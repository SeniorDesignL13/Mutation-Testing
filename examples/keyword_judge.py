"""An example judge adapter: a toy faithfulness judge with no LLM behind it.

It calls a sentence of the answer "supported" when every content word in it appears somewhere in
the passages, and scores the share of supported sentences. It's far too crude to rely on, but it
is free, instant and needs no API key, so it's a quick way to try mtlj, and a template for
wrapping your own judge (see docs/adapters.md):

    uv run mtlj audit run --dataset gold --limit 3 --judge examples.keyword_judge:make_judge

An audit shows its blind spots: it catches swapped names and numbers, since the new word isn't
in the passages, but it also marks down harmless padding ("It is worth noting that..."), which a
good judge shouldn't.
"""

from __future__ import annotations

import re

from mtlj.judges.base import Context, Judge, RawScore, VerdictCounts

_WORD = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
# Words too common to say anything about support.
_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "his",
        "i",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "she",
        "so",
        "that",
        "the",
        "their",
        "them",
        "they",
        "this",
        "to",
        "was",
        "we",
        "were",
        "which",
        "who",
        "with",
        "you",
    ]
)


def _content_words(text: str) -> set[str]:
    return {word for word in _WORD.findall(text.lower()) if word not in _STOPWORDS}


class KeywordOverlapJudge(Judge):
    """Scores the share of the answer's sentences whose content words all appear in a passage."""

    # What mtlj records about the judge, and keys its response cache on.
    name = "keyword-overlap"
    model = "none"
    version = "1.0.0"
    # The scale score_raw returns on; mtlj normalizes it to 0-1, higher = better.
    score_range = (0.0, 1.0)
    higher_is_better = True
    # It's local and instant: no rate limit, and as many calls at once as the runner likes.
    default_rate_limit = None
    default_max_concurrency = 8

    def score_raw(self, input: str, output: str, context: Context) -> RawScore:
        """Score ``output`` against the passages in ``context``; ``input`` isn't used."""
        known: set[str] = set()
        for passage in context.get("passages", []):
            known |= _content_words(passage["text"])
        sentences = [s for s in _SENTENCE_END.split(output.strip()) if _content_words(s)]
        if not sentences:
            # A judge raises when it can't score: mtlj records the error and goes on.
            raise ValueError("the answer has no sentences to check")
        supported = sum(1 for s in sentences if _content_words(s) <= known)
        unsupported = len(sentences) - supported
        # Returning the per-sentence verdicts (not just the score) lets mtlj report them.
        return RawScore(
            supported / len(sentences),
            verdict_counts=VerdictCounts(yes=supported, borderline=0, no=unsupported),
            n_claims=len(sentences),
        )


def make_judge(model: str | None) -> Judge:
    """What ``--judge examples.keyword_judge:make_judge`` calls, with ``--model`` (unused here)."""
    return KeywordOverlapJudge()
