# Auditing your own judge

mtlj can audit any judge you can call from Python: an LLM prompt of your own, a hosted
evaluation API, a fine-tuned classifier. You wrap it in a small **adapter**, a subclass of
`mtlj.judges.base.Judge`, and pass it to `mtlj audit run --judge`.

[`examples/keyword_judge.py`](../examples/keyword_judge.py) is a complete adapter to copy. Try it:

```bash
uv run mtlj audit run --dataset gold --limit 3 --judge examples.keyword_judge:make_judge
```

## The adapter

```python
from mtlj.judges.base import Context, Judge


class MyJudge(Judge):
    name = "my-judge"  # Recorded with every score, and names the run's directory.
    model = "my-model-v2"  # The model or backend behind it.
    version = "1.0.0"  # Bump when the prompt or logic changes.
    score_range = (1.0, 5.0)  # The scale score_raw returns on.
    higher_is_better = True  # False for an error or hallucination score.

    def score_raw(self, input: str, output: str, context: Context) -> float:
        passages = [p["text"] for p in context.get("passages", [])]
        return call_my_judge(question=input, answer=output, sources=passages)


def make_judge(model: str | None) -> Judge:
    return MyJudge()
```

**`score_raw`** gets one answer to judge:

| Argument | What it is |
|---|---|
| `input` | The question the answer responds to |
| `output` | The answer: the original, or a mutant of it |
| `context` | `{"passages": [{"passage_id", "text", "title"}, ...]}`: the sources the answer should be faithful to, in order |

It returns a number on `score_range`. mtlj normalizes it to 0-1 with higher = better, and checks
it: a score outside the range, NaN or a non-number is recorded as that scoring's error rather
than counted. **Raise an exception when the judge can't score** (a timeout, a malformed
response); mtlj records the error, keeps going, and `mtlj audit resume --retry-errors all` can
retry it later. Don't return a made-up score.

**Several calls run at once**, each on its own thread, so `score_raw` must be thread-safe: build
per-call state inside it rather than on `self`.

**`make_judge`** is what `--judge my_module:make_judge` calls, with the `--model` value (None when
none was given). `my_module` is imported from the current directory, like `python -m`, or from an
installed package. Any callable that returns a `Judge` works, including the class itself if its
constructor takes the model.

## Optional parts

**Claim verdicts.** If your judge rules on individual claims, return a `RawScore` so the
verdicts behind the score are kept and reported:

```python
from mtlj.judges.base import RawScore, VerdictCounts

return RawScore(4.0, verdict_counts=VerdictCounts(yes=6, borderline=1, no=0), n_claims=7)
```

**Limits.** A hosted API has a rate limit; a local GPU has room for few calls at once. Say so on
the class, and runs use it unless told otherwise (`--rate-limit`, `--concurrency`):

```python
default_rate_limit = 60.0  # judge calls started a minute
default_max_concurrency = 2  # calls in flight at once
```

Without them a run makes 4 calls at a time with no rate limit.

**Settings.** mtlj caches responses, keyed on the judge's name, model, version, score range and
`cache_settings()`, which defaults to the instance's public attributes. If a setting that changes
scores lives elsewhere (a private attribute, a prompt constant), return it from
`cache_settings()` so two configurations never share cached scores:

```python
    def cache_settings(self):
        return {"temperature": self.temperature, "prompt": PROMPT}
```

Never put API keys in public attributes: `cache_settings()` is hashed into every run's
`audit.json`.

**A local model.** If your judge's model can be served by Ollama, see
[Judging with a local model](ollama.md) for how the built-in judges do it.

## Checking it

Score one example before auditing:

```bash
uv run python -c "from my_module import make_judge; j = make_judge(None); print(j('Where is Paris?', 'Paris is in France.', {'passages': [{'passage_id': 'p1', 'text': 'Paris is the capital of France.', 'title': None}]}))"
```

Then audit a few records with `--limit 3` and read the results ([Audit results](results.md)). A
deterministic judge (like the example) has no noise, so any change it reacts to counts; an LLM
judge needs `samples` of at least 2 for mtlj to measure its noise.

To add a judge to mtlj itself, so it has a short `--judge` name, see "Adding an adapter" in
`tests/judges/test_contract.py`: every built-in judge must pass that contract suite.
