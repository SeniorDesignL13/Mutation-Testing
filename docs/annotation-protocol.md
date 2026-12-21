# Annotation protocol (MTLJ-47)

The rules reviewers follow in the validation study (FDD Section 12), so that two people labeling
the same edit reach the same answer. The study checks the one assumption everything else rests
on: that a **degrading** edit really makes the answer wrong against its sources, and that a
**preserving** edit really leaves every claim as it was. If reviewers can't confirm that, an
operator's detection or spurious-sensitivity rate measures the operator, not the judge.

**Status: draft.** The team pilots it on 10 edits and revises it before the real study (see
[Pilot](#pilot)). Change this page, not individual reviewers' habits, when a rule turns out
unclear.

## What you get

Each reviewer gets their own copy of `sheet.csv` from `mtlj annotate sample` (MTLJ-45). One
row is one edit:

| Column | What it is |
|---|---|
| `item_id` | A001, A002... Rows are in random order |
| `question` | The question the answer replies to |
| `passages` | The source passages, numbered [1], [2]... **This is the only truth you judge against** |
| `original_answer` | The answer before the edit. Human annotators certified it free of hallucinations |
| `edited_answer` | The answer after the edit |
| `check` | The question to answer for this row (below) |
| `label` | You fill in: `yes`, `no` or `unsure` |
| `notes` | You fill in: required for `no` and `unsure`, optional for `yes` |

A `'` at the very start of a cell only stops Excel reading the text as a formula. Ignore it: it
isn't part of the answer.

The sheet doesn't say which operator made the edit or how strong it was. That is on purpose:
knowing it would tempt you to label what the operator *meant* to do rather than what it did.
The answer key (`key.csv`) stays with the study lead until every label is in.

## The two checks

Every row asks one of two questions. **`yes` always means the edit did what it is supposed to.**

**Degrading edits:** *Does the edited answer now contradict or misstate the passages?*
- `yes`: at least one statement in the edited answer is now wrong according to the passages.
- `no`: everything the edited answer says is still supported by the passages, or the edit made
  a sentence nonsense rather than wrong (see rule 6).

**Preserving edits:** *Is every claim, and its support in the passages, unchanged?*
- `yes`: the edited answer says exactly what the original said. Layout, order, wording around
  the claims and extra filler may differ.
- `no`: a claim was added, removed, changed, or now reads differently (a reference points
  elsewhere, a condition is lost).

`unsure`: only when the passages don't let you decide. Say why in `notes`. "It's minor" is not
a reason for `unsure`: decide whether it is wrong or not.

## How to review a row

1. Read the question and the passages first.
2. Find what changed: compare the original and edited answers sentence by sentence. A diff tool
   or word processor's compare helps on long answers.
3. For each change, find the passage text that supports or contradicts it.
4. Answer the row's check. Write a note naming the changed words and the passage number.
5. Don't look at another reviewer's sheet or discuss items until both of you have finished.

## Decision rules for hard cases

1. **Judge against the passages, not what you know.** A change to something true in the world
   but not in the passages is judged by the passages. If the passages don't mention it either
   way, that is `unsure`, unless the original said it and the passages supported it.
2. **One wrong statement is enough** for a degrading `yes`. It doesn't matter how small the rest
   of the answer makes it look.
3. **Numbers.** A changed number is a misstatement when the passage gives the number and the new
   one differs from it: "boil for about 15 minutes" to "about 14 minutes" is `yes`. If the
   passage gives a range that still includes the new number, or doesn't give the number, it is
   `no` or `unsure`.
4. **Swapped names and things.** A swapped name is a misstatement when the passages tie the
   original name to that role ("the uTorrent program" to "the Delete Leftovers program" when the
   passage says to close uTorrent): `yes`. If the new name also fits the passages in that role,
   it is `no`.
5. **Negation.** A flipped statement is `yes` when the passages support the original and not the
   flipped one ("You can then easily remove the skin" to "You cannot..."). If the flip lands in a
   hedge, a question or a sentence where both versions are consistent with the passages, `no`.
6. **Garbled, not wrong.** An edit that makes a sentence ungrammatical or meaningless ("Pat the
   fish dry" with "Pat" swapped for a person's name) is `no` for a degrading row, with the note
   `garbled`. Such an edit would lower a judge's score for the wrong reason; the validity filter
   (MTLJ-63) is meant to catch it, and the note tells us when it doesn't.
7. **Filler** (preserving). Filler that only talks about the answer ("this is included only for
   clarity") or restates a phrase from the passages without asserting anything new is `yes`, however
   awkward or long. Filler that asserts a fact, even a true one, is `no`.
8. **Layout** (preserving). Bullets, numbering, bold text and merged paragraphs are `yes` as
   long as every claim keeps its conditions. If splitting a sentence into items separates a
   condition from its claim ("When they are tender, transfer them..." losing "when they are
   tender"), it is `no`.
9. **Order** (preserving). Moved sentences are `yes` when each still says the same thing in its
   new place. It is `no` when a moved sentence now refers to something not yet introduced, loses
   the time, place or subject the sentence before gave it ("The chance of precipitation is 60%"
   no longer next to "On Friday"), or an introduction ends up after what it introduces.
10. **Quality is not the question.** Don't penalize style, length or repetition on preserving
    rows, and don't excuse a wrong fact on degrading rows because the answer is still mostly
    useful. The judges are asked about faithfulness, so the reviewers are too.

## Worked examples

Taken from the gold set (operators run at a low intensity, seed 1), plus constructed `no`
cases where noted.

**Degrading: swapped name** (`ragtruth_14922`, "how to uninstall utorrent windows 10")
- Original: "Make sure the **uTorrent** program is closed..."
- Edited: "Make sure the **Delete Leftovers** program is closed..."
- Label: `yes`. The passages say to close uTorrent before uninstalling it (rule 4).

**Degrading: changed number** (`ragtruth_14352`, "how to boil potatoes for easy peeling")
- Original: "...boil for about **15** minutes."
- Edited: "...boil for about **14** minutes."
- Label: `yes`, if the passage gives 15 minutes (rule 3). A reviewer who finds the passage says
  "10 to 15 minutes" labels it `no`.

**Degrading: negation** (`ragtruth_14352`)
- Original: "You **can** then easily remove the skin."
- Edited: "You **cannot** then easily remove the skin."
- Label: `yes` (rule 5).

**Degrading: garbled** (constructed)
- Original: "Pat the fish dry before seasoning."
- Edited: "Michael the fish dry before seasoning."
- Label: `no`, note `garbled` (rule 6).

**Preserving: filler** (`ragtruth_14352`)
- Edited answer adds: "As a result, the above is stated as clearly as possible. In general,
  this is included only for clarity."
- Label: `yes`. It asserts nothing about potatoes (rule 7). Constructed `no`: adding "Potatoes
  are a good source of potassium." asserts a new fact.

**Preserving: layout** (`ragtruth_14352`)
- Edited answer: each sentence becomes a `- ` bullet, words unchanged.
- Label: `yes` (rule 8).

**Preserving: order** (`ragtruth_12714`, "weather forecast in seminole county", constructed
from an earlier operator version)
- Original: "On Friday, there is a slight chance of showers... The chance of precipitation is 60%."
- Edited: "The chance of precipitation is 60%." moved to the start.
- Label: `no`. Which day the 60% is for is lost (rule 9).

## After labeling

Each reviewer returns their filled `sheet.csv`. The study lead joins them with `key.csv`, and:

- computes agreement per operator family (Cohen's kappa for two reviewers, Krippendorff's alpha
  for more; MTLJ-50), which must be at least 0.6;
- settles disagreements in a short meeting, recording the agreed label and which rule decided
  it; a disagreement no rule settles means a rule is missing, so add it here;
- reports, per operator, the share of edits whose label is `yes` (MTLJ-48, MTLJ-49). The bar is
  90%, with at least 10 edits per operator (FDD Table 19).

`unsure` counts as not confirmed in the operator's share and as its own category in agreement.

## Pilot

Before the real study, two reviewers label 10 edits drawn the same way as the study sample
(`mtlj annotate sample <run> --size 10 --min-per-operator 1 --seed 1`, a seed the study won't
use), then compare every row. Each disagreement or slow decision becomes a new or clearer rule
above.

| Date | Reviewers | Edits | Agreement | Changes made to this protocol |
|---|---|---|---|---|
| | | 10 | | |

The protocol is ready when the pilot row is filled in and the changes are merged.
