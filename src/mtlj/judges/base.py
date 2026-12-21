"""Framework-agnostic contract for LLM judges.

A judge evaluates an input/output pair with optional context and returns
a normalized score plus metadata identifying the judge and model.

## Creating a Custom Judge

Subclass Judge to integrate a custom scoring function into mtlj. Each judge provides a name,
underlying model, version, declared score range, and a method for normalizing raw scores to the
range [0.0, 1.0].

### Worked example

Suppose you have a judge that scores responses from 1 to 5, where higher scores indicate better
responses.

from dataclasses import dataclass

from mtlj.judges.base import Judge


@dataclass
class MyJudge(Judge):
    name: str = "MyJudge"
    model: str = "example-model"
    version: str = "1.0.0"
    score_range: tuple = (1.0, 5.0)

    def score_raw(self, input, output, context):
        return 4.0


### Using the judge

judge = MyJudge()

print(judge.name)  # MyJudge

print(judge.model)  # example-model

print(judge.version)  # 1.0.0

print(judge.score_range)  # (1.0, 5.0)

print(judge("q", "a", {}).score)  # 0.75


The raw score of 4.0 becomes 0.75 because it lies three-quarters of the way between the declared
minimum of 1.0 and maximum of 5.0.

### Reporting claim verdicts

A judge that rules on individual claims can return a RawScore instead of a float, so the
verdicts the score ignores are kept (see docs/metrics.md, "Decisions"):

    def score_raw(self, input, output, context):
        return RawScore(4.0, verdict_counts=VerdictCounts(yes=6, borderline=1, no=0), n_claims=7)

The counts may sum to less than n_claims, because some judges (DeepEval faithfulness) skip
a verdict for a claim now and then.

### Caching

The runner can answer a call from its response cache (mtlj.engine.cache) instead of calling
the judge. The cache keys each call on the judge's name, model, version, score range and
cache_settings(): everything else that decides its scores. By default that's the judge's
public instance attributes, which is right when its settings are constructor arguments kept as
they are. Override it when a setting lives somewhere else (a private attribute, a client
object), or an attribute can't be written as JSON:

    def cache_settings(self):
        return {"temperature": self._client.temperature, "prompt": PROMPT}

The cache refuses a judge whose settings aren't JSON, such as a CallableJudge, whose function
can't be told apart from another one with the same name.

### Limits

A judge can say how hard the runner may drive it, as class attributes:

    class MyHostedJudge(Judge):
        default_rate_limit = 120.0  # judge calls a minute, to stay under the API's limit
        default_max_concurrency = 1  # e.g. a local model with room for one request at a time

A run uses them when it isn't given its own (``--rate-limit``, ``--concurrency``). Without
them, a run has no rate limit and makes 4 calls at a time. The rate limit counts calls to the
judge, so a judge whose call makes several backend requests sets it at a share of the API's
limit. They don't change scores, so cache_settings() leaves them out, even when an instance
sets its own.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from numbers import Real
from typing import Any, NamedTuple, final

ScoreRange = tuple[float, float]
Context = Mapping[str, Any]


class VerdictCounts(NamedTuple):
    """How many claims the judge ruled yes, borderline, and no."""

    yes: int
    borderline: int
    no: int


@dataclass(frozen=True, slots=True)
class RawScore:
    """A raw score plus the claim verdicts behind it, for judges that report them."""

    score: float
    verdict_counts: VerdictCounts | None = None
    n_claims: int | None = None


def _is_count(value: object) -> bool:
    """True for a non-negative int; bools are rejected even though they subclass int."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


@dataclass(frozen=True, slots=True)
class JudgeResult:
    """Standardized result returned by any judge."""

    score: float
    raw_score: float
    score_range: ScoreRange
    judge_name: str
    model: str
    version: str
    verdict_counts: VerdictCounts | None = None
    n_claims: int | None = None

    def __post_init__(self) -> None:
        if not isfinite(self.score) or not 0.0 <= self.score <= 1.0:
            raise ValueError("score must be finite and within [0.0, 1.0]")

        low, high = self.score_range
        if not isfinite(low) or not isfinite(high) or low >= high:
            raise ValueError("score_range must have finite bounds with low < high")

        if not isfinite(self.raw_score) or not low <= self.raw_score <= high:
            raise ValueError("raw_score must be finite and within score_range")

        if not all((self.judge_name, self.model, self.version)):
            raise ValueError("judge_name, model, and version are required")

        if self.n_claims is not None and not _is_count(self.n_claims):
            raise ValueError("n_claims must be a non-negative int")

        if self.verdict_counts is not None:
            counts = self.verdict_counts
            if not isinstance(counts, (tuple, list)) or len(counts) != 3:
                raise ValueError("verdict_counts must be three non-negative ints")
            if not all(map(_is_count, counts)):
                raise ValueError("verdict_counts must be three non-negative ints")
            # Store a VerdictCounts even when given a plain tuple or list, so the result stays
            # hashable and callers can rely on .yes / ._asdict().
            object.__setattr__(self, "verdict_counts", VerdictCounts(*counts))
            if self.n_claims is None:
                raise ValueError("n_claims is required when verdict_counts is given")
            # Less than n_claims is allowed: DeepEval sometimes skips a verdict for a claim.
            if sum(self.verdict_counts) > self.n_claims:
                raise ValueError("verdict_counts must not sum to more than n_claims")


class Judge(ABC):
    """Base contract for framework-independent LLM judges.

    Implement score_raw() to integrate any local model, hosted LLM,
    evaluation framework, or deterministic test judge.
    """

    name: str
    model: str
    version: str
    score_range: ScoreRange
    higher_is_better: bool = True
    # How hard a run may drive this judge when it isn't told (see "Limits" above). None leaves
    # it to the runner: no rate limit, and its default concurrency.
    default_rate_limit: float | None = None  # judge calls a minute
    default_max_concurrency: int | None = None  # calls in flight at once
    # How the judge's model is served, when the judge runs it itself rather than calling a hosted
    # API: backend, model, digest, quantization, parameter size, context length
    # (mtlj.judges.ollama). Runs record it in results.json. A judge that sets it on itself also
    # keys its cache on it, so another quantization or context length of the same model never
    # reuses its scores.
    serving: Mapping[str, str | int | None] | None = None

    @abstractmethod
    def score_raw(self, input: str, output: str, context: Context) -> float | RawScore:
        """Return a score on this judge's declared score_range, optionally with verdicts."""
        ...  # Place holder

    def cache_settings(self) -> Mapping[str, Any]:
        """Everything besides name, model, version and score range that decides the scores.

        The response cache keys every call on it, so judges that differ in any of it never
        share a cached score. The default is the public instance attributes (see "Caching" in
        this module's docstring); the values must be JSON for the judge to be cached.
        """
        identity = {"name", "model", "version", "score_range", "higher_is_better"}
        # A judge's limits don't change its scores, even when an instance sets its own.
        limits = {"default_rate_limit", "default_max_concurrency"}
        attributes = getattr(self, "__dict__", {})
        return {
            key: value
            for key, value in attributes.items()
            if not key.startswith("_") and key not in identity and key not in limits
        }

    @final
    def __call__(self, input: str, output: str, context: Context) -> JudgeResult:
        """Evaluate and return a normalized score with judge metadata."""
        low, high = self.score_range

        if not isfinite(low) or not isfinite(high) or low >= high:
            raise ValueError("score_range must have finite bounds with low < high")

        raw = self.score_raw(input, output, context)
        if not isinstance(raw, RawScore):
            raw = RawScore(raw)
        # Only real numbers: float() would quietly turn True into 1.0 and "0.5" into 0.5.
        if isinstance(raw.score, bool) or not isinstance(raw.score, Real):
            raise TypeError(f"Judge {self.name!r} returned {raw.score!r}; expected a real number")
        try:
            raw_score = float(raw.score)
        except OverflowError:
            # An int too big for a float (e.g. 10**400) is out of range, not a crash.
            raw_score = float("inf")

        if not isfinite(raw_score) or not low <= raw_score <= high:
            raise ValueError(
                f"Judge {self.name!r} returned {raw_score}; "
                f"expected a finite score in [{low}, {high}]"
            )

        normalized = (raw_score - low) / (high - low)

        if not self.higher_is_better:
            normalized = 1.0 - normalized

        return JudgeResult(
            score=normalized,
            raw_score=raw_score,
            score_range=self.score_range,
            judge_name=self.name,
            model=self.model,
            version=self.version,
            verdict_counts=raw.verdict_counts,
            n_claims=raw.n_claims,
        )
