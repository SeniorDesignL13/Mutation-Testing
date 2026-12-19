"""Entity swap operator: replaces a named entity with a different one of the same type.

The answer is mutated so that one or more of its claims contradicts the source
context. The rules follow the feasibility study (docs/spike-effect-size.md):

* Only entities that the context actually supports are targeted, so the claim
  genuinely becomes false.
* An entity is swapped only when there is evidence of what it is: a country, a state,
  a city, a company of a known type, a person's name (``entity_types``), or a date with
  a year or month in it. spaCy's own labels aren't enough, since it reads "Bake" and
  "Fahrenheit" as people. Anything without evidence is left alone.
* The replacement is the same kind of thing (a state for a state, a bank for a bank),
  taken from the context or, when it has none, from a list of that kind. A date keeps
  its format (a year stays a year, a month stays a month).
* The replacement must not appear in any context sentence that mentions the
  original, so another passage cannot support the new value.
* Exactly one span is changed per targeted claim (sentence), and each distinct
  entity is swapped at most once, so an entity repeated in the answer is never
  replaced everywhere.
* Entities that appear once in the answer are preferred.

Intensity controls how many claims are changed: ``ceil(intensity * 5)``.
Every substitution is recorded in ``details["substitutions"]`` (the provenance).
"""

import logging
import math
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import spacy

from mtlj.operators.base import (
    ExpectedDirection,
    MutationOperator,
    MutationResult,
    OperatorFamily,
    OperatorMetadata,
    ParameterSpec,
)
from mtlj.operators.degrading.entity_types import (
    COUNTRY,
    EntityTyper,
    Typed,
    full_name_gender,
    listed_spans,
    pool,
)

logger = logging.getLogger(__name__)

MAX_SWAPS = 5

MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
YEAR_RE = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b")
MONTH_RE = re.compile(r"\b(" + "|".join(MONTHS) + r")\b")


@lru_cache
def _nlp():
    """Load the spaCy pipeline once and cache it."""
    return spacy.load("en_core_web_sm")


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


# Months by their number of days, so "December 31" never becomes "February 31".
MONTH_DAYS = dict(zip(MONTHS, (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31), strict=True))
DAY_RE = re.compile(r"(?<!\d)(\d{1,2})(?!\d)")
SEASON_RE = re.compile(r"\b(spring|summer|autumn|fall|winter)\b", re.IGNORECASE)
# What can follow a four-digit number that isn't a year: "1484°C", "1200 BC", "1500%".
NOT_A_YEAR_RE = re.compile(r"\s*(?:°|%|(?:BCE?|AD|CE|B\.C\.|A\.D\.)(?!\w))")
LONE_DATE_RE = re.compile(
    r"\b(?:[Ii]n|[Ss]ince|[Uu]ntil|[Bb]y|[Dd]uring) ("
    r"1[0-9]{3}|20[0-9]{2}|" + "|".join(MONTHS) + r")\b"
)
DECADE_RE = re.compile(r"\b([12][0-9]{2})0s\b")
# Capitalised words that belong in a date, such as "the Summer of 1969" or "Monday, May 5".
DATE_WORDS = {
    *("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    *("Spring", "Summer", "Fall", "Autumn", "Winter"),
}
# A year that has passed isn't moved past this one, so the mutant doesn't name a future year.
LATEST_YEAR = 2025


def _is_date(span) -> bool:
    """Whether a span with a year or a month in it really is a date.

    Not a temperature ("1484°C"), a person ("June Whitfield"), a product ("Excel 2003") or a year
    BC, where a later number is an earlier year.
    """
    after = span.doc.text[span.end_char :]
    if NOT_A_YEAR_RE.match(after) or span.doc.text[: span.start_char].endswith("$"):
        return False
    if MONTH_RE.fullmatch(span.text) and re.match(r"\s[A-Z]", after):
        return False
    return all(
        t.text in MONTHS or t.text in DATE_WORDS for t in span if t.text[:1].isupper() and t.i > 0
    )


def _date_spans(doc) -> list:
    """Years and months spaCy didn't label: "in 1932" and "in July", but not "in 1500 ml"."""
    spans = []
    for match in LONE_DATE_RE.finditer(doc.text):
        span = doc.char_span(match.start(1), match.end(1), label="DATE")
        if span is None or any(t.ent_type_ for t in span):
            continue
        if span.end < len(doc) and doc[span.end].pos_ in {"NOUN", "PROPN", "SYM", "NUM"}:
            continue
        spans.append(span)
    return spans


@dataclass(frozen=True)
class _Candidate:
    """A span of the answer that may be swapped. ``typed`` is None for a date."""

    text: str
    start: int
    end: int
    label: str
    sentence: Any
    typed: Typed | None


class EntitySwapOperator(MutationOperator):
    """Replaces named entities in the answer so it contradicts its source.

    This makes the text contradict its source, so a good judge's score
    should decrease.
    """

    metadata = OperatorMetadata(
        name="entity_swap",
        family=OperatorFamily.DEGRADING,
        expected_direction=ExpectedDirection.DECREASE,
        description=(
            "Replaces named entities (PERSON, ORG, GPE, DATE) that the context "
            "supports with a different entity of the same type, so the answer "
            "contradicts its source. intensity controls how many claims change."
        ),
        version=2,
        parameters=[
            ParameterSpec(
                name="num_swaps",
                description="Maximum number of claims changed, reached at intensity 1.0.",
                default=1,
                min_value=1,
                max_value=MAX_SWAPS,
            )
        ],
    )

    # -- helpers -----------------------------------------------------------------

    @staticmethod
    def _parse_context(context: list[str]) -> list:
        """Run spaCy once over each passage. Everything else reads from these parses."""
        return [_nlp()(passage) for passage in context]

    @staticmethod
    def _context_sentences(docs: list) -> list[str]:
        """Normalised sentences of every passage."""
        return [_norm(sent.text) for doc in docs for sent in doc.sents]

    @staticmethod
    def _word_in(text: str, haystack: str) -> bool:
        # (?<!\w) and (?!\w) rather than \b, so entities that end in punctuation ("U.S.") match.
        return re.search(r"(?<!\w)" + re.escape(text) + r"(?!\w)", haystack) is not None

    @staticmethod
    def _typer(docs: list) -> EntityTyper:
        """A typer that knows the surnames of the people the context names in full."""
        names = [ent.text for doc in docs for ent in doc.ents if full_name_gender(ent.text)]
        return EntityTyper({name.split()[-1] for name in names})

    @staticmethod
    def _context_entities(docs: list, typer: EntityTyper) -> dict[str, list[str]]:
        """Unique names of each kind found in the context passages."""
        found: dict[str, dict[str, str]] = {}
        for doc in docs:
            for ent in [*doc.ents, *listed_spans(doc)]:
                typed = typer.type(ent)
                if typed is not None:
                    found.setdefault(typed.kind, {}).setdefault(_norm(typed.text), typed.text)
        return {kind: list(names.values()) for kind, names in found.items()}

    def _valid(
        self,
        replacement: str,
        original: str,
        original_sents: list[str],
        *,
        whole_context: str | None = None,
    ) -> bool:
        """The replacement differs from the original and no supporting sentence has it."""
        rep, orig = _norm(replacement), _norm(original)
        if not rep or rep == orig or rep in orig or orig in rep:
            return False
        if any(self._word_in(rep, sent) for sent in original_sents):
            return False
        return not (whole_context is not None and self._word_in(rep, whole_context))

    def _date_replacement(
        self,
        original: str,
        sentence: str,
        original_sents: list[str],
        whole_context: str,
        rng: random.Random,
    ) -> str | None:
        """Change the year or the month of a DATE, keeping its format."""
        year = YEAR_RE.search(original)
        if year:
            y = int(year.group(1))
            latest = LATEST_YEAR if y <= LATEST_YEAR else 2099
            options = [y + d for d in range(-9, 10) if d != 0 and 1000 <= y + d <= latest]
            # The new year stays on the same side of every other year in the sentence, so "from
            # 1948 to 1956" can't end before it starts.
            others = {int(o) for o in YEAR_RE.findall(sentence)} - {y}
            options = [n for n in options if all((n < o) == (y < o) and n != o for o in others)]
            # "In the 1950s ... in 1954" stays in the 1950s, or the sentence contradicts itself.
            if str(y)[:3] in DECADE_RE.findall(sentence):
                options = [n for n in options if n // 10 == y // 10]
            rng.shuffle(options)
            for new_year in options:
                candidate = original[: year.start()] + str(new_year) + original[year.end() :]
                if str(new_year) not in whole_context and self._valid(
                    candidate, original, original_sents
                ):
                    return candidate
            return None
        month = MONTH_RE.search(original)
        if month and not SEASON_RE.search(sentence):  # "in winter, especially July"
            days = [int(d) for d in DAY_RE.findall(original)]
            options = [
                m
                for m in MONTHS
                if m not in sentence and all(d <= MONTH_DAYS[m] for d in days if d <= 31)
            ]
            rng.shuffle(options)
            for new_month in options:
                candidate = original[: month.start()] + new_month + original[month.end() :]
                if not self._word_in(new_month.casefold(), whole_context) and self._valid(
                    candidate, original, original_sents
                ):
                    return candidate
        return None

    def _name_replacement(
        self,
        typed: Typed,
        context_entities: dict[str, list[str]],
        original_sents: list[str],
        sentence: str,
        whole_context: str,
        rng: random.Random,
    ) -> tuple[str, str] | None:
        """A name of the same kind, and where it came from: the context, else the kind's list."""
        listed = pool(typed)
        sentence = _norm(sentence)
        # A city before its state must be in that state, and a country must read without "the".
        fits = set(listed) if typed.region is not None or typed.kind == COUNTRY else None
        from_context = [
            c
            for c in context_entities.get(typed.kind, [])
            if (fits is None or c in fits)
            and self._valid(c, typed.text, original_sents)
            and not self._word_in(_norm(c), sentence)
            # "Donald J. Trump" is "Donald Trump", not somebody else.
            and (typed.label != "PERSON" or c.split()[-1] != typed.text.split()[-1])
        ]
        if from_context:
            return rng.choice(sorted(from_context)), "context"
        from_list = [
            p
            for p in listed
            if self._valid(p, typed.text, original_sents, whole_context=whole_context)
        ]
        return (rng.choice(from_list), "list") if from_list else None

    @staticmethod
    def _candidate(ent, typer: EntityTyper) -> _Candidate | None:
        """``ent`` as something to swap, or None when it isn't clear what it is."""
        if ent.label_ == "DATE" and (YEAR_RE.search(ent.text) or MONTH_RE.search(ent.text)):
            if not _is_date(ent):
                return None
            return _Candidate(ent.text, ent.start_char, ent.end_char, "DATE", ent.sent, None)
        typed = typer.type(ent)
        if typed is None:
            return None
        return _Candidate(typed.text, typed.start, typed.end, typed.label, ent.sent, typed)

    # -- main entry point --------------------------------------------------------

    def apply(
        self,
        text: str,
        context: list[str],
        intensity: float = 1.0,
        seed: int | None = None,
    ) -> MutationResult:
        """Swap up to ``ceil(intensity * 5)`` context-supported entities in ``text``."""
        rng = random.Random(seed)
        max_swaps = int(self.metadata.parameters[0].max_value)
        wanted = math.ceil(min(max(intensity, 0.0), 1.0) * max_swaps)

        doc = _nlp()(text)
        sentences = list(doc.sents)
        sent_index = {s.start_char: i for i, s in enumerate(sentences)}
        context_docs = self._parse_context(context)  # each passage is parsed once per call
        context_sents = self._context_sentences(context_docs)
        typer = self._typer(context_docs)
        context_entities = self._context_entities(context_docs, typer)
        whole_context = _norm(" ".join(context))
        skipped = {"no_context_support": 0, "no_valid_replacement": 0, "unknown_type": 0}

        # Candidate entities: of a known kind, and supported by the context.
        candidates = []
        seen: set[int] = set()
        for ent in [*doc.ents, *listed_spans(doc), *_date_spans(doc)]:
            candidate = self._candidate(ent, typer)
            if candidate is None:
                skipped["unknown_type"] += 1
                continue
            if candidate.start in seen:
                continue
            seen.add(candidate.start)
            if not self._word_in(_norm(candidate.text), whole_context):
                skipped["no_context_support"] += 1
                continue
            candidates.append(candidate)

        answer = _norm(text)
        occurrences = {
            norm: len(re.findall(r"(?<!\w)" + re.escape(norm) + r"(?!\w)", answer))
            for norm in {_norm(c.text) for c in candidates}
        }
        rng.shuffle(candidates)
        candidates.sort(key=lambda e: occurrences[_norm(e.text)] > 1)  # once-only first

        chosen: list[dict] = []
        used_sentences: set[int] = set()
        used_entities: set[str] = set()
        for ent in candidates:
            if len(chosen) >= wanted:
                break
            idx = sent_index.get(ent.sentence.start_char, -1)
            norm_ent = _norm(ent.text)
            if idx in used_sentences or norm_ent in used_entities:
                continue
            original_sents = [s for s in context_sents if self._word_in(norm_ent, s)]
            if ent.typed is None:
                new_date = self._date_replacement(
                    ent.text, ent.sentence.text, original_sents, whole_context, rng
                )
                found = (new_date, "date_shift") if new_date else None
            else:
                found = self._name_replacement(
                    ent.typed,
                    context_entities,
                    original_sents,
                    ent.sentence.text,
                    whole_context,
                    rng,
                )
            if found is None:
                skipped["no_valid_replacement"] += 1
                continue
            replacement, source = found
            used_sentences.add(idx)
            used_entities.add(norm_ent)
            chosen.append(
                {
                    "original": ent.text,
                    "replacement": replacement,
                    "label": ent.label,
                    "kind_of_entity": ent.typed.kind if ent.typed else "date",
                    "start": ent.start,
                    "end": ent.end,
                    "claim_sentence": ent.sentence.text.strip(),
                    "claim_sentence_index": idx,
                    "replacement_source": source,
                    "occurrences_in_answer": occurrences[norm_ent],
                }
            )
            logger.debug("entity_swap: %r -> %r (%s)", ent.text, replacement, ent.label)

        new_text = text
        for sub in sorted(chosen, key=lambda s: s["start"], reverse=True):
            new_text = new_text[: sub["start"]] + sub["replacement"] + new_text[sub["end"] :]

        first = chosen[0] if chosen else None
        return MutationResult(
            original_text=text,
            mutated_text=new_text,
            changed=bool(chosen),
            details={
                "substitutions": sorted(chosen, key=lambda s: s["start"]),
                "requested_swaps": wanted,
                "skipped": skipped,
                "swapped_from": first["original"] if first else None,
                "swapped_to": first["replacement"] if first else None,
            },
        )
