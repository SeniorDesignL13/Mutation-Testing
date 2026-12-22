"""Audits with the response cache (MTLJ-103): reruns pay only for calls no run has made."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from mtlj.data.records import DatasetRecord
from mtlj.engine.audit import EVALUATIONS_FILE, resume_audit, run_audit
from mtlj.engine.cache import ResponseCache
from mtlj.engine.generator import BatteryItem, default_battery, generate_mutants
from mtlj.engine.results import RESULTS_FILE, read_results
from mtlj.engine.runner import RunSummary, read_evaluations, scoring_key
from mtlj.judges.callable import CallableJudge
from mtlj.operators.registry import get_operator

EXAMPLE_RECORDS = Path(__file__).parent.parent / "data" / "example_records.jsonl"
SAMPLES = 2


def records() -> list[DatasetRecord]:
    return [
        DatasetRecord.model_validate_json(line)
        for line in EXAMPLE_RECORDS.read_text(encoding="utf-8").splitlines()
    ]


def score(input, output, context) -> float:
    """A score from the text alone, so cached and fresh scores agree."""
    return 0.3 + (sum(output.encode("utf-8")) % 97) / 160


class CacheableJudge(CallableJudge):
    """A CallableJudge the cache accepts: its function is named, so it can be told apart."""

    def cache_settings(self):
        return {"score": "text"}


def counting_judge(calls: list[str]) -> CallableJudge:
    lock = threading.Lock()

    def scoring(input, output, context):
        with lock:
            calls.append(output)
        return score(input, output, context)

    return CacheableJudge(scoring, name="stub", model="m", version="1")


def audit(generation, run_dir: Path, cache: ResponseCache | None, calls: list[str]) -> RunSummary:
    summaries: list[RunSummary] = []
    run_audit(
        generation,
        counting_judge(calls),
        run_dir,
        dataset="test",
        samples=SAMPLES,
        cache=cache,
        on_summary=summaries.append,
    )
    return summaries[0]


@pytest.fixture(scope="module")
def generation():
    return generate_mutants(records(), default_battery(), base_seed=3)


def test_a_second_identical_run_is_answered_entirely_from_the_cache(generation, tmp_path: Path):
    calls: list[str] = []
    with ResponseCache(tmp_path / "cache.sqlite") as cache:
        first = audit(generation, tmp_path / "first", cache, calls)
        paid = len(calls)
        second = audit(generation, tmp_path / "second", cache, calls)

    assert paid == first.cache_misses == first.total > 0
    assert first.cache_hits == 0
    assert len(calls) == paid  # The second run called the judge for nothing.
    assert (second.cache_hits, second.cache_misses, second.cache_hit_rate) == (paid, 0, 1.0)
    assert (tmp_path / "second" / RESULTS_FILE).read_bytes() == (
        tmp_path / "first" / RESULTS_FILE
    ).read_bytes()
    rows = read_evaluations(tmp_path / "second" / EVALUATIONS_FILE)
    assert all(row.cached for row in rows)


def test_a_changed_operator_only_calls_the_judge_for_its_mutants(generation, tmp_path: Path):
    changed = [
        BatteryItem(get_operator("verbosity_padding"), (0.375,))
        if item.operator.metadata.name == "verbosity_padding"
        else item
        for item in default_battery()
    ]
    rerun = generate_mutants(records(), changed, base_seed=3)
    padded = [m for m in rerun.mutants if m.operator_name == "verbosity_padding"]
    assert padded

    calls: list[str] = []
    with ResponseCache(tmp_path / "cache.sqlite") as cache:
        audit(generation, tmp_path / "first", cache, calls)
        calls.clear()
        summary = audit(rerun, tmp_path / "second", cache, calls)

    assert set(calls) == {m.mutated_text for m in padded}
    assert len(calls) == len(padded) * SAMPLES == summary.cache_misses
    assert summary.cache_hits == summary.total - summary.cache_misses > 0


def test_no_cache_calls_the_judge_every_time(generation, tmp_path: Path):
    calls: list[str] = []

    audit(generation, tmp_path / "first", None, calls)
    paid = len(calls)
    summary = audit(generation, tmp_path / "second", None, calls)

    assert len(calls) == 2 * paid
    assert summary.cache_hit_rate is None


def test_a_refreshing_cache_calls_the_judge_and_keeps_the_new_scores(generation, tmp_path: Path):
    calls: list[str] = []
    path = tmp_path / "cache.sqlite"
    with ResponseCache(path) as cache:
        audit(generation, tmp_path / "first", cache, calls)
    paid = len(calls)

    with ResponseCache(path, refresh=True) as cache:
        refreshed = audit(generation, tmp_path / "second", cache, calls)
    with ResponseCache(path) as cache:
        third = audit(generation, tmp_path / "third", cache, calls)

    assert len(calls) == 2 * paid
    assert refreshed.cache_hits == 0
    assert third.cache_hit_rate == 1.0


def test_a_resume_with_the_cache_counts_each_scoring_once(generation, tmp_path: Path):
    calls: list[str] = []
    path = tmp_path / "cache.sqlite"
    with ResponseCache(path) as cache:
        audit(generation, tmp_path / "whole", cache, calls)
        whole = read_results(tmp_path / "whole")

        # A second run of the same audit, stopped after 10 scorings.
        run_dir = tmp_path / "run"
        audit(generation, run_dir, cache, calls)
        evaluations = run_dir / EVALUATIONS_FILE
        kept = read_evaluations(evaluations)[:10]
        evaluations.write_text(
            "".join(row.model_dump_json() + "\n" for row in kept), encoding="utf-8"
        )
        (run_dir / RESULTS_FILE).unlink()
        paid = len(calls)

        summaries: list[RunSummary] = []
        resume_audit(run_dir, counting_judge(calls), cache=cache, on_summary=summaries.append)

    assert len(calls) == paid  # Every missing scoring was in the cache.
    (summary,) = summaries
    assert summary.already_stored == 10
    assert summary.cache_hits == summary.total == whole.run.scorings.total - 10
    rows = read_evaluations(run_dir / EVALUATIONS_FILE)
    assert len(rows) == len({scoring_key(row) for row in rows}) == whole.run.scorings.total
    assert read_results(run_dir).run.scorings == whole.run.scorings
    assert (run_dir / RESULTS_FILE).read_bytes() == (tmp_path / "whole" / RESULTS_FILE).read_bytes()
