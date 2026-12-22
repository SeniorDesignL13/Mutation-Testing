# The judge population (MTLJ-88)

Which judges the study audits, the exact versions and models it audits them with, and why. The
selection matches Table 17 of the Final Design Document (Section 11.5). This page adds the
criteria, the evidence behind them and the pins a rerun needs.

## The population

Three judge configurations from two frameworks, all on one local model:

| CLI name (`--judge`) | Framework | Metric and settings | Why it is in |
|---|---|---|---|
| `deepeval-faithfulness` | DeepEval 4.2.8 | `FaithfulnessMetric`, defaults: "borderline" verdicts count as faithful | The most downloaded open-source faithfulness judge; claim-by-claim, which lines up with the operators |
| `deepeval-faithfulness-penalized` | DeepEval 4.2.8 | The same, `penalize_ambiguous_claims=True`: borderline counts as unfaithful | The one setting that changes how unclear claims count. The feasibility study saw contradictions marked "unclear", which this setting is meant to catch |
| `ragas-faithfulness` | Ragas 0.4.4 | `Faithfulness` from `ragas.metrics.collections`, defaults | The second most downloaded; nominally the same metric built a different way, so the two can be compared directly |

Two frameworks, as the ticket requires. A detection rate belongs to a judge *and* its settings
([judges.md](judges.md)), so the two DeepEval configurations are reported as separate judges.

## Selection criteria

1. **Adoption.** The study asks whether the judges teams actually use can be trusted, so the
   judges are chosen for use, not for quality. Adoption is measured by PyPI downloads (the judges
   run inside Python test suites and pipelines) and GitHub stars.
2. **Availability.** Anyone can rerun the audit: the judge is open source under a permissive
   license, installs from PyPI, and runs on a local model, so the audit costs nothing and the
   model can be pinned to exact weights.
3. **A faithfulness metric that scores an answer against retrieved passages.** That is what
   the operators test: a degrading operator adds an unsupported claim, and a preserving one
   changes nothing a faithfulness judge should care about.
4. **An adapter exists or is cheap to write**, within the time left before the full audit
   (Sprint 5).

## Candidates

Adoption as of 13 December 2026: PyPI downloads in the last month from
[pypistats.org](https://pypistats.org), GitHub stars and last push from the GitHub API.

| Framework | PyPI downloads, last month | GitHub stars | License | Decision |
|---|---|---|---|---|
| DeepEval (`deepeval`) | 3,404,814 | 20,225 | Apache-2.0 | **In** (two configurations) |
| Ragas (`ragas`) | 1,295,336 | 16,600 | Apache-2.0 | **In** |
| Promptfoo | n/a (an npm package) | 28,333 | MIT | Out for now: a Node.js tool whose graders are rubrics each team writes, so there is no single published metric to audit. A Promptfoo adapter is a stretch goal |
| Arize Phoenix (`arize-phoenix`) | 549,841 | 12,644 | not a standard open-source license (GitHub reports `NOASSERTION`) | Out: a hallucination label per answer rather than a claim-level score, and the license doesn't meet the availability criterion as clearly |
| TruLens (`trulens`) | 25,488 | 3,720 | MIT | Out: about 1% of DeepEval's downloads |
| UpTrain (`uptrain`) | 833 | 2,366 | Apache-2.0 | Out: no commit since August 2024 |

DeepEval and Ragas lead the Python faithfulness judges by a wide margin, and both meet every
criterion. Promptfoo has the most stars but isn't a Python library, and it doesn't ship one fixed
faithfulness metric.

## Pins

Everything that decides a judge's scores is fixed and recorded, so the audit can be rerun and
compared later.

| What | Pin | Where it is recorded |
|---|---|---|
| DeepEval | 4.2.8 | `uv.lock`; every scoring's `version` in `evaluations.jsonl` |
| Ragas | 0.4.4 (MTLJ-108) | the same |
| Judge model | Llama 3.1 8B Instruct, 4-bit `Q4_K_M`, Ollama tag `llama3.1:8b` | `--model ollama/llama3.1:8b`. Each run's `results.json` records Ollama's model digest, the exact weights, in `run.judge.serving` ([ollama.md](ollama.md#what-a-run-records)), and the response cache keys on it. `audit.json` keeps only a hash of the judge's settings, and `evaluations.jsonl` rows have no digest |
| Sampling | DeepEval at temperature 0; Ragas at its own 0.01 with 4,096 output tokens | the adapters' settings, hashed into `audit.json` |
| Ollama context | `OLLAMA_CONTEXT_LENGTH=8192` | set on the Ollama server ([ollama.md](ollama.md#set-up)). Each run's `results.json` records the length the model ran with, as `context_length` in `run.judge.serving` |

The Ollama digest is pinned by the first full-audit run on the lab PCs: every later run's
`results.json` must report the same digest. A run whose digest differs is on different weights and is a different
judge.

The model is part of a judge's identity: `deepeval-faithfulness` on `llama3.1:8b` is a
different judge from the same metric on `gpt-4o-mini`, and its rates are reported apart. Why
Llama 3.1 8B: it runs on an 8 GB GPU, so the study costs nothing and anyone can repeat it, and
its license permits research use with attribution (FDD Sections 16 and 19).

## Running it

One run per judge configuration, the same battery, seed and samples for each:

```bash
uv run mtlj audit run --config configs/audit.example.toml --dataset corpus-v1 \
    --judge deepeval-faithfulness --model ollama/llama3.1:8b --output runs/full-deepeval
uv run mtlj audit run --config configs/audit.example.toml --dataset corpus-v1 \
    --judge deepeval-faithfulness-penalized --model ollama/llama3.1:8b --output runs/full-deepeval-penalized
uv run mtlj audit run --config configs/audit.example.toml --dataset corpus-v1 \
    --judge ragas-faithfulness --model ollama/llama3.1:8b --output runs/full-ragas
```

The battery for the full audit (which operators beyond the default battery to add) is settled
in MTLJ-86, not here.
