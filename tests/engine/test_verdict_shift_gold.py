"""Verdict shift without score drop on the recorded gold-set fixtures (MTLJ-114).

Replays tests/fixtures/judge/deepeval-faithfulness.jsonl the way scripts/pilot_analysis.py does,
with no judge call and no network, and checks the metric docs/metrics.md reports from it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mtlj.engine.fixtures import FixtureStore, load_inputs
from mtlj.engine.generator import GenerationResult
from mtlj.engine.results import (
    AuditResults,
    DetectionResult,
    SpuriousResult,
    build_results,
    format_summary,
    read_results,
    write_results,
)
from mtlj.engine.runner import DEFAULT_SAMPLES, MemorySink, run_judge_sync
from mtlj.engine.validity import check_mutant
from mtlj.judges.deepeval.faithfulness import DeepEvalFaithfulnessJudge
from mtlj.operators.registry import get_operator

FIXTURES_DIR = Path(__file__).parents[1] / "fixtures"
SCORES = FIXTURES_DIR / "judge" / "deepeval-faithfulness.jsonl"
GOLD_SET = FIXTURES_DIR / "gold-set"
# The battery the fixtures were recorded with. It's pinned here, not taken from
# default_battery(), so changing the default battery or an operator can't break the replay.
RECORDED_BATTERY = {
    "verbosity_padding": [0.125, 0.25, 0.5, 1.0],
    "reformat_to_bullets": [1.0],
    "reformat_to_markdown": [1.0],
    "reformat_to_prose": [1.0],
    "entity_swap": [0.2, 0.6, 1.0],
}


def never_called(input, output, passages):
    raise AssertionError("replay must not call the judge")


@pytest.fixture(scope="module")
def gold_results() -> AuditResults:
    records, mutants = load_inputs(GOLD_SET)
    # The saved mutants are what was scored, so they aren't made again with today's operators.
    # They were recorded before the validity filter existed, so apply it as a run would now. The
    # skipped ones aren't saved, and no rate here counts them.
    mutants = [m for m in mutants if not check_mutant(m)]
    generation = GenerationResult(
        originals=records,
        mutants=mutants,
        skipped=[],
        battery=RECORDED_BATTERY,
        families={name: get_operator(name).metadata.family for name in RECORDED_BATTERY},
    )

    store = FixtureStore(SCORES, mode="replay")
    recorded = store.judge
    assert recorded is not None
    judge = store.replay_as(
        DeepEvalFaithfulnessJudge(recorded.model, **recorded.settings, measure=never_called)
    )
    sink = MemorySink()
    run_judge_sync(
        judge, generation.originals, generation.mutants, sink, cache=store, samples=DEFAULT_SAMPLES
    )
    return build_results(
        generation, sink.evaluations, judge=judge, dataset="gold", samples=DEFAULT_SAMPLES
    )


def swap(results: AuditResults):
    operator = next(o for o in results.operators if o.operator == "entity_swap")
    assert isinstance(operator.overall, DetectionResult)
    return operator


def test_degrading_operators_report_a_consistent_verdict_shift(gold_results):
    for operator in gold_results.operators:
        results = [operator.overall, *(i.result for i in operator.by_intensity)]
        for result in results:
            if isinstance(result, SpuriousResult):
                continue
            shift = result.verdict_shift
            assert shift is not None  # DeepEval reports verdicts
            assert 0 <= shift.shifted <= shift.missed <= shift.testable
            assert shift.missed + shift.detected == shift.testable
            assert shift.detected <= result.detected
            assert shift.testable <= result.testable
            assert shift.sigma >= 0 and shift.tau >= 0
            assert (shift.rate is None) == (shift.testable == 0)
            if shift.rate is not None:
                assert shift.rate == shift.shifted / shift.testable


def test_entity_swap_has_verdict_shifts_the_score_misses(gold_results):
    overall = swap(gold_results).overall
    shift = overall.verdict_shift

    assert shift is not None
    # The numbers in docs/metrics.md: 5 testable swaps, 2 detected by the score, 2 more with
    # fewer yes verdicts and no score drop.
    assert (shift.testable, overall.detected, shift.shifted, shift.missed) == (5, 2, 2, 3)
    assert shift.rate == pytest.approx(0.4)
    assert shift.wilson_ci == pytest.approx((0.1176, 0.7693), abs=1e-3)
    assert shift.sigma == pytest.approx(0.0817, abs=1e-3)
    assert shift.tau == pytest.approx(0.0850, abs=1e-3)
    assert shift.excluded == {"no_counts": 0, "no_headroom": 0}


def test_entity_swap_by_intensity_is_the_worked_example(gold_results):
    by = {i.intensity: i.result for i in swap(gold_results).by_intensity}
    low = by[0.2].verdict_shift
    mid = by[0.6].verdict_shift
    high = by[1.0].verdict_shift

    assert low is not None and mid is not None and high is not None
    assert (low.shifted, low.missed, low.testable) == (2, 2, 3)
    assert low.rate == pytest.approx(2 / 3)
    assert (mid.shifted, mid.missed, mid.testable) == (0, 1, 2)
    assert (high.testable, high.rate, high.wilson_ci) == (0, None, None)


def test_preserving_operators_have_no_verdict_shift(gold_results):
    preserving = [o for o in gold_results.operators if isinstance(o.overall, SpuriousResult)]

    assert preserving
    assert not any(hasattr(o.overall, "verdict_shift") for o in preserving)


def test_the_summary_has_a_verdict_shift_line(gold_results):
    lines = [ln for ln in format_summary(gold_results).splitlines() if "verdict shift" in ln]

    assert len(lines) == 4  # overall and three intensities, for the one degrading operator
    assert lines[0].strip().startswith("verdict shift: 40.0%")
    assert "2/5 shifted, 3 missed by score" in lines[0]


def test_the_field_round_trips_and_files_without_it_still_load(gold_results, tmp_path):
    write_results(gold_results, tmp_path)
    again = read_results(tmp_path)

    assert again == gold_results
    assert again.schema_version == gold_results.schema_version == 1

    # A file written before the field existed has no verdict_shift key.
    import json

    data = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    for operator in data["operators"]:
        for result in [operator["overall"], *(i["result"] for i in operator["by_intensity"])]:
            result.pop("verdict_shift", None)
    (tmp_path / "results.json").write_text(json.dumps(data), encoding="utf-8")
    old = read_results(tmp_path)

    assert swap(old).overall.verdict_shift is None
