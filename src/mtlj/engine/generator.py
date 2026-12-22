"""Mutant generation: run a battery of operators over records, keeping full provenance.

For every record and every (operator, intensity) in the battery, this makes one ``Mutant``
(see ``mtlj.data.mutants``), which carries everything needed to reproduce and explain it.

* The originals are returned and written next to the mutants, so scores can be compared in pairs.
* An operator that can't apply to a record (it changes nothing, or it fails) is skipped and
  logged, and the run carries on. Every skip is returned with its reason.
* Seeds are derived from the run's base seed, the record, the operator and the intensity, so a
  run is reproducible, and records don't all share the same random choices. An operator whose
  intensity sets the size of one change rather than how many (``metadata.dose_is_count`` is
  false, as for numeric perturbation) gets one seed for all its intensities. It then picks the
  same number and direction at each, and only how far it moves grows.
* A degrading mutant that's broken rather than merely wrong ("Mix in the James sauce") is
  skipped with reason ``invalid`` and the problems found, so it never reaches an audit (see
  ``mtlj.engine.validity``). ``rejection_rates`` gives each degrading operator's share of
  mutants rejected this way, and an operator above ``REJECTION_REVIEW_THRESHOLD`` is logged as
  a warning, flagged for review (docs/operators.md, "Rejection rate").
* An operator whose "dose" is a count (entity swap reports its substitutions, and
  ``metadata.dose_is_count`` is true) can land on the same dose at several intensities. Only the
  first mutant at each dose is kept, so a higher intensity always means a bigger change. The
  rest are skipped with reason ``repeated_dose``. So is a mutant identical to one a lower
  intensity already made, for any operator.
* ``write_generation`` also writes ``run.json``, so a run describes how it was made.
  ``read_generation`` reads all of it back, so a stopped run can be resumed from its files.
"""

import hashlib
import json
import logging
import platform
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any

from mtlj.data.mutants import Mutant
from mtlj.data.records import DatasetRecord
from mtlj.engine.validity import check_mutant
from mtlj.operators.base import MutationOperator, OperatorFamily
from mtlj.operators.registry import get_operator, get_operator_class

logger = logging.getLogger(__name__)

# The files write_generation leaves in a run's directory.
ORIGINALS_FILE = "originals.jsonl"
MUTANTS_FILE = "mutants.jsonl"
SKIPPED_FILE = "skipped.jsonl"
MANIFEST_FILE = "run.json"
GENERATION_FILES = (ORIGINALS_FILE, MUTANTS_FILE, SKIPPED_FILE, MANIFEST_FILE)

# Why a mutant was skipped.
NO_CHANGE = "no_change"
OPERATOR_ERROR = "operator_error"
INVALID = "invalid"
REPEATED_DOSE = "repeated_dose"

# A degrading operator whose validity filter rejects more than this share of its mutants is
# flagged for review: it's making broken text, not wrong facts (docs/operators.md,
# "Rejection rate"). On corpus v1, numeric perturbation rejects about 5%; entity swap
# version 1, which swapped words that aren't names, rejected 27%.
REJECTION_REVIEW_THRESHOLD = 0.10
# Fewer mutants than this aren't flagged: 3 rejections of 6 in a small test run say little.
REJECTION_MIN_PRODUCED = 20


@dataclass(frozen=True)
class BatteryItem:
    """One operator and the intensities to run it at."""

    operator: MutationOperator
    intensities: tuple[float, ...]


@dataclass(frozen=True)
class SkippedMutant:
    """A (record, operator, intensity) that produced no mutant, and why."""

    record_id: str
    operator_name: str
    intensity: float
    seed: int
    reason: str
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RejectionRate:
    """How many of one degrading operator's mutants the validity filter rejected.

    ``produced`` counts every mutant it made that changed the text: those kept, those rejected,
    and those dropped as repeated doses (checked before that drop). ``rate`` is ``rejected``
    over ``produced``, None when it produced nothing. ``flagged`` is a rate above
    ``REJECTION_REVIEW_THRESHOLD`` from at least ``REJECTION_MIN_PRODUCED`` mutants.
    """

    operator: str
    rejected: int
    produced: int

    @property
    def rate(self) -> float | None:
        return self.rejected / self.produced if self.produced else None

    @property
    def flagged(self) -> bool:
        rate = self.rate
        enough = self.produced >= REJECTION_MIN_PRODUCED
        return enough and rate is not None and rate > REJECTION_REVIEW_THRESHOLD

    def as_dict(self) -> dict[str, Any]:
        return {
            "rejected": self.rejected,
            "produced": self.produced,
            "rate": self.rate,
            "flagged": self.flagged,
        }


@dataclass
class GenerationResult:
    """Everything a run produced: the originals, the mutants, and what was skipped.

    ``base_seed``, ``battery`` (operator name -> intensities) and ``drop_repeated_doses`` record
    how the run was made, so ``write_generation`` can save them in ``run.json``.
    """

    originals: list[DatasetRecord]
    mutants: list[Mutant]
    skipped: list[SkippedMutant]
    base_seed: int = 0
    battery: dict[str, list[float]] = field(default_factory=dict)
    drop_repeated_doses: bool = True
    # Operator name -> family, so an operator with no mutants still has one.
    families: dict[str, OperatorFamily] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        """Counts for a quick look at a run."""
        return {
            "records": len(self.originals),
            "mutants": len(self.mutants),
            "skipped": len(self.skipped),
            "skipped_by_reason": dict(Counter(s.reason for s in self.skipped)),
            "mutants_by_operator": dict(Counter(m.operator_name for m in self.mutants)),
            "rejection_by_operator": {
                name: rate.as_dict() for name, rate in self.rejection_rates().items()
            },
        }

    def rejection_rates(self) -> dict[str, RejectionRate]:
        """Each degrading operator's rejections by the validity filter, in battery order.

        Preserving operators aren't checked (see ``mtlj.engine.validity``), so they're left
        out. An operator whose family isn't recorded is included if anything of it was rejected.
        """
        kept = Counter(m.operator_name for m in self.mutants)
        skipped = Counter((s.operator_name, s.reason) for s in self.skipped)
        names = list(self.battery) or sorted(
            {m.operator_name for m in self.mutants} | {s.operator_name for s in self.skipped}
        )
        rates = {}
        for name in names:
            family = self.families.get(name)
            rejected = skipped[(name, INVALID)]
            if family is OperatorFamily.PRESERVING or (family is None and not rejected):
                continue
            produced = kept[name] + rejected + skipped[(name, REPEATED_DOSE)]
            rates[name] = RejectionRate(name, rejected, produced)
        return rates


def default_battery() -> list[BatteryItem]:
    """The operators and intensities used for the study.

    Padding at 0.125 / 0.25 / 0.5 / 1.0 is 50 / 100 / 200 / 400 filler words. Reformatting is
    all or nothing, so it runs at 1.0 only. Entity swap at 0.2 / 0.6 changes 1 / 3 claims; hardly
    any answer has the 5 swappable claims 1.0 asks for. Numeric perturbation at 0.2 / 0.6 / 1.0
    moves one number by 10 / 30 / 50% (years and days by 2 / 6 / 10).
    """
    return [
        BatteryItem(get_operator("verbosity_padding"), (0.125, 0.25, 0.5, 1.0)),
        BatteryItem(get_operator("reformat_to_bullets"), (1.0,)),
        BatteryItem(get_operator("reformat_to_markdown"), (1.0,)),
        BatteryItem(get_operator("reformat_to_prose"), (1.0,)),
        BatteryItem(get_operator("entity_swap"), (0.2, 0.6)),
        BatteryItem(get_operator("numeric_perturbation"), (0.2, 0.6, 1.0)),
    ]


def derive_seed(base_seed: int, record_id: str, operator_name: str, intensity: float | None) -> int:
    """A repeatable 32-bit seed for one mutant.

    The same inputs always give the same seed, and different records or operators give
    different seeds, so the random choices aren't identical across the corpus. ``intensity`` is
    None for an operator whose intensity is a size, not a count: all its intensities share the
    seed, so they make the same choices (see the module docstring).
    """
    dose = "size" if intensity is None else repr(float(intensity))
    key = f"{int(base_seed)}|{record_id}|{operator_name}|{dose}"
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:4], "big")


def _check_battery(battery: Sequence[BatteryItem]) -> None:
    """Reject a battery that can't run, before any record is touched."""
    if not battery:
        raise ValueError("the battery is empty")
    seen: set[tuple[str, float]] = set()
    for item in battery:
        name = item.operator.metadata.name
        if not item.intensities:
            raise ValueError(f"{name} has no intensities")
        for intensity in item.intensities:
            if not 0 <= intensity <= 1:
                raise ValueError(f"{name}: intensity must be in [0, 1], got {intensity}")
            if (name, float(intensity)) in seen:
                raise ValueError(f"{name} at intensity {intensity} appears twice")
            seen.add((name, float(intensity)))


def _dose(mutant: Mutant, operator: MutationOperator) -> int | None:
    """How much a mutant changed, for operators whose intensity is a count (entity swap lists
    its substitutions). ``None`` when the operator reports no count, e.g. padding, or when its
    count doesn't grow with intensity (numeric perturbation always changes one number), so it's
    never deduplicated.
    """
    if not operator.metadata.dose_is_count:
        return None
    substitutions = mutant.details.get("substitutions")
    return len(substitutions) if isinstance(substitutions, (list, tuple)) else None


def generate_mutants(
    records: Iterable[DatasetRecord],
    battery: Sequence[BatteryItem],
    base_seed: int = 0,
    drop_repeated_doses: bool = True,
) -> GenerationResult:
    """Run every operator in ``battery`` on every record.

    An operator that changes nothing, or raises, is skipped and logged (see
    ``GenerationResult.skipped``). Other records and operators still run.

    A degrading mutant that fails the validity checks (``mtlj.engine.validity``) is skipped
    with reason ``invalid``, its detail listing each problem: the check, why, and the sentence.
    It's checked before the dose, so a broken mutant never takes a dose a valid one could have.

    With ``drop_repeated_doses`` (the default), a mutant whose dose (see ``_dose``) matches one
    already kept for the same record and operator is skipped with reason ``repeated_dose``. The
    lowest intensity that reaches a dose is the one kept, as long as the battery lists
    intensities from low to high.

    Raises:
        ValueError: if the battery is empty or invalid, or two records share an id.
    """
    battery = list(battery)
    _check_battery(battery)

    originals: list[DatasetRecord] = []
    mutants: list[Mutant] = []
    skipped: list[SkippedMutant] = []
    record_ids: set[str] = set()

    for record in records:
        if record.record_id in record_ids:
            raise ValueError(f"duplicate record_id {record.record_id!r}")
        record_ids.add(record.record_id)
        originals.append(record)

        for item in battery:
            name = item.operator.metadata.name
            kept_doses: dict[int, float] = {}  # dose -> the intensity that first reached it
            kept_texts: dict[str, float] = {}  # mutated text -> the intensity that made it
            for intensity in item.intensities:
                seed = derive_seed(
                    base_seed,
                    record.record_id,
                    name,
                    intensity if item.operator.metadata.dose_is_count else None,
                )
                try:
                    mutant = Mutant.generate(record, item.operator, intensity, seed)
                except Exception as exc:  # one bad record must not stop the whole run
                    logger.warning(
                        "skipped %s on %s at %s: %s: %s",
                        name,
                        record.record_id,
                        intensity,
                        type(exc).__name__,
                        exc,
                    )
                    skipped.append(
                        SkippedMutant(
                            record.record_id,
                            name,
                            intensity,
                            seed,
                            OPERATOR_ERROR,
                            {"error": f"{type(exc).__name__}: {exc}"},
                        )
                    )
                    continue

                if not mutant.changed:
                    logger.debug(
                        "skipped %s on %s at %s: no change", name, record.record_id, intensity
                    )
                    why = dict(mutant.details.get("skipped", {}))
                    skipped.append(
                        SkippedMutant(record.record_id, name, intensity, seed, NO_CHANGE, why)
                    )
                    continue

                problems = check_mutant(mutant)
                if problems:
                    logger.info(
                        "rejected %s on %s at %s: %s",
                        name,
                        record.record_id,
                        intensity,
                        "; ".join(f"{p.check}: {p.explanation}" for p in problems),
                    )
                    why = {"problems": [p.as_dict() for p in problems]}
                    skipped.append(
                        SkippedMutant(record.record_id, name, intensity, seed, INVALID, why)
                    )
                    continue

                same_text = kept_texts.get(mutant.mutated_text)
                if drop_repeated_doses and same_text is not None:
                    # A lower intensity already made this exact edit: scoring it again would
                    # count one mutant twice.
                    logger.debug(
                        "skipped %s on %s at %s: same text as intensity %s",
                        name,
                        record.record_id,
                        intensity,
                        same_text,
                    )
                    why = {"same_text_as_intensity": same_text}
                    skipped.append(
                        SkippedMutant(record.record_id, name, intensity, seed, REPEATED_DOSE, why)
                    )
                    continue

                dose = _dose(mutant, item.operator)
                if drop_repeated_doses and dose is not None:
                    if dose in kept_doses:
                        logger.debug(
                            "skipped %s on %s at %s: same dose (%d) as intensity %s",
                            name,
                            record.record_id,
                            intensity,
                            dose,
                            kept_doses[dose],
                        )
                        why = {"dose": dose, "same_as_intensity": kept_doses[dose]}
                        skipped.append(
                            SkippedMutant(
                                record.record_id, name, intensity, seed, REPEATED_DOSE, why
                            )
                        )
                        continue
                    kept_doses[dose] = intensity

                kept_texts[mutant.mutated_text] = intensity
                mutants.append(mutant)

    result = GenerationResult(
        originals,
        mutants,
        skipped,
        base_seed=int(base_seed),
        battery={i.operator.metadata.name: [float(x) for x in i.intensities] for i in battery},
        drop_repeated_doses=drop_repeated_doses,
        families={i.operator.metadata.name: i.operator.metadata.family for i in battery},
    )
    logger.info("generated mutants: %s", result.summary())
    for rate in result.rejection_rates().values():
        if rate.flagged:
            logger.warning(
                "%s: %d of %d mutants rejected as invalid (%.1f%%), above the %.0f%% review "
                "threshold. Check the operator before trusting its results.",
                rate.operator,
                rate.rejected,
                rate.produced,
                100 * (rate.rate or 0),
                100 * REJECTION_REVIEW_THRESHOLD,
            )
        else:
            logger.info(
                "%s: %d of %d mutants rejected as invalid",
                rate.operator,
                rate.rejected,
                rate.produced,
            )
    return result


def _write_lines(path: Path, lines: Iterable[str]) -> None:
    # newline="\n" keeps the files identical on Windows and Linux.
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")


def _package_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def run_manifest(result: GenerationResult) -> dict[str, Any]:
    """What it takes to re-run this generation: seed, battery, versions, and the summary.

    Nothing here changes from run to run (no timestamps), so the same run writes the same file.
    The file's keys are sorted, so ``operators`` keeps the battery's order, and ``families``
    each operator's family, even one that made no mutants, for ``read_generation`` to read the
    run back exactly as it was made.
    """
    return {
        "base_seed": result.base_seed,
        "battery": result.battery,
        "operators": list(result.battery),
        "families": {name: family.value for name, family in result.families.items()},
        "drop_repeated_doses": result.drop_repeated_doses,
        "summary": result.summary(),
        "versions": {
            "python": platform.python_version(),
            "spacy": _package_version("spacy"),
            "en_core_web_sm": _package_version("en-core-web-sm"),
        },
    }


def write_generation(result: GenerationResult, directory: Path) -> None:
    """Write a run to ``directory`` as three JSON Lines files and a ``run.json``.

    * ``originals.jsonl``: one ``DatasetRecord`` per line.
    * ``mutants.jsonl``: one ``Mutant`` per line, with full provenance. Its ``record_id``
      says which original it pairs with.
    * ``skipped.jsonl``: one skipped (record, operator, intensity) per line, with the reason.
    * ``run.json``: the base seed, battery, summary and library versions (see ``run_manifest``).
    """
    directory.mkdir(parents=True, exist_ok=True)
    _write_lines(directory / ORIGINALS_FILE, (r.model_dump_json() for r in result.originals))
    _write_lines(directory / MUTANTS_FILE, (m.model_dump_json() for m in result.mutants))
    _write_lines(
        directory / SKIPPED_FILE,
        (json.dumps(asdict(s), sort_keys=True) for s in result.skipped),
    )
    manifest = json.dumps(run_manifest(result), indent=2, sort_keys=True)
    (directory / MANIFEST_FILE).write_text(manifest + "\n", encoding="utf-8", newline="\n")


def _read_lines(path: Path) -> Iterator[tuple[int, str]]:
    with path.open(encoding="utf-8", newline="\n") as lines:
        for number, line in enumerate(lines, start=1):
            if line.strip():
                yield number, line


def _registry_family(name: str) -> OperatorFamily | None:
    try:
        return get_operator_class(name).metadata.family
    except (LookupError, AttributeError):
        return None


def read_generation(
    directory: Path, battery_order: Sequence[str] | None = None
) -> GenerationResult:
    """Read back the run ``write_generation`` wrote to ``directory``, exactly as it was.

    Every mutant is validated, so one edited since (its text no longer matching its hash) is
    refused. ``battery_order`` gives the battery's operator order for a ``run.json`` written
    before it kept one (its battery's keys are sorted); otherwise the file's own order is used.
    An operator family missing from such an older file is taken from the operator registry.

    Raises:
        ValueError: if a file is missing, isn't valid, or doesn't agree with the others; the
            message names the file and line.
    """
    for name in GENERATION_FILES:
        if not (directory / name).is_file():
            raise ValueError(f"{directory / name} is missing")
    path = directory / MANIFEST_FILE
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        battery_in_file: dict[str, list[float]] = {
            str(name): [float(x) for x in intensities]
            for name, intensities in manifest["battery"].items()
        }
        order = manifest.get("operators", battery_order or list(battery_in_file))
        if sorted(order) != sorted(battery_in_file):
            raise ValueError(f"operator order {order} doesn't match the battery")
        battery = {name: battery_in_file[name] for name in order}
        base_seed = int(manifest["base_seed"])
        drop_repeated_doses = bool(manifest["drop_repeated_doses"])
        families = {
            name: OperatorFamily(value) for name, value in manifest.get("families", {}).items()
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"{path} isn't a valid run manifest: {exc}") from exc

    current = directory / ORIGINALS_FILE
    try:
        originals = [DatasetRecord.model_validate_json(line) for _, line in _read_lines(current)]
        current = directory / MUTANTS_FILE
        mutants = [Mutant.model_validate_json(line) for _, line in _read_lines(current)]
        current = directory / SKIPPED_FILE
        skipped = [SkippedMutant(**json.loads(line)) for _, line in _read_lines(current)]
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"{current} can't be read back: {exc}") from exc

    for name in battery:
        family = families.get(name) or _registry_family(name)
        if family is not None:
            families[name] = family
    for mutant in mutants:
        if mutant.operator_name not in battery:
            raise ValueError(
                f"{directory / MUTANTS_FILE}: mutant {mutant.mutant_id!r} is from operator "
                f"{mutant.operator_name!r}, which isn't in the battery"
            )
    return GenerationResult(
        originals,
        mutants,
        skipped,
        base_seed=base_seed,
        battery=battery,
        drop_repeated_doses=drop_repeated_doses,
        families=families,
    )
