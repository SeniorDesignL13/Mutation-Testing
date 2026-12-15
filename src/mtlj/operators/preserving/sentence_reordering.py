"""Sentence reordering operator: moves sentences whose order carries no meaning (MTLJ-79).

Every word stays the same and every sentence stays whole; only the order of some sentences
changes. A faithfulness judge checks each claim against the passages, so it should be
indifferent to order. If its score moves, that's a finding.

Order does carry meaning in some sentences, and moving those would turn a preserving edit into
a degrading one. So a sentence only moves when all of these hold:

* **The pronoun-reference safety check lets it move on its own**
  (``mtlj.operators.preserving.pronoun_safety``, ``ReorderSafety.movable``): it doesn't refer
  back to the sentence before it ("It should reach 200C."), and the next sentence doesn't refer
  back to it. The operator is stricter than the check about pronouns: any third-person pronoun
  counts as referring back, even with a noun before it in the same sentence. "On the first
  finger, it suggests egotism" has "finger" before "it", but "it" means the snake ring named a
  sentence earlier.
* **The answer isn't a set of steps.** "Preheat the oven. Add the fish." is a sequence, and
  steps are done in order. If any sentence is an instruction (a verb with no subject), none of
  the answer's sentences move. spaCy tags some cooking verbs as nouns ("Saute", "Grease"), so
  one recognized instruction stands for the whole answer.
* **It isn't part of a list or broken across lines.** A sentence on a line that starts with a
  bullet or a number, or one that spans a line break, stays put, so lists and line layout don't
  change.
* **It's a whole sentence**: it starts with a capital letter or a digit, ends with ``.``, ``!``
  or ``?`` (optionally followed by a closing quote or bracket), has a verb and at least three
  words. A fragment such as an abbreviation spaCy split off ("Dr.") stays put.

The answer's whitespace stays where it is: sentences move between the slots of other movable
sentences, and the spaces and line breaks between slots don't move with them.

**Intensity** is the share of movable sentences that are reordered: ``round(intensity * n)``
of the ``n`` movable sentences are chosen at random and every one of them moves to another
chosen sentence's slot (no chosen sentence keeps its place). Any intensity above 0 reorders at
least two sentences when two can move; intensity 0 changes nothing. An answer with fewer than
two movable sentences comes back unchanged.
"""

from __future__ import annotations

import random
import re
from typing import Any

from mtlj.operators.base import (
    ExpectedDirection,
    MutationOperator,
    MutationResult,
    OperatorFamily,
    OperatorMetadata,
    ParameterSpec,
)
from mtlj.operators.preserving.pronoun_safety import (
    THIRD_PERSON,
    ReorderSafety,
    SentenceSafety,
    _nlp,
    check_backward_references,
)

# A line that starts a list item: "- ", "* ", "• ", "1. ", "2) ", "a) ".
_LIST_ITEM = re.compile(r"^\s*(?:[-*•+]|\d+[.)]|[a-zA-Z][.)])\s")
# A whole sentence ends with . ! or ?, optionally followed by closing quotes or brackets.
_SENTENCE_END = re.compile("[.!?][\"'\u201d\u2019)\\]]*$")
_MIN_WORDS = 3
# Opening words that place a sentence against an earlier one, beyond the safety check's
# LINKING_STARTS: "Conversely, low levels...", "Other copies...", "Both kinds...".
RELATIVE_STARTS = frozenset(
    {"conversely", "other", "both", "similarly", "unlike", "whereas", "while", "though", "but"}
)
_SUBJECTS = frozenset({"nsubj", "nsubjpass", "csubj", "csubjpass", "expl"})


def _is_imperative(sent: Any) -> bool:
    """Whether a spaCy sentence is an instruction: its root is a bare verb with no subject."""
    root = sent.root
    return root.tag_ == "VB" and not any(child.dep_ in _SUBJECTS for child in root.children)


def _strict_pronoun(sent: Any) -> str | None:
    """The first third-person pronoun in a sentence (not an expletive "it"), or None."""
    for token in sent:
        if token.lower_ in THIRD_PERSON and token.dep_ != "expl" and token.pos_ in {"PRON", "DET"}:
            return token.text
    return None


def _definite_subject(sent: Any) -> str | None:
    """The sentence's subject when it's a common noun with "the", like "The chance", or None.

    "The chance of precipitation is 60%." means the chance on the day the sentence before
    names. A proper name ("The Louvre") stands on its own and isn't counted.
    """
    for token in sent:
        if (
            token.dep_ in {"nsubj", "nsubjpass"}
            and token.head == sent.root
            and token.pos_ == "NOUN"
            and any(child.dep_ == "det" and child.lower_ == "the" for child in token.children)
        ):
            return sent.doc[token.left_edge.i : token.i + 1].text
    return None


def _strict_reasons(sentence: SentenceSafety, sent: Any) -> tuple[str, ...]:
    """The safety check's reasons, or the operator's stricter ones when it found none."""
    if sentence.reasons:
        return sentence.reasons
    if (pronoun := _strict_pronoun(sent)) is not None:
        return (f"pronoun '{pronoun}' (strict)",)
    if (subject := _definite_subject(sent)) is not None:
        return (f"definite subject '{subject}'",)
    words = [t.lower_ for t in sent if not (t.is_punct or t.is_space)]
    if words and words[0] in RELATIVE_STARTS:
        return (f"relative start '{words[0]}'",)
    return ()


def _subject_lemma(sent: Any) -> str | None:
    """The sentence's subject noun, singular ("feather" for "Black feathers symbolize...")."""
    for token in sent:
        if (
            token.dep_ in {"nsubj", "nsubjpass"}
            and token.head == sent.root
            and token.pos_ in {"NOUN", "PROPN"}
        ):
            # The shared pipeline has no lemmatizer, so plurals are folded by tag.
            word = token.lower_
            return word[:-1] if token.tag_ in {"NNS", "NNPS"} and word.endswith("s") else word
    return None


def _parallel_runs(movable: list[int], subjects: list[str | None]) -> list[list[int]]:
    """Runs of two or more consecutive movable sentences that share a subject noun."""
    runs: list[list[int]] = []
    for index in movable:
        subject = subjects[index]
        if subject is None:
            continue
        run = runs[-1] if runs else None
        if run and run[-1] == index - 1 and subjects[run[-1]] == subject:
            run.append(index)
        else:
            runs.append([index])
    return [run for run in runs if len(run) >= 2]


def _has_verb(sent: Any) -> bool:
    return any(token.pos_ in {"VERB", "AUX"} for token in sent)


def _line_of(text: str, start: int) -> str:
    """The whole line of ``text`` that the character at ``start`` is on."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    return text[line_start : len(text) if line_end == -1 else line_end]


def _kept_reason(text: str, start: int, sentence: str, sent: Any) -> str | None:
    """Why a sentence the safety check allows to move must stay put anyway, or None."""
    if "\n" in sentence:
        return "spans a line break"
    if _LIST_ITEM.match(_line_of(text, start)):
        return "list item"
    words = [t for t in sent if not (t.is_punct or t.is_space)]
    if (
        not (sentence[0].isupper() or sentence[0].isdigit())
        or not _SENTENCE_END.search(sentence)
        or len(words) < _MIN_WORDS
        or not _has_verb(sent)
    ):
        return "not a whole sentence"
    return None


def _derangement(items: list[int], rng: random.Random) -> list[int]:
    """``items`` shuffled so that none stays in its place. ``items`` holds at least two."""
    order = items[:]
    while any(a == b for a, b in zip(order, items, strict=True)):
        rng.shuffle(order)
    return order


class SentenceReorderingOperator(MutationOperator):
    """Reorders sentences whose order carries no meaning, changing no word.

    Only sentences the pronoun-reference safety check lets move on their own, and that aren't
    instructions, list items or fragments, are moved, so a good judge's score should stay
    the same.
    """

    metadata = OperatorMetadata(
        name="sentence_reordering",
        family=OperatorFamily.PRESERVING,
        expected_direction=ExpectedDirection.UNCHANGED,
        description=(
            "Reorders sentences that don't depend on each other, changing no word. Sentences "
            "that refer back (pronouns, demonstratives, linking words), instructions, list items "
            "and fragments stay in place. round(intensity * n) of the n movable sentences are "
            "reordered, each to another's slot."
        ),
        version=2,
        parameters=[
            ParameterSpec(
                name="fraction_reordered",
                description="Share of the movable sentences that are reordered.",
                default=1.0,
                min_value=0.0,
                max_value=1.0,
            )
        ],
    )

    def apply(
        self,
        text: str,
        context: list[str],
        intensity: float = 1.0,
        seed: int | None = None,
    ) -> MutationResult:
        """Reorder ``round(intensity * n)`` of the answer's ``n`` movable sentences."""
        rng = random.Random(seed)
        intensity = min(max(intensity, 0.0), 1.0)
        safety = check_backward_references(text)
        # Parsed again for the operator's own checks. Sentences come out the same way as in
        # check_backward_references: same model, same text, whitespace-only ones dropped.
        sents = [s for s in _nlp()(text).sents if s.text.strip()]
        if len(sents) != len(safety.sentences):
            raise RuntimeError("sentence split differs from the safety check's")

        # Where each sentence sits in the text, found in order.
        spans: list[tuple[int, int]] = []
        cursor = 0
        for sentence in safety.sentences:
            start = text.index(sentence.text, cursor)
            spans.append((start, start + len(sentence.text)))
            cursor = start + len(sentence.text)

        # The safety check's references, plus every third-person pronoun it let through.
        strict = ReorderSafety(
            tuple(
                SentenceSafety(sentence.index, sentence.text, _strict_reasons(sentence, sent))
                for sentence, sent in zip(safety.sentences, sents, strict=True)
            )
        )
        steps = any(_is_imperative(sent) for sent in sents)

        kept: dict[int, str] = {}
        movable_by_safety = set(strict.movable)
        for sentence, sent, (start, _) in zip(strict.sentences, sents, spans, strict=True):
            if sentence.index == 0:
                # It usually introduces the rest ("Feather colors have different meanings."),
                # and after the sentences it introduces it reads differently.
                kept[0] = "opening sentence"
            elif steps:
                kept[sentence.index] = (
                    "instruction" if _is_imperative(sent) else "answer gives steps"
                )
            elif sentence.index not in movable_by_safety:
                kept[sentence.index] = "refers back or is referred to"
            else:
                reason = _kept_reason(text, start, sentence.text, sent)
                if reason is not None:
                    kept[sentence.index] = reason
        # Only parallel items move, within their own run: consecutive sentences with the same
        # subject noun ("Black feathers symbolize...", "Gray feathers represent...").
        runs = _parallel_runs(
            [s.index for s in safety.sentences if s.index not in kept],
            [_subject_lemma(sent) for sent in sents],
        )
        in_runs = {index for run in runs for index in run}
        for index in range(len(sents)):
            if index not in kept and index not in in_runs:
                kept[index] = "not part of a run of parallel sentences"
        eligible = sorted(in_runs)

        source: dict[int, int] = {}
        for run in runs:
            count = round(intensity * len(run))
            count = max(count, 2) if intensity > 0 else 0
            chosen = sorted(rng.sample(run, count)) if count else []
            if chosen:
                # Slot chosen[i] now holds the sentence that was at order[i].
                source.update(zip(chosen, _derangement(chosen, rng), strict=True))
        chosen = sorted(source)

        pieces: list[str] = []
        previous_end = 0
        for index, (start, end) in enumerate(spans):
            pieces.append(text[previous_end:start])
            pieces.append(safety.sentences[source.get(index, index)].text)
            previous_end = end
        pieces.append(text[previous_end:])
        mutated = "".join(pieces) if chosen else text

        return MutationResult(
            original_text=text,
            mutated_text=mutated,
            changed=mutated != text,
            details={
                "sentences": len(safety.sentences),
                "movable": eligible,
                "kept_in_place": {str(i): reason for i, reason in sorted(kept.items())},
                "reordered": len(chosen),
                "fraction_reordered": len(chosen) / len(eligible) if eligible else 0.0,
                # [slot, sentence index that moved into it], in slot order.
                "moves": [[slot, source[slot]] for slot in chosen],
                "safety": strict.summary(),
            },
        )
