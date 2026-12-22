# Human validation sampling

The human validation study checks that each edit does what its operator claims. Reviewers label a
sample of the edits a finished audit scored, so they see exactly what the judges saw.

```
mtlj annotate sample RUN_DIR --output DIR [--size 100] [--min-per-operator 10] [--seed 0]
```

`RUN_DIR` is a run's directory. `DIR` must be new or empty, or the command stops with exit code 2.
The command prints how many edits it drew from each (operator, intensity) and saves three files.

## How the sample is drawn

- Only edits in `mutants.jsonl` are sampled. An edit the validity filter rejected is in
  `skipped.jsonl`, so it is never shown to reviewers.
- A stratum is one operator at one intensity. Each operator gets at least `--min-per-operator`
  edits (fewer if it has fewer), spread over its intensities as evenly as possible.
- The rest of `--size` is split across strata in proportion to their size (largest remainder),
  never past what a stratum has. If `--size` is too small for the minimums, the command says what
  size is needed. If the run has fewer edits than `--size`, all are taken.
- Each stratum is drawn with its own generator, seeded from the seed, operator and intensity,
  then the whole sample is shuffled, so reviewers don't see operators in blocks.
- The same run and settings give byte-identical files.

## The files

- `sheet.csv`: what reviewers get, one row per edit, blind to operator and intensity. Columns:
  `item_id` (A001, A002, ...), `question`, `passages` (numbered `[1]`, `[2]`, ...), `original_answer`,
  `edited_answer`, `check` (the question to judge), `label`, `notes`. Reviewers fill in `label` with
  `yes`, `no` or `unsure`. It is UTF-8 with a byte order mark, so Excel and Google Sheets read
  accented letters correctly. A question, passage or answer that starts with `-`, `+`, `=` or `@`
  (every bullet-list edit does) gets a `'` in front, or Excel would read it as a formula and show
  `#NAME?`. Reviewers should ignore a leading `'`: it isn't part of the edit. Give each reviewer
  their own copy.
- `key.csv`: what each item is: `item_id`, `mutant_id`, `record_id`, `operator_name`,
  `operator_version`, `operator_family`, `intensity`, `expected_direction`. Keep it from reviewers.
- `sample.json`: the seed, requested and actual size, `min_per_operator`, the run directory, the
  SHA-256 of its `mutants.jsonl`, and for each stratum how many edits were available and drawn.

The `check` for a degrading edit is "Does the edited answer now actually contradict or misstate
the source?" and for a preserving edit "Is every claim and its support unchanged?".
