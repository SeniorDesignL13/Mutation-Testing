# Audit results

Every `mtlj audit run` leaves one directory:

| File | What it holds |
|---|---|
| `results.json` | The results. This is what the dashboard, CI and analysis read |
| `evaluations.jsonl` | Every scoring, one line each, including failures and verdict counts |
| `originals.jsonl`, `mutants.jsonl`, `skipped.jsonl` | What was scored, and what was skipped and why: `no_change`, `operator_error`, `invalid` (a broken degrading mutant, see [operators.md](operators.md#validity-filter)) or `repeated_dose` |
| `excluded.jsonl` | Records left out before any mutant was made, and why (see [corpus-v1.md](corpus-v1.md#sanity-checks)) |
| `run.json` | The seed, battery and library versions behind the mutants |
| `config.toml` | The settings the run used, as an audit file `mtlj audit run --config` can rerun. It names the judge's model even when the run used the default. `output` is left out so a rerun gets its own directory. A dataset file is referenced by its absolute path, not copied |
| `battery.toml` | The operators and intensities the run used, written from the battery it loaded, so a rerun isn't changed by later edits to a battery file or to the default battery |
| `audit.json` | What resuming the run needs: the dataset label and samples its results are built with, the judge that scored it (class, name, model, version, and a SHA-256 of its settings, never the settings themselves, which can hold API keys) and its limits. Written before the first judge call |
| `evaluations.superseded.jsonl` | Only after a resume that scored failed scorings again: their old rows, so every paid call stays on record |
| `.lock` | Empty. Held while a process scores into the directory, so two can't at once |

`mtlj audit show <run directory>` prints `results.json`. `mtlj.engine.results.read_results` loads
it in Python. [metrics.md](metrics.md) defines every metric below.

The file holds no timestamps, so the same run always gives identical bytes. A run that was
stopped and resumed gives the same bytes as one that never stopped.

## The response cache

`mtlj audit run` and `mtlj audit resume` keep every score the judge returns in one SQLite file,
`runs/response-cache.sqlite`, shared by every run. Before calling the judge, a run looks the
scoring up there, and a scoring it finds costs nothing and takes no time. So:

- **The same audit again** is answered entirely from the cache. The run prints
  `Response cache (...): 785 of 785 scorings answered from it (100.0% hit rate)`.
- **A run with one operator changed** calls the judge only for that operator's mutants. The
  originals and every other operator's mutants are the same texts as before, so they're hits.
- **A resume** looks up only the scorings the run is missing. A scoring already in
  `evaluations.jsonl` is never looked up or stored again, so nothing is counted twice.

A cached scoring's line in `evaluations.jsonl` has `"cached": true` and the latency of the call
that first made it. `results.json` is the same whether its scores were cached or not.

**What makes a hit.** The key is the judge (its name, model, version, score range and settings, so
the DeepEval and DeepEval-penalized configs never share a score; for a model served by Ollama, the
settings include how it's served, see [ollama.md](ollama.md#what-a-run-records)), the exact
question, answer and passages, and the sample number. Each of a run's samples of a text is its own
entry, so a rerun gets back the same 5 samples, not one score 5 times, and the noise floor is
unchanged. A run with more samples calls the judge only for the new ones. A new judge or library
version makes new entries. Failed scorings are never cached, so they're tried again next time.

**Options.**

| Option | What it does |
|---|---|
| (none) | Use `runs/response-cache.sqlite`, creating it if needed |
| `--cache FILE` | Use another file, for example one per study |
| `--refresh-cache` | Call the judge for every scoring, and replace the cached scores with the new ones. For fresh samples of texts already scored |
| `--no-cache` | Call the judge for every scoring and store nothing |

**Clearing it.** Delete the file (and any `response-cache.sqlite-wal` or `-shm` next to it) when
no run is using it. Nothing else refers to it: runs keep their own scores in their directories.

**Custom judges.** A judge whose settings can't be written as JSON, such as a `CallableJudge`,
can't be cached safely: two of them with the same name could be given each other's scores. With
the default cache, such a run goes on without a cache and prints a warning. With `--cache` or
`--refresh-cache`, it stops with exit code 2. A judge class can say what decides its scores with
`cache_settings()` (see [Auditing your own judge](adapters.md)).

## Verdict counts

A judge that rules on claims one by one (DeepEval and Ragas faithfulness) stores, on each
scoring's line in `evaluations.jsonl`, how many claims it extracted (`n_claims`) and how many
verdicts came back yes, borderline and no (`verdict_yes`, `verdict_borderline`, `verdict_no`).

`n_claims` is not the denominator of the score. Both judges score the share of faithful
verdicts among the verdicts they got back, and the verdicts don't always match the claims:

- **Fewer verdicts than claims.** The judge skipped some claims. All four fields are kept, and
  the verdicts sum to less than `n_claims`.
- **More verdicts than claims.** This happens now and then on long answers (7 of 1,735 live
  pilot scorings with DeepEval). The score is kept, but all four fields are empty (`null`),
  because counts above the claims would be invented.

Judges that don't rule on claims leave all four fields empty.

## Resuming a run

A run that stopped part way, for whatever reason (the judge went down, Ctrl+C, `docker stop`,
SIGKILL, a power cut), carries on from where it stopped:

```bash
uv run mtlj audit resume runs/example
```

It scores only the scorings `evaluations.jsonl` has no row for, with the run's own mutants,
judge, model and samples, read from its directory. Nothing is regenerated, and the original
dataset or settings files aren't needed. Everything is checked before any call is made: a
different judge (another version, model or settings), a row that isn't one of the run's
scorings, or a scoring stored twice stops it with exit code 2 and leaves the directory as it
was. It asks before scoring more than 1,000, like `audit run`.

- **A row cut short** by the process dying mid-write is dropped and scored again.
- **Failed scorings:** `--retry-errors transient` (the default) scores again those that failed
  for a reason that passes (a timeout, a rate limit, the judge being down). `all` also
  scores again those that failed for good, such as after fixing a revoked API key, and `none`
  keeps every failure. The old rows move to `evaluations.superseded.jsonl`, so
  `evaluations.jsonl` keeps one row per scoring.
- **Limits:** `--concurrency` and `--rate-limit` default to the run's own; the new ones are
  recorded in `results.json`.
- A resume can be stopped and resumed again. While a run or a resume is scoring, another one on
  the same directory is refused.
- A run made before `audit.json` existed is resumed from its `config.toml`, with a warning: only
  the judge's name, model and version can be checked against it, not its settings.

In Python, `mtlj.engine.audit.prepare_resume` shows what a resume would do without changing
anything, and `resume_audit` does it.

## Versioning

`schema_version` is 1, and `read_results` refuses every version but its own. Bump it only for a
breaking change: a field removed, renamed or given a new meaning. A new field doesn't bump it.
Readers ignore fields they don't know, so an older `mtlj` still reads a newer file, and a new
field needs a default so files written before it still read. Other readers, like the dashboard,
should ignore unknown fields too. To change the format, update the models in
`src/mtlj/engine/results.py` and this page, and bump `SCHEMA_VERSION` in the same change if it
breaks.

## Format

```json
{
  "schema_version": 1,
  "run": {},
  "noise": {},
  "operators": [],
  "correction": {},
  "variance": {}
}
```

### `run`

| Field | Meaning |
|---|---|
| `judge` | `name`, `model` and `version`. A rate belongs to a judge and its config, so each has its own run. `serving` says how a locally served model ran (`backend`, `model`, `digest`, `quantization`, `parameter_size`, `context_length`; see [ollama.md](ollama.md)): null for a hosted judge, and in files written before runs recorded it |
| `dataset`, `n_records` | Which dataset the records came from, and how many were used |
| `samples` | N, how many times each text was meant to be scored |
| `alpha` | The false-detection rate |
| `ci_level` | The confidence level of the intervals |
| `base_seed`, `battery`, `drop_repeated_doses` | How the mutants were generated |
| `status` | `complete`, `aborted` or `insufficient_data` |
| `reason` | Why the status isn't `complete`, otherwise null |
| `scorings` | `total`, `ok`, `errors` and `errors_by_type` |
| `limits` | `max_concurrency`, the judge calls in flight at once, and `rate_limit`, the most started a minute (null for none): what the run used, the judge's defaults filled in. Null in files written before runs recorded it. How long calls waited for the rate limit is timing, so it isn't kept here; `mtlj audit run` prints it |

`noise`, `correction`, `variance` and `operators` are only filled in when `status` is
`complete`. Otherwise the first three are null and `operators` is empty:

- **`aborted`:** the run stopped early, because the judge went down or it was stopped with
  Ctrl+C, SIGTERM or SIGHUP. Its rates would mix scored mutants with ones never
  reached, so none are reported. What was scored is still in `evaluations.jsonl`.
- **`insufficient_data`:** no original has the two or more scores that measure noise.

A complete run can still have failed scorings. Check `scorings.errors`.

### `noise`

`sigma` is the noise floor. `n_originals` is how many originals it comes from.

Read a small run's sigma with care. If every original scored the same on every sample, sigma and
tau are 0, so the smallest move counts. The first three gold-set records do this: they score 1.0
every time, so a run of just those flags a padded answer for one lower score in five.

### `operators`

One entry per operator, sorted by name: `operator`, `family`, `operator_errors`,
`repeated_doses`, `overall`, `by_intensity`, `dose_response` and `rejection`. `operator_errors`
counts mutants the operator crashed on, which are in no rate's denominator and no `excluded`
count. A rate with a high count is measured on a smaller sample than it looks. `by_intensity`
lists `{"intensity", "repeated_doses", "result"}` for each intensity in the battery, including
ones with no mutants.

`repeated_doses` counts mutants dropped because they changed no more than the same record's
mutant at a lower intensity, or made exactly the same edit (`same_text_as_intensity` in
`skipped.jsonl`). Entity swap at 1.0 asks for 5 swaps, but a record with only 2
entities gets 2, the same as at 0.6, so its 1.0 mutant is dropped and a higher intensity always
means a bigger change. Those records are in no denominator at that intensity. A high count
means the intensity is measured on fewer records, and on different ones (those with more
entities) than the intensities below it, which matters when comparing rates across intensities
and for `dose_response`.

`overall` pools the operator's intensities. A record appears once per intensity there, and those
mutants share one original, so one unlucky draw can move them together. Its Wilson interval
treats those mutants as independent, so it's too narrow. Its bootstrap interval resamples whole
records, so it holds. Use `by_intensity`, or the pooled `bootstrap_ci`, for anything that
depends on an interval's width. An operator with one intensity has nothing to pool, so its
`overall` is that intensity's result.

Both `overall` and `result` hold:

| Field | Meaning |
|---|---|
| `metric` | `detection_rate` or `spurious_sensitivity` |
| `rate` | The rate. Null when nothing is testable |
| `wilson_ci` | The Wilson interval, as `[low, high]` |
| `bootstrap_ci` | The record-level bootstrap interval: `ci`, `level`, `n_resamples`, `n_valid` and `seed`. Its `ci` is null when no resample had a rate |
| `headline_interval` | Which interval to show first: `bootstrap` from 100 testable mutants, `wilson` below that |
| `testable` | The denominator |
| `excluded` | Mutants left out, by reason: `no_change`, `no_scores`, and `no_headroom` for detection rate |
| `tau`, `n_samples` | The threshold, at N scores on both sides |
| `paired_delta` | `mean`, `ci`, `sd` and `n` of the drop in score. Negative means scores rose |
| `effect_size` | The mean drop in units of sigma. Null when sigma is 0 |
| `p_value`, `above_chance` | The exact binomial test of the hits against `alpha`, and whether p < `alpha` |
| `p_adjusted`, `above_chance_corrected` | The same test after the correction below, and whether the adjusted p < `q` |

`wilson_ci`, `bootstrap_ci` and `headline_interval` are null when nothing is testable. Show the
interval `headline_interval` names, and say which it is: intervals from runs of different sizes
aren't the same kind.

Detection rate adds `detected` and `verdict_shift`. Spurious sensitivity adds `flagged`, `penalized` and `rewarded`.
Read either rate against `alpha`, not against 0: a judge blind to the operator still hits about
`alpha` of mutants through noise. The four test fields are null when the test wasn't run. That's
when nothing is testable, and in an `overall` that pools several intensities, because the test
assumes independent mutants. A judge blind to the change came out above chance 7.9% of the time
when pooled, in a simulation with 20 records, 4 intensities and N = 5.

`verdict_shift` is the share of mutants the score missed but whose "yes" verdicts still dropped
beyond noise ([metrics.md](metrics.md#verdict-shift-without-score-drop)). It's null for a judge
that reports no verdict counts, and in files written before it existed, so it needed no schema
bump. Its fields:

| Field | Meaning |
|---|---|
| `rate`, `wilson_ci` | `shifted` ÷ `testable`, and its Wilson interval. Null when nothing is testable |
| `shifted` | Mutants not detected by the score whose yes share dropped by more than `tau` |
| `testable` | The denominator: the mutants detection rate tests that also have verdict counts and headroom. `missed` + `detected` |
| `missed`, `detected` | The testable mutants the score didn't detect, and did |
| `excluded` | Testable-by-score mutants verdicts can't test: `no_counts` and `no_headroom` |
| `sigma`, `tau`, `n_samples` | The yes share's noise floor and threshold, at N scorings on both sides |

`dose_response` is the operator's fitted curve and onset
([metrics.md](metrics.md#dose-response-curve)). It's null unless two or more intensities above 0
have a testable mutant, so it's null for the reformatting operators, which run at 1.0 only.
Intensity 0 changes nothing and isn't fitted.

`rejection` is how many of a degrading operator's mutants the validity filter rejected
([operators.md](operators.md#rejection-rate)): `rejected`, `produced` (every mutant that changed
the text, kept, rejected or dropped as a repeated dose), `rate` (`rejected` ÷ `produced`, null
when nothing was produced), `threshold` (0.1) and `flagged` (a rate above the threshold from at
least 20 mutants: review the operator before trusting its rates). It's null for preserving
operators, which aren't checked, and in files written before it existed, so it needed no schema
bump.

| Field | Meaning |
|---|---|
| `onset` | The intensity at which the hit rate is `benchmark` of the way from `alpha` to 1. Null when the best fit is no response at any intensity, 0 when every mutant at every intensity is a hit |
| `onset_ci` | Its profile-likelihood interval, `[low, high]`. `high` is null when the data can't rule out a judge that never responds (infinite) |
| `slope` | The slope on log intensity. Null when `onset` is null or 0 |
| `responds` | Whether the hit rate rises above chance somewhere: `high` isn't null |
| `in_range` | Whether `onset` lies between the lowest and highest intensity fitted |
| `fit_p_value` | How well the curve fits the rates. Null with two intensities |
| `alpha`, `benchmark`, `level` | The curve's floor, the onset's benchmark (0.10) and the interval's level |
| `points` | Each intensity fitted: `intensity`, `hits`, `testable` and the curve's `fitted_rate` there |

### `correction`

Every `by_intensity` test in the run, of every operator, degrading and preserving alike, is one
family for the Benjamini-Hochberg correction
([metrics.md](metrics.md#multiple-comparison-correction)). `method` is `benjamini-hochberg`,
`q` is `alpha`, and `n_tests` counts the tests that were run. Pooled figures aren't tested, so
they aren't in it. Judge a result by `above_chance_corrected`. `above_chance` stays in the file
so you can see what the correction changed.

### `variance`

The report from `mtlj.stats.variance`: `level`, a `baseline` estimate from the originals, and one
entry in `conditions` per operator and intensity, with its `ratio` to the baseline. An intensity
with no mutants has a null `estimate`. Its shape belongs to `mtlj.stats.variance`, which
documents it.
