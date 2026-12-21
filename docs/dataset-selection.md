# Dataset Selection: Candidate RAG Datasets
MTLJ-40 · 2026-12-15

## Purpose

This document records why RAGTruth was chosen as the source corpus. Four candidates were
surveyed: RAGTruth, HaluEval, HotpotQA and FEVER. The survey was written after the choice was
made and the corpus built, so it describes the reasoning rather than a decision still open. The
frozen result is described in [corpus-v1.md](corpus-v1.md).

## Criteria

MTLJ needs question, context and answer triples, where the context decides whether the answer is
faithful. Each candidate was rated on four points.

| Criterion | What was checked |
|---|---|
| Size | Enough records for a seeded audit sample after filtering |
| Licensing | A license that permits research use, redistribution of a frozen subset, and an open-source tool |
| Answer quality | Answers are model-style text long enough to pad, reformat and edit, and are known to be faithful |
| Context grounding | The context determines whether the answer is faithful, and a human checked it |

## Comparison

| | RAGTruth | HaluEval (QA) | HotpotQA | FEVER |
|---|---|---|---|---|
| Size | 17,790 responses; 5,934 QA | 10,000 QA samples (35,000 in all) | About 98,000 questions (HF splits) | 185,445 claims |
| License | MIT | MIT (GitHub); Apache-2.0 on one HF mirror | CC BY-SA 4.0 | Wikipedia terms, else CC BY-SA 3.0 |
| Answer source | Six LLMs answer; humans label spans | HotpotQA answer plus a ChatGPT-made false one | Crowd workers; short spans | None; claims are labelled |
| Context grounding | Retrieved passages, human labels | One short knowledge text | 10 paragraphs, gold sentences marked | Wikipedia sentences |
| Fit | Selected | Runner-up | Rejected | Rejected |

Counts and licenses come from the sources listed at the end. Sizes use each source's own unit,
so rows do not compare one to one.

## Candidates

### RAGTruth

A corpus of LLM responses for retrieval-augmented generation, with human labels for
hallucinated spans. It has 2,965 prompts and 17,790 responses from six models. Tasks are
question answering (5,934 responses), data-to-text (6,198) and summarization (5,658 across two
sources). The license is MIT. The QA part uses MS MARCO questions and passages, which are
licensed for non-commercial research. Responses are full model text, and the labels mark
exactly which spans conflict with, or go beyond, the context. A clean response is one with no
labelled span.

Tradeoff: the context is noisy web text, and the questions are everyday queries. Domain range
is narrow once only QA is kept. The labels cover hallucinations only, so "clean" means no
human found a problem, not that a judge agrees.

### HaluEval

A benchmark of 35,000 samples built to test whether models can recognise hallucination. The QA
part has 10,000 samples seeded from HotpotQA. Each holds a knowledge text, a question, the
HotpotQA answer, and a hallucinated answer written by ChatGPT. The GitHub repository is MIT
licensed. One Hugging Face mirror (`pminervini/HaluEval`) lists Apache-2.0. Both permit the use.

Tradeoff: the question, knowledge and answer fit the triple format, and the false answers are
ready-made. The true answers are short spans and the knowledge is a few sentences, so there
is little to pad or reformat. The false answers are model-written, not human-labelled, and
were chosen by ChatGPT to be hard, so they are not natural model output.

### HotpotQA

A multi-hop QA dataset over Wikipedia, with gold supporting sentences. The Hugging Face card
lists 90,447 training and 7,405 validation questions in the distractor setting. The license is
CC BY-SA 4.0. Each question comes with ten paragraphs, and the supporting sentences are marked.

Tradeoff: the context is strong and human-marked, and the size is large. There are no model
answers, only short spans, so there is nothing faithful to mutate. Using it would mean
generating answers first, which adds an unlabelled model into the pipeline. CC BY-SA also
carries a share-alike condition on any redistributed subset.

### FEVER

A fact-verification dataset. It has 185,445 claims labelled SUPPORTS, REFUTES or NOT ENOUGH
INFO, each with Wikipedia evidence sentences. The terms follow Wikipedia's, falling back to
CC BY-SA 3.0.

Tradeoff: the grounding is the cleanest of the four, since evidence is labelled per claim.
The unit is a claim, not an answer to a question, so it has no question and no answer
text. Turning claims into triples would be a different task and a different judge input.

## Hand inspection

### RAGTruth

Five records were drawn from the frozen corpus with a fixed seed and read in full. All five
are QA records, as the corpus keeps only QA. Each has three passages.

| Record | Question | Answer | What was seen |
|---|---|---|---|
| `ragtruth_14856` | how do i breed a shugabeats | 60 words | Steps follow passage two closely; the passages are forum text with stray fragments |
| `ragtruth_15624` | how can you tell who liked your tweet | 66 words | Two sites named in passage one; notification steps from passage three |
| `ragtruth_17664` | which organs are in which quadrants | 77 words | Close paraphrase of three passages, one quadrant each |
| `ragtruth_15264` | process of clotting blood | 81 words | Ordered steps merged from three passages; one closing sentence is a mild summary |
| `ragtruth_12060` | purpose of reabsorption in the nephron | 61 words | Claims trace to passages two and three; quotes the word "cleaning" |

Observations:

- All five answers are grounded in the passages. No claim was found that the passages do not
  support, which fits the human "no hallucination" label.
- Answers run 60 to 81 words, three to five sentences. Over the whole corpus the median is 99
  words and 5 sentences (mean 5.5), measured on the loaded records. The five drawn are
  shorter than that median.
- Answers are mostly paraphrase of the passages, often with the same nouns and numbers. An
  entity or number swap therefore creates a clear contradiction, and padding or bullets have
  room to work.
- The passages are web text with defects: a leading fragment ("nswer from: Guest"), joined
  sentences with a missing first letter, and a garbled character in three passages. Some
  passages are only partly relevant (the tweet answer uses one sentence from passage two).
- The questions are short and informal, with no question mark in any of the five and no capital
  letter in four. They read as search queries.
- The full dataset also has data-to-text and summarization tasks. These are not in the frozen
  corpus and were not inspected here beyond the dataset's own description.

### HaluEval

Four rows were read from the Hugging Face dataset viewer (`qa` config, first rows). Text is
summarized, not copied.

| Row | Question topic | True answer | False answer | Knowledge |
|---|---|---|---|---|
| 0 | Which of two magazines started first | Two words | One sentence naming the other magazine | About 190 characters, two sentences |
| 1 | City of a hotel group's head office | One word | One sentence naming another city | About 180 characters |
| 2 | Who a cartoon character was named after | Three words | Vague sentence, no named person | About 450 characters |
| 3 | Nationality of a person's wife | One word | One sentence naming another nationality | About 450 characters |

Observations:

- The knowledge text does decide the answer. For rows 0, 1 and 3 it states the fact the
  question asks for, and the false answer contradicts it.
- True answers are one to three words. They cannot be padded or reformatted in any useful way,
  and with one claim each, a faithfulness score can only be 0 or 1.
- The false answers are single sentences. Row 2's false answer is vague, not wrong: it avoids
  naming anyone, so a judge has little to check. This shows the cost of model-written
  distractors.
- Knowledge runs roughly 180 to 450 characters, consistent with the 320-character average
  recorded in corpus-v1.md. That is a quarter of RAGTruth's typical context.

## Recommendation

Use RAGTruth QA. Reasons, in order of weight:

1. **Answer length.** Padding and reformatting operators need multi-sentence answers.
   RAGTruth answers have a median of 99 words. HaluEval's true answers are one to three words.
2. **Human-verified clean originals.** Mutation assumes a faithful starting answer. RAGTruth
   labels hallucinated spans by hand, so records with none are certified by people. HaluEval
   and HotpotQA give correct short answers, but the answers are not model text.
3. **Natural failure modes.** RAGTruth's "evident conflict" label matches what the
   entity-substitution operator produces. HaluEval's false answers are written by one model
   under instruction, which makes them a weaker comparison.
4. **License.** MIT, with the MS MARCO non-commercial research terms noted in corpus-v1.md.
   HotpotQA's share-alike and FEVER's Wikipedia terms are workable but heavier.

HaluEval is the runner-up. Its triple format is closer to the target than HotpotQA's or
FEVER's, and its false answers could serve as a ready-made check for degrading operators.
HotpotQA and FEVER are rejected: no model answers in one, no answers at all in the other.

Known costs of the choice are in corpus-v1.md under known limitations: one domain, one
generating model, and 919 records.

## Not verified

- Per-model hallucination rates quoted in corpus-v1.md (GPT-4 at 4.4%, Llama-2-7B at 51.2%).
  The RAGTruth README lists counts over all tasks, and these do not reproduce the figures
  directly. They may be QA-only rates.
- HotpotQA question counts come from the Hugging Face card, whose own viewer totals differ.
  The HotpotQA site gives file sizes only.
- FEVER's license applies to the annotations. Whether the terms attach to this use was not
  checked beyond the license notice.
- HaluEval's Apache-2.0 listing is for one mirror. The authors' repository says MIT.

## Sources

- RAGTruth repository and README (license, counts): https://github.com/ParticleMedia/RAGTruth
- RAGTruth paper: https://arxiv.org/abs/2401.00396
- RAGTruth processed copy (MIT, columns, splits): https://huggingface.co/datasets/wandb/RAGTruth-processed
- HaluEval repository (MIT, sizes, construction): https://github.com/RUCAIBox/HaluEval
- HaluEval paper: https://arxiv.org/abs/2305.11747
- HaluEval Hugging Face mirror (Apache-2.0, QA rows): https://huggingface.co/datasets/pminervini/HaluEval
- HotpotQA site (CC BY-SA 4.0, file sizes): https://hotpotqa.github.io/
- HotpotQA Hugging Face card (split counts): https://huggingface.co/datasets/hotpotqa/hotpot_qa
- FEVER dataset page (claim count, labels): https://fever.ai/dataset/fever.html
- FEVER license notice: https://fever.ai/download/fever/license.html
- FEVER Hugging Face card (splits): https://huggingface.co/datasets/fever/fever
