"""Verdict shift without a score drop: the mutants detection rate can't see, and verdicts can.

A swap that turns a "yes" claim verdict into "borderline" doesn't move DeepEval's default score,
because the default config counts borderline as faithful, so detection rate calls the mutant a
miss. Every scoring stores its verdict counts, so the shift is on record. This module reads them.

A mutant has a verdict shift when the share of its claims the judge rules "yes" drops by more than
the judge's own run-to-run noise in that share can explain, and the score's own drop wasn't big
enough to detect it. The rule is detection rate's (``mtlj.stats.detection``) applied to the yes
share instead of the score: same pooled noise floor, same threshold, same tolerance, same
headroom exclusion. docs/metrics.md ("Verdict shift without score drop") defines the metric and
explains the choices behind it; this module implements it as written there.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

from mtlj.stats.detection import (
    CI_LEVEL,
    DEFAULT_ALPHA,
    DetectionRate,
    ExclusionReason,
    MutantScores,
    detect_mutant,
    noise_floor,
    threshold,
    wilson_interval,
)


class ShiftExclusion(Enum):
    """Why a mutant the score could test is left out of the verdict shift's denominator."""

    NO_COUNTS = "no_counts"  # a scoring of it or of its original has no usable verdict counts
    NO_HEADROOM = "no_headroom"  # mean yes share of the original <= tau: no drop can beat tau


@dataclass(frozen=True, slots=True)
class MutantVerdicts:
    """One mutant's yes share on each successful scoring, linked to its original by record id.

    ``yes_shares`` is None when any of its scorings has no usable verdict counts.
    """

    record_id: str
    yes_shares: Sequence[float] | None


@dataclass(frozen=True, slots=True)
class VerdictShift:
    """Verdict shift for one judge, judge config and operator (or one intensity of it).

    ``shifted`` counts mutants that detection rate misses and whose yes share still dropped
    beyond noise. ``testable`` is the denominator: the mutants detection rate can test that also
    have verdict counts and headroom. ``missed`` is how many of those the score didn't detect,
    and ``detected`` how many it did, so ``shifted <= missed`` and
    ``missed + detected == testable``. ``rate`` and ``ci`` (Wilson, at ``level``) are None when
    nothing is testable. ``sigma`` and ``tau`` are the noise floor and threshold of the yes share,
    ``tau`` at ``n_samples`` scores on both sides.
    """

    rate: float | None
    ci: tuple[float, float] | None
    shifted: int
    missed: int
    detected: int
    testable: int
    excluded: dict[ShiftExclusion, int]
    sigma: float
    tau: float
    n_samples: int
    alpha: float
    level: float


def yes_share(yes: int | None, borderline: int | None, no: int | None) -> float | None:
    """The share of returned verdicts that are "yes", or None without usable counts.

    A share, not a count, because a mutant's claims are extracted again, and fewer claims would
    lower a count without any claim turning unclear. The denominator is the verdicts that came
    back, which is the score's own denominator (docs/results.md, "Verdict counts").
    """
    if yes is None or borderline is None or no is None:
        return None
    total = yes + borderline + no
    return yes / total if total else None


def verdict_shift(
    detection: DetectionRate,
    originals: Mapping[str, Sequence[float] | None],
    mutants: Sequence[MutantVerdicts],
    alpha: float = DEFAULT_ALPHA,
    *,
    level: float = CI_LEVEL,
) -> VerdictShift | None:
    """Verdict shift of one degrading operator's mutants.

    Args:
        detection: the operator's detection rate, for the same mutants.
        originals: yes shares of every original's successful scorings, by record id. None for an
            original with a scoring that has no usable counts. All the usable ones feed the noise
            floor.
        mutants: the mutants' yes shares, in the order ``detection`` was computed from them.
        alpha: one-sided false-detection rate, as for detection rate.
        level: confidence level of the Wilson interval.

    Returns:
        None when no original has two or more scorings with counts, which is when the judge
        reports no verdicts (or too few), so the yes share's noise can't be measured.

    Raises:
        ValueError: if ``mutants`` and ``detection.outcomes`` differ in length.
    """
    if len(mutants) != len(detection.outcomes):
        raise ValueError("need one MutantVerdicts per mutant detection rate was computed from")
    usable = [s for s in originals.values() if s is not None and len(s) >= 2]
    if not usable:
        return None
    sigma = noise_floor(usable)

    excluded = {reason: 0 for reason in ShiftExclusion}
    shifted = missed = detected = 0
    for outcome, mutant in zip(detection.outcomes, mutants, strict=True):
        if outcome.excluded is not None:
            continue  # not testable by score either: counted in detection rate's exclusions
        original = originals.get(mutant.record_id)
        if not original or not mutant.yes_shares:
            excluded[ShiftExclusion.NO_COUNTS] += 1
            continue
        verdict = detect_mutant(
            original, MutantScores(mutant.record_id, mutant.yes_shares), sigma, alpha
        )
        if verdict.excluded is ExclusionReason.NO_HEADROOM:
            excluded[ShiftExclusion.NO_HEADROOM] += 1
        elif outcome.detected:
            detected += 1
        else:
            missed += 1
            shifted += verdict.detected

    testable = missed + detected
    n_samples = max(len(s) for s in [*usable, *(m.yes_shares or () for m in mutants)])
    return VerdictShift(
        rate=shifted / testable if testable else None,
        ci=wilson_interval(shifted, testable, level) if testable else None,
        shifted=shifted,
        missed=missed,
        detected=detected,
        testable=testable,
        excluded=excluded,
        sigma=sigma,
        tau=threshold(sigma, n_samples, n_samples, alpha),
        n_samples=n_samples,
        alpha=alpha,
        level=level,
    )
