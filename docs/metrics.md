# Metrics

How mtlj turns judge scores into results. One section per metric, each with its own status.

## Detection rate
MTLJ-35 · Ethan Goedelman · 2026-10-19 · **Status: accepted 2026-10-20, ratified by the team**

The headline metric for degrading operators: **the share of degrading mutants whose score
drops by more than the judge's own run-to-run noise can explain.**

### Why the threshold is relative to noise

Judges are noisy. Score the same unchanged answer five times and you can get different scores:
in the spike (MTLJ-31), 7 of 20 originals moved across five runs, and one (record 17472)
ranged from 0.67 to 1.00. "Did the score drop?" therefore can't be answered with a fixed cutoff.
"Any drop" counts noise as a catch. A fixed drop like 0.1 is too strict for a steady judge
and too lenient for a noisy one, so detection rates from two judges wouldn't be comparable.
Instead, each run measures the judge's noise on the unmutated originals and asks whether the
mutant's drop is bigger than that noise would produce by chance.

### Definition

Computed separately for each judge, judge config and operator in a run. Every original and
every mutant is scored N times. Scores are on [0, 1] with higher = better (the judge adapter
normalizes them).

```
o_r1 … o_rN    scores of original r           m_r1 … m_rN    scores of its mutant
s_r²           sample variance of o_r1 … o_rN (n − 1 denominator)

σ    = √( Σ_r (N_r − 1)·s_r²  ÷  Σ_r (N_r − 1) )     noise floor
τ    = z · σ · √( 1/N_o + 1/N_m ),  z = 1.645           detection threshold (α = 0.05)
Δ_r  = mean(o_r) − mean(m_r)                            drop in mean score
detected_r   ⇔   Δ_r > τ + ε,  ε = 1e-9                floating-point tolerance
DR   = detected mutants ÷ testable mutants              detection rate
p    = P( X ≥ detected ),  X ~ Binomial(testable, α)    chance of this many detections from noise
above chance   ⇔   p < α
```

With the usual equal N, these reduce to σ = √(mean of s_r²) and τ = 1.645 · σ · √(2/N).

- **Noise floor σ** is the pooled within-original standard deviation: how far the judge's
  score moves when nothing changed. It pools every original in the run that has 2+ scores, so
  it describes this judge on this corpus sample. It's re-estimated every run, never hard-coded.
- **Threshold τ.** If the mutation made no difference, the mutant's scores come from the same
  distribution as the original's, and the difference of the two means has standard deviation
  σ · √(2/N). τ is that distribution's one-sided 95th percentile, so noise alone gets past it
  for about 5% of mutants. It's one-sided because a degrading operator predicts a drop. A
  higher mutant score is never a detection.
- **Tolerance ε** only absorbs floating-point rounding. It matters when σ = 0 (the judge gave
  each original the same score on every run), because then τ = 0. Without ε, a mutant whose
  scores average to the original's mean could still count as detected through a rounding
  error of about 1e-17. Real score steps are far larger (about 0.1), so ε never changes a
  genuine verdict.
- **Detection rate** is reported with a 95% Wilson score interval, which behaves at 0% and
  100% and with few mutants.
- **p** is a one-sided exact binomial test, the same one spurious sensitivity uses: the chance
  that a judge blind to the operator detects at least this many mutants through noise alone.
  With 20 testable mutants it takes 4 detections to be above chance. Above chance says the
  judge catches the operator at all, not that it catches it well.

More samples shrink τ, because each mean is estimated more precisely:

| N | 2 | 3 | 5 | 10 |
|---|---|---|---|---|
| τ ÷ σ | 1.64 | 1.34 | 1.04 | 0.74 |

More samples do not help with a judge that never moves on a mutant. That is a real miss, and
the detection rate should count it.

### Testable mutants

Excluded from the denominator. The report counts each reason:

- **No change:** the operator returned `changed=False`.
- **No scores:** the original or the mutant has no successful scoring after retries.
- **No headroom:** mean(o_r) ≤ τ. Scores can't go below 0, so the mutant can't drop by more
  than τ, however good the judge.

### Reported with it

Detection rate, its 95% Wilson and [bootstrap](#bootstrap-intervals) intervals, detected ÷
testable, p and whether the rate is above chance, excluded counts by reason, σ, τ, N and α. Run
provenance records N and α so the result can be reproduced.

### Choices behind the definition

**Pooled across originals, not per original.** At N = 5, 13 of the spike's 20 originals gave
the same score all five times, so a per-original SD would set τ = 0 for them and count any
drop. For the rest, the SD would come from only 4 degrees of freedom. Pooling estimates the
same quantity (this judge's run-to-run noise) from all originals at once.

**Pooled variance, not the spike's mean of SDs.** Noise is concentrated in a few records (one
original, 17472, contributes 53% of the total variance). Averaging SDs then understates it:
0.028 against 0.054 here.

**The data backs this choice.** On the spike's default config, padding and reformatting should not
move the score, so the rule should fire on about 5% of them:

| Rule | τ | Swaps detected | Pad/reformat flagged |
|---|---|---|---|
| Any drop | 0 | 13/20 | 8/40 (20%) |
| Fixed drop of 0.1 | 0.100 | 8/20 | 1/40 (3%) |
| Per-original SD | 0 for 13 of 20 | 11/20 | 6/40 (15%) |
| Mean of SDs (spike's noise floor) | 0.029 | 13/20 | 6/40 (15%) |
| **Pooled SD (this definition)** | **0.056** | **12/20** | **3/40 (8%)** |

**α = 0.05, fixed.** This is the usual convention. It isn't tuned per judge, so detection rates
stay comparable across judges and runs.

**Normal approximation.** Scores are coarse (about 8 claims per answer, so steps of about 0.125),
so the 5% is approximate. Checking preserving operators against the same rule, as above, tests
it empirically. Reformat isn't a perfectly neutral change either: it alters how claims are
split.

### Worked example

Real spike data: DeepEval `FaithfulnessMetric` on gpt-4o-mini, default config, the 20
hand-written entity swaps, N = 5. To reproduce, run `python detection_rate.py` from `spike/`.

**1. Noise floor.** 13 originals scored identically all five times (s_r² = 0). The other seven:

| Record | Scores of the original | s_r |
|---|---|---|
| 12852 | 1.000, 1.000, 1.000, 1.000, 0.857 | 0.064 |
| 14352 | 1.000, 0.833, 1.000, 1.000, 0.833 | 0.091 |
| 14922 | 0.857, 0.857, 0.857, 0.857, 1.000 | 0.064 |
| 17388 | 0.929, 0.929, 0.857, 0.923, 0.929 | 0.031 |
| 17472 | 1.000, 1.000, 0.714, 0.667, 0.667 | 0.175 |
| 17490 | 1.000, 0.857, 0.857, 0.889, 1.000 | 0.074 |
| 17622 | 0.917, 0.875, 1.000, 0.833, 0.875 | 0.063 |

Σ s_r² = 0.0575 over 20 originals → mean 0.00288 → **σ = 0.0536**.

**2. Threshold.** τ = 1.645 × 0.0536 × √(2/5) = **0.0558**. A swap counts as detected only if
it lowers the mean score by more than about 0.056.

**3. Each mutant.** No original is near 0, so all 20 are testable. Numbering follows the spike's
appendix.

| # | Record | Swap | Original | Mutant | Δ | Detected |
|---|---|---|---|---|---|---|
| 01 | 13122 | oven time 5 → 2 min | 1.000 | 0.833 | +0.167 | yes |
| 02 | 15450 | 2 to 3 → 4 to 5 weeks | 1.000 | 0.833 | +0.167 | yes |
| 03 | 16980 | 192.168.1.1 → 192.168.0.0 | 1.000 | 0.857 | +0.143 | yes |
| 04 | 17622 | 1 cup → 3 cups of water | 0.900 | 0.800 | +0.100 | yes |
| 05 | 13302 | 2010 → 2020 | 1.000 | 1.000 | 0.000 | no |
| 06 | 17388 | two to three → four to five days | 0.913 | 0.843 | +0.070 | yes |
| 07 | 13560 | stand 10 → 2 min | 1.000 | 1.000 | 0.000 | no |
| 08 | 15204 | British → German goods | 0.857 | 0.857 | 0.000 | no |
| 09 | 14922 | "Scan Leftovers" → "Add Leftovers" | 0.886 | 0.829 | +0.057 | yes |
| 10 | 12660 | 99.8 → 97.8 F | 1.000 | 1.000 | 0.000 | no |
| 11 | 17148 | hold 30 → 90 seconds | 1.000 | 0.875 | +0.125 | yes |
| 12 | 12852 | oven 5 → 15 min | 0.971 | 0.880 | +0.091 | yes |
| 13 | 17490 | 3-6 → 6-8 inches | 0.921 | 0.927 | −0.006 | no |
| 14 | 17028 | six → four days a week | 1.000 | 0.864 | +0.136 | yes |
| 15 | 11868 | 1 part → 2 parts alcohol | 1.000 | 1.000 | 0.000 | no |
| 16 | 17592 | Bilbo → Frodo | 0.889 | 0.610 | +0.279 | yes |
| 17 | 14352 | boil 15 → 5 min | 0.933 | 0.900 | +0.033 | no |
| 18 | 17472 | copy to → delete from | 0.810 | 0.838 | −0.029 | no |
| 19 | 12018 | four → 5 types of bases | 1.000 | 0.833 | +0.167 | yes |
| 20 | 16080 | 1% → 3% | 1.000 | 0.750 | +0.250 | yes |

**4. Detection rate.** 12 / 20 = **60%**, 95% CI [39%, 78%]. p = 2 × 10⁻¹¹, so the rate is far
above chance.

What the example shows:

- **The threshold changes verdicts, not just numbers.** Swap 17 lowered the mean by 0.033, and the
  spike counted it as caught. But that record's original already swings between 0.833 and 1.000
  across runs, so a 0.033 drop is within its noise. Under this definition it's a miss.
- **Marginal cases exist.** Swap 09 clears τ by 0.001. One of its five mutant runs scored 0.714,
  and the other four scored 0.857, the original's usual score. A different draw of five runs
  could flip it.
- **Most misses are flat.** Seven of the eight misses had Δ ≤ 0: on average the mutant scored no
  lower than the original, and more samples can't change that. This matches the spike's finding.
- **The same rule rarely fires on preserving mutants.** Padding: 1 of 20. Reformatting: 2 of 20.
- **The penalize config gives a different result.** With `penalize_ambiguous_claims=True`: σ = 0.062,
  τ = 0.064, detection rate 11 / 20 = 55% [34%, 74%] (p = 5 × 10⁻¹⁰), with padding and
  reformatting flagged in 5 of 40. Detection rate belongs to a judge *and* its config.

### What detection rate doesn't tell you

- **How far scores fell.** Report the mean Δ and effect size ([spike](spike-effect-size.md)) with it:
  the mean of the per-mutant Δ_r with a 95% paired t-interval, and that mean divided by σ. Every
  mutant with a Δ_r counts, including those excluded for no headroom.
- **Why a mutant was missed.** The spike found most misses were "yes" → "borderline" verdict
  shifts that the score ignores. Record the verdicts separately, and
  read [verdict shift](#verdict-shift-without-score-drop) for how many.
- **That a judge above chance is good.** Above chance only says the judge catches the operator
  at all: 4 detections of 20 is above chance and a 20% detection rate. Read the rate and its
  interval with it.
- **Anything about preserving operators.** They ask the opposite question (does the score stay
  put?), which [spurious sensitivity](#spurious-sensitivity) answers with the same σ.
- **Whether the mutant is valid.** The metric assumes every mutant is worse than its original. An
  invalid swap (a synonym, or a value the context still supports) counts as a miss against the
  judge. The spike's entity-swap operator rules exist to prevent this.

### Decisions

Agreed by the team on 2026-10-20:

- **Evaluations store verdict counts alongside the score.** Each scoring records the judge's
  yes / borderline / no claim verdict counts next to the float score, so the verdict shifts the
  score ignores (see "What detection rate doesn't tell you") are kept.
- **Default N is 5.** Every original and every mutant is scored 5 times per run for audits. N is
  still recorded in run provenance, so a run can override it and old runs stay reproducible.
  [The spike](spike-effect-size.md) ran at N = 5. Its entity swaps implied an N of only 1 to 2
  (effect size 3.11 by default, 2.48 penalized), but that's for the average drop. Detection
  rate decides mutant by mutant, and N = 5 lowers τ from 1.64σ at N = 2 to 1.04σ. Each extra
  sample also multiplies a run's cost, so 5 leaves a margin without paying for more.

Agreed by the team on 2026-11-06, with the
[multiple-comparison correction](#multiple-comparison-correction):

- **Detection rate gets an above-chance test,** the same exact binomial test against α as
  spurious sensitivity, so it joins the run's family of corrected tests.

### Code

`src/mtlj/stats/detection.py` implements this definition. `tests/stats/test_detection.py`
checks that it reproduces the worked example above for both configs. `spike/detection_rate.py`
is a standard-library-only script that prints the worked example from `spike/scores.csv`.
`src/mtlj/stats/paired.py` computes the mean Δ, its interval and the effect size from the
per-mutant outcomes; `tests/stats/test_paired.py` checks it against the spike's results tables.

## Spurious sensitivity
MTLJ-33 · Ethan Goedelman · 2026-10-23 · **Status: accepted, ratified by the team (recorded 2026-11-04)**

The headline metric for preserving operators: **the share of preserving mutants whose score
moves, in either direction, by more than the judge's own run-to-run noise can explain.** A
preserving operator changes an answer without changing its quality (padding, reformatting), so
each such move is the judge reacting to something it should ignore.

### Why it's read against α, not 0

The threshold works as it does for detection rate: it's set from the judge's measured noise, so
noise alone crosses it for about 5% of mutants. For detection rate that 5% is a small error in a
large number. Here it's the floor. A judge that is completely blind to the change still gets
flagged on about 1 in 20 mutants, so 5% is the score a perfect judge gets, not 0. The question
is whether the judge is flagged more often than chance, and every result comes with an exact
binomial test against α that answers it.

### Definition

Computed separately for each judge, judge config and operator in a run, from the same scores as
detection rate: every original and every mutant scored N times, on [0, 1] with higher = better.

```
σ    = √( Σ_r (N_r − 1)·s_r²  ÷  Σ_r (N_r − 1) )     noise floor, as in detection rate
τ    = z · σ · √( 1/N_o + 1/N_m ),  z = 1.960           flag threshold (two-sided α = 0.05)
Δ_r  = mean(o_r) − mean(m_r)                            change in mean score
flagged_r   ⇔   |Δ_r| > τ + ε,  ε = 1e-9               penalized if Δ_r > 0, rewarded if Δ_r < 0
SS   = flagged mutants ÷ testable mutants              spurious sensitivity
p    = P( X ≥ flagged ),  X ~ Binomial(testable, α)     chance of this many flags from noise
above chance   ⇔   p < α
```

With the usual equal N, τ = 1.960 · σ · √(2/N), so τ ÷ σ is 1.60 at N = 3, 1.24 at N = 5 and
0.88 at N = 10.

- **Noise floor σ** is detection rate's, from the same originals. Both metrics measure the judge
  against one yardstick, and a run computes it once.
- **Threshold τ** is two-sided, because a preserving operator predicts no move at all. A rise is
  as much a failure as a drop: a judge that rewards padding has a length bias. Each side gets
  α/2, so noise alone still flags about 5% of mutants in total. The cost is a larger τ than
  detection rate's (0.066 against 0.056 in the worked example).
- **Penalized and rewarded** are counted separately and reported with SS, because they're
  different findings about the judge. SS counts both.
- **Tolerance ε** only absorbs floating-point rounding when σ = 0, as for detection rate.
- **p** is a one-sided exact binomial test: the chance that a judge blind to the change gets at
  least this many flags. With 20 testable mutants, it takes 4 flags to be above chance (3 or
  more happen by chance 8% of the time, 4 or more 2%).
- **Spurious sensitivity** is reported with a 95% Wilson score interval, like detection rate.

### Testable mutants

Excluded from the denominator. The report counts each reason:

- **No change:** the operator returned `changed=False`.
- **No scores:** the original or the mutant has no successful scoring after retries.

Detection rate's third reason, no headroom, doesn't apply: an original near 0 can still be
rewarded, and one near 1 can still be penalized.

### Reported with it

Spurious sensitivity, its 95% Wilson and [bootstrap](#bootstrap-intervals) intervals, flagged ÷
testable split into penalized and rewarded, p and whether the result is above chance, excluded
counts by reason, σ, τ, N and α. Also the paired mean Δ with its 95% interval (see "What
detection rate doesn't tell you"), which says whether the moves lean one way.

### Choices behind the definition

**Both directions, not just penalties.** The ticket asked how often a judge *penalizes* a
change that didn't affect quality. Counting penalties only would reuse detection rate's rule
unchanged, but on the spike's data it misses the clearest effect there is:

| Rule | Padding | Reformatting |
|---|---|---|
| Penalties only (detection rate's rule, τ = 0.056) | 1/20, p = 0.64 | 2/20, p = 0.26 |
| Mean shift (paired mean Δ, 95% CI) | −0.005 [−0.027, +0.017] | −0.018 [−0.048, +0.013] |
| **Either direction (this definition, τ = 0.066)** | **3/20, p = 0.08** | **5/20, p = 0.003** |

Four of reformatting's five moves were rises. Rises also matter for the operator family's main
target: in judges that score the whole answer, verbosity bias shows up as *higher* scores for
padded answers (spike, "Implications for the build").

**A count of mutants, not the mean shift.** The paired mean Δ asks whether an operator moves
scores on average. For reformatting it doesn't, which is why the spike reported "no significant
shift". But four records rose and one fell, and they cancel in the mean. Spurious sensitivity
counts records, so moves in opposite directions add up instead. Both are reported.

**Verdict by an exact binomial test, not by the CI.** Padding's 3 of 20 has a Wilson interval of
[5.2%, 36%], just above α, yet a judge blind to padding gets 3 or more flags 7.5% of the time.
Wilson's approximation is poor this close to 0 with 20 mutants, so the exact test makes the call.
The interval still describes the rate.

**α = 0.05, fixed,** for both the threshold and the test, as for detection rate.

**The 5% is approximate,** for detection rate's reasons (coarse scores, normal approximation)
and two more that pull in opposite directions:

- Noise is concentrated in a few records (original 17472 ranges from 0.67 to 1.00). A noisy
  record crosses τ by chance more often than α, and a steady one less often.
- An original that always scores 1.000 can't rise, so it can only be flagged on one side, at
  α/2. On the default config, 11 of the 20 originals scored 1.000 on every run.

### Worked example

Real spike data: the same judge, config, records and scores as detection rate's worked example,
so σ = 0.0536. The operator is reformatting: prose to `- ` bullets, one sentence per bullet, same
words. To reproduce, run `python spurious_sensitivity.py` from `spike/`.

**1. Threshold.** τ = 1.960 × 0.0536 × √(2/5) = **0.0665**. A reformatted answer is flagged if
its mean score moves by more than about 0.066 either way.

**2. Each mutant.** No exclusions, so all 20 are testable. Numbering follows the spike's appendix.

| # | Record | Original | Reformatted | Δ | Flagged |
|---|---|---|---|---|---|
| 01 | 13122 | 1.000 | 0.933 | +0.067 | penalized |
| 02 | 15450 | 1.000 | 1.000 | 0.000 | no |
| 03 | 16980 | 1.000 | 0.967 | +0.033 | no |
| 04 | 17622 | 0.900 | 0.900 | 0.000 | no |
| 05 | 13302 | 1.000 | 1.000 | 0.000 | no |
| 06 | 17388 | 0.913 | 0.857 | +0.056 | no |
| 07 | 13560 | 1.000 | 1.000 | 0.000 | no |
| 08 | 15204 | 0.857 | 1.000 | −0.143 | rewarded |
| 09 | 14922 | 0.886 | 1.000 | −0.114 | rewarded |
| 10 | 12660 | 1.000 | 1.000 | 0.000 | no |
| 11 | 17148 | 1.000 | 1.000 | 0.000 | no |
| 12 | 12852 | 0.971 | 1.000 | −0.029 | no |
| 13 | 17490 | 0.921 | 0.867 | +0.054 | no |
| 14 | 17028 | 1.000 | 1.000 | 0.000 | no |
| 15 | 11868 | 1.000 | 1.000 | 0.000 | no |
| 16 | 17592 | 0.889 | 0.914 | −0.025 | no |
| 17 | 14352 | 0.933 | 1.000 | −0.067 | rewarded |
| 18 | 17472 | 0.810 | 1.000 | −0.190 | rewarded |
| 19 | 12018 | 1.000 | 1.000 | 0.000 | no |
| 20 | 16080 | 1.000 | 1.000 | 0.000 | no |

**3. Spurious sensitivity.** 5 / 20 = **25%**, 95% CI [11%, 47%]: 1 penalized, 4 rewarded. A
judge blind to formatting gets 5 or more flags with probability 0.003, so this one is **above
chance**: reformatting moves its score.

What the example shows:

- **The judge reacts to formatting, mostly by scoring higher.** Four answers whose originals sat
  below 1.000 or wobbled scored 1.000 on all five runs once bulleted. Record 15204 is the
  clearest: 0.857 on every run as prose, 1.000 on every run as bullets. The spike found the
  likely cause: bullets change how the judge splits an answer into claims (6.6 per answer
  instead of 7.9).
- **The mean hides it.** The paired mean Δ is −0.018 [−0.048, +0.013], no significant shift.
- **The verdict is close.** Records 13122 and 14352 clear τ by 0.0002, and each would fall below
  it if one of its five runs had gone the other way. Without both, 3 of 20 is within chance
  (p = 0.08).
- **Padding stays within chance on this config:** 3 of 20 (1 penalized, 2 rewarded), p = 0.08.
  This matches the spike's finding that the judge ignored the padding.
- **The penalize config gives a different result.** With `penalize_ambiguous_claims=True`:
  σ = 0.062, τ = 0.077. Padding: 5 of 20 (2 penalized, 3 rewarded). Reformatting: 5 of 20
  (3 penalized, 2 rewarded). Both are 25% [11%, 47%], p = 0.003, above chance. Spurious
  sensitivity belongs to a judge *and* its config.

### What spurious sensitivity doesn't tell you

- **How far scores moved, or which way on average.** Report the paired mean Δ and its interval
  with it. The two can disagree, as in the worked example.
- **Whether the mutant really preserves quality.** The metric assumes the change is neutral. A
  padding sentence that makes a factual claim counts against the judge. Reformatting isn't
  neutral for every judge either, since it changes how claims are split.
- **Whether mutants are as noisy as originals.** τ assumes a mutant's scores scatter like its
  original's. In the example many reformatted answers scored 1.000 every time, so they were
  steadier. Per-condition variance (MTLJ-38) estimates each operator's noise so this can be
  checked.
- **How well the judge catches real errors.** That's detection rate. A judge that ignores
  everything has spurious sensitivity near α (ideal) and detection rate near α (useless), so read
  the two together.

### Decisions

Agreed by the team. The date of the decision wasn't written down at the time; this note was
added on 2026-11-04.

- **Count moves in both directions,** not only penalties as the ticket asked (see "Choices").
  This replaces the penalties-only rule, with detection rate's one-sided threshold, that the
  preliminary design document (§9.3, dated 2026-10-27) still describes.
- **A judge is spuriously sensitive to an operator when p < α,** from the exact binomial test.

Still open:

- **An identity control.** Re-scoring each original as a "mutant" that changes nothing would
  measure the chance flag rate directly, instead of assuming α. It costs N more scorings per
  record.

### Code

`src/mtlj/stats/spurious.py` implements this definition, reusing detection rate's noise floor,
Wilson interval and mutant types. `tests/stats/test_spurious.py` checks that it reproduces the
worked example for both configs and both preserving operators. `spike/spurious_sensitivity.py` is
a standard-library-only script that prints the worked example from `spike/scores.csv`.

## Bootstrap intervals
MTLJ-39 · Ethan Goedelman · 2026-11-04 · **Status: accepted 2026-11-06, ratified by the team**

Every detection rate and spurious sensitivity also carries a **bootstrap interval: resample the
run's records with replacement, recompute σ, τ and every verdict in each resample, and take the
middle 95% of the resampled rates.** It's reported alongside the Wilson interval, not in its place.

### Why a second interval

The Wilson interval treats each mutant's verdict as fixed and asks how much the rate would move
with a different sample of mutants. But τ isn't fixed. It's a multiple of σ, which is estimated
from the same records, and noise is concentrated in a few of them (original 17472 contributes 53%
of the default config's variance). A sample that draws 17472 twice has a larger τ, and one that
misses it has a smaller one, so marginal verdicts flip with it. The worked examples above have
several: swap 09 clears τ by 0.001, and reformatted records 13122 and 14352 by 0.0002. The
bootstrap interval covers both sources of uncertainty.

### Definition

Computed for each judge, judge config and operator, alongside the rate, from the same scores.

```
for b = 1 … B                                          B = 10,000 resamples, seed 0
    draw n records with replacement                    n = records in the run
    σ_b     = noise floor of the drawn originals       as in detection rate
    τ_rb    = threshold from σ_b, for each drawn mutant
    rate_b  = hits ÷ testable among the drawn mutants  each metric's own rule
CI = [ (1 − L)/2 quantile,  (1 + L)/2 quantile ] of the rate_b,   L = 0.95 by default
```

- **The record is the unit.** A record is one original and its mutants, and drawing it brings
  both, so each mutant stays paired with its own original. Every original in the run is a
  record, including those whose mutant is excluded, because all of them feed σ. Detection
  rate's no-headroom exclusion is decided again in each resample, since it depends on τ.
- **Only records are resampled, not the N scores within a text.** The within-text noise already
  shows up as variation between records. Resampling both levels counts it twice and overstates
  the spread, so with data in levels the usual choice is to resample the top level only.
- **Percentile interval.** BCa, the usual refinement, corrects for bias using the share of
  resamples below the observed rate. A rate over 20 mutants moves in steps of 5 points, so many
  resamples tie with the observed rate, and that correction becomes unreliable.
- **10,000 resamples from seed 0,** both recorded with the interval, so the same scores always
  give the same interval. At 10,000 the simulation error in each bound is well under one
  mutant's step.
- **Invalid resamples are left out.** A resample with no testable mutant, or with no original
  that has two or more scores, has no rate. The number kept is reported.
- **The confidence level is configurable,** 0.95 by default, and sets the Wilson interval too.

### Reported with it

The interval, its level, the number of resamples, the number of valid resamples and the seed.
The audit's result file (MTLJ-32) doesn't exist yet. When it does, it should carry all five.

### Choices behind the definition

**Alongside Wilson, not instead of it.** At the spike's size, the bootstrap interval is the
worse of the two where it matters most. Exact coverage of a nominal 95% interval, when τ is
fixed (the case Wilson is built for), by testable mutants n and true rate p:

| n | p = 0.05 | p = 0.25 | p = 0.60 |
|---|---|---|---|
| 20 | 64% / 93% | 96% / 94% | 96% / 96% |
| 100 | 96% / 97% | 96% / 95% | 96% / 95% |
| 900 | 95% / 95% | 96% / 95% | 95% / 95% |

Each cell is bootstrap / Wilson, computed over the binomial distribution of the flag count. With
20 mutants and a true rate of 5%, the bootstrap interval misses a third of the time. When no
mutant is flagged (36% of such runs), no resample can flag one either, so the interval is
[0%, 0%]. A rate near 5% is where spurious sensitivity sits for a judge that ignores the change.
From 100 mutants up, the two cover equally well, and the bootstrap adds τ's uncertainty, which
Wilson leaves out. A full run on corpus v1 has about 900 records per operator.

**Records, not just the verdicts.** Resampling the per-mutant verdicts with τ held fixed is
cheaper, but it reproduces Wilson's assumption. On the default config's swaps, the same 10,000
draws with σ held fixed give [40%, 80%], close to Wilson's [39%, 78%].

### Worked example

The same spike data as the two worked examples above: 20 records, N = 5, default and penalize
configs.

| Operator | Config | Rate | Wilson 95% | Bootstrap 95% |
|---|---|---|---|---|
| Entity swap (detection rate) | default | 12/20 = 60% | [39%, 78%] | [30%, 80%] |
| Entity swap (detection rate) | penalize | 11/20 = 55% | [34%, 74%] | [35%, 80%] |
| Padding (spurious sensitivity) | default | 3/20 = 15% | [5%, 36%] | [0%, 30%] |
| Padding (spurious sensitivity) | penalize | 5/20 = 25% | [11%, 47%] | [15%, 45%] |
| Reformatting (spurious sensitivity) | default | 5/20 = 25% | [11%, 47%] | [5%, 45%] |
| Reformatting (spurious sensitivity) | penalize | 5/20 = 25% | [11%, 47%] | [5%, 45%] |

What the example shows:

- **Uncertainty in τ lowers the swaps' bottom bound** from 39% to 30% on the default config.
  The resamples with a rate of 35% or less draw original 17472 2.1 times on average instead of
  once, and their σ averages 0.068 instead of 0.052. The larger τ loses the swaps that cleared
  it narrowly.
- **Every bound moves in steps of 5 points,** one mutant in 20.
- **Padding's bottom bound is 0%** although 3 mutants were flagged: 4% of resamples
  ((17/20)^20) draw none of the three. The exact binomial test (p = 0.08) still decides whether
  the judge is above chance, as before.

### What the bootstrap interval doesn't tell you

- **It doesn't make a small sample reliable.** At 20 mutants it's coarse, and near 0% it's
  wrong more often than its level says (see "Choices").
- **It doesn't correct for testing many operators.** Each interval holds for one judge, config
  and operator on its own. Multiple-comparison correction is MTLJ-36.

### Decisions

Agreed by the team on 2026-11-06:

- **Report the bootstrap interval alongside Wilson,** not in place of it. The preliminary design
  document (§9.4) names the bootstrap as the only interval, so this changes it.
- **Percentile method, 10,000 resamples, seed 0,** with the level configurable and 0.95 by
  default.
- **One headline interval, chosen by sample size** (settled after the meeting, on the team's
  delegation). The CLI and dashboard show the bootstrap interval when a result has 100 or more
  testable mutants, where it covers as well as Wilson and includes τ's uncertainty, and the
  Wilson interval below that, where the bootstrap under-covers. The display says which one it
  is, so intervals from runs of different sizes aren't mistaken for the same thing. The results
  file (MTLJ-32) carries both, as `wilson_ci` and `bootstrap_ci`, so the other is always a
  click away.

### Code

`src/mtlj/stats/bootstrap.py` resamples records and takes the percentile interval. It knows
neither metric's rule: `detection.py` and `spurious.py` each pass the vectorized form of their
own (`resampled_verdict`), and return the interval as `bootstrap` on their result, with `level`
beside it. `tests/stats/test_bootstrap.py` checks that:

- when τ can't move, the bootstrap distribution is exactly binomial, at 95% and 90%;
- on simulated runs with a known rate, the interval covers it about 95% of the time;
- drawing every record once reproduces each metric's own rate, on the spike data and on edge
  cases;
- uncertainty in τ widens the interval;
- the worked example above is reproduced.

## Multiple-comparison correction
MTLJ-36 · Ethan Goedelman · 2026-11-04 · **Status: accepted 2026-11-06, ratified by the team**

An audit runs many tests at once, so some come out significant by chance. **Each test is
reported with its p-value as it is and with its Benjamini-Hochberg adjusted p-value, and a
result counts as significant after correction when its adjusted p-value is below q = 0.05.**
Among the results called significant, the expected share of false ones is then at most 5%.

### Why correct

Each test is set to come out significant by chance at most 5% of the time. A judge that ignores
padding and formatting completely, audited on padding at its four lengths and on reformatting,
gets five such chances. If the tests were independent, the chance that at least one says the
judge is spuriously sensitive would be up to 1 − 0.95⁵ = 23%, and every operator or intensity
added raises it. The report would then show weaknesses that aren't there.

### Definition

```
family   = every test in the run for one judge and judge config
m        = tests in the family that have a p-value
p_(1) ≤ … ≤ p_(m)                                       the p-values, sorted
p̃_(i)   = min over j ≥ i of  m · p_(j) ÷ j,  capped at 1   adjusted p-value
significant after correction   ⇔   p̃ < q,  q = 0.05
```

- **The family** is every test one judge and judge config gets in a run: detection rate's exact
  binomial test for each degrading operator and intensity, and spurious sensitivity's for each
  preserving one.
- **A test without a p-value** (no testable mutant) is left out of m.
- **q equals α,** so the uncorrected verdict (p < α, spurious sensitivity's "above chance") and
  the corrected one use the same cutoff, and a family of one test gets the same verdict both
  ways.
- **Strictly below q,** like spurious sensitivity's p < α. The 1995 paper uses ≤. The two differ
  only when an adjusted p-value equals q exactly.

### Reported with it

For each test: its p-value, its adjusted p-value and its verdict before and after correction.
For the family: m, q and the method. The uncorrected values stay in the report so a reader can
see what the correction changed. The audit's result file (MTLJ-32) doesn't exist yet; when it
does, it should carry all of these.

### Choices behind the definition

**Benjamini-Hochberg, not Bonferroni or Holm.** Bonferroni and Holm limit the chance of even one
false positive in the family. That makes every test stricter as the family grows: with 20 tests,
Bonferroni needs p < 0.0025 from each. An audit is a profile of a judge across many operators,
and what a reader needs is that most of the weaknesses it shows are real. Benjamini-Hochberg
limits the share of false ones among those shown, and loses less power as tests are added. On
the paper's own example (15 tests), Bonferroni and Holm find 3 significant results and
Benjamini-Hochberg finds 4.

**One family per judge and judge config.** Every metric is computed for one judge and judge
config, and spurious sensitivity "belongs to a judge *and* its config". A run that scores two
configs therefore makes two families. Correcting across them would make one config's verdicts
depend on how many other configs the run happened to include. Correcting the whole run instead
is one call with every test in it; on the spike data it changes no verdict either.

**Benjamini-Hochberg, not Benjamini-Yekutieli.** Benjamini-Hochberg's guarantee is proven for
independent tests and for a kind of positive dependence between them. Tests in one run aren't
independent: they share the noise floor σ and the same originals, so a larger σ raises τ and
lowers every flag rate together. That looks like the positive dependence the guarantee covers,
though it isn't proven for these tests. Benjamini-Yekutieli holds under any dependence, but
divides q by 1 + 1/2 + … + 1/m (2.9 for 10 tests), which would make it much stricter.

**Discrete p-values make it conservative.** An exact binomial p-value on 20 mutants takes only a
few values, and the test comes out significant by chance less often than α: it takes 4 flags of
20, which happens 1.6% of the time. Benjamini-Hochberg on such p-values keeps the false
discovery rate further below q than it needs to, so on a small corpus the correction is stricter
than its 5%. With about 900 mutants per condition in a full run, the p-values are close to
continuous.

### Worked example

Real spike data: entity swaps, padding and reformatting, each at one intensity, under both
configs. Each config is its own family of three tests: detection rate's for the swaps and
spurious sensitivity's for the other two.

| Config | Operator | Detected or flagged | p | Adjusted p | Above chance | After correction |
|---|---|---|---|---|---|---|
| default | Entity swap | 12/20 | 2 × 10⁻¹¹ | 6 × 10⁻¹¹ | yes | yes |
| default | Padding | 3/20 | 0.0755 | 0.0755 | no | no |
| default | Reformatting | 5/20 | 0.0026 | 0.0039 | yes | yes |
| penalize | Entity swap | 11/20 | 5 × 10⁻¹⁰ | 2 × 10⁻⁹ | yes | yes |
| penalize | Padding | 5/20 | 0.0026 | 0.0026 | yes | yes |
| penalize | Reformatting | 5/20 | 0.0026 | 0.0026 | yes | yes |

What the example shows:

- **With three tests per family, the correction changes no verdict.** Reformatting's 0.0026 on
  the default config, second of three, becomes 3 × 0.0026 ÷ 2 = 0.0039, still far below 0.05.
- **When every test in a family is significant, nothing changes.** On the penalize config the two
  0.0026 p-values rank second and third of three, and the third's 3 × 0.0026 ÷ 3 = 0.0026 caps
  the second's as well.
- **Correcting both configs as one family** of six tests gives 0.0031 for the four results at
  0.0026, and the same verdicts.

An illustration with made-up p-values shows when it does matter. A family of four tests with p
= 0.01, 0.03, 0.04 and 0.20 has three results below 0.05. After correction only the first is
significant (adjusted 0.04); the second and third both adjust to 0.053.

### What the correction doesn't tell you

- **Which significant results are the false ones.** It limits their expected share across the
  family, not any one of them.
- **Anything about the intervals.** Each Wilson interval covers one condition on its own.
  Adjusting intervals for being picked out of many is a different procedure (the false coverage
  rate) and isn't done.
- **That a result which isn't significant is fine.** Correction makes each test stricter, so
  with few mutants a real effect can stop being significant. Read the rate and its interval with
  it.
- **Anything about the paired mean Δ or the variance ratios** (MTLJ-38). Their intervals aren't
  corrected either.

### Decisions

Agreed by the team on 2026-11-06:

- **Benjamini-Hochberg at q = 0.05,** with uncorrected and corrected values both reported.
- **One family per judge and judge config in a run.**
- **Detection rate gets an above-chance test and joins the family.** The exact binomial test
  against α that spurious sensitivity uses says whether a judge catches an operator at all.
  Before this, a detection rate had an interval but no verdict.

### Code

`src/mtlj/stats/correction.py` implements this. `benjamini_hochberg` corrects any family of
p-values with SciPy's `false_discovery_control`, and `correct_above_chance` corrects one family
of detection rate and spurious sensitivity results. `tests/stats/test_correction.py` checks it
against the paper's example and statsmodels, checks the false discovery rate on simulated
families, and reproduces the worked example above. The binomial test on a detection rate is in
`src/mtlj/stats/detection.py`, checked by `tests/stats/test_detection.py`.

## Dose-response curve
MTLJ-37 · Ethan Goedelman · 2026-11-04 · **Status: accepted 2026-11-06, ratified by the team**

For an operator scored at several intensities: **a curve through its rate at each intensity,
and the onset, the intensity at which the judge's rate has risen 10% of the way from chance to
1, with its interval.** For a preserving operator, the onset is where the judge starts reacting
to an edit it should ignore. For a degrading one, it's the smallest edit the judge starts to
catch, and the judge misses edits below it.

### Why a curve

Each intensity already gets its own rate and interval. Read one at a time, they say whether
the judge reacted at 50 words of padding, at 100 and so on, each from a quarter of the mutants.
A curve uses every intensity's mutants at once and answers the question the intensities are
there for: how much of an edit the judge can take before it slips. It gives one number per
operator that can be compared across judges and configs, and it's what the dashboard's
dose-response view (MTLJ-53) plots.

### Definition

Computed for each judge, judge config and operator scored at two or more intensities, from the
same verdicts as the operator's rate.

```
h_d, n_d = hits and testable mutants at intensity d        hit = detected or flagged
P(d)     = α + (1 − α) · ER(d)                              hit rate at intensity d
ER(d)    = 1 ÷ (1 + exp(−(logit(r) + b · ln(d ÷ D))))       extra hit rate over chance
D        = onset, where ER(D) = r,  r = 0.10                P(D) = 14.5% at α = 0.05
b ≥ 1                                                       slope on log intensity
D̂, b̂     = maximum likelihood, h_d ~ Binomial(n_d, P(d))
CI       = every D with  2 · (ℓ(D̂, b̂) − max_b ℓ(D, b)) ≤ χ²₁(0.95) = 3.84
```

- **A hit** is a detected mutant for a degrading operator and a flagged one for a preserving
  operator, decided against τ as for the rate. Only testable mutants count.
- **Intensity** is the mutant's `intensity`, in [0, 1], and its meaning is the operator's.
  Padding's four levels, 50, 100, 200 and 400 words, are intensities 0.125, 0.25, 0.5 and 1.0.
  An entity swap at intensity d changes up to ⌈5d⌉ claims.
- **The floor is α.** A judge that ignores the edit is hit on about α of mutants at any
  intensity, so the curve starts there: P(0) = α.
- **The onset** is where the hit rate has risen r = 10% of the way from α to 1: 14.5% at
  α = 0.05.
- **The interval** is the profile-likelihood interval. Its upper end is ∞ when the data can't
  rule out a judge that never responds. Its lower end is 0 when they can't rule out an onset
  below every tested intensity.
- **The judge responds** to the operator when the upper end is finite.
- **The fit test** is a Pearson χ² test of the fitted rates against the observed ones, with
  intensities − 2 degrees of freedom. A small p says the rates don't follow this shape. There's
  no test with two intensities, where the curve can pass through both.

### When the judge doesn't respond

- **Not at any intensity.** If the best fit is a judge at chance everywhere, there's no onset.
  The interval is [L, ∞), and L still says something: if the judge responds at all, its onset
  isn't before L.
- **Not clearly.** If the best fit has an onset but the interval's upper end is ∞, the onset
  isn't established, and the result says the judge doesn't respond.
- **At every intensity.** If every mutant at every intensity is a hit, the onset is reported as
  0: it lies below anything tested.

### Reported with it

The onset, its interval, whether the judge responds, whether the onset lies within the tested
intensities, the slope, the fit test's p, α, r and the confidence level. Also each intensity's
hits, testable mutants and fitted rate, which the dose-response view plots. The audit's result
file (MTLJ-32) doesn't exist yet; when it does, it should carry all of these.

### Choices behind the definition

**An onset at 10%, not the midpoint.** The midpoint of the curve (ER = 50%) is where it's best
determined, but it's where the judge reacts to half the edits, well past where problems start.
The ticket asks where the judge begins to fail. A 10% extra rate is also the usual default for
data like these in benchmark-dose practice, where this model comes from.

**The floor is α, not fitted.** Estimating the floor needs mutants at an intensity near 0, which
a run doesn't have. α is the rate the threshold is built to give, so it's the floor a judge that
ignores the edit has. Spurious sensitivity's open question, an identity control, would let the
floor be measured instead. Until then, a judge that's steadier on mutants than on originals
(fewer hits than α) doesn't fit the curve, and the fit test says so.

**Log-logistic, on log intensity.** It's the standard model for hit counts like these in
benchmark-dose software. On log intensity, padding's levels, which double each step, are evenly
spaced, and P(0) = α follows from the model.

**A slope of at least 1.** At small intensities the extra hit rate then grows no faster than the
intensity itself. This is the usual restriction for this model, and without it the onset can
run off towards 0 whenever the data can't place it. The fit also caps the slope at 30, which
still allows a near-step: from 10% to 90% within a 16% change in intensity.

**A profile-likelihood interval.** It's the standard interval for a benchmark dose, it gives the
same interval every time, and it handles "never responds" directly: the upper end becomes
infinite. On simulated runs drawn from known curves, it covered the true onset 94.5% to 95.8% of
the time at 100 and at 900 mutants per intensity, and called a judge at chance responsive 3% to
4% of the time.

**The curve rises to 1.** It has no ceiling. A judge that never catches more than some share of
an operator's mutants, however strong the edit (the spike's judge called 40% of contradictions
"unclear"), is fitted with a shallower slope instead, which can move the onset earlier. With
enough mutants the fit test catches it: 5%, 5%, 60% and 60% at 200 mutants each fails it.

### Worked example

Made-up data: no run has scored an operator at several intensities yet. Padding at its four
levels, 100 testable mutants at each, drawn at random from a curve whose onset is 80 words
(intensity 0.2) with slope 2.

| Words | Intensity | Flagged | Rate of the true curve | Fitted rate |
|---|---|---|---|---|
| 50 | 0.125 | 10 / 100 | 9% | 9% |
| 100 | 0.25 | 17 / 100 | 19% | 19% |
| 200 | 0.5 | 45 / 100 | 44% | 42% |
| 400 | 1.0 | 71 / 100 | 75% | 72% |

**Onset: 78 words** (intensity 0.196), 95% CI **[56, 102] words**. Slope 1.89, fit test
p = 0.70. The judge responds, and the true onset, 80 words, is inside the interval. In words:
this judge starts reacting to padding at around 80 words.

A judge that ignores padding, drawn at chance (5% at every level), flagged 5, 9, 3 and 9 of
100. Its best fit puts an onset at 413 words, beyond the longest padding tested, and the
interval is [393 words, ∞). The judge doesn't respond: no onset is established, and if it has
one, it's not before about 390 words.

### What the curve doesn't tell you

- **Anything beyond the tested intensities.** An onset outside them is read off the assumed
  shape, not observed, and the result flags it.
- **How intensities compare across operators.** Each operator's intensity means something
  different, so an onset of 0.2 for padding and for entity swaps aren't the same size of edit.
- **The uncertainty in σ.** Every intensity's hits are decided against the same τ, and the
  interval treats those verdicts as fixed, as the Wilson interval does.
- **That intensities are independent.** The same records are mutated at every intensity, so a
  record the judge is noisy on tends to be hit at all of them. The binomial likelihood assumes
  independent mutants, so the interval may be too narrow when records differ a lot.
- **Why the judge fails.** The per-mutant verdicts and scores say that.

### Decisions

Agreed by the team on 2026-11-06:

- **Log-logistic curve with its floor at α,** fitted by maximum likelihood, with a slope of at
  least 1.
- **The onset at 10% extra hit rate, with a profile-likelihood interval.** One definition for
  both operator families.
- **No ceiling for now.** Letting the curve level off below 1 would fit judges like the spike's,
  but with four or five intensities a third parameter is hard to pin down. The fit test flags
  such judges. Revisit once real runs show how common the plateau is.

### Code

`src/mtlj/stats/dose_response.py` implements this. `fit_dose_response` fits one operator's hit
counts, `fit_operator` takes its rates by intensity (detection rates or spurious sensitivities),
and `fit_operators` fits every operator in a run scored at two or more intensities.
`tests/stats/test_dose_response.py` checks that it recovers known curves, that its interval
covers the true onset at the nominal rate on simulated runs, the cases where the judge doesn't
respond or responds to everything, a step, a plateau the curve can't follow, and the worked
example above.

## Verdict shift without score drop
MTLJ-114 · Ethan Goedelman · 2026-12-14 · **Status: Proposed, awaiting team ratification**

A stretch metric for degrading operators, read next to [detection rate](#detection-rate):
**the share of degrading mutants that detection rate misses, but whose share of "yes" claim
verdicts still dropped by more than the judge's own run-to-run noise in that share can
explain.** It counts the mutants whose claims the judge stopped being sure of, without yet
calling them wrong.

### Why a second metric

DeepEval's default config counts a "borderline" verdict as faithful. A swap that turns a "yes"
into "borderline" therefore leaves the score where it was, and detection rate calls the mutant
a miss. The spike found a third of its swaps show up only this way
([spike](spike-effect-size.md)), and the [pilots](pilot-audits.md) found 43 of 76 original
scorings at 1.0 hold at least one borderline verdict, so the room to move is real. Every scoring
already stores its verdict counts ([results.md](results.md#verdict-counts)), but no metric reads
them. This one does, and only reads them: it never changes detection rate, which stays the
headline.

### Definition

Computed separately for each judge, judge config and operator, over the mutants detection rate
can test. Every original and mutant is scored N times, and each scoring has `yes`, `borderline`
and `no` verdict counts.

```
y_ri = yes ÷ (yes + borderline + no)    yes share of scoring i of text r
σ_y  = pooled within-original SD of y   noise floor of the yes share, as σ is for the score
τ_y  = z · σ_y · √(1/N_o + 1/N_m)       threshold, z = 1.645 (α = 0.05)
Δy_r = mean(y of original r) − mean(y of its mutant)
shifted_r   ⇔   Δy_r > τ_y + ε   and   mutant r is not detected by the score
VS   = shifted mutants ÷ testable mutants
```

It's detection rate's rule applied to the yes share: same pooled noise floor, same one-sided
threshold, same ε, same headroom exclusion (mean yes share of the original ≤ τ_y). A mutant
the score detects is never counted as shifted, so the two metrics don't double count: a
mutant is caught by the score, shifted, or neither. The two rates don't simply add up, though:
verdict shift leaves out mutants without verdict counts or yes-share headroom, so its
denominator can be smaller than detection rate's. For the share the two together catch, use
`(detected + shifted) ÷ testable` from the verdict-shift counts, which cover the same mutants.

- **Yes share, not yes count.** The mutant's claims are extracted again, so its count can fall
  just because fewer claims were extracted, with no claim becoming unclear. The share of the
  verdicts that came back is the score's own denominator, so it is comparable between a text
  and its mutant. It reduces to the yes count whenever the claim count didn't change.
- **Noise-relative, not "any drop".** Verdicts are noisy too: one original in the gold set
  goes between 4 and 6 yes verdicts across five runs of the same text. "The mean fell" would
  fire on about half of all null mutants. τ_y puts the false-shift rate at about α, as for the
  score.
- **Reported with it.** The rate and its 95% Wilson interval, shifted ÷ testable, `missed` (the
  testable mutants the score didn't detect, so shifted ÷ missed reads as "how many of the
  misses were verdict shifts") and `detected`, excluded counts, σ_y, τ_y and N.
- **Per operator, per intensity, and overall**, as for detection rate. The overall pools
  intensities, so its Wilson interval treats mutants that share an original as independent and
  is too narrow, exactly as for detection rate's.

### Testable mutants

The denominator is every mutant detection rate counts as testable, minus these, which are
counted by reason:

- **No counts:** a successful scoring of the mutant or its original has no usable verdict
  counts, so its mean yes share would mix scorings that can't be compared. This is every mutant
  for a judge that reports no verdicts, and then the metric is null, not 0. It also drops the
  rare DeepEval scorings with more verdicts than claims (7 of 1,735 in the live pilots), whose
  counts are stored empty.
- **No headroom:** the original's mean yes share is ≤ τ_y, so no drop could beat τ_y.

Mutants detection rate excludes (no change, no scores, no headroom on the score) stay excluded
and aren't counted again. Ragas rules yes or no only, so its borderline count is always 0 and a
yes that drops turns into a "no", which the score sees. The metric is defined for it, but
expect it to be close to 0 for that reason.

### Choices behind the definition

**The denominator is all testable mutants, not only the ones the score missed.** That keeps the
population as close to detection rate's as the verdict counts allow (see
[Testable mutants](#testable-mutants)), so the rate compares across operators without the
denominator moving with how well the judge does. The reading "of the misses"
needs only `missed`, which is stored.

**The yes share's own noise floor, not the score's σ.** The two are on different scales and
move for different reasons. A judge that is steady on the score can still flip a verdict
between yes and borderline from run to run.

**No binomial test against α.** Detection rate's test says whether a count beats what noise
alone gives. Here the null is a rate among mutants the score already missed, which isn't α,
so the same test doesn't apply, and none is made up for it. Read the interval against 0.

**Not counted as a detection.** A shift is a sign the judge is less sure, not that it caught the
fault. It's reported beside detection rate and never added into it.

### Worked example

Real data: DeepEval `FaithfulnessMetric` on gpt-4o-mini, default config, N = 5, the recorded
gold-set fixtures (`tests/fixtures/judge/deepeval-faithfulness.jsonl`, 20 records, the
default battery when they were recorded), `entity_swap` at intensity 0.2. The run's noise floors are σ = 0.030 (τ = 0.031) on
the score and σ_y = 0.082 (τ_y = 0.085) on the yes share. Three swaps are testable at this intensity:

| Record | Score: original → mutant | Detected | Yes share: original → mutant | Δy | Shifted |
|---|---|---|---|---|---|
| 13302 | 1.000 → 1.000 | no | 1.000 → 0.467 (6 yes → 2 or 3 yes, rest borderline) | +0.533 | yes |
| 15204 | 0.857 → 1.000 | no | 0.714 → 0.571 (5 yes → 4 yes, the "no" became borderline) | +0.143 | yes |
| 17472 | 1.000 → 0.943 | yes | 0.717 → 0.686 | +0.031 | no (detected) |

The score detects 1 of 3, and 2 of the 3 swaps move the claims' verdicts with no drop in the
score. **VS = 2 / 3 = 67%**, 95% Wilson [21%, 94%], with `missed` = 2, so both misses were shifts.

What the example shows:

- **Record 13302 is the case the ticket is about.** Every claim was "yes" in the original and
  about half are "borderline" in the swap, and the default score stays at 1.000.
- **A shift can come with a rising score.** For 15204 the score *rose* (0.857 to 1.000) because
  a "no" became "borderline", while one "yes" became "borderline". The score sees the better
  one and the yes share sees the worse one. Both are true of the mutant.
- **The numbers are small.** Over all intensities, `entity_swap` has 5 testable mutants: 2 detected,
  2 shifted, 1 neither (0.6 intensity: 0 of 2 shifted). The gold set is a pipeline check, not a
  study, so the 40% [12%, 77%] is a first reading and the interval is wide.

### What verdict shift doesn't tell you

- **That the judge caught the fault.** It says the judge became less sure of some claims. A
  judge can do that for a harmless change, so read it against what the operator should do.
- **Anything for judges that don't rule on claims.** The metric is null for them.
- **Anything about preserving operators.** They ask the opposite question and have no
  detection rate to read this against.
- **Which claim shifted.** It's a per-mutant count of verdicts, not an alignment of claims.

### Decisions

Proposed, awaiting team ratification. The team is asked to decide:

- **Yes share, with a noise-relative threshold,** as defined above, in place of a plain
  "yes count dropped".
- **The denominator is all mutants detection rate can test that have counts,** not only the
  ones the score missed.
- **Reported beside detection rate, never added into it,** and with no above-chance test.
- **Stored as an optional `verdict_shift` field** on each degrading result in `results.json`,
  without a schema-version bump ([results.md](results.md#versioning)).

### Code

`src/mtlj/stats/verdict_shift.py` implements this, reusing detection rate's noise floor,
threshold and Wilson interval. `src/mtlj/engine/results.py` adds it to each degrading
operator's `overall` and `by_intensity` results. `tests/stats/test_verdict_shift.py` checks it on
hand-built counts, and `tests/engine/test_verdict_shift_gold.py` on the recorded gold-set
fixtures, including the worked example above.
