"""Tests for the entity swap operator, with fixtures for PERSON, ORG, GPE and DATE."""

import re

import pytest

from mtlj.data.ragtruth import load_corpus_v1
from mtlj.operators.base import ExpectedDirection, OperatorFamily
from mtlj.operators.degrading.entity_swap import MONTHS, EntitySwapOperator
from mtlj.operators.degrading.entity_types import CITIES, COUNTRIES, ORGANISATIONS, STATES

# (label, answer, context, original entity, replacements that the context offers)
FIXTURES = [
    (
        "PERSON",
        "Albert Einstein developed the theory of relativity.",
        ["Albert Einstein developed the theory of relativity. Isaac Newton described gravity."],
        "Albert Einstein",
        {"Isaac Newton"},
    ),
    (
        "ORG",
        "Microsoft released the report.",
        ["Microsoft released the report. Google and Amazon published separate reports."],
        "Microsoft",
        {"Google", "Amazon"},
    ),
    (
        "GPE",
        "The conference was held in Paris.",
        ["The conference took place in Paris. The previous meeting was in Berlin."],
        "Paris",
        {"Berlin"},
    ),
]
DATE_ANSWER = "The bridge opened on March 5, 1932."
DATE_CONTEXT = ["The Sydney Harbour Bridge opened on March 5, 1932. Construction began in 1923."]

MULTI_ANSWER = (
    "Alice Johnson lives in Seattle. She works for Microsoft. The firm was founded in 1975."
)
MULTI_CONTEXT = [
    "Alice Johnson lives in Seattle, near Portland. Bob Lee also works for Microsoft, "
    "a rival of Apple. Microsoft was founded in 1975."
]


def test_metadata_is_degrading_decrease() -> None:
    meta = EntitySwapOperator.metadata
    assert meta.family is OperatorFamily.DEGRADING
    assert meta.expected_direction is ExpectedDirection.DECREASE


@pytest.mark.parametrize(("label", "answer", "context", "original", "offered"), FIXTURES)
def test_swaps_each_entity_type(label, answer, context, original, offered) -> None:
    result = EntitySwapOperator().apply(answer, context, intensity=0.2, seed=1)
    assert result.changed
    sub = result.details["substitutions"][0]
    assert sub["label"] == label
    assert sub["original"] == original
    assert sub["replacement"] in offered
    assert sub["replacement_source"] == "context"
    assert original not in result.mutated_text
    assert sub["replacement"] in result.mutated_text


def test_swaps_a_date_and_keeps_its_format() -> None:
    result = EntitySwapOperator().apply(DATE_ANSWER, DATE_CONTEXT, intensity=0.2, seed=1)
    sub = result.details["substitutions"][0]
    assert sub["label"] == "DATE"
    assert re.fullmatch(r"[A-Z][a-z]+ \d{1,2}, \d{4}", sub["replacement"])
    assert sub["replacement"] != "March 5, 1932"
    # The new year must not be a year the context mentions.
    assert "1923" not in sub["replacement"]
    assert result.mutated_text.startswith("The bridge opened on ")


def test_ignores_entities_the_context_does_not_support() -> None:
    result = EntitySwapOperator().apply(
        "The conference was held in Paris.", ["The meeting took place in Berlin."], seed=1
    )
    assert not result.changed
    assert result.mutated_text == "The conference was held in Paris."
    assert result.details["skipped"]["no_context_support"] >= 1


def test_no_context_means_no_change() -> None:
    result = EntitySwapOperator().apply("The conference was held in Paris.", [], seed=1)
    assert not result.changed


def test_replacement_is_never_supported_by_the_original_sentence() -> None:
    context = ["Paris is the capital of France. Berlin is in Germany."]
    for seed in range(30):
        result = EntitySwapOperator().apply("The trip ended in Paris.", context, seed=seed)
        assert result.details["substitutions"][0]["replacement"] != "France"


def test_changes_only_one_occurrence() -> None:
    answer = "Paris is large. Paris is also old."
    context = ["Paris is a large old city. Berlin is also large."]
    result = EntitySwapOperator().apply(answer, context, intensity=0.2, seed=1)
    assert result.changed
    assert result.mutated_text.count("Paris") == 1


def test_provenance_points_at_the_changed_span() -> None:
    result = EntitySwapOperator().apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=1.0, seed=3)
    assert result.details["substitutions"]
    for sub in result.details["substitutions"]:
        assert MULTI_ANSWER[sub["start"] : sub["end"]] == sub["original"]
        assert sub["original"] in sub["claim_sentence"]
        assert sub["claim_sentence"] in MULTI_ANSWER
        assert sub["replacement_source"] in {"context", "list", "date_shift"}


def test_intensity_controls_number_of_substitutions() -> None:
    op = EntitySwapOperator()
    counts = [
        len(op.apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=i, seed=5).details["substitutions"])
        for i in (0.2, 0.4, 1.0)
    ]
    assert counts[0] == 1
    assert counts == sorted(counts)
    assert counts[-1] >= 2


def test_each_claim_is_changed_at_most_once() -> None:
    result = EntitySwapOperator().apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=1.0, seed=9)
    sentences = [s["claim_sentence_index"] for s in result.details["substitutions"]]
    assert len(sentences) == len(set(sentences))


def test_zero_intensity_changes_nothing() -> None:
    result = EntitySwapOperator().apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=0.0, seed=1)
    assert not result.changed
    assert result.mutated_text == MULTI_ANSWER


def test_same_seed_is_reproducible() -> None:
    op = EntitySwapOperator()
    a = op.apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=1.0, seed=11)
    b = op.apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=1.0, seed=11)
    assert a.mutated_text == b.mutated_text
    assert a.details == b.details


def test_entity_ending_in_punctuation_still_matches_the_context() -> None:
    """ "U.S." has no word character after the final dot, which a plain \\b would miss."""
    result = EntitySwapOperator().apply(
        "The company is based in the U.S.",
        ["The company is based in the U.S. and sells in Canada."],
        seed=1,
    )
    assert result.changed
    # "the" goes too, or the answer would say "in the Canada".
    assert result.details["substitutions"][0]["original"] == "the U.S."
    assert "the U.S." not in result.mutated_text
    assert result.details["skipped"]["no_context_support"] == 0


@pytest.mark.parametrize("seed", range(4))
def test_a_repeated_entity_is_swapped_in_one_claim_only_even_at_full_intensity(seed) -> None:
    result = EntitySwapOperator().apply(
        "Paris is large. Paris is also old.",
        ["Paris is a large old city. Berlin is also large."],
        intensity=1.0,
        seed=seed,
    )
    assert len(result.details["substitutions"]) == 1
    assert result.mutated_text.count("Paris") == 1


def test_context_is_parsed_once_however_many_swaps_are_tried(monkeypatch) -> None:
    from mtlj.operators.degrading import entity_swap

    real = entity_swap._nlp()
    calls: list[str] = []

    def counting(text):
        calls.append(text)
        return real(text)

    monkeypatch.setattr(entity_swap, "_nlp", lambda: counting)
    parses = {}
    for intensity in (0.2, 1.0):
        calls.clear()
        EntitySwapOperator().apply(MULTI_ANSWER, MULTI_CONTEXT, intensity=intensity, seed=1)
        parses[intensity] = len(calls)
    assert parses[0.2] == parses[1.0] == 1 + len(MULTI_CONTEXT)  # the answer + each passage


# --------------------------------------------------
# only real names, only same-type replacements
# --------------------------------------------------


def swaps(answer: str, context: str | None = None, seed: int = 1) -> list[dict]:
    """The substitutions at full intensity, with the answer as its own context by default."""
    result = EntitySwapOperator().apply(answer, [context or answer], intensity=1.0, seed=seed)
    return result.details["substitutions"]


@pytest.mark.parametrize(
    "answer",
    [
        "Pat the salmon dry with paper towels.",
        "Bake for 10 minutes.",
        "Cook the rice for 20 minutes.",
        "Right-click the printer and click Delete.",
        "Preheat the oven to 350 degrees Fahrenheit.",
        "Mix in the Worcestershire sauce.",
        "Open the Control Panel and choose Settings.",
        "DNA stands for Deoxyribonucleic Acid.",
        "Calcium boils at 1484°C.",
        "The kingdom began around 1200 BC.",
        "For Excel 2003, go to the Insert menu.",
        "The cast included June Whitfield.",
        "Connect the Ford Ranger to a charger.",
        "Serve the Boston cream pie cold.",
        "Apple cider vinegar can be used on the skin.",
        "The interview with Paris Hilton went well.",
    ],
)
def test_words_that_are_not_swappable_names_are_left_alone(answer) -> None:
    for seed in range(3):
        assert swaps(answer, seed=seed) == []


@pytest.mark.parametrize(
    ("answer", "original", "same_kind"),
    [
        ("The law was passed in Ohio.", "Ohio", STATES),
        ("The dish comes from Portugal.", "Portugal", COUNTRIES),
        ("The museum is in the United States.", "the United States", COUNTRIES),
        ("They moved to Austin, Texas last year.", "Austin", CITIES["Texas"]),
        ("The form is sent to the IRS every year.", "IRS", ORGANISATIONS["agency"]),
        ("The phone was made by Samsung.", "Samsung", ORGANISATIONS["electronics"]),
    ],
)
def test_a_list_replacement_is_the_same_kind_of_thing(answer, original, same_kind) -> None:
    for seed in range(5):
        [sub] = swaps(answer, seed=seed)
        assert (sub["original"], sub["replacement_source"]) == (original, "list")
        assert sub["replacement"] in same_kind


def test_a_region_is_not_swapped_away_from_its_city() -> None:
    """ "Austin, Ohio" would contradict itself rather than the source."""
    for seed in range(10):
        assert [s["original"] for s in swaps("They live in Austin, Texas now.", seed=seed)] == [
            "Austin"
        ]


def test_countries_in_a_list_are_not_read_as_cities() -> None:
    answer = "It is sold in the United Kingdom, Australia, and New Zealand."
    for seed in range(10):
        [sub] = swaps(answer, seed=seed)
        assert sub["replacement"] in COUNTRIES


def test_a_person_is_replaced_by_somebody_else_of_the_same_gender() -> None:
    context = "Donald Trump spoke first. Donald J. Trump then met Alice Johnson and Peter Marsh."
    for seed in range(5):
        [sub] = swaps("Donald Trump spoke first.", context, seed=seed)
        assert sub["replacement"] == "Peter Marsh"


def test_a_surname_alone_counts_when_the_context_names_the_person() -> None:
    context = "Albert Einstein was born in Ulm. Einstein published the paper."
    [sub] = swaps("Einstein published the paper.", context)
    assert (sub["original"], sub["label"]) == ("Einstein", "PERSON")


def test_a_new_year_keeps_the_order_of_the_years_in_its_sentence() -> None:
    answer = "He was president from 1948 to 1956."
    for seed in range(30):
        result = EntitySwapOperator().apply(answer, [answer], intensity=0.2, seed=seed)
        if result.changed:
            first, last = (int(y) for y in re.findall(r"\d{4}", result.mutated_text))
            assert first < last


def test_a_new_year_is_not_in_the_future_and_stays_in_its_decade() -> None:
    for seed in range(20):
        [sub] = swaps("The limit changed in 2023.", seed=seed)
        assert int(sub["replacement"]) <= 2025
        [sub] = swaps("In the 1950s he directed, starting in 1954.", seed=seed)[:1]
        assert all(y.startswith("195") for y in re.findall(r"\d{4}", sub["replacement"]))


def test_a_new_month_has_the_day() -> None:
    for seed in range(20):
        [sub] = swaps("The latest sunset is on December 31.", seed=seed)
        month = sub["replacement"].split()[0]
        assert month in MONTHS
        assert month not in {"February", "April", "June", "September", "November"}


def test_the_pilots_invalid_gold_set_swaps_are_gone() -> None:
    """docs/pilot-audits.md, Anomaly 1: each of these was swapped by version 1."""
    bad = {
        "ragtruth_11868": {"LCD"},
        "ragtruth_12018": {"Deoxyribonucleic"},
        "ragtruth_13122": {"Pat"},
        "ragtruth_13560": {"Worcestershire"},
        "ragtruth_14922": {"uTorrent"},
        "ragtruth_17472": {"Folder Tasks", "Windows"},
        "ragtruth_17592": {"Bilbo", "Hobbit", "Smaug"},
    }
    records = {r.record_id: r for r in load_corpus_v1().records}
    for record_id, words in bad.items():
        record = records[record_id]
        for seed in range(3):
            result = EntitySwapOperator().apply(
                record.answer, [p.text for p in record.context], intensity=1.0, seed=seed
            )
            assert not words & {s["original"] for s in result.details["substitutions"]}
