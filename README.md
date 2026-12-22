# mtlj — Mutation Testing for LLM Judges

LLM judges (DeepEval, Ragas, your own prompt) score AI answers, and teams trust those scores to
decide what ships. mtlj tests the judge. It changes ("mutates") answers in ways that *should*
lower the score (a swapped name, a wrong number, an inserted "not") and in ways that *shouldn't*
change it (padding, reformatting, reordering). Then it measures, with statistics that account
for the judge's own noise, how often the judge notices each kind of change.

## Quickstart

You need [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/),
which installs the right Python by itself.

```bash
git clone https://github.com/SeniorDesignL13/Mutation-Testing.git
cd Mutation-Testing
uv sync
```

On Windows, clone into a short folder like `C:\code`: some packages have very long file paths.
The first `uv sync` takes a few minutes.

### 1. Try it, free

The example judge in [`examples/keyword_judge.py`](examples/keyword_judge.py) needs no API key
and runs in seconds:

```bash
uv run mtlj audit run --dataset gold --limit 3 --samples 2 --judge examples.keyword_judge:make_judge
```

It prints (shortened):

```text
Planned: 3 originals and 21 mutants, 2 scorings each: 48 scorings with keyword-overlap (none), 8 at a time, no rate limit.

Judge: keyword-overlap (none, version 1.0.0)
Status: complete
Scorings: 48 ok, 0 failed
Noise floor: 0.000

Detection rate (degrading operators)
  entity_swap: n/a, 0/0 detected, excluded no_change 6
  numeric_perturbation: n/a, 0/0 detected, mean drop +0.000, excluded no_change 3, no_headroom 3

Spurious sensitivity (preserving operators, read against 5%)
  reformat_to_bullets: 0.0% [0.0%, 56.1%] (Wilson), 0/3 flagged (0 penalized, 0 rewarded), mean drop +0.000
  verbosity_padding: 66.7% [39.1%, 86.2%] (Wilson), 8/12 flagged (8 penalized, 0 rewarded), mean drop +0.184
    ...
    dose-response: onset 0.0198 [0.00482, 0.104], outside the tested intensities

Saved to runs/keyword-overlap-<date>-<time>
```

The toy judge already shows a flaw an audit is for: it marks down harmless padding (8 of 12
padded answers scored lower), because padding adds words the passages don't contain. There's no
detection rate yet: none of these 3 answers has a name or date to swap, and this judge scores the
one with a usable number change too low to drop any further. `--dataset corpus-v1` has enough that
do.

### 2. Audit a real judge

With an OpenAI key, `cp .env.example .env` and set `OPENAI_API_KEY` in it, then:

```bash
uv run mtlj audit run --dataset gold --limit 3 --output runs/example
```

This audits DeepEval's faithfulness metric, the default judge, with `gpt-4o-mini`: 3 records and
their mutants, 5 scorings each. It's 120 scorings, about 4 minutes and under 15 cents. It prints
(shortened):

```text
Planned: 3 originals and 21 mutants, 5 scorings each: 120 scorings with deepeval-faithfulness (gpt-4o-mini).

Judge: deepeval-faithfulness (gpt-4o-mini, version 4.2.8)
Dataset: gold (3 records)
Status: complete
Samples: 5, alpha: 0.05
Scorings: 120 ok, 0 failed
Noise floor: 0.000

Detection rate (degrading operators)
  entity_swap: n/a, 0/0 detected, excluded no_change 6
    intensity 0.2: n/a, 0/0 detected, excluded no_change 3
    ...
  numeric_perturbation: ...

Spurious sensitivity (preserving operators, read against 5%)
  ...
  verbosity_padding: 8.3% [1.5%, 35.4%] (Wilson), 1/12 flagged (1 penalized, 0 rewarded), mean drop +0.002
    ...
    dose-response: ...

Saved to runs/example
```

No key? A model on your own GPU works too, for free: `--model ollama/qwen2.5:7b-instruct` after
[setting up Ollama](docs/ollama.md).

`--judge` picks the judge: `deepeval-faithfulness` (default), `deepeval-faithfulness-penalized`,
`ragas-faithfulness`, or your own (below). `--model` sets its model. [Judges](docs/judges.md)
explains how the built-in ones differ.

### 3. Read the results

- **Detection rate:** of the mutants that should score lower, how many did, by more than the
  judge's noise. Higher is better.
- **Spurious sensitivity:** of the mutants that shouldn't change the score, how many did anyway.
  It's read against 5%, the rate noise alone gives. Lower is better.
- **Noise floor:** how much the judge's score moves when it scores the *same* answer again.
  Changes smaller than this don't count.
- **Intervals** are 95%. Each line says which kind: the bootstrap from 100 testable mutants up,
  Wilson below that. **Above chance** is after correcting for the number of tests in the run.
- **Dose-response:** the intensity at which the judge starts to react, for operators run at more
  than one intensity.

Three records are only enough to try it: the intervals are wide. For real numbers use all of
`--dataset gold` (20 records) or `--dataset corpus-v1` (919). `--dataset` also takes your own
RAGTruth-format `.jsonl` file. `uv run mtlj audit show runs/example` prints a run's results again,
and [Audit results](docs/results.md) explains every file a run leaves, including the
machine-readable `results.json`.

A big run takes hours, so mtlj asks before any run over 1,000 scorings (`--yes` skips the
question, for `nohup` or CI). The command exits 1 if the run stops early, and a stopped run
doesn't start over: `uv run mtlj audit resume runs/example` scores only what's missing, and ends
with the results an uninterrupted run would have given (see
[Resuming a run](docs/results.md#resuming-a-run)).

Every score a judge returns is also kept in a response cache, `runs/response-cache.sqlite`, so
running the same audit again, or one with a single operator changed, pays only for the calls no
earlier run made. The run prints its hit rate. `--no-cache` calls the judge for every scoring,
`--refresh-cache` calls it for every scoring and keeps the new scores, and `--cache FILE` uses
another file. To clear the cache, delete the file. See
[The response cache](docs/results.md#the-response-cache).

## Audit your own judge

Wrap your judge in a small Python class with a `score_raw(input, output, context)` method that
returns its score, then pass a function that builds it to `--judge`:

```python
# my_judge.py
from mtlj.judges.base import Context, Judge


class MyJudge(Judge):
    name = "my-judge"
    model = "my-model-v2"
    version = "1.0.0"
    score_range = (1.0, 5.0)  # Your judge's own scale; mtlj normalizes it.

    def score_raw(self, input: str, output: str, context: Context) -> float:
        passages = [p["text"] for p in context["passages"]]
        return call_my_judge(question=input, answer=output, sources=passages)


def make_judge(model: str | None) -> Judge:
    return MyJudge()
```

```bash
uv run mtlj audit run --dataset gold --limit 3 --judge my_judge:make_judge
```

[Auditing your own judge](docs/adapters.md) covers the rest: errors, thread safety, claim
verdicts, rate limits and caching.

## Configuration

Every option can live in an audit file instead, so a run can be reviewed and repeated rather
than rebuilt from shell history:

```bash
uv run mtlj audit run --config configs/audit.example.toml --limit 3
```

| Key / option | Default | What it sets |
|---|---|---|
| `dataset` | (required) | `gold` (20 hand-checked records), `corpus-v1` (919), or a RAGTruth `.jsonl` file |
| `judge` | `deepeval-faithfulness` | A built-in judge, or `module:function` for your own |
| `model` | the judge's own (`gpt-4o-mini`) | The judge's model; `ollama/<name>` for a local one |
| `battery` | `default` | The mutations to run: `default`, some of its operators by name (`entity_swap,negation_insertion`), or a battery file ([`configs/battery.example.toml`](configs/battery.example.toml)) |
| `samples` | 5 | Scorings per text. At least 2, so the judge's noise can be measured |
| `seed` | 0 | Seed for generating mutants. The same seed and records give the same mutants |
| `concurrency` | the judge's own, else 4 | Judge calls in flight at once |
| `rate_limit` | the judge's own (120 for DeepEval) | Most judge calls started a minute, retries included; 0 for none |
| `limit` | all | Use only the first N records |
| `output` | a new directory under `runs/` | An empty directory for the run |

[`configs/audit.example.toml`](configs/audit.example.toml) is the study's setup, with each key
explained. Options given on the command line override the file. Relative paths in the file are
read from the file's directory. Everything is checked before anything runs: a mistyped key or a
value of the wrong type stops the command with exit code 2 and names the file and key.

Each run saves the settings it used as `config.toml` in its directory, including the judge's
model and, in `battery.toml`, the exact operators and intensities. `--config
runs/example/config.toml --output runs/again` reruns it. A dataset file is referenced by its
absolute path rather than copied; `originals.jsonl` holds the exact records the run used.

## Documentation

- **[Auditing your own judge](docs/adapters.md)**: writing an adapter
- **[Judging with a local model](docs/ollama.md)**: Ollama setup and supported models
- **[Judges](docs/judges.md)**: the built-in judges, and how Ragas faithfulness differs from DeepEval's
- **[Operators](docs/operators.md)**: every mutation, what it changes, and its validity checks
- **[Audit results](docs/results.md)**: what a run leaves behind and the `results.json` format
- **[Metrics](docs/metrics.md)**: how detection rates, noise and intervals are computed
- **[Human validation sampling](docs/validation.md)**: drawing the sample reviewers label

## Contributing

The team develops with Docker, so the website, API and database run without installing Node or
Postgres.

1. Install **[Docker Desktop](https://docs.docker.com/get-started/get-docker/)**, open it and
   leave it running.
2. In the clone, run `docker compose up`. Wait until the messages slow down (the first time takes
   a few minutes), then open **http://localhost:3000**. You should see a table of green checks.

Every day, `docker compose up`, edit and save: the website and API reload by themselves within a
few seconds. Stop with **Ctrl+C**.

| Address | What it is |
|---|---|
| http://localhost:3000 | The website |
| http://localhost:8000/docs | The API. Click any route, then **Try it out** |

```
src/mtlj/              The Python code
├── operators/           Mutations: changes made to answers  ← most work starts here
│   ├── degrading/         ...that should LOWER a judge's score
│   └── preserving/        ...that should NOT change it
├── judges/              Connects to the judges we test (DeepEval, Ragas, Ollama)
├── engine/              Generates mutants, runs the judge, builds results
├── stats/               Statistics on the results
├── cli/                 The `mtlj` command
└── api/                 The web API the website calls
tests/                 Tests, laid out the same way as src/mtlj/
examples/              Example judge adapters
frontend/              The website (Nuxt + PrimeVue)
scratch/               Your playground. Never committed
docs/                  How to develop, and the team rules
migrations/            Database changes (generated for you)
docker/                How Docker builds the app (rarely touched)
scripts/check.py       Run before every pull request
compose.yaml           What `docker compose up` starts
pyproject.toml         Python packages and tool settings
```

You can ignore the rest: `uv.lock` and `frontend/package-lock.json` are generated, `.github/`
runs the automatic checks, and the dotfiles configure tools.

- **[How to develop](docs/DEVELOPER.md)**: running Python on your machine, how-tos, fixing problems
- **[Rules for contributing](docs/CONTRIBUTING.md)**: how Jira and GitHub work together, Git step by step, pull requests, code style

## License

The code is released under the [MIT License](LICENSE). The corpus in `corpus/v1/` is drawn from
[RAGTruth](https://github.com/ParticleMedia/RAGTruth) (MIT), and its passages keep the terms of
the sources RAGTruth took them from (see [corpus-v1.md](docs/corpus-v1.md)).

## Tech stack

Python 3.12 (uv, FastAPI, SQLAlchemy, Alembic, Typer, spaCy, NLTK,
NumPy/SciPy/statsmodels, DeepEval, Ragas, Ollama) · Postgres 16 · Nuxt 4 + PrimeVue 4 ·
Docker Compose · GitHub Actions
