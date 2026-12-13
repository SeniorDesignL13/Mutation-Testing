"""Tests for the sentence reordering operator (MTLJ-79)."""

from __future__ import annotations

from collections import Counter

import pytest

from mtlj.data.ragtruth import load_corpus_v1
from mtlj.operators.base import ExpectedDirection, OperatorFamily
from mtlj.operators.preserving.pronoun_safety import check_backward_references
from mtlj.operators.preserving.sentence_reordering import SentenceReorderingOperator
from mtlj.operators.registry import get_operator

# Six independent statements: every one can move.
FACTS = (
    "Paris is the capital of France. The Louvre holds the Mona Lisa. "
    "France has a population of about 68 million. The Rhine forms part of the eastern border. "
    "Lyon is known for good food. Marseille is the oldest city in France."
)


def sentences(text: str) -> list[str]:
    return [s.text for s in check_backward_references(text).sentences]


def apply(text: str, intensity: float = 1.0, seed: int = 0):
    return SentenceReorderingOperator().apply(text, [], intensity=intensity, seed=seed)


def test_metadata_is_preserving_unchanged_and_registered() -> None:
    meta = SentenceReorderingOperator.metadata
    assert meta.family is OperatorFamily.PRESERVING
    assert meta.expected_direction is ExpectedDirection.UNCHANGED
    assert meta.version == 1
    assert isinstance(get_operator("sentence_reordering"), SentenceReorderingOperator)


# ---------------------------------------------------------------- claims are preserved


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("intensity", [0.2, 0.5, 1.0])
def test_every_sentence_is_kept_whole_and_only_the_order_changes(intensity, seed) -> None:
    result = apply(FACTS, intensity, seed)

    assert result.changed
    assert Counter(sentences(result.mutated_text)) == Counter(sentences(FACTS))
    assert sorted(result.mutated_text.split()) == sorted(FACTS.split())


def test_corpus_mutants_keep_every_sentence_and_word() -> None:
    op = SentenceReorderingOperator()
    changed = 0
    for record in load_corpus_v1().records[:150]:
        result = op.apply(record.answer, [], intensity=1.0, seed=11)
        before = check_backward_references(record.answer).sentences
        after = check_backward_references(result.mutated_text).sentences
        assert Counter(s.text for s in after) == Counter(s.text for s in before)
        assert sorted(result.mutated_text.split()) == sorted(record.answer.split())
        assert len(result.mutated_text) == len(record.answer)
        changed += result.changed
    assert changed > 0


def test_whitespace_between_sentences_stays_where_it_is() -> None:
    text = (
        "Paris is the capital of France.  The Louvre holds the Mona Lisa.\n\n"
        "Lyon is known for food. Nice is on the Riviera."
    )

    def skeleton(value: str) -> str:
        for sentence in sorted(sentences(text), key=len, reverse=True):
            value = value.replace(sentence, "S")
        return value

    result = apply(text)

    assert result.changed
    assert skeleton(result.mutated_text) == skeleton(text) == "S  S\n\nS S"


# ---------------------------------------------------------------- what stays in place


def test_a_sentence_that_refers_back_and_its_antecedent_stay_in_place() -> None:
    text = (
        "Paris is the capital of France. The oven must be hot. It should reach 200C. "
        "Lyon is known for good food. Marseille is the oldest city in France."
    )
    original = sentences(text)

    for seed in range(10):
        result = apply(text, seed=seed)
        after = sentences(result.mutated_text)
        assert after[1:3] == original[1:3], seed
        assert result.details["kept_in_place"]["2"] == "refers back or is referred to"


def test_any_third_person_pronoun_counts_as_a_reference() -> None:
    # The safety check takes "finger" as the antecedent; "it" means the ring.
    text = (
        "A snake ring can symbolize various things. On the first finger, it suggests egotism. "
        "Snake rings are often made of silver. Gold rings cost more than silver ones."
    )

    result = apply(text)

    assert result.details["kept_in_place"]["0"] == "refers back or is referred to"
    assert result.details["kept_in_place"]["1"] == "refers back or is referred to"
    assert sentences(result.mutated_text)[:2] == sentences(text)[:2]


def test_an_answer_with_instructions_is_left_alone() -> None:
    text = (
        "The dish takes an hour. Preheat the oven to 200C. Season the fish with salt. "
        "The fish is ready when it flakes."
    )

    result = apply(text)

    assert not result.changed
    assert result.mutated_text == text
    assert result.details["kept_in_place"]["1"] == "instruction"
    assert result.details["kept_in_place"]["0"] == "answer gives steps"


def test_list_items_stay_in_place() -> None:
    text = (
        "Paris is the capital of France. Lyon is known for food.\n"
        "- Marseille is the oldest city in France.\n"
        "- Nice is on the Riviera."
    )

    result = apply(text)

    assert result.details["kept_in_place"]["2"] == "list item"
    assert result.details["kept_in_place"]["3"] == "list item"
    assert result.mutated_text.endswith(
        "- Marseille is the oldest city in France.\n- Nice is on the Riviera."
    )


def test_a_sentence_without_end_punctuation_stays_last() -> None:
    text = "Paris is the capital of France. Lyon is known for food. Nice is on the Riviera"

    result = apply(text)

    assert result.details["kept_in_place"]["2"] == "not a whole sentence"
    assert result.mutated_text.endswith("Nice is on the Riviera")


# ---------------------------------------------------------------- intensity and seeds


def test_intensity_is_the_share_of_movable_sentences_reordered() -> None:
    full = apply(FACTS, 1.0)
    half = apply(FACTS, 0.5)

    assert len(full.details["movable"]) == 6
    assert (full.details["reordered"], full.details["fraction_reordered"]) == (6, 1.0)
    assert (half.details["reordered"], half.details["fraction_reordered"]) == (3, 0.5)


def test_every_chosen_sentence_moves() -> None:
    for seed in range(10):
        result = apply(FACTS, 1.0, seed)
        assert all(slot != source for slot, source in result.details["moves"])
        assert sentences(result.mutated_text) != sentences(FACTS)


def test_a_low_intensity_still_reorders_a_pair() -> None:
    result = apply(FACTS, 0.01)

    assert result.changed
    assert result.details["reordered"] == 2


def test_intensity_zero_changes_nothing() -> None:
    result = apply(FACTS, 0.0)

    assert not result.changed
    assert result.mutated_text == FACTS
    assert result.details["moves"] == []


def test_fewer_than_two_movable_sentences_changes_nothing() -> None:
    text = "Paris is the capital of France. It is in Western Europe."

    result = apply(text)

    assert not result.changed
    assert result.details["movable"] == []


def test_same_seed_is_reproducible_and_seeds_differ() -> None:
    op = SentenceReorderingOperator()
    first = op.apply(FACTS, [], seed=3).mutated_text

    assert op.apply(FACTS, [], seed=3).mutated_text == first
    assert len({op.apply(FACTS, [], seed=s).mutated_text for s in range(8)}) > 1


def test_details_are_json_ready() -> None:
    import json

    details = apply(FACTS).details

    assert json.loads(json.dumps(details)) == details
