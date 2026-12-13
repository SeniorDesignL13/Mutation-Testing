"""DeepEval's faithfulness metric as a judge.

Each call builds a fresh metric, because a metric keeps its claims and verdicts on itself and
the runner scores from several threads at once. The metric runs synchronously, since the runner
already puts each call on its own worker thread.

DeepEval times out and retries its own calls to OpenAI; set
``DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE`` and ``DEEPEVAL_RETRY_MAX_ATTEMPTS`` to change
that. It reads ``OPENAI_API_KEY`` from the environment or a ``.env`` file in the working directory.
A model written ``ollama/<name>`` is served by a local Ollama server instead (mtlj.judges.ollama),
through DeepEval's own ``OllamaModel``, which asks Ollama for output in each step's JSON schema.

The two configs are different judges (a detection rate belongs to a judge *and* its config, see
docs/metrics.md), so they have different names. ``penalize_ambiguous_claims`` stops counting
"borderline" verdicts as faithful.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from functools import partial
from importlib import import_module
from importlib.metadata import version as installed_version
from typing import TYPE_CHECKING

from mtlj.judges import ollama
from mtlj.judges.base import Context, Judge, RawScore, VerdictCounts

if TYPE_CHECKING:
    from deepeval.models import DeepEvalBaseLLM

DEFAULT_MODEL = "gpt-4o-mini"

Measure = Callable[[str, str, list[str]], float | RawScore]


def measure_faithfulness(
    input: str,
    output: str,
    passages: list[str],
    *,
    model: str | DeepEvalBaseLLM,
    penalize_ambiguous_claims: bool = False,
    on_cost: Callable[[float | None], None] | None = None,
    ollama_url: str | None = None,
) -> RawScore:
    """Score ``output`` against ``passages`` with one fresh ``FaithfulnessMetric``.

    An ``ollama/<name>`` model is served by the Ollama server at ``ollama_url`` (default
    ``ollama.base_url()``); any other name is an OpenAI model.

    ``on_cost``, if given, is called once with what DeepEval says the call cost in US dollars
    (None when it can't tell), after the metric has run, also when the metric raises part way
    or the result is then rejected, since the LLM calls already made were billed. The fixture
    recorder uses it to enforce a spending cap, and stops when a cost comes back None.

    DeepEval sometimes returns more verdicts than it extracted claims, mostly on long answers.
    The score is still the share of faithful verdicts, so it is kept, but the verdict counts
    and n_claims are reported as None.

    Raises:
        ValueError: if the answer has claims but no verdict came back. DeepEval scores that
            1.0, though nothing was judged.
    """
    # Imported here because DeepEval adds seconds to startup, which every mtlj command would
    # otherwise pay for.
    from deepeval.metrics import FaithfulnessMetric
    from deepeval.models import OllamaModel, OpenAIModel
    from deepeval.test_case import LLMTestCase

    if isinstance(model, str):
        # A bare name would let DeepEval's USE_* provider settings choose the backend, while
        # every result still reported this model.
        local = ollama.model_name(model)
        if local is not None:
            model = OllamaModel(
                model=local, base_url=ollama_url or ollama.base_url(), temperature=0.0
            )
        else:
            model = OpenAIModel(model=model, temperature=0.0)
    metric = FaithfulnessMetric(
        model=model,
        eval_mode="llm",
        async_mode=False,
        include_reason=False,  # Doesn't affect the score, and would add a fourth LLM call.
        penalize_ambiguous_claims=penalize_ambiguous_claims,
    )
    case = LLMTestCase(input=input, actual_output=output, retrieval_context=passages)
    try:
        score = metric.measure(case, _show_indicator=False)
    finally:
        # Also when measure raises part way: the LLM calls it made before failing were billed.
        if on_cost is not None:
            on_cost(metric.evaluation_cost)

    labels = Counter(str(verdict.verdict) for verdict in metric.verdicts)
    counts = VerdictCounts(labels["yes"], labels["borderline"], labels["no"])
    n_claims = len(metric.claims)
    if n_claims and not any(counts):
        raise ValueError(f"DeepEval returned no verdicts for {n_claims} claims")
    if sum(counts) > n_claims:
        # DeepEval scores over the verdicts it got back, so the score stands, but counts above
        # the claims would be invented. Report neither, as the Ragas adapter does.
        return RawScore(score)
    return RawScore(score, verdict_counts=counts, n_claims=n_claims)


class DeepEvalFaithfulnessJudge(Judge):
    """Scores how well an answer is supported by its passages, from 0 to 1.

    Args:
        model: the OpenAI model DeepEval judges with, or ``ollama/<name>`` for a model served
            by a local Ollama server.
        penalize_ambiguous_claims: count "borderline" verdicts as unfaithful.
        measure: replaces the DeepEval call, for tests.
        ollama_info: what the Ollama server says ``model`` is, for tests. Looked up when not
            given.

    Raises:
        OllamaError: for an Ollama model, if the server can't be reached or hasn't pulled it.
    """

    score_range = (0.0, 1.0)
    higher_is_better = True
    # Each call makes about 3 OpenAI requests (claims, truths, verdicts), so this is about 360
    # requests a minute: under the 500 a minute of OpenAI's first usage tier for gpt-4o-mini.
    default_rate_limit = 120.0

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        *,
        penalize_ambiguous_claims: bool = False,
        measure: Measure | None = None,
        ollama_info: ollama.OllamaModelInfo | None = None,
    ) -> None:
        suffix = "-penalized" if penalize_ambiguous_claims else ""
        self.name = f"deepeval-faithfulness{suffix}"
        self.model = model
        self.version = installed_version("deepeval")
        self.penalize_ambiguous_claims = penalize_ambiguous_claims
        local = ollama.model_name(model)
        ollama_url = None
        if local is not None:
            ollama_url = ollama.base_url()
            info = ollama_info or ollama.fetch_model_info(local, url=ollama_url)
            # Public, so the response cache keys on the exact weights (see Judge.serving).
            self.serving = info.serving()
            # A local model is free and has no API limit, but a GPU serves few calls at once.
            self.default_rate_limit = None
            self.default_max_concurrency = ollama.DEFAULT_MAX_CONCURRENCY
        if measure is None:
            # Load it now, so the seconds this takes don't land in the first scores' latency.
            import_module("deepeval")
        self._measure = measure or partial(
            measure_faithfulness,
            model=model,
            penalize_ambiguous_claims=penalize_ambiguous_claims,
            ollama_url=ollama_url,
        )

    def score_raw(self, input: str, output: str, context: Context) -> float | RawScore:
        """Measure ``output``, passing the context's passages to DeepEval in order."""
        passages = [passage["text"] for passage in context.get("passages", [])]
        return self._measure(input, output, passages)
