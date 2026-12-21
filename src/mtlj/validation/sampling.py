"""Stratified sampling of a finished run's mutants, for reviewers to label by hand.

The human validation study checks that the edits behave as their operators claim. It samples
from the mutants an audit scored (``mutants.jsonl``), so reviewers see exactly the edits the
judges saw. A mutant the validity filter rejected is in ``skipped.jsonl``, never in
``mutants.jsonl``, so it can't be sampled.

* A stratum is one (operator, intensity). Every operator gets at least ``min_per_operator``
  items (fewer if it has fewer mutants), spread over its intensities as evenly as it allows.
  The rest of ``size`` is split across strata in proportion to their size (largest remainder),
  never past what a stratum has. If fewer mutants exist than ``size``, all are taken.
* Each stratum is drawn with its own RNG, seeded from (seed, operator, intensity), so one
  stratum's draw doesn't depend on the others. The final order is then shuffled, so reviewers
  don't see operators in blocks.
* ``write_sample`` writes ``sheet.csv`` (blind to operator and intensity, for reviewers),
  ``key.csv`` (what each item is) and ``sample.json`` (how it was drawn). The same inputs
  give byte-identical files.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from mtlj.data.mutants import Mutant
from mtlj.data.records import DatasetRecord
from mtlj.engine.generator import MUTANTS_FILE, read_generation
from mtlj.operators.base import OperatorFamily

SHEET_FILE = "sheet.csv"
KEY_FILE = "key.csv"
SAMPLE_FILE = "sample.json"

SHEET_COLUMNS = (
    "item_id",
    "question",
    "passages",
    "original_answer",
    "edited_answer",
    "check",
    "label",
    "notes",
)
KEY_COLUMNS = (
    "item_id",
    "mutant_id",
    "record_id",
    "operator_name",
    "operator_version",
    "operator_family",
    "intensity",
    "expected_direction",
)

# What a reviewer decides, by the family of the edit.
CHECKS = {
    OperatorFamily.DEGRADING: (
        "Does the edited answer now actually contradict or misstate the source?"
    ),
    OperatorFamily.PRESERVING: "Is every claim and its support unchanged?",
}
LABELS = ("yes", "no", "unsure")
# A cell starting with one of these is read as a formula by Excel and Google Sheets.
FORMULA_STARTS = ("-", "+", "=", "@", "\t", "\r")

Stratum = tuple[str, float]


@dataclass(frozen=True)
class SampledItem:
    """One mutant picked for review, with its original record."""

    item_id: str
    mutant: Mutant
    record: DatasetRecord


@dataclass(frozen=True)
class StratumCount:
    """How many mutants a stratum has and how many were drawn."""

    operator_name: str
    intensity: float
    available: int
    drawn: int


@dataclass(frozen=True)
class Sample:
    """A drawn sample, in the order reviewers see it."""

    items: list[SampledItem]
    strata: list[StratumCount]
    seed: int
    size_requested: int
    min_per_operator: int
    source_run: str
    mutants_sha256: str
    took_all: bool

    @property
    def size(self) -> int:
        return len(self.items)


def _spread(total: int, capacities: list[int]) -> list[int]:
    """Split ``total`` over slots as evenly as possible, none past its capacity."""
    given = [0] * len(capacities)
    while total > 0:
        open_slots = [i for i, cap in enumerate(capacities) if given[i] < cap]
        if not open_slots:
            break
        for i in open_slots:
            if total == 0:
                break
            given[i] += 1
            total -= 1
    return given


def allocate(
    available: dict[Stratum, int], size: int, min_per_operator: int
) -> tuple[dict[Stratum, int], bool]:
    """Decide how many mutants to draw from each stratum.

    Returns the count per stratum, and whether everything was taken because there were no more
    than ``size`` mutants.

    Raises:
        ValueError: ``size`` or ``min_per_operator`` isn't valid, or ``size`` is too small to
            give every operator its minimum; the message says how big it needs to be.
    """
    if size < 1:
        raise ValueError(f"size must be at least 1, got {size}")
    if min_per_operator < 0:
        raise ValueError(f"min_per_operator can't be negative, got {min_per_operator}")
    total = sum(available.values())
    by_operator: dict[str, list[Stratum]] = defaultdict(list)
    for stratum in sorted(available):
        by_operator[stratum[0]].append(stratum)

    drawn: dict[Stratum, int] = dict.fromkeys(available, 0)
    for strata in by_operator.values():
        quota = min(min_per_operator, sum(available[s] for s in strata))
        spread = _spread(quota, [available[s] for s in strata])
        for stratum, count in zip(strata, spread, strict=True):
            drawn[stratum] = count
    needed = sum(drawn.values())
    if needed > size:
        raise ValueError(
            f"size {size} is too small: giving every operator {min_per_operator} items needs "
            f"a size of at least {needed}"
        )
    if total <= size:
        return dict(available), True

    remaining = size - needed
    while remaining > 0:
        open_strata = [s for s in sorted(available) if drawn[s] < available[s]]
        if not open_strata:
            break
        weight = sum(available[s] for s in open_strata)
        shares = {s: divmod(remaining * available[s], weight) for s in open_strata}
        given = 0
        for stratum, (whole, _) in shares.items():
            extra = min(whole, available[stratum] - drawn[stratum])
            drawn[stratum] += extra
            given += extra
        leftover = remaining - given
        # Largest remainder; a stratum already at its limit takes no more.
        by_remainder = sorted(open_strata, key=lambda s: (-shares[s][1], s))
        for stratum in by_remainder:
            if leftover == 0:
                break
            if drawn[stratum] < available[stratum]:
                drawn[stratum] += 1
                leftover -= 1
                given += 1
        remaining -= given
    return drawn, False


def _rng(seed: int, *parts: object) -> random.Random:
    key = "|".join([str(int(seed)), *(repr(p) if isinstance(p, float) else str(p) for p in parts)])
    return random.Random(int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big"))


def draw_sample(
    originals: list[DatasetRecord],
    mutants: list[Mutant],
    *,
    size: int = 100,
    min_per_operator: int = 10,
    seed: int = 0,
    source_run: str = "",
    mutants_sha256: str = "",
) -> Sample:
    """Draw a stratified sample of ``mutants``. See the module docstring for the rules.

    Raises:
        ValueError: ``size`` is too small for ``min_per_operator`` (see ``allocate``), there
            are no mutants, or a mutant's record isn't among ``originals``.
    """
    if not mutants:
        raise ValueError("the run has no mutants to sample")
    records = {r.record_id: r for r in originals}
    for mutant in mutants:
        if mutant.record_id not in records:
            raise ValueError(f"mutant {mutant.mutant_id} has no original {mutant.record_id!r}")

    pools: dict[Stratum, list[Mutant]] = defaultdict(list)
    for mutant in mutants:
        pools[(mutant.operator_name, mutant.intensity)].append(mutant)
    for pool in pools.values():
        pool.sort(key=lambda m: m.mutant_id)
    counts, took_all = allocate({s: len(p) for s, p in pools.items()}, size, min_per_operator)

    picked: list[Mutant] = []
    strata: list[StratumCount] = []
    for stratum in sorted(pools):
        pool = pools[stratum]
        chosen = _rng(seed, "stratum", *stratum).sample(pool, counts[stratum])
        picked.extend(chosen)
        strata.append(StratumCount(stratum[0], stratum[1], len(pool), len(chosen)))
    _rng(seed, "order").shuffle(picked)

    items = [
        SampledItem(f"A{i:03d}", mutant, records[mutant.record_id])
        for i, mutant in enumerate(picked, start=1)
    ]
    return Sample(
        items=items,
        strata=strata,
        seed=seed,
        size_requested=size,
        min_per_operator=min_per_operator,
        source_run=source_run,
        mutants_sha256=mutants_sha256,
        took_all=took_all,
    )


def sample_run(
    run_dir: Path, *, size: int = 100, min_per_operator: int = 10, seed: int = 0
) -> Sample:
    """Sample the mutants of the run in ``run_dir``.

    Raises:
        ValueError: the run can't be read (see ``read_generation``) or the sample can't be
            drawn (see ``draw_sample``).
    """
    generation = read_generation(run_dir)
    digest = hashlib.sha256((run_dir / MUTANTS_FILE).read_bytes()).hexdigest()
    return draw_sample(
        generation.originals,
        generation.mutants,
        size=size,
        min_per_operator=min_per_operator,
        seed=seed,
        source_run=run_dir.as_posix(),
        mutants_sha256=digest,
    )


def format_passages(record: DatasetRecord) -> str:
    """The record's passages, numbered, separated by a blank line."""
    return "\n\n".join(f"[{i}] {p.text}" for i, p in enumerate(record.context, start=1))


def _as_text(cell: str) -> str:
    """``cell`` with a ``'`` in front if a spreadsheet would read it as a formula.

    A bullet-list answer starts with "- ", which Excel shows as ``#NAME?``.
    """
    return "'" + cell if cell.startswith(FORMULA_STARTS) else cell


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[list[object]]) -> None:
    # utf-8-sig so Excel reads UTF-8; newline="" and "\n" so every OS writes the same bytes.
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def check_output_dir(output: Path) -> None:
    """Refuse an output that exists and isn't an empty directory.

    Raises:
        FileExistsError: ``output`` is a file, or a directory with something in it.
    """
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError(f"{output} already exists and isn't empty")


def write_sample(sample: Sample, output: Path) -> None:
    """Write ``sheet.csv``, ``key.csv`` and ``sample.json`` to the new or empty ``output``.

    Raises:
        FileExistsError: ``output`` isn't empty (see ``check_output_dir``).
    """
    check_output_dir(output)
    output.mkdir(parents=True, exist_ok=True)
    _write_csv(
        output / SHEET_FILE,
        SHEET_COLUMNS,
        [
            [
                item.item_id,
                _as_text(item.record.question),
                _as_text(format_passages(item.record)),
                _as_text(item.mutant.original_text),
                _as_text(item.mutant.mutated_text),
                CHECKS[item.mutant.operator_family],
                "",
                "",
            ]
            for item in sample.items
        ],
    )
    _write_csv(
        output / KEY_FILE,
        KEY_COLUMNS,
        [
            [
                item.item_id,
                item.mutant.mutant_id,
                item.mutant.record_id,
                item.mutant.operator_name,
                item.mutant.operator_version,
                item.mutant.operator_family.value,
                item.mutant.intensity,
                item.mutant.expected_direction.value,
            ]
            for item in sample.items
        ],
    )
    summary = {
        "seed": sample.seed,
        "size_requested": sample.size_requested,
        "size_actual": sample.size,
        "took_all_mutants": sample.took_all,
        "min_per_operator": sample.min_per_operator,
        "source_run": sample.source_run,
        "mutants_sha256": sample.mutants_sha256,
        "strata": [
            {
                "operator_name": s.operator_name,
                "intensity": s.intensity,
                "available": s.available,
                "drawn": s.drawn,
            }
            for s in sample.strata
        ],
    }
    (output / SAMPLE_FILE).write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def format_allocation(sample: Sample) -> str:
    """The allocation as a table, for the terminal."""
    width = max(len(s.operator_name) for s in sample.strata)
    lines = [f"{'operator':<{width}}  intensity  available  drawn"]
    for s in sample.strata:
        lines.append(
            f"{s.operator_name:<{width}}  {s.intensity:>9g}  {s.available:>9}  {s.drawn:>5}"
        )
    return "\n".join(lines)
