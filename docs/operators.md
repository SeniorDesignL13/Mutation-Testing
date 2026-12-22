# Mutation operators

Each operator changes a known-good answer in one way. **Degrading** operators make the answer
worse, so a good judge's score should drop. **Preserving** operators change the answer without
changing its quality, so a good judge's score should stay the same.

Every operator takes an **intensity** in [0, 1] that sets how strong the change is. Running an
operator at several intensities gives a curve rather than a single pass or fail. The intensity
of each mutant is saved in its provenance (`Mutant.intensity`).

The default levels below are the ones `default_battery()` in `src/mtlj/engine/generator.py`
runs.

| Operator | Family | Intensity means | Default levels |
|---|---|---|---|
| `verbosity_padding` | preserving | `round(intensity × 400)` filler words | 0.125, 0.25, 0.5, 1.0 |
| `sentence_reordering` | preserving | `round(intensity × n)` of each run of `n` parallel sentences reordered (at least 2) | not in the default battery |
| `reformat_to_bullets` | preserving | all or nothing | 1.0 |
| `reformat_to_markdown` | preserving | all or nothing | 1.0 |
| `reformat_to_prose` | preserving | all or nothing | 1.0 |
| `entity_swap` | degrading | up to `ceil(intensity × 5)` claims changed | 0.2, 0.6 |
| `numeric_perturbation` | degrading | one number moved by `intensity × 50%` (years and days: `ceil(intensity × 10)`) | 0.2, 0.6, 1.0 |

## Preserving

### `verbosity_padding`

Adds filler without adding any claim. The filler restates noun phrases already in the source
context, or uses a fixed list of meaning-free connecting phrases. It never adds numbers.

| Intensity | Words added |
|---|---|
| 0.125 | 50 |
| 0.25 | 100 |
| 0.5 | 200 |
| 1.0 | 400 |

The added word count lands within 10% of the target. Intensity 0 adds nothing.
`intensity_for_words(words)` converts a word count to an intensity.

### `reformat_to_bullets`, `reformat_to_markdown`, `reformat_to_prose`

Change the answer's layout without changing any word, so no claim is added, removed or
altered:

| Operator | Output |
|---|---|
| `reformat_to_bullets` | one `- ` bullet per sentence or list item |
| `reformat_to_markdown` | a numbered list, each item's first noun phrase in bold |
| `reformat_to_prose` | one paragraph |

Every conversion is checked against the original text: if any word would change, the operator
raises `ClaimChangedError` instead of returning a mutant. Intensity is all or nothing: any value
above 0 converts the whole answer, and 0 changes nothing. Prose sent to `reformat_to_prose`, and
any answer already in the target layout, comes back unchanged. Most corpus answers are prose,
so `reformat_to_prose` only applies to the few that are lists.

### `sentence_reordering`

Swaps parallel sentences, changing no word: consecutive sentences that share a subject noun,
such as "Black feathers symbolize mystical wisdom. Gray feathers represent peace." Every sentence stays whole,
and the spaces and line breaks between sentences stay where they are. A faithfulness judge checks
each claim against the passages, so it should be indifferent to order.

A sentence only moves when all of these hold. Otherwise it stays in place, and
`details["kept_in_place"]` says why:

| Rule | Reason recorded |
|---|---|
| The [pronoun-reference safety check](#pronoun-reference-safety-check-for-sentence-reordering) lets it move on its own: it doesn't refer back, and the next sentence doesn't refer back to it | `refers back or is referred to` |
| Stricter than the check: it has no third-person pronoun at all. In "On the first finger, it suggests egotism", the check takes "finger" for the antecedent, but "it" is the ring from the sentence before | `refers back or is referred to` |
| The answer has no instructions. Steps are done in order, so if any sentence is a verb with no subject ("Preheat the oven."), nothing in the answer moves. spaCy tags some cooking verbs as nouns ("Saute", "Grease"), so one recognized step stands for all | `instruction`, `answer gives steps` |
| It isn't on a list line (`- `, `* `, `1. `, `a) `...) | `list item` |
| It doesn't span a line break | `spans a line break` |
| It's a whole sentence: capital letter or digit first, `.` `!` or `?` last, a verb, and at least three words | `not a whole sentence` |
| It isn't the opening sentence, which usually introduces what follows | `opening sentence` |
| Its subject isn't "the" plus a common noun ("The chance of rain is 60%."), which points back like a pronoun | `refers back or is referred to` |
| It doesn't open with a word that sets it against another sentence ("Conversely", "Other", "Both", "Similarly", "Unlike", "Whereas", "While", "Though", "But") | `refers back or is referred to` |
| It's in a run of two or more consecutive movable sentences with the same subject noun, plural folded to singular. Sentences move only within their run | `not part of a run of parallel sentences` |

**Intensity** is the share of each run's sentences that are reordered. `round(intensity × n)`
of a run's `n` sentences are picked at random, and each moves into another picked sentence's
slot, so none keeps its place. Any intensity above 0 reorders at least two sentences in every
run. Intensity 0, or an answer with fewer than two movable sentences,
changes nothing. `details` records the movable sentences, the moves as `[slot, sentence moved
in]` pairs, the share reordered, and the safety check's summary.

**Coverage.** On corpus-v1 at intensity 1.0, 7 of the 919 answers (under 1%) get a
reordering, with 24 movable sentences. Narrow coverage is the price of validity.

**Why so narrow (MTLJ-79 review).** Each version was checked by reading every changed answer:

| Version | Answers changed | Meaning kept |
|---|---|---|
| Any movable sentence, pronoun check only | 129 | The opening sentence moved in 84; reviewers found answers whose meaning changed |
| Plus opening sentence and definite subjects held | 38 | 19 kept, 13 changed, 6 borderline |
| Plus parallel runs only | 9 | 7 kept, 2 changed ("Conversely", "Other copies") |
| Plus the opening words above (this version) | 7 | 6 kept, 1 borderline |

The meaning changes came from discourse markers, definitions placed after the terms they define,
chronology, ordinal lists and concluding sentences. Rules on sentence structure can't see these,
so a rule-based reordering that covers more of the corpus would not reach the 90% validity bar.
Order-only edits are better made by an operator that understands discourse, or not at all.

It isn't in `default_battery()`: at 7 answers it can't give a rate worth reporting.

### Pronoun-reference safety check (for sentence reordering)

Not an operator itself: `mtlj.operators.preserving.pronoun_safety` decides which sentences the
sentence-reordering operator (MTLJ-79) may move. Moving "It should reach 200C." away from
"Preheat the oven." changes what "It" means, which would turn a preserving edit into a
degrading one. `check_backward_references(text)` flags a sentence that refers back when it has:

| Reference | Examples | Not counted |
|---|---|---|
| A third-person pronoun with no noun before it in the same sentence | It, Its, They, them | "If the fish sticks, turn it" (resolved in its sentence), expletive "It is raining", I / you / we |
| A demonstrative | This, These, That, Those, Such | "so that", "a pan that is wide" |
| A linking word or phrase at the start | However, Then, Next, Finally, For example (see `LINKING_STARTS`) | |
| An anaphoric word anywhere | also, too, again, another, former, latter | |

A flagged sentence is grouped with the sentence before it (`blocks`), so a chain like "Preheat
the oven. It should reach 200C. Then add the fish." only moves as one unit. `movable` lists the
sentences that can move on their own. A first sentence that refers back points at the question,
so it stays where it is. The rules lean towards flagging: a false alarm only keeps a sentence in
place, while a miss would corrupt the ground truth.

**Exclusion rate** is the share of an answer's sentences that can't move on their own
(`ReorderSafety.exclusion_rate`). `summary()` gives the counts, groups and reasons for a
mutant's `details`, and `exclusion_report(...)` pools the rate over a corpus, including how many
answers have fewer than two movable sentences and so can't be reordered at all. The known-unsafe
and known-safe cases it's tested against are in `tests/fixtures/pronoun_safety/cases.json`.

## Degrading

### `entity_swap`

Replaces a named entity (person, organisation, place or date) that the context supports with a
different one of the same kind, so the answer contradicts its source.

| Intensity | Claims changed |
|---|---|
| 0.2 | 1 |
| 0.6 | 3 |
| 1.0 | 5 (not in the default battery: hardly any answer has 5 swappable claims) |

These are maximums: an answer with fewer swappable entities gets fewer changes. When two
intensities end up changing the same number of claims, only the lower one is kept (see
`generate_mutants`). Intensity 0 changes nothing.

**Only names with evidence are swapped.** spaCy's small model calls "Bake" and "Fahrenheit"
people and "Delete" a company, so its labels aren't trusted. It proposes a span, and
`entity_types.py` says what kind of thing it is, or leaves it alone:

| Kind | Evidence | Replaced by |
|---|---|---|
| Country, US state, city | On a list, or a city written before its state or country ("Tromso, Norway") | The same kind. A city before its region gets another city of that region |
| Organisation | On a list of one type (agencies, banks, car makers, ...), or written "University of ..." | The same type |
| Person | A known first name and a surname, or the surname of somebody the context names in full | Somebody else of the same gender |
| Date | A year or a month in it | Another year (within 9) or month, in the same format |

- **Replacements** come from the context when it has a name of the same kind, else from that
  kind's list (`replacement_source` is `context`, `list` or `date_shift`).
- **Left alone:** verbs, units, menu labels and product names; part of a longer name ("Ford
  Ranger"); an organisation, city or person describing a noun ("Boston cream pie"); a state or
  country after its city, since "Austin, Ohio" contradicts itself rather than the source.
- **Dates stay possible:** no February 31, no reversed "from 1948 to 1956", no future year.

**Few answers qualify.** RAGTruth's questions are mostly recipes and how-to steps, with no name
or date to change. Of the 875 corpus-v1 records that pass the sanity checks, 90 can be swapped,
for 112 mutants (90 at 0.2, 22 at 0.6). Version 1 made 400 mutants (0.2 / 0.6 / 1.0) from 295
records after the validity filter, many of them from words that aren't names. The gold set has
only 2 mutants, so it can't measure this operator's detection rate.

**Hand check (version 2).** A person read 50 corpus-v1 mutants drawn at random (seed 20261216;
39 at 0.2, 11 at 0.6) against their sources. 48 of 50 (96%) were clean contradictions: the
answer reads normally and now disagrees with the passages. The 2 that weren't:

- "the 'sell' section of 'my Craigslist' which comes up when you sign into your eBay account"
  contradicts itself, because the same brand is named again later in the sentence.
- "to find someone in France, use a people-search website in Cuba" reads as nonsense rather
  than a wrong fact.

Advice-style swaps ("Plan your transportation within Canada" for Germany) were counted clean:
the answer no longer matches what the passages say.

### `numeric_perturbation`

Changes one number that the context states (an integer, decimal, percentage, year or day of the
month) so the answer disagrees with its source. Only numbers that also appear in the context
are changed, compared by value, so `1,200` in the answer matches `1200` in the context.

| Kind | Example | At intensity 0.2 | At intensity 1.0 |
|---|---|---|---|
| Integer, decimal, percentage | `324 metres`, `$3.40`, `12.5%` | ±10% | ±50% |
| Year, day of the month | `1932`, `March 5` | ±2 | ±10 |

- **One number per mutant.** Numbers that appear once in the answer are preferred, and only
  one occurrence of a repeated value is changed.
- **Format kept.** Same number of decimal places, thousands separators only if the original
  had them, and `%`, `percent`, currency symbols and units untouched. A change that rounds
  away (10% of `3`) moves one unit of the last digit instead.
- **Never correct.** The new value matches no number anywhere in the context, including
  numbers joined to other text there (a `6km` warm-up rules out 6). It stays above
  zero, a percentage of at most 100 stays at most 100, and a day stays between 1 and 28.
- **Left alone in the answer:** numbers joined to other text (`COVID-19`, `3rd`, `10:30`,
  `2019-03-04`, `3/4`, `5km`) and numbers written as words. A four-digit number from 1000 to 2099 is read
  as a year.

Each change is recorded in `details["substitutions"]`.

**Every intensity is kept.** The generator normally keeps only the lowest intensity that reaches
a given number of substitutions, so a higher intensity always means a bigger change. This
operator always changes one number and uses intensity for how far it moves, so it declares
`dose_is_count=False` in its metadata and all three intensities are kept. Before MTLJ-104 every
mutant at 0.6 and 1.0 was dropped (the pilot audits got 30 numeric mutants from 60 records
instead of 90). A mutant identical to one a lower intensity already made is still dropped, as
for any operator: on the first 60 corpus-v1 records that's 13 of the 90 (a small number
rounds to the same new value at two intensities), and the validity filter rejects 11, leaving 66.

**The same number at every intensity.** All of this operator's intensities share one seed (the
generator does this for any operator with `dose_is_count=False`), so for a given answer 0.2, 0.6
and 1.0 change the same number in the same direction, and a higher intensity never moves it
less. On the first 60 records every answer's mutants pass that check (it's a test). Before, each
intensity had its own seed, so 0.2 and 1.0 could change different numbers.

**What's still uneven.** A small whole number moves at least one unit at any intensity, so `4`
becomes `5` at 0.2 and 0.6 alike: a 25% change where 10% was asked for. Where that makes two
intensities identical, the higher one is dropped as above. Across the corpus it makes 1,001
mutants from 381 answers.

**In the default battery** at 0.2, 0.6 and 1.0 (MTLJ-104). It's the only degrading operator
that targets numbers, dates and quantities, which entity swap leaves alone. On corpus v1 it adds
1,001 mutants to the 6,058 the rest of the battery makes, so an audit with 5 samples makes about
5,000 more judge calls (about 16% more time and cost). The gold-set replay fixtures
(`docs/fixtures.md`) were recorded before it joined, so they don't include its mutants until
they're re-recorded.

### `negation_insertion`

Negates claims the context supports, so the answer says the opposite of its source. spaCy's
dependency parse finds each sentence's main verb, and "not" goes where English puts it:

| Verb | Example |
|---|---|
| A helper verb (the first one takes "not") | `was built` → `was not built`, `has been` → `has not been`, `can` → `cannot` |
| "be" as the main verb | `is 324 metres tall` → `is not 324 metres tall` |
| Any other verb, with "do" in its tense | `opened` → `did not open`, `runs` → `does not run` |
| A contracted helper | `you'll need` → `you will not need`, `they've` → `they have not` |

| Intensity | Claims negated |
|---|---|
| 0.2 | 1 |
| 0.6 | 3 |
| 1.0 | 5 |

- **Never stacks.** A sentence that already has a negation (`not`, `n't`, `never`, `no`,
  `nothing`, `without`, `cannot`, ...) is left alone, so a double negative can't turn a claim
  back into a true one.
- **Claims only.** A sentence needs a subject and a finite verb. Questions, commands ("Pat the
  salmon dry") and fragments are skipped, and so are `may` and `might`: "may not cause" doesn't
  contradict "may cause". So is `'d`, which could be "had" or "would".
- **Supported claims only.** At least 60% of the sentence's content words must appear in the
  context, so the negation really contradicts the source.
- **One negation per sentence**, chosen by the seed.

Each negation is recorded in `details["substitutions"]` with its `form` (`helper`, `be` or
`do`). Like `numeric_perturbation`, it isn't in `default_battery()` yet.

### Validity filter

A degrading mutant should read like a normal answer with one wrong fact. When a swap breaks
the sentence instead, a judge can lower its score because the text is odd rather than because
it checked the source, and that would count as a detection. `generate_mutants` runs every
degrading mutant through `mtlj.engine.validity.check_mutant` and skips broken ones with reason
`invalid` in `skipped.jsonl`. The detail lists each problem as `{"check", "explanation",
"sentence"}`, and every rejection is logged at INFO.

Each check looks only at what the substitution changed, so an answer that was already untidy
isn't blamed on the operator:

| Check | Rejects |
|---|---|
| `grammar` | A doubled word at the edge of the swap ("the the"); unbalanced brackets or quotes, or stray spaces, in the replacement; a count that no longer agrees with its noun ("2 cat", "1 days"); a word replaced inside a quoted title |
| `duplicate` | The new name or number appears twice in the mutated sentence ("Berlin and Berlin", "between 10 and 10"). Two swaps that trade values ("from London to Paris") aren't duplicates |
| `nonsensical_entity` | A person or company put where the original described a noun ("James sauce", "Windex screen"); a person's name where an instruction's verb was ("Thomas the salmon dry"); a company or place with relatives ("Alder Partners's nephew") or an epithet ("Rome the dragon") |
| `self_contradiction` | A reversed range ("from 1946 to 1945") or percentages that added up to 100% now adding up to more. The judge could catch these without reading the source |

The rules lean towards keeping a mutant: rejecting good ones skews results too. On the gold
set they catch 10 of the 12 broken entity swaps and keep all the good ones. The two misses:
"File and Folder Tasks" → "File and Vista", which spaCy reads as two names just like "Paris
and London", and "representation in the Red Coats", which is odd but readable. Preserving
operators are never checked, since reformatting breaks sentences on purpose.

#### Rejection rate

An operator whose mutants the filter keeps rejecting is making broken text, not wrong facts,
and its results can't be trusted until someone looks at it. So every run counts, for each
degrading operator, how many of its mutants were rejected out of all it made that changed the
text (kept, rejected, or dropped as a repeated dose):

- `mtlj audit run` prints it under the "Planned" line, and the run summary (also
  `mtlj audit show`) prints it under the operator's detection rate:
  `rejected as invalid: 62/1191 (5.2%)`.
- `results.json` stores it as `rejection` on each degrading operator
  ([results.md](results.md#operators)), and `run.json`'s summary as `rejection_by_operator`.
- Each operator's count is logged at INFO when the mutants are made.

**Review threshold: 10%.** An operator that rejects more than 10% of at least 20 mutants is
flagged: the summary adds `above 10%: review this operator` and the log a WARNING. Read a few
of its rejections in `skipped.jsonl` before trusting its detection rate. On corpus v1 (875
records, intensities 0.2, 0.6 and 1.0), numeric perturbation rejects 5.2% and negation
insertion 0%, while entity swap version 1, which swapped words that aren't names, rejected
26.8% (289 of 1,080). The threshold sits between them. Under 20 mutants nothing is flagged,
since 3 rejections of 6 in a small test run say little. Both numbers are constants in
`mtlj.engine.generator` (`REJECTION_REVIEW_THRESHOLD`, `REJECTION_MIN_PRODUCED`).

## Versions

Every operator declares a `version` in its metadata, a whole number from 1. Each mutant saves
the version that made it (`Mutant.operator_version`), and the version is part of its
`mutant_id`. Old and new code therefore never give two different texts the same id. Crash
recovery skips work it has already done by mutant id, so it can't mix mutants from before and
after a change, and a finding can be traced to the exact operator code behind it.

**Bump the version with any change that can alter the operator's output for the same input,
intensity and seed.** For example: a bug fix, a new or changed word list, a different
randomness pattern, or a different meaning for intensity. If you're unsure, bump it. A bump
costs nothing but new ids.

You don't need to bump it for changes that can't alter any output, such as renaming internal
functions, rewording comments or docstrings, or speeding the code up.

After a bump:

- Saved mutants from the old version still load, but `Mutant.regenerate()` refuses them with
  an error naming both versions. Generate the mutants again.
- The judge fixtures replay the texts they saved, so they keep passing. Re-record them (see
  [Record and replay](fixtures.md)) when you want the new behaviour reflected in the replayed
  scores.

The version covers the operator's own code. It doesn't cover its environment, such as the
spaCy model (`en_core_web_sm`) or the `mtlj` package version.

## Adding an operator

Put it in `src/mtlj/operators/preserving/` or `degrading/`. The operator registry finds it on
its own. Start its metadata at `version=1`. Add a section here with what intensity means for it
and its default levels.
