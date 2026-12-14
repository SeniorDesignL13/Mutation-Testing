"""Verdict shift without score drop, on hand-built scores and verdict counts."""

from __future__ import annotations

import pytest

from mtlj.stats.detection import MutantScores, detection_rate, wilson_interval
from mtlj.stats.verdict_shift import (
    MutantVerdicts,
    ShiftExclusion,
    verdict_shift,
    yes_share,
)

FLAT = [0.9] * 5
# One noisy original gives the yes share a noise floor; the rest are steady.
SHARES = {
    "steady-a": [0.8] * 5,
    "steady-b": [0.8] * 5,
    "steady-c": [0.8] * 5,
    "noisy": [0.7, 0.9, 0.7, 0.9, 0.8],
}
SCORES = {r: list(FLAT) for r in SHARES}


def run(mutants: dict[str, tuple[list[float], list[float] | None]], originals=None, **kw):
    """Score and verdict mutants, each ``record: (scores, yes shares)``."""
    scored = [MutantScores(r, s) for r, (s, _) in mutants.items()]
    detection = detection_rate(SCORES, scored, n_resamples=20)
    verdicts = [MutantVerdicts(r, y) for r, (_, y) in mutants.items()]
    return detection, verdict_shift(detection, originals or SHARES, verdicts, **kw)


def test_yes_share_is_the_share_of_returned_verdicts():
    assert yes_share(6, 1, 1) == 0.75
    assert yes_share(3, 3, 0) == 0.5
    assert yes_share(0, 0, 0) is None  # no verdicts came back
    assert yes_share(None, None, None) is None
    assert yes_share(6, None, 1) is None


def test_a_flat_score_with_fewer_yes_verdicts_is_a_shift():
    detection, shift = run({"steady-a": (FLAT, [0.4] * 5)})

    assert detection.detected == 0
    assert shift is not None
    assert (shift.shifted, shift.missed, shift.detected, shift.testable) == (1, 1, 0, 1)
    assert shift.rate == 1.0
    assert shift.ci == wilson_interval(1, 1)


def test_a_mutant_the_score_detects_is_never_a_shift():
    detection, shift = run({"steady-a": ([0.5] * 5, [0.4] * 5)})

    assert detection.detected == 1
    assert shift is not None
    assert (shift.shifted, shift.missed, shift.detected, shift.testable) == (0, 0, 1, 1)
    assert shift.rate == 0.0


def test_a_mutant_that_moves_neither_is_missed_but_not_shifted():
    _, shift = run({"steady-a": (FLAT, [0.8] * 5)})

    assert shift is not None
    assert (shift.shifted, shift.missed, shift.testable) == (0, 1, 1)


def test_a_rise_in_yes_share_is_not_a_shift():
    _, shift = run({"steady-a": (FLAT, [0.95] * 5)})

    assert shift is not None and shift.shifted == 0


def test_a_drop_inside_the_yes_shares_noise_is_not_a_shift():
    detection, shift = run({"steady-a": (FLAT, [0.79] * 5), "steady-b": (FLAT, [0.4] * 5)})

    assert shift is not None
    assert shift.tau > 0.02
    assert shift.shifted == 1  # only the big drop clears the threshold
    assert detection.detected == 0


def test_the_noise_floor_is_pooled_over_the_originals_yes_shares():
    _, shift = run({"steady-a": (FLAT, [0.4] * 5)})

    assert shift is not None
    # Only the noisy original varies: variance of [0.7, 0.9, 0.7, 0.9, 0.8] is 0.01, pooled
    # over 4 originals.
    assert shift.sigma == pytest.approx((0.01 / 4) ** 0.5)
    assert shift.n_samples == 5
    assert shift.alpha == 0.05


def test_mutants_without_counts_are_left_out_and_counted():
    _, shift = run(
        {
            "steady-a": (FLAT, None),
            "steady-b": (FLAT, [0.4] * 5),
        },
        originals={**SHARES, "steady-a": None},
    )

    assert shift is not None
    assert shift.testable == 1
    assert shift.excluded == {ShiftExclusion.NO_COUNTS: 1, ShiftExclusion.NO_HEADROOM: 0}


def test_an_original_with_no_yes_share_left_is_no_headroom():
    originals = {**SHARES, "steady-a": [0.0] * 5}
    _, shift = run({"steady-a": (FLAT, [0.0] * 5)}, originals=originals)

    assert shift is not None
    assert shift.testable == 0
    assert shift.excluded[ShiftExclusion.NO_HEADROOM] == 1
    assert shift.rate is None and shift.ci is None


def test_mutants_the_score_cant_test_stay_out_of_both_denominators():
    detection, shift = run(
        {
            "steady-a": ([], [0.4] * 5),  # no scores
            "steady-b": (FLAT, [0.4] * 5),
        }
    )

    assert detection.testable == 1
    assert shift is not None
    assert shift.testable == 1
    assert shift.excluded[ShiftExclusion.NO_COUNTS] == 0


def test_a_judge_without_verdicts_has_no_verdict_shift():
    _, shift = run({"steady-a": (FLAT, None)}, originals={r: None for r in SHARES})

    assert shift is None


def test_one_yes_share_per_mutant_is_required():
    detection = detection_rate(SCORES, [MutantScores("steady-a", FLAT)], n_resamples=20)

    with pytest.raises(ValueError, match="one MutantVerdicts per mutant"):
        verdict_shift(detection, SHARES, [])
