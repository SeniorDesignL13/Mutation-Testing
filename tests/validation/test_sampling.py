"""Stratified sampling of a run's mutants for human review."""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mtlj.cli.main import app
from mtlj.data.records import DatasetRecord, Passage
from mtlj.engine.generator import default_battery, generate_mutants, write_generation
from mtlj.validation.sampling import (
    CHECKS,
    KEY_COLUMNS,
    KEY_FILE,
    SAMPLE_FILE,
    SHEET_COLUMNS,
    SHEET_FILE,
    allocate,
    draw_sample,
    sample_run,
    write_sample,
)

EXAMPLE_RECORDS = Path(__file__).parent.parent / "data" / "example_records.jsonl"
runner = CliRunner()


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    base = [
        DatasetRecord.model_validate_json(line)
        for line in EXAMPLE_RECORDS.read_text(encoding="utf-8").splitlines()
    ]
    records = [
        r.model_copy(update={"record_id": f"{r.record_id}_{i}"}) for i in range(8) for r in base
    ]
    directory = tmp_path_factory.mktemp("run")
    write_generation(generate_mutants(records, default_battery(), base_seed=3), directory)
    return directory


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def counts_by_operator(sample) -> Counter:
    return Counter(item.mutant.operator_name for item in sample.items)


def test_every_operator_gets_its_minimum(run_dir: Path) -> None:
    sample = sample_run(run_dir, size=60, min_per_operator=5, seed=1)
    available = Counter()
    for s in sample.strata:
        available[s.operator_name] += s.available
    counts = counts_by_operator(sample)
    assert set(counts) == set(available)
    for name, n in counts.items():
        assert n >= min(5, available[name])
    assert sample.size == 60


def test_minimum_is_spread_over_intensities(run_dir: Path) -> None:
    sample = sample_run(run_dir, size=40, min_per_operator=8, seed=1)
    padding = [s.drawn for s in sample.strata if s.operator_name == "verbosity_padding"]
    assert max(padding) - min(padding) <= 1


def test_rejected_mutants_are_never_sampled(run_dir: Path) -> None:
    scored = {
        json.loads(line)["mutant_id"]
        for line in (run_dir / "mutants.jsonl").read_text(encoding="utf-8").splitlines()
    }
    sample = sample_run(run_dir, size=1000, seed=0)
    assert {item.mutant.mutant_id for item in sample.items} <= scored


def test_allocation_is_proportional_for_the_remainder() -> None:
    available = {("a", 0.5): 300, ("a", 1.0): 100, ("b", 1.0): 600}
    drawn, took_all = allocate(available, size=110, min_per_operator=5)
    assert not took_all
    assert sum(drawn.values()) == 110
    # 10 for the minimums (a: 3 + 2 = 5, b: 5), then 100 split 30 : 10 : 60.
    assert drawn == {("a", 0.5): 3 + 30, ("a", 1.0): 2 + 10, ("b", 1.0): 5 + 60}


def test_allocation_caps_at_availability_and_redistributes() -> None:
    available = {("a", 1.0): 2, ("b", 1.0): 100}
    drawn, _ = allocate(available, size=30, min_per_operator=2)
    assert drawn == {("a", 1.0): 2, ("b", 1.0): 28}


def test_largest_remainder_sums_exactly() -> None:
    available = {("a", 1.0): 7, ("b", 1.0): 7, ("c", 1.0): 7}
    drawn, _ = allocate(available, size=10, min_per_operator=0)
    assert sum(drawn.values()) == 10
    assert sorted(drawn.values()) == [3, 3, 4]


def test_minimum_is_capped_by_what_exists() -> None:
    drawn, _ = allocate({("a", 1.0): 2, ("b", 1.0): 50}, size=20, min_per_operator=10)
    assert drawn[("a", 1.0)] == 2


def test_too_small_a_size_names_the_size_needed() -> None:
    with pytest.raises(ValueError, match="at least 20"):
        allocate({("a", 1.0): 50, ("b", 1.0): 50}, size=15, min_per_operator=10)


def test_fewer_mutants_than_size_takes_them_all(run_dir: Path) -> None:
    sample = sample_run(run_dir, size=100000, min_per_operator=1)
    assert sample.took_all
    assert sample.size == sum(s.available for s in sample.strata)
    assert sample.size < sample.size_requested


def test_size_is_configurable(run_dir: Path) -> None:
    assert sample_run(run_dir, size=30, min_per_operator=2).size == 30
    assert sample_run(run_dir, size=45, min_per_operator=2).size == 45


def test_same_seed_gives_identical_bytes(run_dir: Path, tmp_path: Path) -> None:
    for name in ("one", "two"):
        write_sample(sample_run(run_dir, size=50, min_per_operator=4, seed=7), tmp_path / name)
    for file in (SHEET_FILE, KEY_FILE, SAMPLE_FILE):
        assert (tmp_path / "one" / file).read_bytes() == (tmp_path / "two" / file).read_bytes()


def test_different_seed_gives_a_different_sample(run_dir: Path) -> None:
    a = sample_run(run_dir, size=50, min_per_operator=4, seed=1)
    b = sample_run(run_dir, size=50, min_per_operator=4, seed=2)
    assert [i.mutant.mutant_id for i in a.items] != [i.mutant.mutant_id for i in b.items]


def test_items_are_shuffled_not_grouped_by_operator(run_dir: Path) -> None:
    sample = sample_run(run_dir, size=50, min_per_operator=4, seed=5)
    full = sample_run(run_dir, size=50, min_per_operator=4, seed=5)
    assert [i.item_id for i in sample.items] == [i.item_id for i in full.items]
    # Items are shuffled across operators, not grouped in blocks.
    names = [i.mutant.operator_name for i in sample.items]
    blocks = sum(1 for x, y in itertools.pairwise(names) if x != y) + 1
    assert blocks > len(set(names))


def test_sheet_is_blind_and_aligned_with_the_key(run_dir: Path, tmp_path: Path) -> None:
    sample = sample_run(run_dir, size=40, min_per_operator=3, seed=0)
    write_sample(sample, tmp_path / "out")
    raw = (tmp_path / "out" / SHEET_FILE).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    sheet = read_csv(tmp_path / "out" / SHEET_FILE)
    key = read_csv(tmp_path / "out" / KEY_FILE)
    assert tuple(sheet[0]) == SHEET_COLUMNS
    assert tuple(key[0]) == KEY_COLUMNS
    assert [r["item_id"] for r in sheet] == [r["item_id"] for r in key]
    assert [r["item_id"] for r in sheet][:2] == ["A001", "A002"]
    text = raw.decode("utf-8")
    for operator in {r["operator_name"] for r in key}:
        assert operator not in text
    assert "intensity" not in text.lower()
    for s, k in zip(sheet, key, strict=True):
        assert s["label"] == "" and s["notes"] == ""
        assert s["check"] in CHECKS.values()
        assert s["check"] == CHECKS[next(f for f in CHECKS if f.value == k["operator_family"])]


def test_sample_json_describes_the_draw(run_dir: Path, tmp_path: Path) -> None:
    write_sample(sample_run(run_dir, size=40, min_per_operator=3, seed=9), tmp_path / "out")
    data = json.loads((tmp_path / "out" / SAMPLE_FILE).read_text(encoding="utf-8"))
    assert data["seed"] == 9
    assert data["size_requested"] == 40 and data["size_actual"] == 40
    assert data["min_per_operator"] == 3
    expected = hashlib.sha256((run_dir / "mutants.jsonl").read_bytes()).hexdigest()
    assert data["mutants_sha256"] == expected
    assert sum(s["drawn"] for s in data["strata"]) == 40
    assert all(s["drawn"] <= s["available"] for s in data["strata"])


def test_non_empty_output_is_refused(run_dir: Path, tmp_path: Path) -> None:
    (tmp_path / "taken").mkdir()
    (tmp_path / "taken" / "x.txt").write_text("hi")
    with pytest.raises(FileExistsError):
        write_sample(sample_run(run_dir, size=20, min_per_operator=1), tmp_path / "taken")


def test_csv_round_trips_awkward_text(run_dir: Path, tmp_path: Path) -> None:
    sample = sample_run(run_dir, size=10, min_per_operator=1, seed=0)
    item = sample.items[0]
    record = item.record.model_copy(
        update={
            "question": 'Who said "hi, there"?\nTwice',
            "context": [
                Passage(passage_id="p1", text='First, with "quotes"\nand a newline'),
                Passage(passage_id="p2", text="Second, café — ünïcode"),
            ],
        }
    )
    awkward = item.__class__(item.item_id, item.mutant, record)
    write_sample(type(sample)(**{**sample.__dict__, "items": [awkward]}), tmp_path / "out")
    row = read_csv(tmp_path / "out" / SHEET_FILE)[0]
    assert row["question"] == record.question
    assert row["passages"] == (
        '[1] First, with "quotes"\nand a newline\n\n[2] Second, café — ünïcode'
    )


def test_draw_needs_the_original_and_some_mutants(run_dir: Path) -> None:
    with pytest.raises(ValueError, match="no mutants"):
        draw_sample([], [])


def test_cli_samples_and_prints_the_allocation(run_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        ["annotate", "sample", str(run_dir), "--size", "30", "--min-per-operator", "2",
         "--seed", "4", "--output", str(out)],
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert "verbosity_padding" in result.output and "available" in result.output
    assert sorted(p.name for p in out.iterdir()) == [KEY_FILE, SAMPLE_FILE, SHEET_FILE]


def test_cli_refuses_a_non_empty_output(run_dir: Path, tmp_path: Path) -> None:
    (tmp_path / "x.txt").write_text("hi")
    result = runner.invoke(app, ["annotate", "sample", str(run_dir), "--output", str(tmp_path)])
    assert result.exit_code == 2
    assert "isn't empty" in result.output


def test_cli_reports_a_size_that_is_too_small(run_dir: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["annotate", "sample", str(run_dir), "--size", "5", "--output", str(tmp_path / "o")],
    )
    assert result.exit_code == 2
    assert "at least" in result.output
    assert not (tmp_path / "o").exists()


def test_cli_reports_a_missing_run(tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["annotate", "sample", str(tmp_path / "nope"), "--output", str(tmp_path / "o")]
    )
    assert result.exit_code == 2


@pytest.mark.parametrize("start", ["- ", "+", "=", "@", "\t", "\r"])
def test_text_a_spreadsheet_would_read_as_a_formula_is_quoted(
    run_dir: Path, tmp_path: Path, start: str
) -> None:
    sample = sample_run(run_dir, size=10, min_per_operator=1, seed=0)
    item = sample.items[0]
    text = f"{start}The phone numbers - all of them."
    record = item.record.model_copy(update={"question": text})
    awkward = item.__class__(item.item_id, item.mutant, record)
    write_sample(type(sample)(**{**sample.__dict__, "items": [awkward]}), tmp_path / "out")
    row = read_csv(tmp_path / "out" / SHEET_FILE)[0]
    assert row["question"] == "'" + text


def test_no_cell_of_a_real_sample_starts_a_formula(run_dir: Path, tmp_path: Path) -> None:
    sample = sample_run(run_dir, size=1000, min_per_operator=1)
    assert any(i.mutant.mutated_text.startswith("-") for i in sample.items)  # bullet lists
    write_sample(sample, tmp_path / "out")
    for row in read_csv(tmp_path / "out" / SHEET_FILE):
        assert not any(cell.startswith(("-", "+", "=", "@")) for cell in row.values())
