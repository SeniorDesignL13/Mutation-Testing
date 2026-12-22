"""Tests for the sentence reordering operator (MTLJ-79)."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from mtlj.data.ragtruth import load_corpus_v1
from mtlj.operators.base import ExpectedDirection, OperatorFamily
from mtlj.operators.preserving.pronoun_safety import check_backward_references
from mtlj.operators.preserving.sentence_reordering import SentenceReorderingOperator
from mtlj.operators.registry import get_operator

# An opening sentence, then six parallel items that share the subject "feathers".
FEATHERS = (
    "Feather colors carry different meanings. Black feathers symbolize mystical wisdom. "
    "Gray feathers represent peace and neutrality. Brown feathers symbolize stability. "
    "Pink feathers attract love. White feathers symbolize hope and purity. "
    "Red feathers symbolize courage and vitality."
)


def sentences(text: str) -> list[str]:
    return [s.text for s in check_backward_references(text).sentences]


def apply(text: str, intensity: float = 1.0, seed: int = 0):
    return SentenceReorderingOperator().apply(text, [], intensity=intensity, seed=seed)


@pytest.fixture(scope="module")
def corpus() -> dict:
    return {record.record_id: record for record in load_corpus_v1().records}


def test_metadata_is_preserving_unchanged_and_registered() -> None:
    meta = SentenceReorderingOperator.metadata
    assert meta.family is OperatorFamily.PRESERVING
    assert meta.expected_direction is ExpectedDirection.UNCHANGED
    assert meta.version == 2
    assert isinstance(get_operator("sentence_reordering"), SentenceReorderingOperator)


# ---------------------------------------------------------------- claims are preserved


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("intensity", [0.2, 0.5, 1.0])
def test_every_sentence_is_kept_whole_and_only_the_order_changes(intensity, seed) -> None:
    result = apply(FEATHERS, intensity, seed)

    assert result.changed
    assert Counter(sentences(result.mutated_text)) == Counter(sentences(FEATHERS))
    assert sorted(result.mutated_text.split()) == sorted(FEATHERS.split())


def test_corpus_mutants_keep_every_sentence_and_word(corpus) -> None:
    op = SentenceReorderingOperator()
    for record in list(corpus.values())[:150]:
        result = op.apply(record.answer, [], intensity=1.0, seed=11)
        before = check_backward_references(record.answer).sentences
        after = check_backward_references(result.mutated_text).sentences
        assert Counter(s.text for s in after) == Counter(s.text for s in before)
        assert sorted(result.mutated_text.split()) == sorted(record.answer.split())
        assert len(result.mutated_text) == len(record.answer)


def test_whitespace_between_sentences_stays_where_it_is() -> None:
    text = (
        "Ribbons come in many colors.  Pink ribbons support breast cancer awareness.\n\n"
        "Red ribbons support HIV awareness. Gold ribbons support childhood cancer awareness."
    )

    def skeleton(value: str) -> str:
        for sentence in sorted(sentences(text), key=len, reverse=True):
            value = value.replace(sentence, "S")
        return value

    result = apply(text)

    assert result.changed
    assert skeleton(result.mutated_text) == skeleton(text) == "S  S\n\nS S"


# ---------------------------------------------------------------- what moves and what stays


def test_only_parallel_items_move_and_the_opening_sentence_stays_first() -> None:
    for seed in range(10):
        result = apply(FEATHERS, seed=seed)
        assert sentences(result.mutated_text)[0] == "Feather colors carry different meanings."
        assert result.details["kept_in_place"] == {"0": "opening sentence"}
        assert result.details["movable"] == [1, 2, 3, 4, 5, 6]


def test_sentences_with_different_subjects_stay_in_place() -> None:
    text = (
        "France is in Western Europe. Paris is the capital of France. "
        "The Louvre holds the Mona Lisa. Lyon is known for good food."
    )

    result = apply(text)

    assert not result.changed
    assert result.details["kept_in_place"]["2"] == "not part of a run of parallel sentences"


def test_an_introduction_stays_ahead_of_its_list(corpus) -> None:
    # From the review: the opening sentence ended up after the list it introduces.
    record = corpus["ragtruth_14250"]

    result = SentenceReorderingOperator().apply(record.answer, [], intensity=1.0, seed=0)

    assert result.changed
    assert result.mutated_text.startswith("Feather colors have different meanings.")


def test_a_sentence_that_needs_the_one_before_stays_with_it(corpus) -> None:
    # From the review: "The chance of precipitation is 60%." lost which day it was for.
    record = corpus["ragtruth_12714"]

    result = SentenceReorderingOperator().apply(record.answer, [], intensity=1.0, seed=0)

    assert not result.changed


@pytest.mark.parametrize(
    "sentence",
    [
        "It should reach 200C.",  # the safety check
        "On the first finger, it suggests egotism.",  # stricter pronoun rule
        "The chance of rain is 60%.",  # definite subject
        "Conversely, low levels exclude heart failure.",  # relative start
        "Other copies are filed at the office.",  # relative start
    ],
)
def test_a_sentence_that_points_back_holds_itself_and_its_antecedent(sentence) -> None:
    text = (
        "Rings have many meanings. Silver rings mean purity. Gold rings mean wealth. "
        f"{sentence} Copper rings mean healing."
    )

    result = apply(text)

    reason = "refers back or is referred to"
    assert result.details["kept_in_place"]["3"] == reason
    assert result.details["kept_in_place"]["2"] == reason  # the sentence it points back to
    assert sentences(result.mutated_text)[2:4] == sentences(text)[2:4]


def test_an_answer_with_instructions_is_left_alone() -> None:
    text = (
        "The dish takes an hour. Preheat the oven to 200C. Season the fish with salt. "
        "The fish is ready when it flakes."
    )

    result = apply(text)

    assert not result.changed
    assert result.details["kept_in_place"]["1"] == "instruction"
    assert result.details["kept_in_place"]["2"] == "answer gives steps"


def test_list_items_stay_in_place() -> None:
    text = (
        "Ribbons come in many colors.\n"
        "- Pink ribbons support breast cancer awareness.\n"
        "- Red ribbons support HIV awareness."
    )

    result = apply(text)

    assert not result.changed
    assert result.details["kept_in_place"]["1"] == "list item"


def test_a_sentence_without_end_punctuation_stays_last() -> None:
    text = (
        "Ribbons come in many colors. Pink ribbons support breast cancer awareness. "
        "Red ribbons support HIV awareness. Gold ribbons support childhood cancer awareness"
    )

    result = apply(text)

    assert result.details["kept_in_place"]["3"] == "not a whole sentence"
    assert result.mutated_text.endswith("Gold ribbons support childhood cancer awareness")


# ---------------------------------------------------------------- intensity and seeds


def test_intensity_is_the_share_of_movable_sentences_reordered() -> None:
    full = apply(FEATHERS, 1.0)
    half = apply(FEATHERS, 0.5)

    assert (full.details["reordered"], full.details["fraction_reordered"]) == (6, 1.0)
    assert (half.details["reordered"], half.details["fraction_reordered"]) == (3, 0.5)


def test_every_chosen_sentence_moves() -> None:
    for seed in range(10):
        result = apply(FEATHERS, 1.0, seed)
        assert all(slot != source for slot, source in result.details["moves"])


def test_a_low_intensity_still_reorders_a_pair() -> None:
    result = apply(FEATHERS, 0.01)

    assert result.changed
    assert result.details["reordered"] == 2


def test_intensity_zero_changes_nothing() -> None:
    result = apply(FEATHERS, 0.0)

    assert not result.changed
    assert result.mutated_text == FEATHERS
    assert result.details["moves"] == []


def test_same_seed_is_reproducible_and_seeds_differ() -> None:
    op = SentenceReorderingOperator()
    first = op.apply(FEATHERS, [], seed=3).mutated_text

    assert op.apply(FEATHERS, [], seed=3).mutated_text == first
    assert len({op.apply(FEATHERS, [], seed=s).mutated_text for s in range(8)}) > 1


def test_details_are_json_ready() -> None:
    details = apply(FEATHERS).details

    assert json.loads(json.dumps(details)) == details
