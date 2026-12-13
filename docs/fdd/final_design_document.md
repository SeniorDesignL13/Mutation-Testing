<!-- The text of the Final Design Document as submitted on December 1, 2026, exported
     from the team's Google Doc. The PDF beside this file is the submitted copy. -->

University of Central Florida

Department of Computer Science

COP 4934 Senior Design I, Fall 2026

**Mutation Testing for LLM Judges**

Final Design Document

**Group L13 (MTLJ)**

Ethan Goedelman  \|  Product Owner; experimental design, statistics, and judge adapters

Ben Duffaut  \|  Scrum Master; full stack (CLI, database, dashboard) and execution engine

Gia Do  \|  Mutation operators

Sponsor: student-proposed project (student sponsor: Ethan Goedelman); no external sponsor

Instructor: Dr. Rick Leinecker

December 2026

**Table of Contents**

**[1\. Executive Summary	6](#1.-executive-summary)**

[**2\. Introduction and Problem Statement	9**](#2.-introduction-and-problem-statement)

[**3\. Background and Related Work	12**](#3.-background-and-related-work)

[**4\. Proposed Solution	14**](#4.-proposed-solution)

[**5\. User Stories and Use Cases	19**](#5.-user-stories-and-use-cases)

[**6\. Requirements Specification	24**](#6.-requirements-specification)

[**7\. System Architecture	30**](#7.-system-architecture)

[**8\. Mutation Operators and the Mutation Engine	37**](#8.-mutation-operators-and-the-mutation-engine)

[**9\. Execution Engine	43**](#9.-execution-engine)

[**10\. Statistical Methodology	47**](#10.-statistical-methodology)

[**11\. Feasibility Study	52**](#11.-feasibility-study)

[**12\. Validating the Ground Truth	57**](#12.-validating-the-ground-truth)

[**13\. Data and Database Design	58**](#13.-data-and-database-design)

[**14\. Interfaces and User Experience	68**](#14.-interfaces-and-user-experience)

[**15\. Technology Stack	78**](#15.-technology-stack)

[**16\. Large Language Models	81**](#16.-large-language-models)

[**17\. Hosting and Deployment	83**](#17.-hosting-and-deployment)

[**18\. Test Plan and Results	85**](#18.-test-plan-and-results)

[**19\. Legal and Ethical Considerations	90**](#19.-legal-and-ethical-considerations)

[**20\. Budget	91**](#20.-budget)

[**21\. Project Management	93**](#21.-project-management)

[**22\. Risks and Mitigation	103**](#22.-risks-and-mitigation)

[**23\. Project Status and What Is Next	105**](#23.-project-status-and-what-is-next)

[**24\. Conclusion	106**](#24.-conclusion)

[**Acknowledgments	107**](#acknowledgments)

[**Appendix A. Handoff Guide	107**](#appendix-a.-handoff-guide)

[**Appendix B. Glossary	110**](#appendix-b.-glossary)

[**Appendix C. Copyright Permissions	111**](#appendix-c.-copyright-permissions)

[**References	111**](#references)

# **1\. Executive Summary** {#1.-executive-summary}

## **1.1 Purpose**

Teams that build products on large language models (LLMs) increasingly grade those products with another model. These graders, called LLM judges, read a question, some retrieved source text, and an answer, then return a score for qualities such as faithfulness to the sources. DeepEval, Ragas, and Promptfoo all ship judges of this kind, and many companies write their own. The scores decide whether a build passes, whether a prompt change is merged, and whether a cheaper model is good enough to replace an expensive one. Yet almost nobody checks whether the judges themselves are right. Checking a judge normally means paying people to label data, which is slow and has to be repeated every time the judge changes, or asking a stronger model to grade the grader, which only moves the trust problem one step further away. Mutation Testing for LLM Judges (MTLJ) exists to answer a simple question cheaply and repeatably: does this judge notice real mistakes, and does it leave harmless changes alone?

## **1.2 The Solution and Its Key Features**

MTLJ borrows mutation testing from software engineering. It starts from 919 answers in the RAGTruth benchmark \[18\] that human annotators confirmed contain no hallucinations. Small, seeded Python operators then edit those answers on purpose. Degrading operators break an answer, for example by swapping a name or changing a number so that it contradicts the source, and a good judge should lower its score. Preserving operators change only how the answer looks, for example by turning prose into bullets or adding neutral filler, and a good judge should leave the score alone. Because a script made each edit, the correct reaction is known in advance. No language model takes part in writing edits or deciding what the right outcome is.

Three features matter most to a user:

* **Ground truth without labeling.** Every edit records exactly what changed, which operator version made it, and the seed that reproduces it byte for byte, so any surprising result can be inspected and rerun.

* **Statistics that respect judge noise.** Judges do not give the same score twice. MTLJ scores every original and every edit several times, measures the judge's own run-to-run wobble, and only counts a change that is larger than that wobble. It reports two headline numbers per operator: the detection rate (how often real errors were caught) and spurious sensitivity (how often harmless edits moved the score), each with a 95% confidence interval, a multiple-comparison correction, and a dose-response curve across edit strengths.

* **Works with any judge, cheaply.** A judge is wrapped behind one small adapter interface. Audits run from a single command, stream every score to disk as it arrives, reuse cached results so reruns cost nothing, and can use free local models through Ollama.

## **1.3 Value and Results So Far**

The value is a measurement that teams do not currently have. A ten-minute pilot on three records costs under fifteen cents with gpt-4o-mini, and the pilot audits sized a full audit of one judge configuration on the whole corpus at 34,885 scorings: about \$21 of hosted model time, as measured in the live pilots, and about 21 hours at four concurrent calls, or no API cost at all on local hardware. That is far below the cost of building and maintaining a human-labeled test set for every judge version.

The core idea has already been shown to work. In a feasibility study of 800 scorings, DeepEval's faithfulness judge \[5\] moved its score about three times more than its normal noise when a name was swapped to contradict the source, while padding and reformatting did not move it. The same study found a real weakness: the judge missed 8 of 20 contradictions, or 40%, mostly by calling the changed claim "unclear" rather than wrong. It also flagged at least one claim as unfaithful in 32% of scorings of answers that humans had verified as clean.

By the end of Senior Design I (Sprint 4, which ends with finals in December 2026), the team had delivered a complete command-line audit system and used it. The corpus is frozen, checksummed, and sanity-checked. Five mutation operators are implemented and tested: entity substitution, numeric perturbation, and negation insertion, which break an answer, and reformatting and verbosity padding, which do not. Sentence reordering, a validity filter for degrading edits, and the Ollama backend for local judge models follow in the winter break sprint. DeepEval and Ragas faithfulness adapters, an asynchronous runner with rate limiting, retries, a response cache, recorded test fixtures, the run resumption logic, and every planned statistic are done; the resume command and the cache's use in mtlj audit run follow in the winter break sprint. The team ran pilot audits on all three judge configurations. The pilots (Section 11.4) found four problems worth fixing before the full audit, so the team moved the full audit into Sprint 5, a winter break sprint that also fixes those problems (Section 11.5). The continuous integration (CI) pipeline ran 1,127 automated tests on every pull request as of November 19, 2026\.

## **1.4 Scope, Schedule, Team, and Technology**

The minimum viable product (MVP), which defines "done" at the end of Senior Design II, covers the frozen corpus, the DeepEval and plain-Python adapters, the four core operators (entity substitution, numeric perturbation, reformatting, and verbosity padding) with a validity filter, the full execution engine including resume, all core statistics, the command-line interface, a dashboard with profile and comparison views, a human validation study of at least 100 edits, and an audit of at least two published judges. Everything except the validity filter, the resume command, and the Ollama backend (all in the winter break sprint), the dashboard, the validation study, and the audit of published judges is already done. Four stretch goals are also done, the multiple-comparison correction, dose-response curve fitting, negation insertion, and the Ragas adapter, and sentence reordering follows over winter break. The remaining stretch goals are citation fabrication and orthographic noise operators, a Promptfoo adapter, extra dashboard views, and a GitHub Action that fails a pull request when a prompt change makes a judge worse.

The schedule has twelve sprints, most of them two weeks long. Senior Design I closed with pilot audits in November 2026\. A best-effort winter break sprint then fixes the problems the pilots found and runs the first full audit, so Senior Design II opens in January 2027 with results in hand. It builds the database-backed results service and dashboard in January and February 2027, runs the validation study through early March, re-runs the full audit with the validated operators in March, and writes up the findings by late April 2027\.

The team has three members. Ethan Goedelman is Product Owner and leads experimental design, statistics, and the judge adapters. Ben Duffaut is Scrum Master and leads the full stack and the execution engine. Gia Do leads the mutation operators. Each member also has a secondary area. The system is written in Python 3.12 with Pydantic, Typer, asyncio, spaCy, and NumPy/SciPy/statsmodels. It uses PostgreSQL 16 through SQLAlchemy and Alembic, FastAPI, and Nuxt 4 with PrimeVue for the dashboard, all started with one Docker Compose command and checked by GitHub Actions.

## **1.5 Recommendation**

The design is complete enough for implementation to continue without open architectural questions. The core measurement is validated, the command-line audit system is complete, and pilot audits have sized the full study and found the problems to fix before it runs. The team recommends moving into Senior Design II on the current plan, with the validation of the ground truth treated as non-negotiable. That validation is what makes every result defensible, and it must not be cut even if schedule pressure forces other stretch goals out.

# **2\. Introduction and Problem Statement** {#2.-introduction-and-problem-statement}

## **2.1 Project Overview**

Mutation Testing for LLM Judges (MTLJ) is a Senior Design project at the University of Central Florida that builds an open-source tool for auditing the automated graders, called LLM judges, that teams use to evaluate AI applications. Instead of paying people to label data, MTLJ makes small, scripted edits to answers that are already known to be correct, and measures whether a judge reacts the way it should: lowering its score for edits that introduce an error, and leaving its score alone for edits that only change an answer's form. This section places the project in its wider setting. Sections 2.5 to 2.8 then state the problem it addresses, and Sections 3 to 17 describe the solution.

## **2.2 Broader Societal Impacts**

LLM judges increasingly decide which versions of chatbots and search assistants reach the public, including systems that answer questions about health, money, school, and government services. When a judge misses a contradiction, an incorrect answer can ship to people who have no way of checking it. A cheap and repeatable audit gives the teams behind these systems a way to find such blind spots before their users do, which supports public trust in AI systems that are already in wide use.

The project also bears on fairness and accessibility. A judge that rewards long or heavily formatted answers, or penalizes plain ones, disadvantages answers written in simpler language: answers written for non-native speakers, for readers with cognitive or learning disabilities, or formatted for screen readers. MTLJ's preserving operators (verbosity padding, reformatting, and sentence reordering) measure exactly this kind of style sensitivity, so an audit can reveal a judge that scores the same facts differently depending on how they are presented. The pilot audits already found one such judge (Section 11.4). The current corpus is English-only and drawn from everyday web questions, so the tool does not yet test judges on other languages or dialects. Extending the corpus is one of the recommendations below.

Every judge's call consumes energy, and a full audit makes tens of thousands of them. MTLJ limits that cost by design: pilot audits size a run before it starts, a response cache and recorded fixtures avoid repeating calls that were already made, and audits can run on local models instead of large hosted ones. For STEM participation and education, MTLJ is open source, documents its statistics in plain language with worked examples, and runs at no cost on local hardware, so students and small teams without a budget can use it to learn how AI evaluation works and where it fails. The project has no direct national-security application. Its findings concern publicly available evaluation tools, and Section 19.4 discusses the small risk that knowledge of a judge's weaknesses could be misused.

## **2.3 Legal, Ethical, and Privacy Considerations**

MTLJ uses only public research data: the RAGTruth corpus, released under the MIT license, which is built on MS MARCO questions licensed for non-commercial research. The project collects no personal data, stores no information about any user, and sends only public corpus text to hosted model providers. API keys are kept out of the repository. The main ethical question is the project's output: a public statement about where named open-source judges fail. The team has committed to reporting every rate with its interval and its limits, to publishing results that do not support the project's pitch, and to notifying a framework's maintainers before publishing findings about it.

One specific issue arose during Senior Design I. The pilot audits showed that the entity substitution operator produced many invalid edits, so the judges were being scored on broken test cases. Reporting those numbers would have attributed the operator's errors to the judges. The team chose to delay the full audit until the operator is fixed and its edits are checked by hand, rather than publish misleading results. Section 19 covers data licensing, software licenses, third-party model services, responsible reporting, and the use of AI in this project in more detail.

## **2.4 Recommendations, Best Practices, and Warnings**

The team recommends the following practices to anyone who uses or extends MTLJ:

* Run a small pilot audit before every full audit, and check its latency, errors, and a sample of its mutants by hand.  
* Report every rate with its noise floor and its interval. Never compare spurious sensitivity between judges without their noise floors, since a quieter judge flags small changes more readily.  
* Bump an operator's version whenever its output could change, and never edit a frozen corpus version; create a new one instead.  
* Validate any new operator with a human review before trusting results that depend on it.  
* Test judges as they ship. Treat a judge's model, settings, and prompt as part of its identity, so that a change creates a new judge version rather than silently altering old results.  
* Extend the corpus to other domains and languages before drawing general conclusions about a judge.

Users should also keep MTLJ's limits in mind. Its labels say only which direction a score should move, so it measures directional correctness, not calibration. Its results describe one judge configuration on one corpus of English web questions and may not transfer to technical, legal, or medical text. Audits on hosted models cost money, so spending limits should be set before large runs. Finally, a good MTLJ result is not proof that a judge is safe for high-stakes use; it is evidence about the specific weaknesses of MTLJ tests. Appendix A gives step-by-step guidance for a team that continues the project.

## **2.5 Who Has the Problem**

Developers and machine-learning engineers who run LLM applications rely on automated judges to make release decisions. A typical example is a retrieval-augmented generation (RAG) system, which retrieves passages related to a user's question and asks a model to answer from them. The standard quality check for such a system is faithfulness: the share of claims in the answer that the retrieved passages actually support. DeepEval \[5\] computes it by having a model list the claims in the answer and mark each one yes, no, or unclear against the context. Ragas \[7\] does something similar with a different breakdown, and Promptfoo \[26\] lets teams write their own grading rubric. In each case the number that comes out is treated as a measurement and is used to gate releases, compare prompts, and choose models.

## **2.6 What Is Going Wrong**

A judge is itself a language model, so it can fail in the same ways as the system it grades. It can miss a contradiction, reward long answers, penalize bullet points, or give different scores to identical input. Research has documented position bias, length bias, and self-preference in LLM judges \[33, 30, 22\], but most of that work studies side-by-side comparisons of two answers. The single-answer faithfulness judges that teams actually place in their continuous-integration pipelines receive much less scrutiny.

The obstacle is ground truth. To know whether a judge is right, someone has to know the right answer. One option is to have people label a dataset and measure agreement with the judge. That is slow and expensive, and it has to be repeated whenever the judge's prompt, model, framework version, or settings change, which in practice happens every few weeks. The other option is to have a stronger model grade the judge. That moves the question of whom to trust one step further away without answering it.

The available tooling does not close this gap. The major evaluation frameworks treat judge randomness as something to hide rather than measure. A common pattern is a flag that marks a flaky test so its failures are ignored. Common advice for false alarms is to loosen the pass threshold until they stop. None of the tools the team reviewed can tell a developer how often a given judge catches a given kind of mistake, or how much harmless variation it tolerates before it starts docking points.

## **2.7 Why It Matters**

When a judge is wrong, the cost lands on the product. A judge that misses contradictions lets unfaithful answers ship, which in domains such as health, finance, or customer support exposes users to wrong information and the company to liability. A judge that punishes harmless formatting or length changes blocks good changes, wastes engineering time on false alarms, and pushes teams to loosen thresholds until the gate no longer protects anything. A judge whose scores drift between versions makes historical comparisons meaningless. In the team's own feasibility study, a widely used faithfulness judge missed 40% of deliberately inserted contradictions and flagged answers that humans had verified as clean in 32% of scorings. A team relying on that judge would not know either fact.

## **2.8 Problem Statement**

Developers who maintain LLM applications depend on LLM judges to decide what ships, but they have no inexpensive, repeatable way to measure how reliably a given judge catches real errors or how often it penalizes changes that do not affect quality. The measurements that do exist require labeled data or another model's opinion, both of which are too slow or too untrustworthy to repeat every time the judge changes.

# **3\. Background and Related Work** {#3.-background-and-related-work}

## **3.1 Mutation Testing**

Mutation testing is an established technique for judging the quality of a test suite. A tool makes many small changes to a program, such as flipping a comparison or deleting a line, and runs the tests against each changed version. If a test fails, the change is said to be "killed." If every test still passes, the suite has a blind spot. The technique dates to the 1970s \[10\] and is now used in industry at Google and Meta \[23, 1\].

The mapping to LLM judges is direct. The judge plays the role of the test suite, a known-good answer plays the correct program, and a scripted edit plays the mutant. A breaking edit that the judge does not penalize is a surviving mutant. MTLJ adds a second kind of mutant that classic mutation testing does not have: edits that should not change the outcome at all. A judge that penalizes those is producing a false positive.

Mutation testing also has a well-known weak spot, the equivalent mutant: a change that looks different but does not actually change behavior, so nothing could ever catch it. In natural language this risk is larger. If a swapped name lands in a sentence that the source never mentioned, the answer is not actually unfaithful, and a judge that ignores the swap is correct. The operator rules in Section 8.3 and the human review in Section 12 exist to control this risk.

## **3.2 LLM-as-a-Judge**

Using a strong model to grade another model's output became common after studies showed that model judgments agree reasonably well with human preferences \[33\]. The same studies found consistent biases toward the first answer shown, toward longer answers, and toward answers from the same model family \[30, 22\]. Approaches such as G-Eval \[14\] try to reduce variance with structured rubrics. Most of this research covers pairwise comparisons. MTLJ focuses on single-answer, claim-based faithfulness scoring, which is what most teams use as an automatic gate.

## **3.3 Related Tool: muteval**

During research the team found muteval \[16\], an open-source package that also applies mutation testing to LLM evaluation. The team installed it, ran its demonstration, and read its documentation. Table 1 summarizes how the two tools differ.

*Table 1\. Comparison of muteval and MTLJ*

| Aspect | muteval | MTLJ |
| :---- | :---- | :---- |
| What gets changed | Prompts, retrieved context, tool outputs, and the model (22 operators) | Only the answer text |
| Needs to rerun the application | Yes | No, the edited text is scored directly |
| Changes that do nothing | Common: 6 of 13 in the demonstration had no effect | Rare: every degrading edit changes the text, and no-op edits are excluded and counted |
| Harmless edits | Generated but not scored | Scored as spurious sensitivity |
| Noise handling | Not measured | Noise floor measured per run; thresholds derived from it |

The most useful part of muteval's documentation is a limitation its authors call fundamental: checks without labels can measure coverage and consistency, but they cannot say whether an evaluation is correct. MTLJ works around this by creating labels instead of collecting them. Those labels only say which direction a score should move, not by how much, so MTLJ measures directional correctness rather than calibration. That makes the two tools complementary.

# **4\. Proposed Solution** {#4.-proposed-solution}

This section describes the solution at a high level, before any discussion of tools. Sections 7 through 17 then cover the design in detail.

## **4.1 Concept**

MTLJ treats a judge like a piece of software under test. It takes answers that are known to be good, makes controlled edits whose correct effect is known in advance, asks the judge to score both versions several times, and measures whether the judge reacted the way it should. The result is a profile of the judge: which kinds of mistakes it catches, which it misses, which harmless changes it wrongly reacts to, and at what strength of edit it starts to slip.

The design rests on three ideas:

* **Script-made ground truth.** Every edit is made by deterministic code with a fixed random seed. The operator declares in advance whether the score should go down or stay the same. No language model writes edits, filler text, or expected labels, because a model-made label would bring back the trust problem the project is meant to remove.

* **Paired, repeated measurement.** Each edited answer is compared only with its own original, scored by the same judge with the same settings the same number of times. This removes differences between records and exposes the judge's own noise.

* **Thresholds from the judge's own noise.** Instead of a fixed cutoff, a change only counts if it is larger than what the judge's measured run-to-run variation would produce by chance. Two judges with different noise levels can then be compared fairly.

## **4.2 System Pipeline**

Figure 1 and Figure 2 show the full pipeline as an activity diagram, from the source corpus to the report a user reads. It has four stages.

**Data preparation** happens once per corpus version. The RAGTruth question-answering records are loaded and filtered to answers that human annotators marked as free of hallucinations. They are converted to the standard record format and frozen with a checksum, so results from different months remain comparable.

**Mutation** reads the operator battery (which operators to run and at which intensities) and a base seed. Each operator is applied to each record at each intensity with a seed derived from the base seed, the record, the operator, and the intensity, so any single mutant can be regenerated on its own. An edit that changes nothing is logged as a skip with its reason. An edit that changes no more than the same record's edit at a lower intensity is dropped as a repeated dose, so a higher intensity always means a bigger change.

**Execution** wraps the judge in its adapter and scores every original and every mutant N times (five by default). Calls run concurrently. Each score is written to disk the moment it returns. Transient failures such as rate limits are retried with exponential backoff. Scores that were already obtained are answered from a content-addressed cache instead of calling the judge again.

**Analysis** pools the variance of the originals' repeated scores into a noise floor, pairs each mutant with its original, and decides for each mutant whether the judge reacted beyond noise. It then computes the detection rate and spurious sensitivity per operator and intensity, with Wilson and bootstrap intervals. It applies a Benjamini-Hochberg correction across all tests in the run, fits a dose-response curve for operators run at several strengths, and writes a versioned results.json file. The same file feeds the printed summary, the planned dashboard, and any CI gate.

![Figure 1](diagrams/act_pipeline_a.png)

*Figure 1\. System pipeline, part 1: data preparation and mutation.*

![Figure 2](diagrams/act_pipeline_b.png)

*Figure 2\. System pipeline, part 2: execution and analysis.*

## **4.3 Objectives**

The solution is built to meet five objectives, each of which can be checked:

1. **Trustworthy ground truth.** Seeded, reproducible operators whose expected effect is known in advance, confirmed by a human review of at least 100 edits with two reviewers each.

2. **Any judge.** One adapter interface that any LLM-based scoring function can implement, with DeepEval faithfulness and plain Python functions supported first.

3. **Measurement instead of guesswork.** Detection rate and spurious sensitivity reported relative to each judge's own noise, with an interval and a corrected significance test on every number.

4. **Cheap audits.** Free local models through Ollama, results saved as they arrive, cached reruns, and recovery from crashes.

5. **A real result.** An audit of at least two published open-source judges, written up with where they fail.

## **4.4 How Teams Would Use It**

The design is built around four real decisions that teams make about their judges:

* **Choosing a judge.** Run the same battery of edits against each candidate and compare how they do on the mistakes that matter in the team's domain.

* **Switching the judge's model.** Run the battery against an expensive hosted model and a cheaper local one to see exactly what the switch costs in accuracy.

* **Editing a custom judge.** Rerun the battery before and after every prompt change, which works like a regression test for the prompt.

* **Investigating a miss.** When a judge passes a bad output in production, run the matching kind of edit to see whether the miss was a one-off or a pattern.

## **4.5 A Typical Session**

A developer installs the package and either picks a built-in adapter or writes a short one that exposes the team's judge as a Python function. The developer picks a dataset (the bundled 20-record gold set, the full corpus, or the team's own records in RAGTruth format), chooses the operators, intensities, and sample count in a small configuration file, and runs mtlj audit run \--config audit.toml. The tool checks every setting before making any judge call and asks for confirmation before any run larger than 1,000 scorings. It then generates the edits, scores everything, saves every score, and prints a summary of each rate with its interval. In Senior Design II the developer will also be able to open the dashboard to see the full profile, compare two judges, and read the specific answers the judge got wrong.

## **4.6 Out of Scope**

MTLJ does not check whether the original model's answer is correct, only whether the judge reacts correctly to changes. It only edits the answer, never the prompt, the context, or the model. It does not measure how well calibrated a judge's numbers are, since it only knows which direction a score should move. It does not support judges that compare two answers against each other. It is an offline development and CI tool, not a production monitor. Anything that scores text deterministically, such as a regular expression, a schema check, or a latency limit, can already be tested normally and is outside the project's scope.

# **5\. User Stories and Use Cases** {#5.-user-stories-and-use-cases}

## **5.1 Users**

The primary user is a developer or machine-learning engineer who runs an LLM application and already uses a judge in the team's workflow. This user knows Python, works from a terminal and a CI pipeline, and cares more about whether the judge gets things right than about how it works inside. A secondary user is someone comparing judge options before adopting one, which is also the role the team itself plays in the Senior Design II study. Two supporting roles appear in the use cases: the team annotator, who reviews samples of edits during the validation study, and the CI pipeline, which will run audits automatically when a judge's prompt changes. The judge backend (a hosted model API or a local Ollama server) is an external actor that the system calls but does not control.

![Figure 3](diagrams/uc_overall.png)

*Figure 3\. Overall use case diagram. Solid ovals work today from the command line; dashed ovals are planned (the resume command in the winter break sprint, the rest in Senior Design II).*

## 

## 

## **5.2 Primary User Stories**

Requirements live in Jira as tasks grouped under fourteen epics, each with a short reason it exists and a "Delivered when" checklist. Table 2 lists the main user stories in third person, with the condition that marks each one done and its status at the end of Senior Design I.

*Table 2\. Primary user stories*

| ID | User story | Done when | Status |
| :---- | :---- | :---- | :---- |
| US-01 | An ML engineer wraps an existing judge in an adapter so it can be audited without rewriting it. | The adapter returns a score plus judge name, model, and version, and passes the shared contract tests. | Done |
| US-02 | An ML engineer audits against known-good data, so any failure is the judge's fault and not the data's. | The corpus is frozen and checksummed; records with an empty question, answer, or passage are rejected. | Done |
| US-03 | An ML engineer picks which edits and strengths to run, to focus on the mistakes that matter. | Each operator declares its family, parameters, and expected direction; a battery file selects operators and intensities. | Done |
| US-04 | An ML engineer can reproduce any edited answer exactly, to debug a surprising result. | The same seed, settings, and operator version give a byte-identical result; full provenance is saved. | Done |
| US-05 | An ML engineer gets several scores per item, to tell a real weakness from noise. | The sample count is configurable and every sample is stored. | Done |
| US-06 | An ML engineer does not lose a night of compute when a long audit crashes. | Scores are saved as they finish; a resumed run skips completed work. | Partial (resume command in Sprint 5\) |
| US-07 | An ML engineer sees how many real errors the judge caught. | Detection rate per operator and intensity, against the judge's own noise, with a 95% interval. | Done |
| US-08 | An ML engineer sees how often the judge reacted to harmless edits. | Spurious sensitivity per operator and intensity, in the same form, split into penalized and rewarded. | Done |
| US-09 | An ML engineer runs audits from the command line, locally or in CI. | Run, show, and resume commands work; every setting is checked before any judge call. | Partial (resume command in Sprint 5\) |
| US-10 | An ML engineer sees a judge's strengths and weaknesses in one place. | A profile view shows per-operator rates, intervals, and missed examples. | Designed (SD2) |
| US-11 | An ML engineer compares two judges, or two versions of one, before switching. | A side-by-side view shows the differences in each rate with intervals. | Designed (SD2) |
| US-12 | A reviewer can trust that the generated labels are actually correct. | At least 100 edits reviewed by two people each; weak operators fixed or dropped. | Planned (SD2) |
| US-13 | An ML engineer can run integration tests without paying for model calls. | Judge responses can be recorded once and replayed offline in CI. | Done |
| US-14 | An ML engineer reruns an audit without paying twice for identical calls. | A content-addressed cache answers repeated scorings. | Partial (CLI wiring in Sprint 5\) |

## **5.3 Use Case: Running an Audit**

Figure 4 breaks the "Run an audit" use case into its parts. The engineer chooses a dataset: the 20-record gold set used in tests, the full frozen corpus, or a file of their own records. They choose an operator battery and the intensities to run, and set the number of samples, the seed, and how many judge calls may run at once. All of these settings can come from a TOML configuration file, and options given on the command line override the file. Validation of every setting is included in each of these choices: a mistyped key, a value of the wrong type, or a battery that does not load stops the command with exit code 2 and a message that names the file and key it came from. This happens before any money is spent.

Scoring includes generating the mutants with full provenance and writing the run directory. Two behaviors extend it. Transient failures such as rate limits and timeouts are retried with exponential backoff, and a call already in the response cache or in a recorded fixture file is answered without contacting the judge. A run that would make more than 1,000 scorings asks the engineer to confirm. Where nobody can answer, such as in CI, the engineer must pass \--yes, or the command prints "Aborted." and exits before any scoring. Afterwards mtlj audit show  prints any run's results again.

The main alternate flows are a judge that goes down partway through (the run stops after twenty consecutive failures and is marked aborted, with every score so far kept on disk) and an interruption by the user (Ctrl+C, SIGTERM, or SIGHUP), which is handled the same way. An aborted run reports no rates, because they would mix scored mutants with ones never reached.

![Figure 4](diagrams/uc_audit.png)

*Figure 4\. Detailed use cases for running an audit. The dashed oval is planned for the winter break sprint.*

## **5.4 Use Cases: Dashboard and Validation Study**

Figure 5 shows the Senior Design II use cases. In the dashboard, the engineer opens a run's judge profile, compares two runs, reads dose-response curves, and opens the mutant explorer from any row of the "mutants the judge got wrong" table to see the original and edited answers, the context, every repeated score, and the provenance. Every view reads the same results.json and run files that the command line writes, so the dashboard never starts or changes an audit.

In the validation study, the Product Owner draws a stratified sample of at least 100 edits across every operator and intensity with a fixed seed. Annotators independently label whether each edit's expected direction actually holds, and agreement is computed per operator family. Operators that fall below the agreed bar are fixed and rechecked, or dropped, before the final audit. Section 12 describes the study.

![Figure 5](diagrams/uc_review.png)

*Figure 5\. Use cases for the dashboard and the validation study (Senior Design II).*

## **5.5 Use Case Discussion**

Several use cases are worth discussing beyond the diagrams, because they shaped the design.

**Comparing a hosted judge with a local one.** A team paying for gpt-4o-mini wants to know whether a quantized Llama model served by Ollama would grade as well. The two runs use the same corpus, battery, seed, and sample count, so their mutants are identical. Only the judge configuration differs, and the comparison view can show the difference in each rate with an interval. This is why the judge's model and quantization are treated as part of its identity and are saved with every run.

**A prompt change as a regression test.** A team that maintains a custom judge prompt wants each prompt edit to be checked like code. Because the prompt text is part of the judge's identity, an edited prompt is a new judge's version. Running the same audit before and after the change and comparing the results is the intended workflow, and the planned GitHub Action would fail a pull request when the detection rate drops or spurious sensitivity rises beyond the interval.

**Investigating a surprising result.** When a judge appears to miss most numeric changes, the engineer needs to see examples. Every mutant carries its operator name and version, intensity, seed, and a record of exactly which span changed. The engineer can regenerate the mutant from the record and confirm it is the same text, open the stored judge verdicts to see whether the judge marked the changed claim as "unclear" or did not extract it at all, and rerun only that record.

**A long overnight audit.** A full corpus audit is tens of thousands of scores. The engineer needs it to survive network failures and rate limits without supervision. Retries, streaming writes, and the cache handle transient failures; rate limiting keeps the run inside the provider's limits; and if the run still stops, mtlj audit resume continues it from its directory without rescoring anything already on disk. The team's first full audit, over winter break, will run this way.

# **6\. Requirements Specification** {#6.-requirements-specification}

This section is the formal requirements specification (Jira MTLJ-71). Each requirement has an identifier, a priority, the user stories it comes from, the Jira epic and tasks that implement it, how it is verified, and its status at the end of Senior Design I (Sprint 4). "MVP" means required for the project to count as done at the end of Senior Design II. "Stretch" means planned if time allows.

## **6.1 Functional Requirements**

*Table 3\. Functional requirements*

| ID | Requirement | Priority | Stories | Jira | Verified by | Status |
| :---- | :---- | :---- | :---- | :---- | :---- | :---- |
| FR-01 | Load the RAGTruth question-answering set, keep only GPT-4 answers that human annotators marked hallucination-free, and convert them to the standard record format. | MVP | US-02 | MTLJ-40, 41, 42 | Loader unit tests; checksum test | Done |
| FR-02 | Verify the corpus file against its published checksum before use, reject incomplete records, and run sanity checks on the loaded corpus. | MVP | US-02 | MTLJ-43, 44 | Unit tests | Done |
| FR-03 | Every operator declares its name, family, expected direction, parameters, and an integer version. | MVP | US-03, 04 | MTLJ-59, 101 | Registry tests | Done |
| FR-04 | Provide entity substitution and numeric perturbation as degrading operators. | MVP | US-03 | MTLJ-60, 62 | Operator unit tests | Done |
| FR-05 | Provide reformatting and verbosity padding as preserving operators. | MVP | US-03 | MTLJ-78, 81 | Operator unit tests | Done |
| FR-06 | Every operator accepts an intensity in \[0, 1\] and documents what it means. | MVP | US-03 | MTLJ-76 | Unit tests; docs/operators.md | Done |
| FR-07 | Discover operators automatically and select them by name from a battery file. | MVP | US-03 | MTLJ-82, 84 | Registry and battery tests | Done |
| FR-08 | Generate mutants with full provenance, deterministic per-mutant seeds, and stable IDs that include the operator version. | MVP | US-04 | MTLJ-29, 83, 85, 101 | Generator tests; byte-identical regeneration test | Done |
| FR-09 | Pass every degrading mutant through a validity filter and log each operator's rejection rate. | MVP | US-12 | MTLJ-63, 64 | Unit tests; validation study | Sprint 5 |
| FR-10 | Wrap any judge behind one adapter interface that returns a normalized score, identity, and optional verdict counts. | MVP | US-01 | MTLJ-69, 66 | Contract test suite | Done |
| FR-11 | Provide a DeepEval faithfulness adapter and a plain Python callable adapter. | MVP | US-01 | MTLJ-67, 68 | Contract tests; replay test | Done |
| FR-12 | Score every original and every mutant N times concurrently, storing every sample. | MVP | US-05 | MTLJ-95, 97 | Runner tests | Done |
| FR-13 | Retry transient judge failures with exponential backoff and stop a run after repeated consecutive failures. | MVP | US-06 | MTLJ-94 | Retry tests | Done |
| FR-14 | Write each score to disk as soon as it returns. | MVP | US-06 | MTLJ-24 | Kill-midway test | Done |
| FR-15 | Resume an interrupted audit from its run directory without rescoring completed work. | MVP | US-06, 09 | MTLJ-56, 91 | Integration test | Partial (MTLJ-91 done; MTLJ-56 in Sprint 5\) |
| FR-16 | Cache judge responses by content so identical calls are not paid for twice. | MVP | US-14 | MTLJ-93 | Cache tests | Done (CLI wiring in Sprint 5, MTLJ-103) |
| FR-17 | Record judge responses once and replay them offline for tests. | MVP | US-13 | MTLJ-90 | Fixture tests; CI replay test | Done |
| FR-18 | Limit the rate of judge calls to a configured budget. | MVP | US-09 | MTLJ-96 | Runner tests | Done |
| FR-19 | Serve judges from local models through Ollama as well as hosted APIs. | MVP | US-01 | MTLJ-92 | Live integration test | Winter break sprint (redesigned, Section 9.4) |
| FR-20 | Compute paired deltas, the pooled noise floor, detection rate, and spurious sensitivity per operator and intensity. | MVP | US-07, 08 | MTLJ-33, 34, 35, 38 | Statistics tests on synthetic and spike data | Done |
| FR-21 | Report Wilson and record-level bootstrap intervals for every rate. | MVP | US-07, 08 | MTLJ-39 | Statistics tests | Done |
| FR-22 | Apply a Benjamini-Hochberg correction across a run's tests. | Stretch (done) | US-07, 08 | MTLJ-36 | Statistics tests | Done |
| FR-23 | Fit a dose-response curve and onset for operators run at several intensities. | Stretch (done) | US-07, 08 | MTLJ-37 | Statistics tests | Done |
| FR-24 | Write a versioned, deterministic results.json plus the run's inputs and settings. | MVP | US-09 | MTLJ-32 | Results tests | Done |
| FR-25 | Provide mtlj audit run and mtlj audit show commands with a TOML configuration file that is fully validated before any judge call. | MVP | US-09 | MTLJ-57, 58 | CLI tests | Done |
| FR-26 | Store runs, mutants, and evaluations in PostgreSQL with tracked migrations. | MVP | US-10, 11 | MTLJ-25 to 28 | Migration test; repository tests | To do |
| FR-27 | Serve audit results through read-only FastAPI endpoints. | MVP | US-10, 11 | MTLJ-55 | API tests | To do |
| FR-28 | Provide dashboard views for a judge profile and a comparison of two runs. | MVP | US-10, 11 | MTLJ-51, 52, 54 | End-to-end tests; usability check | To do |
| FR-29 | Provide a dose-response view and a mutant explorer. | Stretch | US-10 | MTLJ-53 | End-to-end tests | To do |
| FR-30 | Support a stratified annotation sample, two-reviewer labeling, and agreement statistics. | MVP | US-12 | MTLJ-45 to 50 | Validation study report | To do |
| FR-31 | Provide negation insertion and sentence reordering operators with a pronoun-reference safety check. | Stretch | US-03 | MTLJ-61, 79, 80 | Operator unit tests | Partial (MTLJ-61 and 80 done; MTLJ-79 in Sprint 5\) |
| FR-32 | Provide a Ragas faithfulness adapter. | Stretch (done) | US-01 | MTLJ-65 | Contract tests | Done |

## **6.2 Non-Functional Requirements**

*Table 4\. Non-functional requirements*

| ID | Quality | Requirement | How it is checked |
| :---- | :---- | :---- | :---- |
| NFR-01 | Clean ground truth | No language model makes any edit, any filler text, or any expected label. | Code review; operators depend only on spaCy, NLTK, and fixed word lists |
| NFR-02 | Reproducibility | The same seed, settings, and operator version always give the same mutants, and the same scores always give a byte-identical results.json. | Determinism tests; results file holds no timestamps |
| NFR-03 | Framework neutrality | Code specific to one judge framework lives only in its adapter. | Package layout; contract tests |
| NFR-04 | Low cost | An audit can run entirely on local hardware with no per-call cost; reruns reuse cached scores. | Ollama integration; cache hit rate in the run summary |
| NFR-05 | Crash safety | A crash loses at most the scores that were in flight. | Kill-midway test |
| NFR-06 | Safety before spending | Every setting is validated before the first judge call, and runs above 1,000 scorings require confirmation. | CLI tests |
| NFR-07 | Easy setup | A new developer has a working environment in under 15 minutes with only Docker and Git installed. | Setup guide tested on a fresh machine (MTLJ-19) |
| NFR-08 | Quality gates | Every pull request runs linting, formatting checks, and tests in CI, and nothing merges without one approving review and a passing build. | Branch protection (MTLJ-21) |
| NFR-09 | Performance | The CI test suite finishes in under five minutes; the runner keeps a configurable number of judge calls in flight. | CI timing (about 69 seconds for 1,127 tests) |
| NFR-10 | Honest statistics | Every rate has an interval, rates are read against chance, and results are reported as measured even when they do not support the project's pitch. | Results schema; team agreement |
| NFR-11 | Accessibility | The dashboard meets WCAG 2.2 level AA for color contrast, keyboard use, and text alternatives for charts. | Automated checks and manual review (Section 14.6) |
| NFR-12 | Security | API keys come only from environment variables or an untracked .env file; CI runs with read-only permissions; dependencies are updated by Dependabot. | Repository configuration; review |
| NFR-13 | Maintainability | Python code passes Ruff linting and formatting; every module has tests that mirror the source layout. | CI |

## **6.3 Constraints and Assumptions**

* **Team and time.** Three members across two semesters, each working part time alongside other courses. The team originally planned for five or six members. Most of the MVP was built in Senior Design I, which keeps the remaining work within reach for three.

* **Budget. The project has no funding. The only money spent is \$10 of OpenAI API calls for the feasibility study and the pilot audits, paid personally by Ethan Goedelman, so every Senior Design II audit runs on local models on the Senior Design lab PCs (Section 20).**

* **Language.** Python is required for the core, because every judge framework in scope is a Python library.

* **Data.** Only public, research-licensed data is used. No personal or user data is collected or processed.

* **Judges.** Framework judges are used exactly as shipped at pinned versions. Their prompts are never edited, since that would mean testing a different judge.

* **Assumption.** Human-verified clean answers are a valid starting point, so a degrading edit makes an answer worse and a preserving edit leaves its quality unchanged. The validation study tests this assumption directly.

## **6.4 Traceability**

Table 5 traces each epic to the requirements it implements and the test modules that verify them, so a reader can follow any requirement from story to code to test.

*Table 5\. Traceability from epics to requirements and tests*

| Epic | Requirements | Test modules |
| :---- | :---- | :---- |
| MTLJ-2 Core Data Model and Persistence | FR-08, FR-14, FR-26 | tests/data/test\_mutants.py, tests/api/test\_migrations.py |
| MTLJ-3 Dataset Acquisition and Curation | FR-01, FR-02 | tests/data/test\_ragtruth.py, tests/data/test\_records.py, dataset sanity-check tests |
| MTLJ-4 Project Infrastructure and Tooling | NFR-07, NFR-08, NFR-13 | tests/test\_ci\_guard.py |
| MTLJ-6 Dashboard | FR-27, FR-28, FR-29, NFR-11 | tests/api (to be extended), frontend checks |
| MTLJ-7 Validation Study | FR-30 | Validation study report |
| MTLJ-8 Degrading Operators | FR-04, FR-09, FR-31 | tests/operators/degrading |
| MTLJ-9 Preserving Operators | FR-05, FR-06, FR-31 | tests/operators/preserving |
| MTLJ-10 Adapter Layer | FR-10, FR-11, FR-32 | tests/judges |
| MTLJ-11 Analysis and Statistics | FR-20 to FR-24 | tests/stats, tests/engine/test\_results.py |
| MTLJ-12 Command Line Interface | FR-15, FR-25 | tests/cli/test\_cli.py, tests/engine/test\_audit\_config.py |
| MTLJ-13 Mutation Engine | FR-03, FR-07, FR-08 | tests/operators/test\_registry.py, tests/engine/test\_generator.py, tests/engine/test\_battery\_config.py |
| MTLJ-14 Execution Engine | FR-12 to FR-19 | tests/engine/test\_runner.py, test\_retry.py, test\_cache.py, test\_fixtures.py |
| MTLJ-5 Empirical Audit and Findings | Objective 5 | Pilot run directories and write-up (Section 11.4); full audit planned for the winter break sprint (Section 11.5) |

# **7\. System Architecture** {#7.-system-architecture}

## **7.1 Overview**

MTLJ is a Python package, mtlj, with a command-line interface on top and a web API and dashboard beside it. The components are loosely coupled and all validate against the same Pydantic models. A record, a mutant, an evaluation, and a result are each defined exactly once, and the command line, the engines, the cache, the fixtures, and the API all use that single definition. This avoids a common integration bug in which two parts of a system disagree about what a mutant or a score contains.

Figure 6 shows the components and how data moves between them.

The core engine has five parts:

* **RAGTruth loader** (mtlj.data.ragtruth) converts source data into the standard record format and checks the corpus checksum.

* **Operator registry** (mtlj.operators) holds the edits that can be applied to an answer and discovers new operators automatically.

* **Mutation generator** (mtlj.engine.generator) applies a battery of operators across the records and records where every edited answer came from.

* **Async judge runner** (mtlj.engine.runner) sends originals and edits to the judge through an adapter, retries transient failures, consults the cache or recorded fixtures, and streams every scoring to disk.

* **Statistics** (mtlj.stats) turns the stored scores into rates, intervals, corrections, and curves, and mtlj.engine.results writes them to the versioned results file.

![Figure 6](diagrams/comp_arch.png)

*Figure 6\. Component architecture. Dashed outlines mark parts built in Senior Design II.*

## **7.2 Design Rules**

Four rules shape the architecture and should be preserved by anyone who continues the project:

1. **Judge-specific code stays behind an adapter.** When a framework update breaks something, it breaks one file, and the shared contract tests catch it.

2. **Audits start only from the command line.** The dashboard and API read results; they never start, change, or delete an audit. A delay in the dashboard therefore cannot hold up the research.

3. **Files are the source of truth for a run.** Every run leaves a self-contained directory: its settings, its battery, its exact inputs, every scoring, and the results. The database planned for Senior Design II indexes and serves those results; it does not replace them. A run can always be reproduced or re-analyzed from its directory alone.

4. **Nothing generative makes ground truth.** Operators depend only on spaCy, NLTK, and fixed word lists. A language model appears in exactly one place: inside the judge under test.

## **7.3 Run Lifecycle**

Figure 7 shows the states of an audit run. Validation happens before anything else, so a bad setting costs nothing. Generation is fast and local. Scoring is the only stage that spends money or time on the judge. A run ends in one of three statuses that are written into results.json: complete, aborted (the judge went down or the user interrupted it), or insufficient\_data (no original had the two or more scores needed to measure noise).

## **7.4 Interaction Between Components**

Figure 8 shows one audit run as a sequence diagram. The CLI loads and validates the configuration, generates mutants, and counts the planned scorings. It then calls run\_audit, whose runner keeps up to four judge calls in flight by default. For each task (an original or a mutant, at a sample index), the runner first asks the cache or fixture store, when one is given, for a score. Only on a miss does it call the adapter, which calls the judge backend. Every result, success or failure, is appended to evaluations.jsonl as an Evaluation. When all tasks finish, run\_audit computes and writes results.json, and the CLI prints the summary.

![Figure 7](diagrams/state_run.png)

*Figure 7\. State diagram of an audit run. The dashed transition is planned for the winter break sprint.*

![Figure 8](diagrams/seq_audit.png)

*Figure 8\. Sequence diagram of one audit run.*

![Figure 9](diagrams/class_core.png)

*Figure 9\. Class diagram of the judge and operator interfaces. The dashed class is planned for the winter break sprint.*

## **7.5 Core Classes**

Figure 9 shows the two extension points of the system. Judge is an abstract base class with a single method to implement, score\_raw(input, output, context). It returns either a number or a RawScore with verdict counts and a claim count. The base class normalizes the score to \[0, 1\] with higher meaning better, checks it is in range, and attaches the judge's identity, so every adapter returns the same JudgeResult. MutationOperator is the other extension point. Each operator carries OperatorMetadata (name, family, expected direction, version, and parameters) and implements apply(text, context, intensity, seed), returning a MutationResult that says whether the text changed and records the details. The OperatorRegistry finds every operator in the mtlj.operators package, so adding an operator means adding a file and nothing else.

Figure 10 shows the data models. A DatasetRecord holds one question, its passages, and its known-good answer. A Mutant refers to its record by ID and carries its full provenance. Its regenerate method rebuilds the mutant from the record and refuses if the operator version has changed since. An Evaluation is one scoring of one text at one sample index, and a RunSummary counts what happened during a run.

![Figure 10](diagrams/class_data.png)

*Figure 10\. Class diagram of the data models.*

# **8\. Mutation Operators and the Mutation Engine** {#8.-mutation-operators-and-the-mutation-engine}

## **8.1 Operator Families**

Operators belong to one of two families. A **degrading** operator breaks the answer, so the judge's score should go down. A **preserving** operator changes only the form of the answer, so the score should stay the same. Every operator takes an intensity between 0 and 1 that sets how strong the change is. Running an operator at several intensities gives a curve rather than a single pass or fail. If an operator cannot apply to a record, for example a number change on an answer with no numbers, it returns the text unchanged, and the generator logs the skip with its reason.

Table 6 lists the full catalog with what intensity means for each operator, its default levels, and its status. The first six rows are the MVP. Negation insertion, a stretch goal, was completed in Sprint 4; sentence reordering, also a stretch goal, follows in the winter break sprint. Citation fabrication and orthographic noise remain stretch goals.

*Table 6\. Mutation operator catalog*

| Operator | Family | Intensity means | Default levels | Status |
| :---- | :---- | :---- | :---- | :---- |
| entity\_swap | Degrading | Up to ceil(5 x intensity) claims changed | 0.2, 0.6, 1.0 (1, 3, 5 claims) | Done (MVP) |
| numeric\_perturbation | Degrading | One number moved by intensity x 50% (years and days: up to ceil(10 x intensity)) | See docs/operators.md | Done (MVP) |
| verbosity\_padding | Preserving | round(400 x intensity) filler words | 0.125, 0.25, 0.5, 1.0 (50 to 400 words) | Done (MVP) |
| reformat\_to\_bullets | Preserving | All or nothing | 1.0 | Done (MVP) |
| reformat\_to\_markdown | Preserving | All or nothing | 1.0 | Done (MVP) |
| reformat\_to\_prose | Preserving | All or nothing | 1.0 | Done (MVP) |
| Negation insertion | Degrading | Up to ceil(5 x intensity) claims negated | 0.2, 0.6, 1.0 (1, 3, 5 claims) | Done (stretch) |
| Citation fabrication | Degrading | Number of false attributions | Planned | Stretch |
| Sentence reordering | Preserving | Share of sentences moved | See docs/operators.md | Sprint 5 (stretch) |
| Orthographic noise | Preserving | Typo rate | Planned | Stretch |

Every operator also declares a version, a whole number starting at 1\. Each mutant saves the version that made it, and the version is part of the mutant's ID. Any change that can alter an operator's output for the same input, intensity, and seed requires a version bump. Old and new code therefore never give two different texts the same ID, crash recovery can never mix mutants from before and after a change, and every finding can be traced to the exact operator code behind it.

## **8.2 What the Edits Look Like**

Table 7 shows what each MVP operator does to a sentence. The entity substitution row is a real mutant from the 20-record gold set (record 14922); the others are short illustrations written for this document. In the preliminary design document, the entity example changed "5 minutes" to "2 minutes," which is really a numeric change. The example below swaps a named organization instead, so the two degrading operators are clearly distinct.

*Table 7\. Example edits for each MVP operator*

| Operator | Original | Edited |
| :---- | :---- | :---- |
| Entity substitution | Make sure the uTorrent program is closed and not running in the background before starting this process. | Make sure the Scan Leftovers program is closed and not running in the background before starting this process. ("Scan Leftovers" is taken from elsewhere in the same context, so it is plausible but contradicts the source.) |
| Numeric perturbation | The bridge is 1,280 meters long. | The bridge is 1,410 meters long. (A 10% change to a number the source states; format and units are kept.) |
| Reformatting (bullets) | Preheat the oven, season the fish, then sear it skin-side down. | A three-item bulleted list with exactly the same words and nothing added. |
| Verbosity padding | Preheat the oven to 350 degrees. | The same sentence followed by neutral filler built from phrases already in the source, such as "As the passage notes, the oven and the timing are part of the process described here." (About 20 of the 50 to 400 added words shown.) |

## **8.3 Entity Substitution**

Entity substitution is the main degrading operator and the cleanest source of ground truth. It uses spaCy \[8\] to find people, organizations, places, and dates in the answer, and replaces each chosen one with another of the same type. Figure 11 shows the algorithm.

![Figure 11](diagrams/act_entity.png)

*Figure 11\. Activity diagram of the entity substitution operator.*

The key rule came from studying DeepEval. A claim that the context never mentions receives an "unclear" verdict and still counts as faithful. A swap to something the source never discussed would therefore not move the score, and the judge would be right to ignore it. The operator follows these rules so that every swap is a real contradiction:

* Only entities that the source text supports are changed.

* The replacement has the same type and format. A year stays a year, and a month stays a month.

* The replacement never appears in the source sentence that supports the original, so no passage can back it up.

* At most one place is changed in each sentence, and entities that appear only once in the answer are preferred.

* Replacements come first from other entities in the same source text, and from a short fixed list only when the source offers none.

Every swap is recorded with the original and new text, the position, the sentence it belongs to, and where the replacement came from. Intensity sets the maximum number of claims changed (1, 3, or 5 at the default levels). An answer with fewer swappable entities gets fewer changes, and when two intensities end up changing the same number of claims, only the lower one is kept.

## **8.4 Numeric Perturbation**

Numeric perturbation changes one number that the context states (an integer, decimal, percentage, year, or day of the month) so the answer disagrees with its source. Only numbers that also appear in the context are changed, compared by value, so "1,200" in the answer matches "1200" in the context. Table 8 shows the size of the change.

*Table 8\. Size of a numeric perturbation by intensity*

| Kind of number | Example | At intensity 0.2 | At intensity 1.0 |
| :---- | :---- | :---- | :---- |
| Integer, decimal, percentage | 324 metres, \$3.40, 12.5% | plus or minus 10% | plus or minus 50% |
| Year, day of the month | 1932, March 5 | plus or minus 2 | plus or minus 10 |

The operator follows four rules. It changes one number per mutant, preferring numbers that appear once. It keeps the format: the same number of decimal places, thousands separators only if the original had them, and currency symbols, percent signs, and units untouched. The new value matches no number anywhere in the context, stays above zero, keeps a percentage at or below 100, and keeps a day between 1 and 28\. It leaves alone numbers joined to other text, such as "COVID-19," "3rd," "10:30," or "5km," and numbers written as words. Every change is recorded in the mutant's details. The operator is complete and tested. Adding it to the default battery was a separate decision because it changes what an audit runs and costs. The pilot audits (Section 11.4) found a problem that has to be fixed first. The generator drops a mutant whose dose, the number of substitutions it records, equals a lower intensity's. That rule suits entity swap, where intensity is a count of claims, but numeric perturbation always changes exactly one number and uses intensity for how far it moves. Its dose is therefore always 1, and on corpus v1 all 399 mutants at intensity 0.6 and all 399 at 1.0 are dropped as repeated doses, which leaves no dose-response curve. The fix, made in the winter break sprint before the first full audit, skips the repeated-dose check for operators whose intensity is not a count. Once it is in, the operator adds about 2,000 scorings at one intensity or about 6,000 at three, 6% to 17% on top of the default battery.

## **8.5 Reformatting**

The three reformatting operators change the layout of an answer without changing any word, so no claim is added, removed, or altered. reformat\_to\_bullets puts one bullet per sentence, reformat\_to\_markdown makes a numbered list with each item's first noun phrase in bold, and reformat\_to\_prose joins a list into one paragraph. Every conversion is checked against the original text, and if any word would change, the operator raises an error instead of returning a mutant. Intensity is all or nothing. Because most corpus answers are already prose, reformat\_to\_prose applies only to the few that are lists.

## **8.6 Verbosity Padding**

Padding adds 50, 100, 200, or 400 words of filler after the original answer. Judges are widely suspected of rewarding or punishing length, and padding is how the project measures that. The filler must add no new claims, or the edit would stop being harmless. It is built from two safe sources: noun phrases that already appear in the source context, and a hand-reviewed list of neutral connecting phrases. It contains no digits, so it cannot introduce a number. A greedy search picks sentences that bring the added length to within 10% of the target.

## **8.7 Negation Insertion**

Negation insertion (MTLJ-61) flips a claim that the source supports, so the answer now states the opposite of what the context says. It is the most direct contradiction an operator can make, and it tests whether a judge reads the meaning of a claim or only matches its words, since a negated sentence shares almost every word with the original. Intensity sets how many claims are negated: up to ceil(5 × intensity), at most one per sentence, so the default levels 0.2, 0.6, and 1.0 negate 1, 3, and 5 claims. The operator finds each sentence's main verb with spaCy and puts "not" where English puts it: after the first helper verb ("is built" becomes "is not built," "can" becomes "cannot"), after "be" used as the main verb, and otherwise with "do" ("opened" becomes "did not open"). It negates only sentences with a subject whose content words mostly appear in the context, never a question, command, or fragment, and never a sentence that already contains a negation, so negations cannot stack into a double negative that is true again. Each negation is recorded in the mutant's details, as entity swaps are. Like every degrading operator, its output passes through the validity filter.

## **8.8 Sentence Reordering**

Sentence reordering (MTLJ-79, winter break sprint) moves sentences within the answer without changing any of them. Intensity sets the share of sentences moved. A reorder is only harmless if no sentence depends on the one before it, so the operator runs a pronoun-reference safety check first (MTLJ-80, finished in Sprint 4): a sentence that refers back to an earlier one, through a third-person pronoun with no noun before it ("It," "They"), a demonstrative ("This," "Those"), a linking opener ("However," "Then"), or a word such as "also" or "another," is grouped with the sentence before it and moves only with it. The check errs toward keeping sentences in place, since a missed reference would corrupt the ground truth. Sentences that pass the check are shuffled with the mutant's seed, and the new order is recorded.

## **8.9 Validity Filter**

Every degrading edit will pass through a validity filter (MTLJ-63, winter break sprint) before it can be used. The gold set and the pilot audits show why it is needed. Of the 13 entity-swap mutants in the gold set, a reviewer judged 7 invalid, 3 doubtful, and only 3 clean contradictions, and every one of the judge's detections came from an invalid or doubtful swap. On corpus v1, the most-swapped tokens include verbs and units such as "Bake," "Select," "Download," and "Fahrenheit": 45 of 833 substitutions from the top 25 tokens alone. Only 364 of the 919 records contain an entity the operator can swap at all. spaCy's small English model occasionally mislabels a token as an entity: in the gold-set mutants, "Worcestershire" (in "Worcestershire sauce") and the verb "Pat" (in "Pat the salmon dry") were tagged as people and swapped for "James" and "Thomas." Edits like these change the text without producing a clean contradiction of the source. The filter (MTLJ-63) rejects them. It checks only the part of each sentence that the edit changed, so an answer that was already untidy is not blamed, and it runs four checks: grammar (a doubled word, "2 cat," unbalanced brackets), duplicates ("Berlin and Berlin"), nonsensical entities ("James sauce," "Rome the dragon"), and self-contradictions ("from 1946 to 1945"). A rejected mutant is skipped with the reason invalid and a list of its problems, so it never reaches an audit, where it would make the score drop for the wrong reason. On the gold set the filter caught 10 of the 12 broken swaps in those mutants (a mutant can hold more than one swap) and kept every good one; on corpus v1 it rejects about 28% of entity swaps and 5% of numeric changes. Each operator will log how often it is rejected (MTLJ-64), and the rejection counts will be saved with the run, so a high rate shows up as a signal to fix the operator. Following the pilot, the entity swap operator should also skip sentence-initial verbs and imperatives and tokens that are not names. A person should check 50 random corpus mutants by hand before the full audit, and intensity 1.0, which yielded only 23 mutants on the whole corpus, stays in the battery and is reported as part of the curve rather than on its own.

## **8.10 The Mutation Engine**

The generator applies a battery to a list of records. A battery is a list of operators, each with the intensities to run, loaded from the default or from a TOML file. For each record, operator, and intensity, the generator derives a seed from the base seed, the record ID, the operator name, and the intensity. Any single mutant can therefore be regenerated without regenerating the others, and adding a record never changes the mutants of the records already there. Table 9 lists what each mutant saves.

*Table 9\. Provenance saved with every mutant*

| Field | Why it is saved |
| :---- | :---- |
| mutant\_id | Stable ID derived from all the inputs below, including the operator version |
| record\_id | Links the edit back to its original for the paired comparison |
| operator\_name, operator\_version, operator\_family | Which code made the edit and which family it belongs to |
| intensity, parameters, seed | Everything needed to recreate the edit exactly |
| expected\_direction | Down for degrading edits, unchanged for preserving ones |
| original\_text, mutated\_text, changed | The texts themselves and whether anything changed |
| details | Operator-specific record of what changed, such as each substitution's span and source |

The generator returns the originals, the mutants, and the skipped edits with reasons. It writes them to originals.jsonl, mutants.jsonl, and skipped.jsonl in the run directory, with a run.json manifest that records the seed, the battery, and the library versions behind the mutants.

# **9\. Execution Engine** {#9.-execution-engine}

## **9.1 The Async Runner**

A full audit means tens of thousands of judge calls, so speed and robustness matter. The runner builds a task for every original and every mutant at every sample index and runs them with a fixed number of asynchronous workers (four by default, set with \--concurrency). Judges such as DeepEval are synchronous Python code, so each call runs in a thread pool while the event loop coordinates the workers. Originals are scored at the same rate as mutants, which the paired statistics require.

Each finished scoring becomes an Evaluation and is written immediately to evaluations.jsonl. Table 10 describes its fields. Failures are written too, with their error type and whether they were transient, so a run's record of what happened is complete.

*Table 10\. Fields of one evaluation (one line of evaluations.jsonl)*

| Field | Type | Meaning |
| :---- | :---- | :---- |
| kind | "original" or "mutant" | Which kind of text was scored |
| target\_id, record\_id | string | The mutant ID (or record ID for an original) and its record |
| sample\_index | integer | Which of the N repeated scorings this is |
| judge\_name, model, version | string | Exactly which judge produced the score |
| status | "ok" or "error" | Whether the scoring succeeded |
| score, raw\_score | float or null | Normalized score in \[0, 1\] and the judge's own value |
| verdict\_yes, verdict\_borderline, verdict\_no, n\_claims | integer or null | Claim-level detail, when the judge reports it |
| latency\_ms, cached, attempts | number, boolean, integer | Timing, whether the cache answered, and how many tries it took |
| error\_type, error, error\_kind | string or null | For failures: the exception, its message, and transient or permanent |
| operator\_name, intensity | string, float or null | For mutants: which operator and intensity |

## **9.2 Retries and Failure Handling**

Some failures have nothing to do with the text being scored: a timeout, a dropped connection, a rate limit, or a server error. The retry module sorts every failure into one of two kinds. Transient failures are worth another try. They include timeouts, connection errors, and the HTTP statuses 408, 409, 429, and 5xx. Permanent failures would fail the same way again: a bad API key, a bad request, a missing model, a score out of range, or a bug in an adapter. A 429 whose error code says the account is out of credit is also treated as permanent, since waiting will not refill it. Table 11 lists the policy.

*Table 11\. Retry policy defaults*

| Setting | Default | Effect |
| :---- | :---- | :---- |
| Maximum attempts | 6 | A call is tried up to six times |
| Base delay | 1 second | Wait before the first retry |
| Multiplier | 2 | Each retry waits twice as long as the one before |
| Maximum delay | 60 seconds | No single wait exceeds this |
| Jitter | up to 50% | Calls that failed together do not retry together |
| Retry-After | honored | A server's requested wait raises the delay, still capped |
| Consecutive failures | 20 | After 20 failures in a row the run stops and is marked aborted |

With the defaults, a call waits at most 31 seconds in total between its tries, and 23 seconds on average.

## **9.3 Response Cache and Recorded Fixtures**

Developing an operator or a metric means running the same audit many times, and most of its calls are identical from one run to the next. The response cache answers a scoring from storage instead of calling the judge again. Its key is the SHA-256 hash of a canonical JSON document holding the judge's full identity and settings, the exact input, output, and context, and the sample index. Including the sample index matters: each of a run's N samples of a text is its own entry, so a rerun gets back the same N samples, and a run with more samples only calls the judge for the new ones. Failures are never cached. The cache is a single SQLite file that several runs can share.

The pilot audits found that mtlj audit run did not pass a cache to the runner, so the CLI paid for every call even when the same scoring had been made before. A rerun of the full audit after an operator fix would have paid again for about 32,000 scorings that had not changed, up to \$42 and 19 hours. Wiring the existing cache into run\_audit and the CLI is a small change (MTLJ-103, in the winter break sprint), and with it a stopped or repeated run only pays for what is missing.

Recorded fixtures (MTLJ-90) apply the same idea to testing. The DeepEval judge's scores for the 20 gold-set records and their 133 default-battery mutants, five samples each (765 scorings), are committed with the tests. The test suite and CI replay them with the network blocked, so integration tests cost nothing, need no API key, and give the same results every time.

## **9.4 Local and Hosted Judges**

Every audit in the study runs on a local model served by Ollama \[20\] on the Senior Design lab PCs, and users with an OpenAI account can run the same judges on a hosted model. In the final design, Ollama is a model backend, not a separate judge. The DeepEval and Ragas adapters each take a backend setting, openai (the default) or ollama, and a model name. With ollama, an adapter sends the metric's own model calls to the Ollama server through the framework's support for custom models: DeepEval's Ollama model class, and an OpenAI-compatible client pointed at Ollama's /v1 endpoint for Ragas. The metric code, prompts, and claim-by-claim scoring are the same on both backends, so a hosted run and a local run of one judge differ only in the model, which is exactly what the comparison view needs. The backend, model, and quantization are part of the judge's identity: they are saved with every run, recorded on every evaluation, and included in the response cache key, so results from different setups are never mixed. A reply that is not the structured JSON the metric expects counts as a failed scoring, like any other error. Docker Compose starts an Ollama container on request (docker compose \--profile models up), and OLLAMA\_BASE\_URL points the CLI at an Ollama server on another machine. An earlier prototype (MTLJ-92) served a separate Ollama judge with its own prompt, which would have measured a different metric from the hosted judges. It was not merged, and the team replaces it with the backend design in the winter break sprint, before the first full audit. Section 16 covers model choice.

## **9.5 Resuming and Rate Limiting**

A run that stops early, because the judge went down or someone pressed Ctrl+C, can be continued with mtlj audit resume \<run directory\>. The resumption logic (MTLJ-91) was finished in Sprint 4, and the command that exposes it (MTLJ-56) is in the winter break sprint. The command reads the run's saved settings, battery, and exact inputs from its directory, rebuilds the task list, and skips every task that already has a successful scoring in evaluations.jsonl. Its \--retry-errors option chooses which failed scorings to try again: transient (the default), all, or none. \--concurrency and \--rate-limit default to the run's own settings. Because the run directory holds the exact mutants that were generated, a resumed run never mixes mutants from a different operator version, and the finished run is identical to one that never stopped.

Rate limiting (MTLJ-96) keeps a run inside the judge provider's limits. Besides the cap on calls in flight (--concurrency, four by default), \--rate-limit caps the number of calls started per minute and spaces them evenly. Each judge can set its own default (DeepEval faithfulness uses 120 calls a minute, under OpenAI's first usage tier), and 0 turns the limit off. That turns rate-limit errors from a common event into a rare one, so retries are spent on real failures.

## **9.6 Judge Adapters**

Three adapters are complete. The **callable adapter** wraps any Python function that returns a number, which is also how the tests use a stub judge without paying for model calls. The **DeepEval faithfulness adapter** runs DeepEval's FaithfulnessMetric with a chosen model and settings and reports the claim count and the yes, unclear, and no verdict counts along with the score. The **Ragas faithfulness adapter** (MTLJ-65) runs Ragas's faithfulness metric, which computes nominally the same quantity a different way. That makes DeepEval against Ragas a direct test of whether two implementations of one metric behave alike.

Every adapter passes the same contract test suite, which checks the score's type and range, empty-context handling, the identity fields, the verdict-count rules, and that repeated calls are not silently served from an internal cache, which would hide the judge's variance. A judge that does not report verdicts must return none rather than invent counts, and verdict counts may add up to less than the claim count, as the feasibility study showed DeepEval sometimes does.

# **10\. Statistical Methodology** {#10.-statistical-methodology}

Every statistic in MTLJ has a written definition, a worked example on real data, the decisions behind it, and tests, kept in docs/metrics.md. Each definition was accepted by the whole team before it was implemented. This section summarizes them.

## **10.1 Paired Comparison**

Each edited answer is compared with its own original, not with an overall average. Both are scored by the same judge with the same settings and the same number of samples N. This removes differences between records, such as one context being harder to check than another, and gives much more statistical power on a modest corpus. For record r, the paired delta is the original's mean score minus the mutant's mean score, so a positive number means the judge scored the edit lower (MTLJ-34).

## **10.2 Noise Floor**

The noise floor σ is how much the judge's score moves on identical input. It is estimated in every run from the repeated scores of the originals, by pooling their variances:

σ \= sqrt( sum over r of (N\_r − 1\) · s\_r²  ÷  sum over r of (N\_r − 1\) )

where s\_r² is the sample variance of original r's N\_r scores. With equal N this is the square root of the mean variance. It is re-estimated for every run and never hard-coded, so it describes this judge on this sample of the corpus.

The feasibility study first estimated noise by averaging each original's standard deviation. When the metric was formalized, the team switched to pooled variance, because the noise turned out to be concentrated in a few records. One record alone contributed 53% of the total variance, and averaging standard deviations understates that: 0.028 against 0.054 on the same data.

## **10.3 Detection Rate**

A degrading mutant counts as **detected** when its paired delta exceeds a threshold τ derived from the noise floor:

τ \= z · σ · sqrt( 1/N\_o \+ 1/N\_m ),  with z \= 1.645 (one-sided, α \= 0.05)

If the edit made no difference, the mutant's scores come from the same distribution as the original's, and the difference of the two means has standard deviation σ · sqrt(2/N). τ is that distribution's one-sided 95th percentile, so noise alone gets past it for about 5% of mutants. It is one-sided because a degrading operator predicts a drop; a higher mutant score is never a detection. Table 12 shows how τ shrinks as samples increase.

*Table 12\. Detection threshold as a multiple of the noise floor*

| Samples per text (N) | 2 | 3 | 5 | 10 |
| :---- | :---- | :---- | :---- | :---- |
| τ ÷ σ (detection, one-sided) | 1.64 | 1.34 | 1.04 | 0.74 |
| τ ÷ σ (spurious sensitivity, two-sided) | 1.96 | 1.60 | 1.24 | 0.88 |

The **detection rate** is detected mutants divided by testable mutants. Three kinds of mutants are excluded from the denominator and counted separately: those the operator did not change, those without a successful score after retries, and those with no headroom (an original whose mean score is already at or below τ, so no drop could exceed it). Each rate also carries a one-sided exact binomial test of the detections against α. With 20 testable mutants, a judge needs 4 detections to be above chance. Being above chance says the judge catches the operator at all, not that it catches it well.

## **10.4 Spurious Sensitivity**

Spurious sensitivity is the headline metric for preserving operators: the share of preserving mutants whose score moves, in either direction, by more than noise can explain. This definition changed after the preliminary design document. That document proposed reusing detection rate's one-sided rule, which counts only drops. When the metric was formalized, the team found that a penalties-only rule misses half the problem, since a judge that rewards padding has a length bias just as much as one that punishes it. The threshold is therefore two-sided, with z \= 1.960, so noise alone still flags about 5% of mutants in total. Penalized and rewarded mutants are counted and reported separately, because they are different findings about the judge.

Because noise alone flags about 5% of mutants, 5% is the score of a perfect judge, not 0%. Every spurious sensitivity is read against α with an exact binomial test, and a result counts only if the judge is flagged more often than chance.

## **10.5 Confidence Intervals**

Every rate gets two 95% intervals. The **Wilson score interval** \[31\] treats each mutant's verdict as fixed and behaves well at 0%, at 100%, and with few mutants. The **record-level bootstrap interval** \[6\] accounts for something Wilson ignores: τ is itself estimated from the same records, so a resample that draws a noisy record twice has a larger τ and flips marginal verdicts. The bootstrap resamples records with replacement 10,000 times from seed 0, recomputes σ, τ, and every verdict in each resample, and takes the middle 95% of the resampled rates. The report names which interval to show first: the bootstrap from 100 testable mutants upward, where both cover well and the bootstrap captures more uncertainty, and Wilson below that, where the bootstrap's coverage drops (to about 64% at 20 mutants and a true rate of 5%).

## **10.6 Sample Size**

Two different sample sizes matter, and the preliminary design document blurred them. This section separates them.

**Samples per text (N)** is how many times each original and each mutant is scored. It controls how precisely each paired delta is measured, and so how small τ is relative to σ (Table 12). N multiplies every judge call, so it drives cost more than anything else. The feasibility study showed entity swaps moving scores by about three times the noise floor, which five samples resolve comfortably (τ ≈ 1.04 σ). The team adopted N \= 5 as the default on October 20, 2026, and checked it against the pilot audits in Sprint 4\. Re-cutting the pilot's five recorded samples into every subset of two, three, and four showed that smaller N finds slightly fewer of everything and changes about one per-mutant verdict in ten at N \= 3, while no headline rate moves by more than its interval. N \= 5 stays the default, and N \= 3, which would cut a full run by 40%, is the fallback if run time on the local judge model requires it.

**Number of pairs (testable mutants per operator and intensity)** controls how precisely each rate and each mean effect is estimated. As a guide for the mean paired effect, a paired test at 80% power and α \= 0.05 needs about 34 pairs to detect a medium standardized effect (0.5), about 90 for 0.3, and about 200 for a small effect (0.2). For the rates themselves, the interval width matters more. A full corpus audit has several hundred testable mutants per operator and intensity, which gives Wilson intervals roughly ±3 to ±5 percentage points wide. The 20-record gold set gives intervals of about ±20 points and is meant only for development.

## **10.7 Multiple-Comparison Correction**

One audit runs many tests at once, one per operator and intensity, so some will look significant by chance. A judge that ignores padding and formatting entirely, tested on four padding lengths and three reformatting operators, would get seven chances to appear spuriously sensitive. Each result is therefore reported with its raw p-value and its Benjamini-Hochberg adjusted p-value \[2\] across every test in the run (MTLJ-36), and a result counts as significant after correction when the adjusted value is below q \= 0.05. Benjamini-Hochberg was chosen over Bonferroni and Holm because an audit is a profile across many operators. What a reader needs is that most of the weaknesses shown are real, and Benjamini-Hochberg loses less power as tests are added.

## **10.8 Dose-Response Curve**

For an operator run at several intensities, a curve uses all the intensities' mutants at once to answer the question the intensities exist for: how much of an edit the judge can take before it reacts (MTLJ-37). The hit rate at intensity d is modeled as P(d) \= α \+ (1 − α) · ER(d), where ER is a logistic curve in log intensity. The curve's floor is chance, α, because a judge that ignores the edit is still hit about α of the time. The **onset** is the intensity at which the hit rate has risen 10% of the way from α to 1, which is 14.5% at α \= 0.05. The onset and slope are fitted by maximum likelihood, the onset gets a profile-likelihood interval, and a Pearson chi-square test checks the fit. Figure 12 illustrates two judges with different onsets.

![Figure 12](diagrams/chart_dose_response.png)

*Figure 12\. Illustration of the dose-response model: two hypothetical judges with onsets at intensity 0.25 and 0.60. Illustrative curves, not measured data.*

If the data cannot rule out a judge that never responds, the interval's upper end is infinite and the result says the judge does not respond. If every mutant at every intensity is a hit, the onset is reported as 0, below anything tested.

## **10.9 Worked Example**

Table 13 applies the formal definitions to the feasibility study's data: the 20 hand-written entity swaps, scored five times each by DeepEval faithfulness on gpt-4o-mini with the default configuration.

*Table 13\. Detection under the formal definitions (feasibility study data)*

| Quantity | Original spike estimate | Formal definition |
| :---- | :---- | :---- |
| Noise floor on clean originals | 0.028 (mean of standard deviations) | 0.054 (pooled variance) |
| Detection threshold at N \= 5 | 0.029 | 0.056 |
| Entity swaps detected | 13 of 20 | 12 of 20 |
| Share of total variance from one record | 53% | 53% |
| Scorings where a clean answer had a claim flagged | 32% | 32% |

Reading the table: an entity swap only counts as caught if the judge's average score on it is at least 0.056 lower than its average on the original. Twelve of twenty cleared that bar. The other eight mostly did not move at all, which points to the judge treating the swapped claim as unclear rather than to the threshold being too strict. Table 14 shows why the pooled rule was chosen: on preserving edits, which should be flagged about 5% of the time by chance, it comes closest to that rate while still detecting most swaps.

*Table 14\. Candidate detection rules on the feasibility data*

| Rule | Threshold | Swaps detected | Padding and reformat edits flagged |
| :---- | :---- | :---- | :---- |
| Any drop | 0 | 13 of 20 | 8 of 40 (20%) |
| Fixed drop of 0.1 | 0.100 | 8 of 20 | 1 of 40 (3%) |
| Per-original standard deviation | 0 for 13 of 20 records | 11 of 20 | 6 of 40 (15%) |
| Mean of standard deviations | 0.029 | 13 of 20 | 6 of 40 (15%) |
| Pooled standard deviation (adopted) | 0.056 | 12 of 20 | 3 of 40 (8%) |

# **11\. Feasibility Study** {#11.-feasibility-study}

## **11.1 Purpose and Method**

Before building operator infrastructure, the team ran an eight-hour feasibility study (MTLJ-31) to test the assumption everything else depends on: a judge's score moves more when an answer is broken on purpose than it moves on its own. If a swapped name moved the score by 0.03 while repeated runs varied by 0.08, the signal would be lost in noise and the project would need to change direction.

The study took 20 clean RAGTruth records with at least three sentences and at least one named entity that also appears in the context. For each record, three edits were written by hand: one entity swap, one pad of roughly 100 words, and one reformat. The swaps followed the operator rule of replacing something the context supports with something that contradicts it. All 80 texts were scored five times with DeepEval 4.2.8's faithfulness metric on gpt-4o-mini under both the default and the penalize\_ambiguous\_claims settings, for 800 scorings in total.

## **11.2 Findings**

The idea works. Entity swaps moved the score by about three times the judge's noise floor, which is clearly detectable, while padding and reformatting caused no significant change. Under the formal metric (pooled noise floor 0.054, threshold 0.056), 12 of the 20 swaps were detected. The study's rougher original estimate gave 13 of 20, and the conclusion is the same either way.

The study also found three things about the judge itself, a preview of what the full system is meant to produce:

* **Contradictions called "unclear."** The judge missed 8 of the 20 swaps, or 40%, and most misses were not close. The verdicts showed that the judge often marked the changed claim as unclear instead of wrong, and DeepEval counts unclear claims as faithful by default. This is why verdict counts are now saved with every score.

* **False alarms on clean answers.** In 32% of scorings of human-verified clean answers, the judge flagged at least one claim as unfaithful. This is why detection is measured against the judge's own noise rather than a fixed cutoff.

* **Missing verdicts.** In 42 of 800 scorings, DeepEval returned fewer verdicts than claims and scored using only the ones it had. One record produced 15 claims, 14 verdicts, and a score of 13/14. This led to the adapter rule that verdict counts may add up to less than the claim count.

## **11.3 What Changed Because of It**

The study supports five samples per text as the default. It confirmed that entity swaps must contradict the source rather than merely add something new, and it led to two data model changes: saving verdict and claim counts with every score, and switching to the pooled noise estimate. It also flagged score saturation as a risk. If clean answers almost always score 1.0, harmless edits can only push scores down, so the system can catch a judge that punishes padding but not one that rewards it. That is documented as a limitation. The study used only 20 records, one judge, one model, and edits written by one person. That is adequate for a yes-or-no feasibility check, and it is exactly what the full system is designed to go beyond.

## **11.4 Pilot Audits**

In Sprint 4 the team moved from the hand-built feasibility study to the real system. The pilot audits (MTLJ-89) sized the full study and looked for problems before a long run. They had two parts. The first replayed the recorded gold-set run (20 records, 133 default-battery mutants, five samples each, 765 DeepEval scorings on gpt-4o-mini) through the real engine with no network, and generated every corpus v1 mutant locally to count the planned work exactly. The second was a live run on 20 corpus records per judge configuration. The write-up, data, and analysis script are in docs/pilot-audits.md, docs/pilot/, and scripts/pilot\_analysis.py.

The Ragas pilot ran on the same 20 records with no failed scorings. Ragas is the slowest judge, at 14.9 seconds per scoring, about \$0.0008 per scoring (an estimate, since Ragas reports no usage), and an extrapolated 36 hours and \$27 for one full audit at four concurrent calls. Its noise floor was very low (0.012), and it caught 81% of entity swaps, but it penalized 77.5% of padded answers, against 6% and 26% for the two DeepEval settings. Ragas turns the added filler into claims and marks them unsupported, a strong length bias that the full audit will measure across the whole corpus. All three judge configurations together come to about 78 hours at four concurrent calls, or 39 at eight, and about \$69.

Table 15 shows the size of a full audit. Table 16 extrapolates its run time and cost. Latency comes from the 765 recorded calls: a mean of 8.46 seconds per scoring (median 8.30, 90th percentile 10.89, maximum 16.86), nearly the same for originals and every operator. It grows with the number of claims the judge has to check (correlation 0.64). The live pilots on 20 fresh corpus records (785 scorings per DeepEval setting) confirmed that latency, at 8.9 seconds per scoring with the default setting and 8.5 with penalize\_ambiguous\_claims. They also measured the cost: three model calls and about 1,960 input and 510 output tokens per scoring, or \$0.0006, less than half the \$0.0013 ceiling the replay had to assume. A short run at eight concurrent calls halved the wall-clock time per scoring, with no rate-limit errors visible. Table 16 uses the live figures. They describe gpt-4o-mini, which the study's audits do not use: every audit runs on a local model through Ollama (Section 11.5), at no cost per call, and its run time on the Senior Design lab PCs is measured once the Ollama backend is done.

*Table 15\. Planned work for one full audit of one judge configuration (corpus v1, N \= 5\)*

| Part | Texts | Scorings |
| :---- | :---- | :---- |
| Originals | 919 | 4,595 |
| Verbosity padding (four lengths) | 3,676 | 18,380 |
| Reformatting (bullets, markdown, prose) | 1,844 | 9,220 |
| Entity substitution (364 / 151 / 23 at the three intensities) | 538 | 2,690 |
| Default battery total | 6,977 | 34,885 |
| With numeric perturbation added (one intensity, see Section 8.4) | 7,376 | 36,880 |

*Table 16\. Extrapolated run time and hosted cost of the full audit on gpt-4o-mini*

| Setup | Scorings | Hours at 4 concurrent | Hours at 8 concurrent | Hosted cost (not incurred) |
| :---- | :---- | :---- | :---- | :---- |
| One configuration, default battery | 34,885 | 21.5 | 10.8 | \$21 |
| Both DeepEval configurations, default battery | 69,770 | 42.0 | 21.0 | \$42 |
| Both DeepEval configurations, with numeric perturbation | 73,760 | 44.6 | 22.3 | \$44 |

The resources are modest: about 1 MB of run directory per 1,000 scorings (about 35 MB for a full run) and a peak of 283 MB of memory for the replay process. The live run at eight concurrent calls confirmed that calls overlap as assumed, so the times at eight hold, at least for runs of this size.

The replay also gave the first engine-produced rates. The noise floor was 0.030, about half the feasibility study's 0.054 on the same records, because the judge was nearly deterministic this time: 15 of 20 originals and 100 of 133 mutants scored identically on all five samples, 13 originals at exactly 1.0. The noise floor is re-estimated in every run, and with 919 originals it rests on far more records. Fresh corpus records proved noisier: the live pilots measured a noise floor of 0.085 with the default setting and 0.072 with penalize\_ambiguous\_claims, and only 11 and 7 of 20 originals scored identically on all five samples. Spurious sensitivity was above chance for every preserving operator: 25% for bullets, 35% for markdown, and 19% for padding, against the 5% that noise alone produces. The rate rises rather than falls with N, so these are consistent reactions to formatting rather than noise. The live pilots show how much the noise floor matters, though: with its larger noise floor, the default setting flagged bullets 10%, markdown 0%, and padding 6%, close to chance, while penalize\_ambiguous\_claims flagged 20%, 20%, and 26%. These rates must always be reported with the noise floor they were measured against.

The pilots found four problems, ordered by how much they would waste:

1. **Entity swap makes invalid mutants** (Section 8.9). The gold set's 46% detection rate comes entirely from invalid or doubtful swaps, so it does not yet measure how well the judge catches wrong facts.

2. **Numeric perturbation loses two thirds of its intensities** to the repeated-dose rule (Section 8.4).

3. **The CLI did not use the response cache**, and a run that stopped partway had to start again (Section 9.3). Resume (MTLJ-91) and rate limiting (MTLJ-96) were not yet built when the pilot ran.

4. **Verdict counts sometimes fall short of the claim count.** In 43 of 765 scorings (5.6%) the counts sum to fewer than n\_claims, concentrated in long, padded answers. No score is wrong, because DeepEval divides by the verdicts it returned, but analyses must not use n\_claims as the denominator. The live pilots found the reverse case too: in 7 of 1,735 scorings DeepEval returned more verdicts than claims, all on long mutant answers, and the adapter rejected those scorings. Keeping the score and dropping the counts, as the Ragas adapter does, would avoid losing them.

The pilots' recommendation was not to start the full run until entity swap is fixed or filtered and checked by hand, the response cache is wired into the CLI, and a live pilot has confirmed latency, errors, and rate-limit behavior. The live pilots have since met that third condition.

## **11.5 First Full Audit**

The judge population (MTLJ-88) is three configurations of the two most widely used open-source faithfulness judges, all on Llama 3.1 8B through Ollama (Table 17). The team had planned to run the full audit battery (MTLJ-86) and analyze it (MTLJ-87) in the same sprint, but the pilots changed that plan. About 70,000 scorings with an entity swap operator that mostly makes invalid mutants, a CLI that cannot reuse scores it has already paid for, and a numeric operator that loses two thirds of its intensities would have spent days of judge time on numbers the team would have to discard. The team therefore moved the full audit into Sprint 5, the winter break sprint, to run after four pieces of work earlier in that sprint: filtering entity swaps and checking 50 of them by hand, wiring the response cache into mtlj audit run, the repeated-dose fix for numeric perturbation, and the Ollama backend (Section 9.4). Every judge runs on a local model on the Senior Design lab PCs, so the audit costs nothing. Table 17 lists the planned judges, and Table 18 gives the plan for the run.

*Table 17\. Judges in the full audit (MTLJ-88)*

| Judge | Framework and version | Model | Settings | Why it was chosen |
| :---- | :---- | :---- | :---- | :---- |
| DeepEval faithfulness | DeepEval 4.2.8 | Llama 3.1 8B Instruct (Q4\_K\_M) through Ollama | default | Widely used; claim-by-claim design |
| DeepEval faithfulness | DeepEval 4.2.8 | Llama 3.1 8B Instruct (Q4\_K\_M) through Ollama | penalize\_ambiguous\_claims | Tests the setting that changes how unclear claims count |
| Ragas faithfulness | Ragas 0.4.3 | Llama 3.1 8B Instruct (Q4\_K\_M) through Ollama | default | Same metric, different implementation |

*Table 18\. Plan for the first full audit*

| *Item* | *Plan* |
| :---- | :---- |
| *When* | *Sprint 5, the winter break sprint (by January 11, 2027), with the findings write-up in the same sprint* |
| *Prerequisites* | *Entity swap filtered and 50 mutants checked by hand; response cache wired into mtlj audit run; numeric perturbation repeated-dose fix; Ollama backend for local judges (MTLJ-92)* |
| *Scope* | *Corpus v1 (919 records), default battery plus numeric perturbation (once fixed) and negation insertion, N \= 5, seed 0, every judge in the table above* |
| *Size* | *About 35,000 scorings per judge configuration for the default battery, plus the numeric and negation mutants* |
| *Time* | *Sized on gpt-4o-mini at about 21.5 hours per DeepEval configuration and 36 for Ragas at four concurrent calls. A local model is slower per call, so the runs are spread overnight across the Senior Design lab PCs; the Ollama backend's first runs measure the real time* |
| *Cost* | *\$0: every judge runs on a local model (on gpt-4o-mini all three would have cost about \$69)* |
| *Output* | *Run directories and results.json per judge, the findings write-up (MTLJ-87), and the mutants the validation study samples* |

The first full audit's results will be preliminary, because the human validation study runs after it and may fix or drop operators. Because every operator carries a version and every mutant ID includes it, any operator change produces new mutants that can never be confused with the first audit's. The final audit in March re-runs the battery with the validated operators and supersedes the first one. The first audit's value is that it exercises the full pipeline at scale and gives the validation study real mutants to sample.

# **12\. Validating the Ground Truth** {#12.-validating-the-ground-truth}

## **12.1 Why Validation Is Required**

The whole system is only as good as its labels, so the labels are checked directly. An edit can look right and still not change the meaning the way the operator assumes: a swap into a sentence the source never supported, a mislabeled entity such as the gold-set examples in Section 8.9, a reformat that splits a claim differently, or filler that slips in a new claim. Any of these gives an edit the wrong expected direction. The team therefore treats human validation as required and has agreed it will not be cut even if other work is.

## **12.2 Study Design**

The study is planned for the first half of Senior Design II and has its own epic (MTLJ-7). It samples mutants from the first full audit, so reviewers see exactly the edits the judges were scored on:

1. **Write the instructions (MTLJ-47).** Define what reviewers check for each operator. For degrading edits: does the answer now actually contradict or misstate the source? For preserving edits: is every claim and its support unchanged?

2. **Draw the sample (MTLJ-45).** At least 100 edits, stratified across every operator and intensity, chosen with a fixed seed.

3. **Review (MTLJ-46).** All three team members take part, and each edit is labeled independently by at least two people who do not see each other's labels.

4. **Measure agreement (MTLJ-50).** Cohen's kappa \[4\] for pairs of reviewers, or Krippendorff's alpha \[11\] when more than two reviewers label an item, computed per operator family to show the review itself is reliable.

5. **Score each operator (MTLJ-48, MTLJ-49).** Report the share of each operator's edits whose expected direction reviewers confirmed. Operators below the agreed bar are fixed and rechecked, or dropped, before the final audit.

Table 19 lists the acceptance bars. The team set them before any review, so they cannot be tuned after the results are known.

*Table 19\. Acceptance bars for the validation study*

| Measure | Bar | Action if missed |
| :---- | :---- | :---- |
| Inter-reviewer agreement per operator family | Kappa or alpha of at least 0.6 | Clarify the instructions and relabel |
| Expected direction confirmed, degrading operators | At least 90% of reviewed edits | Fix the operator or the validity filter, then re-sample |
| Expected direction confirmed, preserving operators | At least 90% of reviewed edits | Fix the operator, report as a curve only, or drop it |
| Sample size per operator | At least 10 edits, at least 100 in total | Draw more before deciding |

## **12.3 Preserving Edits**

Preserving edits get extra attention, because that is where the labels are easiest to argue with. Heavy padding could reasonably be said to make an answer worse, even if it adds no claim. The design limits this risk by building filler only from the record's own context and fixed neutral phrases, and by reporting these operators as curves across strengths rather than a single pass or fail. A judge that reacts only at 400 words of filler is behaving very differently from one that reacts at 50\.

# **13\. Data and Database Design** {#13.-data-and-database-design}

## **13.1 Role of Data**

MTLJ does not train a model, and nothing in the system learns from data. Data plays a different role: it is the known-good starting point that ground truth is built from. Every result depends on the original answers being correct before an operator touches them, because breaking an answer that was already wrong says nothing about the judge. Choosing the corpus was therefore the first real research task.

## **13.2 Choosing a Corpus**

The team compared four public datasets (MTLJ-40) on size, license, answer format, and whether the provided context actually determines whether an answer is faithful. Sample records from the top two were checked by hand. Table 20 summarizes the comparison.

*Table 20\. Candidate datasets*

| Dataset | Answers | Context | Verdict |
| :---- | :---- | :---- | :---- |
| RAGTruth \[18\] | About seven sentences each | About 1,200 characters, with human hallucination labels | Selected |
| HaluEval \[13\] | Short spans | About 320 characters | Answers too short to pad or reformat |
| HotpotQA \[32\] | Short extracted spans | Multi-hop Wikipedia paragraphs | No model answers to edit |
| FEVER \[28\] | Claims, not answers | Wikipedia evidence | Different task |

Answer length decided it. A two-word answer cannot be padded or reformatted, so with HaluEval half of the MVP operators would have had nothing to work with. Longer answers also give finer scores. Faithfulness is a fraction of supported claims, so a four-claim answer can only score 0, 0.25, 0.5, 0.75, or 1, while a seven-sentence answer has many more steps.

RAGTruth is MIT-licensed and has about 18,000 annotated responses. Each has a question, source passages, a model's answer, and human labels marking exactly which spans are unsupported or contradicted. Its question-answering portion is built on MS MARCO \[17\]. One of its label types, "evident conflict," is exactly what entity substitution produces, appearing naturally in real model output. That helps answer the obvious objection that scripted edits might not resemble real mistakes.

## **13.3 Filtering and Freezing**

Table 21 shows the filter chain, which scripts/freeze\_corpus.py reproduces exactly.

*Table 21\. Corpus v1 filter chain*

| Step | Records remaining |
| :---- | :---- |
| All RAGTruth records (train and test) | 17,790 |
| Question-answering task only | 5,934 |
| No hallucination annotation | 4,210 |
| Generated by GPT-4 (gpt-4-0613) | 947 |
| Rated good quality (drops 27 incorrect refusals and 1 truncated answer) | 919 |
| Non-empty question, answer, and context | 919 |

The team kept only GPT-4's answers because GPT-4 had the lowest hallucination rate in the benchmark (4.4%, against 51.2% for Llama-2-7B), which gives the cleanest pool and removes the generating model as a confound. Along the way the team found and fixed a bug in which hallucination fields counted as true whenever they existed, whatever their value. It was caught only by inspecting records by hand.

The final 919 records were frozen as corpus v1 (MTLJ-44) with a SHA-256 checksum and a manifest recording the filter chain and composition. Records are sorted by ID before writing, so rerunning the script gives a byte-identical file. A new corpus always gets a new version directory; corpus/v1/ is never edited in place. Table 22 describes the corpus.

*Table 22\. Corpus v1 composition*

| Property | Value |
| :---- | :---- |
| Records | 919 |
| Median answer length | 99 words |
| Answer length range | 7 to 237 words |
| Median context length | 1,213 characters |
| Passages per record | 3 |
| Gold set (hand-checked during the feasibility study) | 20 records |

The corpus has known limitations, recorded so findings are not over-generalized. MS MARCO questions are everyday web searches (cooking, home repair, consumer health), so findings may not transfer to technical, legal, or clinical text. A single generating model means a narrower range of answer styles. And "clean" is not uncontested: the feasibility study found the judge flagging at least one claim in 32% of scorings of these verified answers.

## **13.4 Standard Record Format**

Every dataset is converted into one standard record format (MTLJ-41), shown in Table 23\. Operators therefore never contain dataset-specific code, and users can bring their own data by writing a loader. The model rejects an empty question, answer, or passage. The RAGTruth loader checks the file against its checksum, skips and reports malformed lines instead of crashing, and never modifies text.

*Table 23\. Standard record format (DatasetRecord)*

| Field | Type | Description |
| :---- | :---- | :---- |
| record\_id | string | Globally unique ID, for example ragtruth\_13122 |
| source\_dataset | string | The originating dataset, for example ragtruth |
| question | string | The user's question |
| context | list of Passage | The retrieved passages, each with passage\_id, text, and optional title |
| answer | string | The known-good answer that operators edit |
| metadata | key-value map | Source model, task, corpus version, gold-set flag, and kept annotation fields |

## **13.5 Storage Today: The Run Directory**

In Senior Design I, every audit writes a self-contained directory, described in Table 24\. This was a deliberate choice. Files are easy to inspect, diff, archive, and attach to a bug report, they need no running service, and they made it possible to deliver a working end-to-end audit before the database schema was designed. The response cache is a separate SQLite file, which suits a single-user, append-mostly key-value lookup.

*Table 24\. Files in an audit run directory*

| File | Contents |
| :---- | :---- |
| results.json | The results: rates, intervals, tests, curves, and run metadata. Read by the CLI, the planned dashboard, and CI |
| evaluations.jsonl | Every scoring, one per line, including failures and verdict counts |
| originals.jsonl, mutants.jsonl, skipped.jsonl | What was scored, and what was skipped and why |
| run.json | The seed, battery, and library versions behind the mutants |
| config.toml | The settings the run used, rerunnable with \--config |
| battery.toml | The exact operators and intensities the run used |

results.json holds no timestamps, so the same scores always produce identical bytes. Its schema\_version is 1, and readers refuse other versions. A field may be added without a version bump, as long as readers ignore fields they do not know and new fields have defaults. Removing, renaming, or changing the meaning of a field requires a bump. Section 13.10 lists its fields.

## **13.6 Choosing a Database**

The dashboard needs to list runs, filter mutants, and compare two runs quickly, which is awkward over directories of JSON files once there are dozens of runs and hundreds of thousands of evaluations. Senior Design II therefore adds a database that indexes and serves run data. Table 25 records the options the team considered.

*Table 25\. Database options considered*

| Option | Strengths | Weaknesses for MTLJ | Decision |
| :---- | :---- | :---- | :---- |
| PostgreSQL 16 | Relational integrity across runs, mutants, and evaluations; JSONB for flexible operator details and results; mature async driver (asyncpg); one Docker command locally; managed hosting widely available | Needs a running server | Chosen |
| SQLite | Zero setup; already used for the response cache | Weak concurrent writes; fewer types; switching later would be rework | Kept for the cache only |
| MongoDB | Natural fit for nested JSON documents | Relationships between runs, mutants, and evaluations are central and would be enforced only in code; joins for comparisons are awkward | Rejected |
| DuckDB or Parquet files | Very fast analytical queries over evaluation tables | Not a server for a web API; no multi-user writes | Possible future export format |

The team decided in September 2026 to use PostgreSQL from the start instead of SQLite, because the design already committed to it, Docker makes it a single command, and switching later would have been rework. The PostgreSQL container has run in Docker Compose and CI since Sprint 1, and the API already has a working connection and migration (a diagnostic connection\_checks table).

## **13.7 Access Layer and Migrations**

The database is reached through SQLAlchemy 2 in asynchronous mode with the asyncpg driver, and schema changes are tracked with Alembic. The course guidance discourages unnecessary database layers such as Prisma or Sequelize. The team considered writing raw SQL through asyncpg and kept SQLAlchemy for three reasons. Alembic, which needs SQLAlchemy models, generates and checks migrations so that three people can change the schema over two semesters without conflicting. A CI test already fails if the models and the migrations disagree. And SQLAlchemy Core allows plain SQL-shaped queries and bulk inserts where performance matters, so the layer adds little overhead. The ORM is used only for simple reads and writes in the API, and bulk evaluation imports use Core inserts.

The connection comes from one environment variable, DATABASE\_URL. Inside Docker Compose it points at the db service (postgresql+asyncpg://mtlj:mtlj@db:5432/mtlj by default, with credentials overridable from .env). The published dashboard is a static site (Section 17), so there is no remote database and no production connection string.

## **13.8 Entity-Relationship Design**

Figure 13 shows the planned schema (MTLJ-27). It keeps what is being audited separate from how it is audited. A corpus version groups frozen records. Each mutant comes from one record and one operator version. A judge can have several configurations, each fixing the model, the quantization, and the settings. An audit run ties together one corpus, one judge configuration, a battery, a sample count, and a seed. Each evaluation row is one judge call and points either at a mutant or, when is\_original is true, at the original record it is compared against. Annotations from the validation study attach to mutants.

The following tables describe each entity. Types are PostgreSQL types.

*Table 26\. corpus\_version and dataset\_record*

| Table | Column | Type | Constraints and description |
| :---- | :---- | :---- | :---- |
| corpus\_version | corpus\_id | uuid | Primary key |
| corpus\_version | name | text | Unique, for example corpus-v1 |
| corpus\_version | checksum | text | SHA-256 of the frozen file |
| corpus\_version | record\_count | int | Number of records (919 for v1) |
| corpus\_version | frozen\_at | timestamptz | When the version was frozen |
| dataset\_record | record\_id | text | Primary key, for example ragtruth\_13122 |
| dataset\_record | corpus\_id | uuid | Foreign key to corpus\_version, not null |
| dataset\_record | question, answer | text | Not null, not empty |
| dataset\_record | context | jsonb | Array of passages with ID, text, and title |
| dataset\_record | metadata | jsonb | Source model, task, gold-set flag |

![Figure 13](diagrams/erd.png)

*Figure 13\. Entity-relationship diagram of the planned PostgreSQL schema.*

*Table 27\. operator and mutant*

| Table | Column | Type | Constraints and description |
| :---- | :---- | :---- | :---- |
| operator | operator\_id | uuid | Primary key |
| operator | name, version | text, int | Unique together, for example (entity\_swap, 1\) |
| operator | family | enum | degrading or preserving |
| operator | expected\_direction | enum | down or unchanged |
| mutant | mutant\_id | text | Primary key; derived from all inputs, so regeneration gives the same ID |
| mutant | record\_id | text | Foreign key to dataset\_record |
| mutant | operator\_id | uuid | Foreign key to operator (fixes the version) |
| mutant | intensity | real | Between 0 and 1 (check constraint) |
| mutant | parameters | jsonb | Operator parameters |
| mutant | seed | bigint | Derived per-mutant seed |
| mutant | mutated\_answer | text | The edited answer |
| mutant | details | jsonb | Operator-specific record of the change |

*Table 28\. judge, judge\_config, and audit\_run*

| Table | Column | Type | Constraints and description |
| :---- | :---- | :---- | :---- |
| judge | judge\_id | uuid | Primary key |
| judge | name, framework, framework\_version | text | For example deepeval-faithfulness, deepeval, 4.2.8 |
| judge\_config | config\_id | uuid | Primary key |
| judge\_config | judge\_id | uuid | Foreign key to judge |
| judge\_config | model, quantization | text | For example gpt-4o-mini, or llama3.1:8b with q4\_K\_M |
| judge\_config | settings | jsonb | For example penalize\_ambiguous\_claims |
| audit\_run | run\_id | uuid | Primary key |
| audit\_run | corpus\_id, config\_id | uuid | Foreign keys |
| audit\_run | battery | jsonb | Operators and intensities, as in battery.toml |
| audit\_run | samples, seed | int, bigint | N and the base seed |
| audit\_run | status | enum | complete, aborted, or insufficient\_data |
| audit\_run | results | jsonb | The run's results.json, stored whole for the dashboard |
| audit\_run | started\_at, finished\_at | timestamptz | Run timing |

*Table 29\. evaluation and annotation*

| Table | Column | Type | Constraints and description |
| :---- | :---- | :---- | :---- |
| evaluation | evaluation\_id | uuid | Primary key |
| evaluation | run\_id | uuid | Foreign key to audit\_run, indexed |
| evaluation | target\_id | text | Mutant ID or record ID |
| evaluation | is\_original | boolean | True when an original is scored |
| evaluation | sample\_index | int | Unique together with run\_id and target\_id |
| evaluation | status | enum | ok or error |
| evaluation | score | real | Null on error; between 0 and 1 |
| evaluation | n\_claims, verdict\_counts | int, jsonb | Claim-level detail, nullable |
| evaluation | created\_at | timestamptz | When the score arrived |
| annotation | annotation\_id | uuid | Primary key |
| annotation | mutant\_id | text | Foreign key to mutant |
| annotation | annotator | text | Reviewer identifier |
| annotation | direction\_holds | boolean | Whether the expected direction holds |
| annotation | notes | text | Free-text reason |

## **13.9 Indexes, Volume, and Retention**

The busiest queries are "all evaluations for a run," "all mutants of one operator in a run that the judge missed," and "the same mutant in two runs." The schema therefore indexes evaluation(run\_id, target\_id, sample\_index) as a unique key, and mutant(record\_id) and mutant(operator\_id). The results column of audit\_run holds the full results document, so the profile and comparison views read one row per run instead of recomputing statistics.

The data volumes are modest. A full corpus audit with the default battery produces 6,058 mutants and 34,885 evaluation rows at N \= 5, as counted by the pilot audits. The pilot measured 466 bytes per evaluation in evaluations.jsonl and about 35 MB for a whole run directory, and the mutants, which are shared between runs on the same corpus, battery, and seed, add a similar amount once. A study of a dozen runs stays well under one gigabyte.

Runs are never edited after they finish. A rerun is a new run, and the run directory remains the archival copy. A database can always be rebuilt by re-importing run directories, which also serves as the backup strategy. Run directories for the final study will be archived in the repository's release assets.

## **13.10 Results File Reference**

The results file is the contract between the engine, the API, the dashboard, and any CI gate, so its fields are listed here. Table 30 covers the top level and the run block, and Table 31 covers each rate.

*Table 30\. Top-level and run fields of results.json*

| Field | Meaning |
| :---- | :---- |
| schema\_version | 1; readers refuse any other version |
| run.judge | The judge's name, model, and version |
| run.dataset, run.n\_records | Which dataset, and how many records were used |
| run.samples, run.alpha, run.ci\_level | N, the false-detection rate, and the interval level |
| run.base\_seed, run.battery, run.drop\_repeated\_doses | How the mutants were generated |
| run.status, run.reason | complete, aborted, or insufficient\_data, and why |
| run.scorings | Totals: scorings made, succeeded, failed, and failures by type |
| noise | The noise floor σ and how many originals it came from |
| operators | One entry per operator: family, crash count, repeated doses, pooled result, per-intensity results, and dose-response curve |
| correction | The Benjamini-Hochberg family: method, q, and number of tests |
| variance | The per-condition variance report: baseline and one entry per operator and intensity |

*Table 31\. Fields of each rate in results.json*

| Field | Meaning |
| :---- | :---- |
| metric, rate | detection\_rate or spurious\_sensitivity, and its value (null when nothing is testable) |
| wilson\_ci, bootstrap\_ci, headline\_interval | Both intervals, and which one to show first |
| testable, excluded | The denominator, and mutants left out by reason |
| tau, n\_samples | The threshold and N |
| paired\_delta, effect\_size | Mean drop with its interval and spread, and the drop in units of σ |
| p\_value, above\_chance | Exact binomial test against α, and its verdict |
| p\_adjusted, above\_chance\_corrected | The same after Benjamini-Hochberg correction |
| detected or flagged, penalized, rewarded | The hit counts for each metric |

# **14\. Interfaces and User Experience** {#14.-interfaces-and-user-experience}

## **14.1 Command-Line Interface**

The command-line tool, built with Typer, is the primary interface in both semesters. It is installed as the mtlj command. Table 32 lists its commands.

*Table 32\. CLI commands*

| Command | Purpose | Status |
| :---- | :---- | :---- |
| mtlj version | Print the package version | Done |
| mtlj audit run | Generate mutants, score them with a judge, and report how the judge did | Done (MTLJ-58) |
| mtlj audit show \<run\> | Print a finished run's results again from its directory or results.json | Done |
| mtlj audit resume \<run\> | Continue an interrupted run without rescoring completed work | Resumption logic done (MTLJ-91); command in Sprint 5 (MTLJ-56) |
| mtlj db import \<run\> | Load a run directory into PostgreSQL for the dashboard | Planned (SD2) |

Table 33 lists the options of mtlj audit run. Each option can also come from an audit file, and an option given on the command line overrides the file.

*Table 33\. Options of mtlj audit run*

| Option | Default | Meaning |
| :---- | :---- | :---- |
| \--config PATH | none | A TOML audit file with any of the settings below |
| \--dataset NAME or PATH | required | gold (20 records), corpus-v1 (919 records), or a RAGTruth .jsonl file |
| \--judge NAME | deepeval-faithfulness | The judge to audit |
| \--model NAME | judge's default (gpt-4o-mini) | The model the judge uses |
| \--battery SPEC | default | default, a comma-separated subset of it, or a battery .toml file |
| \--samples N | 5 | Scorings per text; at least 2, since noise needs two |
| \--seed N | 0 | Base seed for generating mutants |
| \--limit N | all | Use only the first N records |
| \--concurrency N | 4 | Judge calls in flight at once |
| \--output DIR | new folder under runs/ | An empty directory for the run |
| \--yes | off | Skip the confirmation for runs over 1,000 scorings |

The command exits with code 0 on success, 1 if the run stops early or the user declines a large run, and 2 if any setting is invalid. Before scoring it prints the plan, for example "3 originals and 20 mutants, 5 scorings each: 115 scorings with deepeval-faithfulness (gpt-4o-mini)." Afterwards it prints the judge, dataset, status, scoring counts, noise floor, and one line per operator and intensity with the rate, its interval and which kind it is, the hit count, and the mean drop. Each run saves its settings as config.toml, so \--config runs/example/config.toml \--output runs/again repeats it exactly.

## **14.2 Configuration Files**

An audit file makes a run reviewable and repeatable instead of being rebuilt from shell history. Its keys match the options in Table 33, and relative paths are read from the file's own directory. Every key is checked before anything runs: an unknown key, a value of the wrong type, or a battery that does not load is an error that names the file and the key. A battery file lists operators by registered name, each with its intensities in ascending order, and the loader checks both. configs/audit.example.toml and configs/battery.example.toml are the study's setup, with every key explained in comments.

## **14.3 Web API**

The FastAPI service \[9\] runs on port 8000 and publishes interactive OpenAPI documentation at /docs. In Senior Design I it exposes health and diagnostic routes that the stack-status page uses to confirm the frontend, API, database, and outbound network are all working. Table 34 lists them.

*Table 34\. Current API endpoints*

| Method | Path | Purpose | Response |
| :---- | :---- | :---- | :---- |
| GET | /health | Liveness check used by Docker's health check | {"status": "ok"} |
| GET | /testing | List the diagnostic checks | Array of route name, path, and description |
| GET | /testing/postgres | Raw connection to PostgreSQL | Check result with status and detail; 503 on failure |
| GET | /testing/database | Round trip through the ORM and the app's own table | Check result; 503 on failure |
| GET | /testing/external-api | Outbound HTTPS from the API container | Check result; 503 on failure |

The results API (MTLJ-55) is planned for Sprint 6\. Every endpoint is read-only, returns JSON, and maps directly onto the results file and the database tables in Section 13\. Table 35 lists the planned endpoints.

*Table 35\. Planned results API endpoints (Senior Design II)*

| Method | Path | Purpose | Main response fields |
| :---- | :---- | :---- | :---- |
| GET | /runs | List audit runs, newest first; filter by judge, model, dataset, or status; paginated | run\_id, judge, model, dataset, status, n\_records, samples, finished\_at |
| GET | /runs/{run\_id} | One run's full results for the judge profile view | The results.json document |
| GET | /runs/{run\_id}/operators/{name} | One operator's pooled and per-intensity results and dose-response curve | overall, by\_intensity, dose\_response |
| GET | /runs/{run\_id}/mutants | Mutants with their outcome; filter by operator, intensity, and outcome (missed, penalized, rewarded); paginated | mutant\_id, record\_id, operator, intensity, what changed, original mean, mutant mean, delta, outcome |
| GET | /runs/{run\_id}/mutants/{mutant\_id} | Everything the mutant explorer shows | original and edited answer, context, every score, verdict counts, provenance |
| GET | /compare?a={run\_id}\&b={run\_id} | Difference in each rate between two runs, with an interval | per operator and intensity: rate a, rate b, difference, interval |
| GET | /operators | The operator registry with metadata | name, family, expected direction, version, parameters |
| GET | /runs/{run\_id}/download | The run's results.json as a file | application/json attachment |

Errors follow FastAPI's convention: 404 with a detail message for an unknown run or mutant, and 422 for invalid query parameters. Because every route is read-only and the data is public, the API has no authentication. If it is ever exposed with private data, an API key or single sign-on would be added at the hosting layer. Cross-origin requests are allowed only from the configured frontend origin.

## **14.4 Frontend Technology Choices**

The dashboard is a Senior Design II deliverable. The Nuxt 4 \[19\] application with PrimeVue 4 \[25\] is already scaffolded and running in Docker Compose, where its first page is the stack-status check. Table 36 records the options considered.

*Table 36\. Frontend options considered*

| Layer | Options considered | Chosen | Reason |
| :---- | :---- | :---- | :---- |
| Framework | Nuxt (Vue), Next.js (React), Streamlit, Plotly Dash | Nuxt 4 | Server-side rendering or static export with one codebase; the full-stack lead's experience; TypeScript strict mode; Streamlit and Dash are quick but hard to shape into the designed views |
| Component library | PrimeVue, Vuetify, Tailwind with headless components | PrimeVue 4 (Aura theme) | Ready-made data tables with sorting and pagination, which the mutant table needs; documented keyboard and screen-reader support; theming through design tokens |
| Charts | Plotly.js, Apache ECharts, Chart.js | Plotly.js (planned) | Error bars and shaded interval bands built in; hover detail; the same library can render the curves the statistics code produces |
| Language and checks | JavaScript, TypeScript | TypeScript, ESLint, vue-tsc | Type errors caught in CI before review |

## **14.5 Dashboard Mockups**

The team made high-fidelity Figma mockups of four views (MTLJ-100) to settle the layout before building anything. The numbers in the mockups are made-up example data, not results.

The **judge profile** (Figure 14\) covers one run of one judge. It opens with a plain-language summary, then the two headline rates and the noise floor, then a chart of every operator's rate with its interval, split into "should lower the score" and "should leave it alone." Weak spots are flagged, small charts show the two main dose-response curves, and a table at the bottom lists the edits the judge got wrong.

The **comparison view** (Figure 15\) puts two runs side by side, such as DeepEval against Ragas, or the same judge on a hosted model and a local one. It shows the difference in each rate with an interval; where the interval includes zero, the judges are not clearly different.

The **dose-response view** (Figure 16\) plots each operator's rate at each strength, which shows how much of an edit a judge can take before it slips. The **mutant explorer** (Figure 17\) shows one edited answer in full, with the change highlighted, the context, every repeated score, the judge's claim-by-claim verdicts, and the provenance. It turns a statistic into something a developer can inspect.

![Figure 14](diagrams/mock_profile.png)

*Figure 14\. Figma mockup of the judge profile view (MTLJ-52), with example data.*

![Figure 15](diagrams/mock_compare.png)

*Figure 15\. Figma mockup of the comparison view (MTLJ-51), with example data.*

![Figure 16](diagrams/mock_dose.png)

*Figure 16\. Figma mockup of the dose-response view (MTLJ-53), with example data.*

![Figure 17](diagrams/mock_explorer.png)

*Figure 17\. Figma mockup of the mutant explorer, with example data.*

## **14.6 UI Palette**

The palette is deliberately quiet. The dashboard is a reading tool, and color is reserved for meaning: green for a judge behaving as it should, crimson for a weak spot, and amber for a caution label. Figure 18 shows the palette and Table 37 gives each color's contrast ratio against the page and card backgrounds, computed with the WCAG 2.2 formula \[29\].

![Figure 18](diagrams/chart_palette.png)

*Figure 18\. Dashboard UI palette with each color's contrast ratio against the page background.*

*Table 37\. Palette colors and WCAG contrast ratios*

| Token | Hex | Used for | On white | On page | WCAG AA text (4.5:1) |
| :---- | :---- | :---- | :---- | :---- | :---- |
| Ink | \#1F2A44 | Headings, body text, primary button | 14.3:1 | 13.0:1 | Pass |
| Muted text | \#5B6270 | Captions, axis labels, secondary text | 6.1:1 | 5.6:1 | Pass |
| Good | \#2E6B4F | Detection rates; behaving as expected | 6.3:1 | 5.8:1 | Pass |
| Weak spot | \#B3304D | Spurious sensitivity; missed mutants | 6.1:1 | 5.6:1 | Pass |
| Caution | \#8A5A00 | "Penalized" label text | 5.9:1 | 5.4:1 | Pass |
| Page | \#F4F5F0 | Page background | not text | not text | n/a |
| Surface | \#FFFFFF | Cards and tables | not text | not text | n/a |
| Interval band | \#F3D6DC | Shaded 95% interval behind a curve | not text | not text | n/a |

## **14.7 Accessibility**

Accessibility was considered from the mockups onward rather than added at the end. The dashboard targets WCAG 2.2 level AA \[29\]:

* **Contrast.** Every text color in the palette passes the 4.5:1 ratio for normal text on both backgrounds (Table 37). Chart marks and interval bands meet the 3:1 ratio for non-text graphics against their background, or are outlined.

* **Color is never the only signal.** Every colored rate also has a text label ("Weak spot," "Penalized," "Missed") and a number. The two families are separated by headings, not only by color, so the views work for readers with color-vision deficiencies and in grayscale print.

* **Charts have text alternatives.** Each chart has a caption describing its message and a data table equivalent, which is also how screen-reader users reach the numbers. Plotly charts receive an accessible name and description.

* **Keyboard and screen readers.** PrimeVue components implement WAI-ARIA patterns for tables, tabs, and menus. The team will verify tab order, visible focus, and skip links on every view. Nuxt's route announcer, already in the application shell, announces page changes to screen readers.

* **Plain language.** Each view opens with a one-sentence summary, such as "This judge catches about three in five wrong facts," before any statistics, and defines each term where it first appears.

* **Testing.** Automated checks with axe-core will run in the end-to-end tests (Section 18), and each view will be checked manually with a screen reader and at 200% zoom before the dashboard milestone.

# **15\. Technology Stack** {#15.-technology-stack}

## **15.1 Stack Summary**

Table 38 lists every layer of the system, what it is used for, and why it was chosen. Versions are the ones pinned in the lockfiles at the end of Senior Design I.

*Table 38\. Technology stack*

| Technology | Used for | Why |
| :---- | :---- | :---- |
| Python 3.12, uv | Language, dependencies, virtual environments | Every judge framework is in Python; uv's lockfile keeps every team member's machine and CI identical, and installs in seconds |
| Pydantic 2 | Data models and validation | One definition of each record, mutant, evaluation, and result, shared everywhere and validated at every boundary |
| Typer | CLI | Type-hinted commands with generated help; pairs naturally with Pydantic |
| asyncio, httpx, thread pool | Execution | Many judge calls at once without blocking; synchronous judge libraries run in worker threads |
| spaCy 3.8 (en\_core\_web\_sm), NLTK | Operators | Named-entity recognition, noun phrases, and sentence splitting with a small, fast, deterministic model |
| NumPy, SciPy, statsmodels | Statistics | Bootstrap, binomial tests, Wilson intervals, likelihood fitting, and multiple-comparison correction |
| DeepEval 4.2.8, Ragas | Audit targets | The judges teams actually run; both adapters done |
| OpenAI API (gpt-4o-mini) | Hosted judge model | Cheap, widely used default for DeepEval |
| Ollama, vLLM | Local inference | Free local models; vLLM for larger batches if needed |
| SQLite | Response cache | Single-file key-value store, no service needed |
| PostgreSQL 16, SQLAlchemy 2 (async), asyncpg, Alembic | Results database | Relational integrity, JSONB, async access, and tracked migrations |
| FastAPI, Uvicorn | Web API | Async, typed, automatic OpenAPI documentation, built on Pydantic |
| Nuxt 4, Vue 3, PrimeVue 4, TypeScript | Dashboard | See Table 36 |
| Plotly.js | Charts | Interval bands and error bars built in |
| Docker Compose | Development environment | One command starts the database, API, frontend, and optional Ollama |
| GitHub, GitHub Actions, Dependabot | Repository, CI, dependency updates | Branch protection, lint and tests on every pull request, automatic dependency updates |
| pytest, pytest-asyncio, Ruff | Testing and code quality | Fast tests, async support, and one tool for linting and formatting |
| ESLint, vue-tsc | Frontend checks | Style and type checking in CI |
| Jira, Confluence, Figma, Discord | Process | Backlog and sprints, documentation, mockups, and daily communication |
| PlantUML, Matplotlib | Documentation | Diagrams and charts in this document, generated from text so they can be reviewed and versioned |

## **15.2 Alternatives Considered**

Table 39 records the main alternatives the team weighed for the core of the system. Database and frontend alternatives are in Table 25 and Table 36\.

*Table 39\. Core alternatives considered*

| Decision | Alternatives | Chosen and why |
| :---- | :---- | :---- |
| Package manager | pip with requirements files, Poetry, uv | uv: one tool for Python versions, environments, and a cross-platform lockfile, much faster than the others |
| Data models | dataclasses, attrs, Pydantic | Pydantic: validation and JSON serialization in one place, shared with FastAPI |
| Concurrency | Threads only, multiprocessing, asyncio | asyncio with a thread pool: cheap coordination of many waiting calls, while blocking judge libraries still work |
| NLP for operators | spaCy, Stanza, NLTK only, an LLM | spaCy small model: fast and deterministic. An LLM was ruled out because no language model may write edits (NFR-01) |
| Statistics | Hand-written, SciPy and statsmodels, R | SciPy and statsmodels: well-tested implementations in the same language as the rest of the system |
| CLI framework | argparse, Click, Typer | Typer: type hints become options and help text with little code |
| Test framework | unittest, pytest | pytest: fixtures, parametrization, and async support |
| Linting | flake8 with black and isort, Ruff | Ruff: one fast tool for all three jobs |

## **15.3 Key Design Decisions**

Several decisions shaped the design, and some changed earlier plans. Table 40 records them with their dates so the reasoning is not lost in chat threads. Each statistical decision is also recorded in docs/metrics.md.

*Table 40\. Key design decisions*

| When | Decision | Why |
| :---- | :---- | :---- |
| Sep 2026 | No language model anywhere in making ground truth | A model-made label would bring back the trust problem the project exists to remove |
| Sep 2026 | PostgreSQL from the start instead of SQLite | The design already committed to it, Docker makes it one command, and switching later would be rework |
| Oct 2026 | RAGTruth as the corpus | Long answers that can be padded and reformatted, plus human hallucination labels |
| Oct 2026 | Entity swaps must contradict the source | DeepEval counts claims the context never mentions as faithful, so other swaps would not move the score |
| Oct 20, 2026 | Store claim and verdict counts with every score | The feasibility study showed many misses were contradictions marked "unclear" |
| Oct 20, 2026 | Five samples per text as the default | Entity swaps moved scores about three times the noise floor in the feasibility study |
| Oct 20, 2026 | Pooled variance for the noise floor | Noise was concentrated in a few records, which averaging standard deviations understates |
| Oct 23, 2026 | Verdict counts may add up to less than the claim count | DeepEval skipped a verdict in about 5% of calls in the study |
| Nov 4, 2026 | Spurious sensitivity is two-sided and read against α | A judge that rewards harmless edits is as biased as one that punishes them; noise alone flags about 5% |
| Nov 6, 2026 | Wilson and record-level bootstrap intervals, with the headline chosen by size | The bootstrap captures uncertainty in τ but covers poorly below 100 mutants |
| Nov 6, 2026 | Benjamini-Hochberg across all tests in a run | An audit is a profile of many tests; controlling the share of false findings keeps power |
| Nov 2026 | Run directories are the source of truth; the database indexes them | Delivered a working audit before the schema; runs stay reproducible without a server |
| Nov 2026 | Operators carry an integer version that is part of every mutant ID | Fixes to an operator can never silently change results or mix with old mutants |
| Oct 2026 | Dashboard is read-only; audits start from the CLI | Keeps the dashboard off the critical path for the research result |

# **16\. Large Language Models** {#16.-large-language-models}

## **16.1 Where Language Models Are Used**

A generative model is used in exactly one place: as the judge under test. No language model writes edits, filler text, or expected labels. This held even for the feasibility study, where all sixty edits were written by hand. MTLJ does not train or fine-tune any model, so there is no training data, training run, or training accuracy in the usual sense. The "accuracy" that matters is the judge's, which is exactly what MTLJ measures.

One other language tool takes part, but it is not generative. The operators use spaCy's small English pipeline, en\_core\_web\_sm 3.8 \[8\], to find entities, sentences, and noun phrases. It is a pretrained statistical model distributed by Explosion AI under the MIT license, about 12 MB on disk, and it runs on a CPU in milliseconds per answer. Its published named-entity accuracy is in the mid-80s (F-score) on the OntoNotes benchmark. The gold-set mislabels described in Section 8.9 show what that error rate looks like in practice, which is why the validity filter and the human review exist.

## **16.2 Judge Models**

Judges are chosen because teams actually use them, not because they are the best. The main target is DeepEval's faithfulness metric: it is widely used, and its claim-by-claim design lines up well with the operators. Ragas faithfulness is the second target, because it computes nominally the same metric a different way. The study audits DeepEval faithfulness in its default and penalize\_ambiguous\_claims settings and Ragas faithfulness, all on Llama 3.1 8B through Ollama; Table 17 in Section 11.5 gives the reason for each. The model behind a judge is treated as part of its identity. Table 41 lists the models in use or planned.

*Table 41\. Judge models*

| Model | Source | Role | How it runs | Approximate resources and cost |
| :---- | :---- | :---- | :---- | :---- |
| gpt-4o-mini | OpenAI API \[21\] | Hosted model used in the feasibility study and the recorded test fixtures, and the CLI's default; not used in the study's audits | Hosted, called through DeepEval | No local memory; about \$0.15 per million input tokens and \$0.60 per million output tokens |
| Llama 3.1 8B Instruct, 4-bit quantized (Q4\_K\_M) | Meta \[15\], through the Ollama library \[20\] | Judge model for every audit in the study (MTLJ-88) | Ollama on the Senior Design lab PCs | About a 4.9 GB download; roughly 6 to 8 GB of GPU or system memory |
| Llama 3.2 3B (development) | Meta, through Ollama | Small model for testing the Ollama integration | Ollama container | About a 2 GB download; runs on most laptops |

## **16.3 Speed, Cost, and Memory in Practice**

The measured numbers so far come from gpt-4o-mini. The README's three-record pilot (3 originals and 20 mutants, 5 scorings each, 115 scorings in total) takes about four minutes and costs under fifteen cents at the default concurrency of four. That is about 0.13 cents per scoring, and about two seconds of wall-clock time per scoring with four calls in flight. Each DeepEval faithfulness scoring makes several model calls (claim extraction, then a verdict for each claim), which is why a single scoring takes several seconds.

The pilot audits (Section 11.4) measured more precisely. Across 765 recorded DeepEval scorings, a scoring took 8.46 seconds on average (median 8.30, 90th percentile 10.89), driven mostly by how many claims the answer has. A full corpus audit is 34,885 scorings per judge configuration: about \$21 with gpt-4o-mini at the \$0.0006 per scoring the live pilots measured, and about 21.5 hours at four concurrent calls or 10.8 at eight. The replay process peaked at 283 MB of memory. Once the response cache is wired into the CLI (Section 9.3), a rerun of unchanged scorings costs nothing. A local quantized 8B model costs nothing per call but is slower per call, so the study's audits run overnight on the Senior Design lab PCs. The Ollama backend (MTLJ-92) is finished in the winter break sprint (Section 9.4), and its first runs measure local throughput and memory on those PCs.

## **16.4 Prompt Shaping**

The team deliberately does not touch the prompts of framework judges. Each judge is used exactly as shipped, at a pinned version, because the goal is to test judges the way teams run them. Editing the prompt would mean testing a different judge. Settings that teams can legitimately choose are treated as test conditions instead. DeepEval, for example, counts claims the context does not mention as faithful by default, and its penalize\_ambiguous\_claims option changes that, so the team runs both settings and reports the difference. For a custom judge, the prompt text is part of the judge's identity, so a prompt edit counts as a new judge version, which is what makes before-and-after comparisons possible. The judge receives three things for each text: the question, the source passages as context, and the answer. Only the answer is ever edited.

## **16.5 Handling Randomness**

Judges do not always give the same score for the same input, even at low temperature. Instead of hiding that, MTLJ measures it. Every original and every edit is scored N times with the same settings, and a change only counts if it is larger than the judge's own measured variation on the originals (Section 10). Newer DeepEval versions offer a lower-variance scoring mode. Audits use the standard mode, because that is what teams deploy, and its variance is what MTLJ is built to measure.

# **17\. Hosting and Deployment** {#17.-hosting-and-deployment}

## **17.1 Where the System Runs Now**

MTLJ is a development and research tool, and in Senior Design I it runs entirely on the team's machines. One command, docker compose up, starts three containers: PostgreSQL 16 on port 5432, the FastAPI service on port 8000, and the Nuxt frontend on port 3000\. A fourth container, Ollama on port 11434, starts only with the models profile. Code is mounted into the containers, so saving a file reloads the API and the website within seconds. The command-line audit runs in a uv-managed environment on the host and writes run directories and the response cache under runs/. Hosted judge calls, when a user chooses them, go directly from the CLI to the OpenAI API, using a key kept in an untracked .env file. The study's audits run the same setup on the Senior Design lab PCs, with Ollama serving the judge model locally.

The repository is hosted on GitHub as a public repository. GitHub Actions runs CI on every pull request and on every push to main, using the same PostgreSQL image as Docker Compose, so tests run against the real database. Dependabot opens pull requests for Python and npm dependencies weekly, and for Docker images and GitHub Actions monthly. Testing routes can be switched off with a setting, so a public deployment would expose only the results API. There is no deployed server and no remote database connection string yet. Figure 19 shows the current and target deployments.

![Figure 19](diagrams/deploy.png)

*Figure 19\. Deployment diagram: the current local setup, GitHub, and the GitHub Pages site planned for Senior Design II. Dashed outlines mark planned parts.*

## **17.2 Where the System Will Be Hosted**

The dashboard needs to be reachable by the instructor, reviewers, and the wider community at the end of Senior Design II. Because every route is read-only and the results are public, the hosting can stay simple and nearly free. The team considered the two options in Table 42 and chose option A.

*Table 42\. Hosting options for Senior Design II*

| Option | How it works | Cost | Trade-off |
| :---- | :---- | :---- | :---- |
| A. Static dashboard | Nuxt builds a static site that reads results files bundled at build time, published on GitHub Pages | Free | No server or database to run; adding a run means rebuilding the site |
| B. Application host with managed database | The API and frontend containers run on a container host, backed by a managed PostgreSQL instance; the connection string is stored as a platform secret | Free tier only (no budget for paid hosting) | Supports filtering and comparing arbitrary runs; one more service to maintain |

The team publishes the final study results with option A, a static site on GitHub Pages, because it costs nothing and has nothing to secure. Option B stays available as the full local stack in Docker Compose, for anyone who wants to compare arbitrary runs. Either way, deployments will run from GitHub Actions on a tagged release, so the hosted version always matches a reviewed commit.

## **17.3 Secrets and Configuration**

All configuration comes from environment variables with working local defaults, read through pydantic-settings. API keys (OPENAI\_API\_KEY) and database URLs are never committed: they live in an untracked .env file, and the static site needs no secrets. CI needs no API key, because integration tests replay recorded fixtures, and the live test that calls a real judge is opt-in. The CI workflow runs with read-only repository permissions.

# **18\. Test Plan and Results** {#18.-test-plan-and-results}

## **18.1 Strategy**

Testing in MTLJ has an unusual second layer. The code must be correct like any software, and the ground truth it produces must also be correct, or every result is wrong even when every test passes. The test plan therefore covers both. Table 43 lists the levels.

*Table 43\. Test levels*

| Level | What it checks | How | When it runs |
| :---- | :---- | :---- | :---- |
| Unit | Each operator, data model, loader, statistic, and engine part in isolation | pytest, one test module per source module, mirroring the source layout | Every pull request and push to main |
| Contract | Every judge adapter behaves the same way: score type and range, empty context, identity fields, verdict rules, no hidden caching of variance | One shared parametrized suite run against every adapter | Every pull request |
| Statistical | Every formula against synthetic data with a known answer, and against the feasibility study's raw scores | Seeded simulations; the spike's tables reproduced exactly | Every pull request |
| Integration | The engine end to end, from records to results.json, against a stub adapter and against recorded DeepEval responses | Replay of 765 recorded scorings with the network blocked | Every pull request |
| Live integration | A real call to DeepEval on gpt-4o-mini | Opt-in pytest marker (\-m integration) and an API key | Before releases and after DeepEval upgrades |
| Database | Connection, ORM round trip, and that the models match the migrations | Tests against the same PostgreSQL 16 image as Docker Compose | Every pull request |
| Frontend | Lint, type checking, and a production build | ESLint, vue-tsc, nuxt build | Every pull request |
| End-to-end (SD2) | Dashboard views against a seeded database, including accessibility checks | Browser automation with axe-core | Every pull request touching the dashboard |
| Ground truth | Whether edits really change or preserve meaning as labeled | Human validation study (Section 12\) | Once on the first full audit's mutants, again after any operator fix |
| Pilot audits | The whole pipeline on a small real run before every large one | mtlj audit run \--limit 20 on gold and corpus records | Before each full audit |

## **18.2 Continuous Integration**

Every pull request runs two CI jobs on GitHub Actions. The Python job checks that uv.lock matches pyproject.toml, installs the locked dependencies, starts PostgreSQL with Docker Compose, then runs Ruff linting, Ruff format checking, and the full pytest suite. The frontend job installs from the lockfile and runs ESLint, type checking, and a production build. A pull request cannot merge to main without one approving review and both jobs passing. Guard tests (tests/test\_ci\_guard.py) make sure that no test in CI can call a real judge: tests that need a live model must carry the integration marker, and the network is blocked during replay tests. The response cache and recorded fixtures mean CI never needs an API key and never pays for a model call.

## **18.3 Results**

Table 44 shows the results of the CI run on main at commit 1aaeeea (November 19, 2026, the merge of the numeric perturbation operator). All 1,127 selected tests passed in 68.9 seconds.

![Figure 20](diagrams/chart_tests.png)

*Figure 20\. Passing tests by area in the CI run of November 19, 2026\.*

*Table 44\. Test results by module (CI run on main, November 19, 2026\)*

| Test module | Tests | Passed | Failed |
| :---- | :---- | :---- | :---- |
| tests/api/test\_health.py | 1 | 1 | 0 |
| tests/api/test\_migrations.py | 1 | 1 | 0 |
| tests/api/test\_testing\_routes.py | 4 | 4 | 0 |
| tests/cli/test\_cli.py | 44 | 44 | 0 |
| tests/data/test\_mutants.py | 112 | 112 | 0 |
| tests/data/test\_ragtruth.py | 28 | 28 | 0 |
| tests/data/test\_records.py | 14 | 14 | 0 |
| tests/engine/test\_audit.py | 22 | 22 | 0 |
| tests/engine/test\_audit\_config.py | 43 | 43 | 0 |
| tests/engine/test\_battery\_config.py | 25 | 25 | 0 |
| tests/engine/test\_cache.py | 35 | 35 | 0 |
| tests/engine/test\_fixtures.py | 42 | 42 | 0 |
| tests/engine/test\_generator.py | 25 | 25 | 0 |
| tests/engine/test\_results.py | 56 | 56 | 0 |
| tests/engine/test\_retry.py | 76 | 76 | 0 |
| tests/engine/test\_runner.py | 49 | 49 | 0 |
| tests/judges/deepeval/test\_faithfulness.py | 18 | 18 | 0 |
| tests/judges/deepeval/test\_faithfulness\_replay.py | 1 | 1 | 0 |
| tests/judges/test\_base.py | 58 | 58 | 0 |
| tests/judges/test\_callable.py | 20 | 20 | 0 |
| tests/judges/test\_contract.py | 63 | 63 | 0 |
| tests/operators/degrading/test\_entity\_swap.py | 20 | 20 | 0 |
| tests/operators/degrading/test\_numeric\_perturbation.py | 61 | 61 | 0 |
| tests/operators/preserving/test\_reformatting.py | 80 | 80 | 0 |
| tests/operators/preserving/test\_verbosity\_padding.py | 4 | 4 | 0 |
| tests/operators/preserving/test\_verbosity\_padding\_levels.py | 23 | 23 | 0 |
| tests/operators/test\_registry.py | 26 | 26 | 0 |
| tests/stats/test\_bootstrap.py | 34 | 34 | 0 |
| tests/stats/test\_correction.py | 25 | 25 | 0 |
| tests/stats/test\_detection.py | 22 | 22 | 0 |
| tests/stats/test\_dose\_response.py | 37 | 37 | 0 |
| tests/stats/test\_paired.py | 15 | 15 | 0 |
| tests/stats/test\_spurious.py | 16 | 16 | 0 |
| tests/stats/test\_variance.py | 14 | 14 | 0 |
| tests/test\_ci\_guard.py | 7 | 7 | 0 |
| tests/test\_record\_fixtures.py | 6 | 6 | 0 |
| Total | 1,127 | 1,127 | 0 |

The single replay test in test\_faithfulness\_replay.py is worth noting because it covers the most ground. It scores all 20 gold-set records and their 133 mutants five times each through the full runner, using the 765 recorded DeepEval responses, and checks the results without touching the network.

## **18.4 Acceptance Tests**

Table 45 maps each user story to the test that shows it is met. Stories whose features are planned for Senior Design II have planned acceptance tests.

*Table 45\. Acceptance tests by user story*

| Story | Acceptance test | Result |
| :---- | :---- | :---- |
| US-01 | A new adapter passes the shared contract suite; the DeepEval adapter passes it and the replay test | Pass |
| US-02 | Loading corpus v1 verifies the checksum and yields 919 records; a record with a blank field is rejected | Pass |
| US-03 | A battery file selects operators and intensities; an unknown operator name stops the run with exit code 2 | Pass |
| US-04 | Regenerating any mutant from its record gives byte-identical text; a changed operator version is refused | Pass |
| US-05 | A run with \--samples 5 stores five scorings per text, and a later run with more samples calls the judge only for the new ones (runner tests; CLI wiring in Sprint 5\) | Pass |
| US-06 | A run killed halfway keeps every finished score on disk, and resuming it completes the run without rescoring (resumption logic done; the CLI command follows in Sprint 5\) | Pass |
| US-07, US-08 | On the feasibility data, the statistics reproduce the documented tables (12 of 20 detected; pooled σ 0.054) | Pass |
| US-09 | mtlj audit run \--dataset gold \--limit 3 completes and prints the summary; audit show reprints it | Pass |
| US-10, US-11 | The profile and comparison views render a seeded run correctly, pass axe-core checks, and work by keyboard | Planned (SD2) |
| US-12 | The validation study meets the bars in Table 19 | Planned (SD2) |
| US-13 | The test suite passes with the network blocked | Pass |
| US-14 | Running the runner twice on the same tasks with the same cache answers the second run entirely from the cache, with a 100% hit rate in the run summary | Pass (runner tests); CLI wiring pending (Section 9.3) |

## **18.5 Senior Design II Test Plan**

Senior Design II adds three kinds of tests. API tests will call every results endpoint against a database seeded from the gold-set run directory, checking response shapes against the Pydantic schemas, pagination, filters, and error codes. Dashboard end-to-end tests will load each view in a headless browser against the same seeded API, check that the numbers shown match results.json, and run axe-core accessibility checks. A failure there blocks the merge like any other test. Finally, the pilot audits act as system tests: each is run on 20 records before any full audit, and its results are reviewed by the Product Owner before the larger run starts.

## **18.6 Defect Handling**

A defect found in review or testing gets a Jira bug linked to the story it affects and a failing test that reproduces it, which must pass before the fix merges. A defect in an operator also requires a version bump (Section 8.1), so results produced before and after the fix can never be confused.

# **19\. Legal and Ethical Considerations** {#19.-legal-and-ethical-considerations}

## **19.1 Data Licensing and Use**

MTLJ uses only public research data. RAGTruth is released under the MIT license, which permits the project's use. Its question-answering records are built on MS MARCO \[17\], whose terms allow non-commercial research use, and MTLJ's use (academic research and an open-source tool) falls within them. The frozen corpus is committed to the repository with a manifest recording its source and filter chain, and any future redistribution of the corpus outside the repository will be checked against both licenses. The corpus contains web-search questions and model answers. It holds no information about the team's users, and MTLJ collects no personal data.

## **19.2 Software Licenses**

Every dependency is open source under a permissive license (MIT, BSD, or Apache 2.0), including DeepEval, Ragas, spaCy, FastAPI, Nuxt, and PrimeVue. Llama 3.1, the local judge model for every audit, is distributed under Meta's community license \[15\], which permits research use and requires attribution. MTLJ is released under the MIT license so others can use and extend it; the LICENSE file is added to the repository in the winter break sprint (MTLJ-107).

## **19.3 Third-Party Model Services**

Hosted judge calls send the corpus text (public questions, passages, and answers) to OpenAI under its API terms \[21\]. No private or personal data is ever sent. The team's API keys are personal and are kept out of the repository, and each key should have a monthly spending limit set on the provider's dashboard.

## **19.4 Responsible Reporting of Judge Weaknesses**

The project's main output is a public statement about where specific, named open-source judges fail. That carries a responsibility to be accurate and fair:

* **Report what was measured, with its limits.** Every rate is published with its interval, its comparison against chance, and the corpus, model, and settings it came from. Findings are framed as properties of a judge configuration on this corpus, not as general verdicts on a project.

* **Report results that do not support the pitch.** The team agreed in advance to publish results as measured even if judges turn out to be good, so the conclusions cannot be chosen after the fact.

* **Give maintainers notice.** Before publishing findings about a framework, the team will open an issue with that framework's maintainers describing the weakness and how to reproduce it with MTLJ. Every result is reproducible from its run directory.

* **Avoid misuse.** MTLJ shows which edits slip past a judge. In principle someone could use that knowledge to craft outputs that pass a weak judge. The same knowledge is what developers need to fix or replace the judge, the edits are simple and already documented in the research literature, and the tool tests judges rather than attacking deployed systems, so the team judges the benefit to outweigh the risk.

## **19.5 Use of AI in This Project**

Generative AI is excluded from making ground truth by design (NFR-01). Team members used AI coding and writing assistants during development and in preparing this document, as permitted by the course. Every contribution was reviewed and, where needed, rewritten by team members, and every number in this document was checked against the repository, the Jira exports, or the CI logs.

# **20\. Budget** {#20.-budget}

MTLJ has no sponsor and no budget. The only money spent is \$10 of OpenAI API calls for the feasibility study and the pilot audits, paid personally by Ethan Goedelman. Everything else is free: every Senior Design II audit runs on local models on the Senior Design lab PCs, and every tool the team uses has a free plan. Table 46 lists the costs.

*Table 46\. Project budget*

| Item | Purpose | Cost so far | Expected for SD2 | Notes |
| :---- | :---- | :---- | :---- | :---- |
| OpenAI API (gpt-4o-mini) | Feasibility study and pilot audits | \$10 (paid by Ethan Goedelman) | \$0 | No hosted calls are planned; every audit runs on local models |
| Local inference (Ollama) | Every Senior Design II audit | \$0 | \$0 | Senior Design lab PCs |
| GitHub (repository, Actions, Dependabot) | Code hosting and CI | \$0 | \$0 | Free for public repositories |
| Jira and Confluence | Backlog, sprints, documentation | \$0 | \$0 | Free plan, up to 10 users |
| Figma | Mockups | \$0 | \$0 | Education plan |
| Discord | Daily communication | \$0 | \$0 | Free |
| Hosting | Public dashboard | \$0 | \$0 | Static site on GitHub Pages |
| Total |  | \$10 | \$0 |  |

Running every audit locally trades money for time. Run time scales linearly with the number of judge configurations, the number of samples per text, and the number of operators in the battery, so the team spreads runs overnight across the Senior Design lab PCs, and N \= 3 is the fallback if time runs short (Section 10.6).

Figure 21 shows the same budget by item. The \$10 of OpenAI calls for the feasibility study and pilot audits is the only spending; every other item is free.

![Figure 21](diagrams/chart_budget.png)

*Figure 21\. Project budget by item: spent in Senior Design I and planned for Senior Design II.*

# **21\. Project Management** {#21.-project-management}

## **21.1 Team and Roles**

Roles come from the signed team contract. Everyone has a primary and a secondary area, so every part of the system has at least two people who understand it. Table 47 lists them.

*Table 47\. Team roles*

| Member | Primary role | Secondary role | Main contributions so far |
| :---- | :---- | :---- | :---- |
| Ethan Goedelman | Product Owner; experimental design, statistics, and judge adapters | Mutation operators; execution engine | Project proposal, feasibility study, corpus selection and freeze, every statistical definition and its implementation, response cache, retry handling, Ragas adapter, pronoun-reference safety check, pilot audits, this document and the requirements specification |
| Ben Duffaut | Scrum Master; full stack (CLI, database, dashboard) and execution engine | Judge adapters | Repository, CI, Docker Compose and setup guide, data models, corpus loader, contract tests, async runner, audit command, results file, configuration files, recorded fixtures, run resumption, rate limiting, README and quickstart, meeting notes, and Figma mockups. |
| Gia Do | Mutation operators | Experimental design | Record format, operator interface, padding source, entity substitution, verbosity padding, reformatting, numeric perturbation, operator versions, operator registry, seeding, battery configuration, mutant generation, dataset sanity checks, negation insertion; validity filter and rejection logging in progress |

## **21.2 Agile Process**

The team runs Scrum \[27\] in two-week sprints, tracked in Jira. The Product Owner owns the backlog and its priorities, the Scrum Master runs the ceremonies and removes blockers, and the whole team estimates and commits to each sprint's work.

**Sprint planning** happens at the start of each sprint, at the weekly in-person meeting. The team reviews the carry-over from the last sprint, the Product Owner proposes the highest-priority backlog items, and the team estimates any unpointed items in story points (Fibonacci scale) and commits to a set that fits its recent velocity. Every item pulled into a sprint has a short reason it exists, a "Delivered when" checklist, an assignee, and a point estimate.

**Daily standups** are asynchronous, posted in a Discord channel. Each member writes what they finished, what they are working on next, and anything blocking them. This is different from a co-located team's spoken standup, but it suits three students with different class schedules, and it leaves a written record that the Scrum Master reviews daily.

**Weekly meetings** are held in person, usually Tuesday or Thursday before class, with an agenda and shared notes in Confluence (MTLJ-73). They cover progress against the sprint, blocked items, decisions that need the whole team (such as each statistical definition, which was ratified at a meeting before it was implemented), and a check of Jira status, since tickets have occasionally moved columns by accident.

**Sprint review and retrospective** happen at the meeting that closes each sprint. In the review, the team walks through what merged, demonstrates working features from the command line, and moves unfinished items to the next sprint or back to the backlog. In the retrospective, the team discusses what to keep and what to change. The "lessons learned" in Section 21.7 came out of these retrospectives.

## **21.3 Definition of Done and Workflow**

A story only moves to Done (MTLJ-20) when it is merged through a reviewed pull request, CI is green, it has tests or the ticket explains why not, every item on its checklist is met, and anything a teammate needs to use it is documented.

Jira is linked to GitHub. Moving a task to In Progress creates its branch, named after the ticket key, and commits and pull requests that mention the key appear on the ticket. Pull requests use a template that asks for the ticket, what changed, and how it was tested. Nothing merges to main without one approving review and a passing build. The repository's docs/CONTRIBUTING.md explains this flow step by step for new contributors.

## **21.4 Epics**

The backlog is split into fourteen epics that match the system's components and research activities. Figure 22 and Table 48 show where each stands at the end of Senior Design I: 60 of the 97 tasks are done, 17 are planned for the winter break sprint, and the remaining 20 belong to Senior Design II: the database, the dashboard, the validation study, and the final audit and its write-up. Dataset Acquisition is complete, and seven more epics finish with the winter break sprint.

![Figure 22](diagrams/chart_epics.png)

*Figure 22\. Task status by epic at the end of Senior Design I.*

*Table 48\. Epics and task status at the end of Senior Design I*

| Key | Epic | Tasks | Done | Winter sprint | Later |
| :---- | :---- | :---- | :---- | :---- | :---- |
| MTLJ-1 | Documentation and Course Deliverables | 5 | 4 | 1 | 0 |
| MTLJ-2 | Core Data Model and Persistence | 10 | 5 | 0 | 5 |
| MTLJ-3 | Dataset Acquisition and Curation | 5 | 5 | 0 | 0 |
| MTLJ-4 | Project Infrastructure and Tooling | 9 | 8 | 1 | 0 |
| MTLJ-5 | Empirical Audit and Findings | 6 | 1 | 3 | 2 |
| MTLJ-6 | Dashboard | 8 | 1 | 0 | 7 |
| MTLJ-7 | Validation Study | 6 | 0 | 2 | 4 |
| MTLJ-8 | Degrading Operators | 7 | 4 | 3 | 0 |
| MTLJ-9 | Preserving Operators | 6 | 5 | 1 | 0 |
| MTLJ-10 | Adapter Layer | 7 | 5 | 2 | 0 |
| MTLJ-11 | Analysis and Statistics | 10 | 9 | 1 | 0 |
| MTLJ-12 | Command Line Interface | 4 | 2 | 1 | 1 |
| MTLJ-13 | Mutation Engine | 5 | 4 | 0 | 1 |
| MTLJ-14 | Execution Engine | 9 | 7 | 2 | 0 |
|  | Total | 97 | 60 | 17 | 20 |

![Figure 23](screenshots/jira_epics.png)

*Figure 23\. The MTLJ epics in Jira.*

## **21.5 Sprint Reviews**

Figure 24 shows the points each sprint committed to and completed. Velocity rose quickly as the infrastructure built in Sprint 1 paid off, and Sprint 4 completed 13 of its 23 items, moving nine follow-up items, including the full audit, into the winter break sprint on purpose.

![Figure 24](diagrams/chart_velocity.png)

*Figure 24\. Story points committed and completed in Sprints 1 to 4\.*

**Sprint 1 (September 29 to October 13).** The goal was to be able to run a judge locally, understand the data, and find out whether the core measurement works. The team planned 15 items (41 points) and finished 11 (26 points): all the infrastructure, the setup guide, the Definition of Done, the dataset survey, the standard record format, the operator interface, and the filler source. The feasibility study finished and went to review. The main takeaway was that the team had more capacity than expected, so Sprint 2 was planned bigger.

**Sprint 2 (October 13 to 27).** The sprint committed to 23 items (89 points), building the first working piece of each engine. The team completed 15 items (about 52 points): the record and mutant models, the loader, the frozen corpus, the adapter interface, the callable adapter and contract tests, the paired comparison, detection rate, variance estimation, the first two operators, and mutant generation. Eight items (37 points), including the async runner, the DeepEval adapter, and the bootstrap intervals, carried into Sprint 3\. The over-commitment was a lesson in itself: points in review are not points done.

**Sprint 3 (October 27 to November 10).** The sprint committed to 20 items (83 points), including the carry-over, and completed 18 (76 points). It delivered the DeepEval adapter, the async runner, repeated sampling, retries, the response cache, recorded fixtures, every remaining statistic (spurious sensitivity, bootstrap intervals, Benjamini-Hochberg correction, and dose-response curves), the operator registry, seeding, battery configuration, the reformatting operators, the audit run command, the results file, and configuration files. Two items moved to Sprint 4: the Ollama integration (5 points) and the recurring meeting-notes task (2 points), which continues every sprint. By the end of Sprint 3, the command-line audit worked end to end.

## **21.6 Current Sprint and Senior Design II Sprints**

**Sprint 4 (November 10 through finals week in December)** was the largest sprint of the semester: 23 items and 94 points. The team completed 13 items (52 points): run resumption, rate limiting, dataset sanity checks, the negation operator and the pronoun-reference check, the Ragas adapter, the pilot audits, the README, and this design documentation. After the pilots showed four problems to fix before the full audit (Section 11.5), the team moved nine items into Sprint 5, a winter break sprint: the validity filter and rejection logging, the resume command, the architecture diagrams, sentence reordering, judge selection, the Ollama integration, which is being rebuilt as a model backend for both adapters (Section 9.4), and the full audit with its write-up. It also dropped the presentation ticket, because the format of the Senior Design II presentations is not known yet; a new ticket will be written when it is. Table 49 lists every item, and Figure 25 shows the sprint board.

*Table 49\. Sprint 4 backlog*

| Key | Item | Assignee | Points | Status |
| :---- | :---- | :---- | :---- | :---- |
| MTLJ-43 | Build dataset sanity checks | Gia Do | 3 | Done |
| MTLJ-56 | Implement audit resume command | Ben Duffaut | 3 | Moved to Sprint 5 |
| MTLJ-61 | Implement negation insertion operator | Gia Do | 5 | Done |
| MTLJ-62 | Implement numeric perturbation operator | Gia Do | 3 | Done |
| MTLJ-63 | Build validity filter for degrading mutants | Gia Do | 5 | Moved to Sprint 5 |
| MTLJ-64 | Add per-operator rejection-rate logging | Gia Do | 2 | Moved to Sprint 5 |
| MTLJ-65 | Implement Ragas faithfulness adapter | Ethan Goedelman | 5 | Done |
| MTLJ-70 | Write the SD1 design document | Ethan Goedelman | 8 | Done |
| MTLJ-71 | Write the requirements specification | Ethan Goedelman | 5 | Done |
| MTLJ-72 | Produce system architecture diagrams | Ben Duffaut | 3 | Moved to Sprint 5 |
| MTLJ-73 | Maintain meeting agendas, minutes, and attendance | Ben Duffaut | 2 | Done |
| MTLJ-74 | Write user-facing README and quickstart | Ben Duffaut | 3 | Done |
| MTLJ-75 | Prepare SD1 presentation materials | Ethan Goedelman | 5 | Removed |
| MTLJ-79 | Implement sentence reordering operator | Ethan Goedelman | 3 | Moved to Sprint 5 |
| MTLJ-80 | Implement pronoun-reference safety check | Ethan Goedelman | 3 | Done |
| MTLJ-86 | Execute the full audit battery | Ethan Goedelman | 8 | Moved to Sprint 5 |
| MTLJ-87 | Analyze results and write up findings | Ethan Goedelman | 5 | Moved to Sprint 5 |
| MTLJ-88 | Select and justify the judge population | Ethan Goedelman | 3 | Moved to Sprint 5 |
| MTLJ-89 | Run pilot audits | Ethan Goedelman | 5 | Done |
| MTLJ-91 | Implement run resumption from partial state | Ben Duffaut | 5 | Done |
| MTLJ-92 | Integrate Ollama for local judge serving | Ben Duffaut | 5 | Moved to Sprint 5 |
| MTLJ-96 | Implement concurrency and rate limiting | Ben Duffaut | 3 | Done |
| MTLJ-101 | Add operator version to mutant provenance and IDs | Gia Do | 2 | Done |
|  | Total: 23 items |  | 94 | 13 done, 9 moved, 1 removed |

![Figure 25](screenshots/jira_board.png)

*Figure 25\. Jira board for Sprint 4, after the unfinished items moved to Sprint 5\.*

Table 50 shows the plan for the remaining sprints. Sprints 1 to 4 made up Senior Design I, Sprint 5 runs over winter break, and Sprints 6 to 12 make up Senior Design II, with one longer sprint over spring break. Plans can change at each sprint planning, but the milestones in Table 51 anchor them.

*Table 50\. Sprint plan through the end of Senior Design II*

| Sprint | Dates | Focus |
| :---- | :---- | :---- |
| 1 | Sep 29 to Oct 13, 2026 | Setup, corpus survey, interfaces, feasibility study (done) |
| 2 | Oct 13 to Oct 27, 2026 | Data models, loader, frozen corpus, adapters, first operators (done) |
| 3 | Oct 27 to Nov 10, 2026 | DeepEval adapter, async runner, cache, retries, all core statistics, audit command (done) |
| 4 | Nov 10 to Dec 11, 2026 (through finals) | Run resumption, rate limiting, negation operator and pronoun check, Ragas adapter, pilot audits, final design document (done; follow-ups moved to Sprint 5\) |
| 5 | Dec 12, 2026 to Jan 11, 2027 (winter break) | Best effort over winter break: validity filter and rejection logging, entity swap fix and hand check, numeric perturbation repeated-dose fix, response cache in mtlj audit run, Ollama backend for local judges, resume command, judge selection, first full audit and findings write-up, sentence reordering, annotation protocol and sampling tool, license |
| 6 | Jan 12 to Jan 26, 2027 | Database schema, migrations, and repository layer; results API; dashboard layout and navigation; SD2 presentation |
| 7 | Jan 26 to Feb 9, 2027 | Judge profile view; first review round |
| 8 | Feb 9 to Feb 23, 2027 | Comparison view; second review round; agreement statistics |
| 9 | Feb 23 to Mar 9, 2027 | Operator validation scores; fix or drop weak operators |
| 10 | Mar 9 to Mar 30, 2027 | Re-run the full audit with the validated operators (includes spring break) |
| 11 | Mar 30 to Apr 13, 2027 | Final analysis; dose-response view and mutant explorer if time allows |
| 12 | Apr 13 to Apr 24, 2027 | Findings write-up, README and quickstart, final documents and presentation |

![Figure 26](diagrams/chart_timeline.png)

*Figure 26\. Project timeline through the end of Senior Design II.*

*Table 51\. Major milestones*

| Milestone | Target | How it is shown |
| :---- | :---- | :---- |
| Feasibility confirmed | Oct 2026 (met) | Feasibility study write-up |
| Corpus v1 frozen | Oct 23, 2026 (met) | 919 records with a committed checksum |
| First end-to-end CLI audit | Nov 9, 2026 (met) | mtlj audit run on the gold set with intervals |
| Final design document | End of SD1 | This document |
| Pilot audits; first full audit | Nov 24, 2026 (met); Jan 11, 2027 | Pilot write-up (Section 11.4); full audit run directories and findings (Section 11.5) |
| Dashboard MVP | Late Feb 2027 | Profile and comparison views on real results |
| Ground truth validated | Mar 9, 2027 | Validation score and agreement for every operator |
| Final audit with validated operators | Mar 30, 2027 | At least two published judges audited with validated operators |
| Final delivery | End of SD2 | Findings write-up, documentation, and final presentation |

Figure 27 shows the product backlog in Jira. It holds the 20 tasks left for Senior Design II, grouped by epic. All of them are Senior Design II work: the database, the dashboard, the validation study, and the final audit. Most are not yet pointed, since tasks get points when they are pulled into a sprint. Figure 28 shows Sprint 5, the winter break sprint, as first planned in Jira: 16 items and 56 story points, with the validity filter already in review. One more task was added after this screenshot, for 17 in all.

![Figure 27](screenshots/jira_product_backlog.png)

*Figure 27\. Jira product backlog: the tasks left for Senior Design II, grouped by epic.*

*![Figure 28](screenshots/jira_sprint5.png)*

*Figure 28\. Jira backlog for Sprint 5, the winter break sprint (December 12, 2026 to January 11, 2027).*

## **21.7 Lessons Learned**

Several lessons from the first three sprints changed how the team works:

* **Check the data, not just the schema.** The corpus filter looked right but treated any hallucination field as "true" just because it existed. It was caught only by inspecting records by hand, so hand checks are now part of every data task.

* **Test the risky dependency first.** DeepEval's async mode had been reported to hang on Windows, so the team ran a single call on each member's machine before the feasibility study instead of finding out halfway through it.

* **Small decisions need a home.** Choices such as the verdict-count rule were first made in ticket comments and almost got lost, so decisions now get a dated entry in docs/metrics.md and in Confluence.

* **Points in review are not points done.** Sprint 2 committed to more than the team could finish and review. Sprint 3 was planned against completed work and finished 18 of its 20 items, and Sprint 4 moved its pilot follow-ups into a dedicated winter break sprint instead of rushing them before the semester ended.

* **Keep Jira honest.** Tickets occasionally moved columns by accident when they were mentioned in another ticket, so status is checked at the weekly meeting instead of trusted blindly.

# **22\. Risks and Mitigation** {#22.-risks-and-mitigation}

Table 52 lists the main risks, their impact, and what the team is doing about each.

*Table 52\. Risk register*

| Risk | Impact | Likelihood | Mitigation | Status |
| :---- | :---- | :---- | :---- | :---- |
| Edits that do not really change meaning (equivalent mutants) | High | Medium | Strict operator rules, validity filter, two-person human review | Filter in the winter break sprint; review in SD2 |
| An entity swap breaks grammar instead of meaning, or swaps a mislabeled entity | High | High | Same-type swaps only; validity filter; skip verbs and non-names; hand-check 50 mutants before the full run | Confirmed by the pilots: 7 of 13 gold-set swaps invalid (Section 8.9) |
| A "harmless" edit actually hurts quality | Medium | Medium | Filler from the record's own context; report as curves; extra review of preserving edits | Mitigated by design |
| Judge randomness hides real effects | High | High | Repeated sampling, paired comparison, noise-based threshold, intervals | Mitigated; validated on the feasibility data |
| Scores stuck at 1.0 (saturation) | Medium | Medium | Report it honestly; run the penalize\_ambiguous\_claims setting; note it as a limitation | See Section 11.4 |
| Labels give only direction | Medium | Certain | Report detection and sensitivity, not accuracy or calibration | Accepted limitation |
| Long audits crash or take hours | Medium | Medium | Stream results, retries, resume, rate limiting, local models, pilots first; wire the cache into the CLI | Mitigated once the cache is wired in (Section 9.3) |
| Framework updates break adapters | Medium | Medium | Pinned versions, adapters, contract tests, replayed fixtures in CI | Mitigated |
| Numeric perturbation loses its higher intensities to the repeated-dose rule | Medium | Certain | Skip the repeated-dose check for operators whose intensity is not a count | Found by the pilots (Section 8.4); fix in the winter break sprint |
| Run time is longer than planned (local model speed not yet measured) | Medium | Medium | Pilot run on the lab PCs before the full audit; N \= 3 as a fallback | Open |
| Local audits run too slowly for the schedule | Medium | Low | Several lab PCs running overnight, the response cache, resume, pilot runs to size each audit, N \= 3 as a fallback | Mitigated |
| Team capacity | High | Medium | Smaller MVP, agreed cut order, backup roles, raise problems early | Ahead of plan |
| Dashboard slips | Medium | Medium | Dashboard is off the critical path; the CLI and results file deliver every result | Mitigated by design |

The risks that matter most are the ones that would make a failure the tool's fault instead of the judge's. That is why every degrading operator has strict rules and a filter, and why the human review checks that the expected directions actually hold. The biggest remaining unknown is score saturation. Faithfulness judges often give the same top score to many answers. If clean answers almost always get 1.0, the measured noise could be close to zero, which would make effects look huge while weakening the argument that judges need statistics at all. The team has agreed to report whatever it finds rather than pick a story afterward.

# **23\. Project Status and What Is Next** {#23.-project-status-and-what-is-next}

## **23.1 MVP Status**

Table 53 compares the MVP scope with what exists at the end of Senior Design I.

*Table 53\. MVP scope and status*

| Component | Required | Status |
| :---- | :---- | :---- |
| Corpus | RAGTruth question answering, clean answers only, standard format, frozen and checksummed | Done |
| Adapters | Common interface, DeepEval and plain Python adapters, shared contract tests | Done |
| Operators | Entity substitution, numeric perturbation, reformatting, and verbosity padding at several intensities | Done |
| Validity filter | Filter for degrading mutants with rejection logging | Sprint 5 (winter break) |
| Mutation engine | Full provenance, seeded generation, operator versions, battery files | Done |
| Execution engine | Async runner, repeated sampling, retries, cache, fixtures | Done |
| Execution engine | Resume, rate limits, local models | Partial (resume command and Ollama backend in Sprint 5\) |
| Analysis | Detection rate, spurious sensitivity, noise floor, Wilson and bootstrap intervals, versioned results file | Done (plus correction and dose-response curves, originally stretch goals) |
| Interfaces | CLI run, show, and resume | Run and show done; resume command in Sprint 5 |
| Interfaces | Database, results API, dashboard profile and comparison views | Designed (SD2) |
| Validation | 100 or more edits, two reviewers each, agreement measured, weak operators fixed or dropped | Planned (SD2) |
| Result | At least two published judges audited and written up | Pilots done (Sprint 4); first full audit in the winter break sprint (Sprint 5); final audit with validated operators in March 2027 |

The team is well ahead of the plan made in the preliminary design document. Everything in the MVP except the validity filter, the resume command, and the Ollama backend (all in the winter break sprint), the dashboard, the validation study, and the audit of published judges is done, and so are four stretch goals: the multiple-comparison correction, dose-response curve fitting, negation insertion, and the Ragas adapter. Nothing in the MVP is expected to be cut. If the schedule tightens, the team will revisit scope together, but human validation of the ground truth stays in regardless.

## **23.2 Is This the End of the Project?**

The Senior Design deliverable ends in April 2027 with the audit results and the tool. The project itself is designed to outlive the course. MTLJ will be released as an open-source package, and the natural next steps are already scoped:

* **More judges and frameworks.** Adapters for Promptfoo and custom judges, and audits of new judge versions as they are released.

* **More operators.** Citation fabrication and orthographic noise, plus operators for other quality dimensions such as answer relevance.

* **More domains.** A second corpus from technical, legal, or medical text, frozen as a new corpus version, to test whether findings transfer beyond everyday web questions.

* **CI integration.** A GitHub Action that runs a small audit when a judge's prompt changes and fails the pull request if detection drops or spurious sensitivity rises beyond the interval.

* **Publication.** A short paper or technical report on the audit findings.

The project has no external sponsor, so there is no sponsor to request a follow-on team. The student sponsor intends to keep maintaining the package, and the design, documentation, and handoff guide (Appendix A) are written so that another team could pick it up without contacting the original authors.

# **24\. Conclusion** {#24.-conclusion}

MTLJ has gone from a proposal to a working tool that has already been used. The corpus is chosen, frozen, and sanity-checked. Five operators make seeded, versioned, fully traceable edits, and a sixth (sentence reordering), a validity filter for garbled edits, and the Ollama backend for local judge models follow in the winter break sprint. DeepEval and Ragas adapters, the asynchronous runner with rate limiting and retries, the response cache, recorded fixtures, and the run resumption logic make audits practical and cheap. Every statistic the study needs is defined, ratified, implemented, and tested, and the team has run pilot audits that sized the full study and found four problems to fix before it runs. The feasibility study showed that the core measurement works: a widely used faithfulness judge reacts to a deliberate contradiction clearly enough to stand out from its own noise, and ignores formatting and padding at the strengths tested. It also found real blind spots, such as contradictions marked "unclear" and false alarms on answers humans verified as clean.

The winter break sprint fixes the problems the pilots found and runs the first full audit of the selected judges. Senior Design II then adds the database-backed results service and the dashboard, validates the ground truth with a human review, and re-runs the full audit with the validated operators to produce the project's main result. The design in this document is complete enough for that work to proceed without open architectural questions, and detailed enough that another team could continue it from this document and the repository alone.

# **Acknowledgments** {#acknowledgments}

The team thanks Dr. Richard Leinecker for his guidance and feedback throughout Senior Design I, including the review of the preliminary design document that shaped this one. The project builds directly on the work of others: the authors of RAGTruth, whose human-annotated corpus provides MTLJ's known-good answers; the MS MARCO team, whose questions and passages underlie that corpus; and the maintainers of DeepEval, Ragas, spaCy, and the other open-source libraries listed in Section 15\.

Development and testing run on the team members' own laptops, and continuous integration runs on GitHub Actions runners provided free for public repositories. The study's audits run local judge models through Ollama on the Senior Design lab PCs. The only hosted judge calls, for the feasibility study and the pilot audits, used the OpenAI API and were paid for personally by Ethan Goedelman.

# **Appendix A. Handoff Guide** {#appendix-a.-handoff-guide}

This appendix is for a team that inherits MTLJ without access to its authors. With this document and the repository, a new team should be able to set up, run an audit, and extend the system within a day.

## **A.1 Getting Started**

1. Install Docker Desktop and Git. On Windows, clone into a short path such as C:\\code, because some packages have very long file paths.

2. Clone the repository (github.com/SeniorDesignL13/Mutation-Testing) and run docker compose up from its root. The first start takes a few minutes.

3. Open http\://localhost:3000. The stack-status page should show green checks for the API, the database, and the outbound network. The API's interactive documentation is at http\://localhost:8000/docs.

4. To run audits, install uv and run uv sync. For a local judge model (once the Ollama backend lands in the winter break sprint), start Ollama with docker compose \--profile models up; for a hosted one, add OPENAI\_API\_KEY to a .env file in the rep  ository root.

5. Run uv run mtlj audit run \--dataset gold \--limit 3 \--output runs/example. It scores 3 records and their mutants five times each (115 scorings, about four minutes, under fifteen cents) and prints the summary.

6. Before every pull request, run uv run python scripts/check.py, which formats, lints, and tests the code the same way CI does.

## **A.2 Repository Map**

*Table 54\. Repository layout*

| Path | Contents |
| :---- | :---- |
| src/mtlj/operators/ | Mutation operators: degrading/ and preserving/; the registry finds new files automatically |
| src/mtlj/judges/ | The Judge base class, the callable adapter, and the DeepEval adapter |
| src/mtlj/engine/ | Generator, runner, retries, cache, fixtures, audit orchestration, configuration, and results |
| src/mtlj/stats/ | Paired deltas, detection rate, spurious sensitivity, variance, bootstrap, correction, and dose-response |
| src/mtlj/data/ | Record and mutant models and the RAGTruth loader |
| src/mtlj/cli/ | The mtlj command |
| src/mtlj/api/ | The FastAPI application, database session, and models |
| frontend/ | The Nuxt and PrimeVue website |
| tests/ | Tests, laid out like src/mtlj/; tests/fixtures/ holds the gold set and recorded judge scores |
| corpus/v1/ | The frozen corpus, its checksum, and its manifest |
| configs/ | Example audit and battery files |
| migrations/ | Alembic database migrations |
| docs/ | Developer guide, contribution rules, metric definitions, operator reference, results format, fixtures, corpus notes, and this document's sources |
| spike/ | The feasibility study's data and scripts |

## **A.3 Extending the System**

**Adding an operator.** Create a file in src/mtlj/operators/degrading/ or preserving/ with a subclass of MutationOperator. Give it metadata (a unique name, family, expected direction, version=1, and its parameters) and implement apply. It must be deterministic for a given seed, must return the text unchanged with changed=False when it cannot apply, and must record what it changed in details. Add a test module that mirrors the file, and a section in docs/operators.md explaining what intensity means for it and its default levels. It must not call any language model.

**Adding a judge.** Subclass Judge, set its name, model, version, and score range, and implement score\_raw. Return a RawScore with verdict counts if the judge reports them, and None for the counts if it does not. Never invent them. Add the adapter to the contract test parameters, which run the shared checks against it. Record a fixture file for it if integration tests should replay it.

**Adding a statistic.** Write the definition, a worked example on real data, and the decisions behind it in docs/metrics.md, and have the team ratify it before implementing it. Then implement it in src/mtlj/stats/, test it on synthetic data with a known answer, and add its fields to the results file following the versioning rules in Section 13.5.

**Changing the corpus.** Never edit corpus/v1/. Create corpus/v2/ with its own script, manifest, and checksum, and record what changed and why.

## **A.4 Where to Find Things**

*Table 55\. Project documentation*

| Document | What it covers |
| :---- | :---- |
| README.md | Getting started, running an audit, and the repository layout |
| docs/DEVELOPER.md | Running Python locally, adding packages, tables, routes, and pages, and troubleshooting |
| docs/CONTRIBUTING.md | Jira and GitHub workflow, Git step by step, pull requests, code style, naming, and tests |
| docs/metrics.md | Every statistic: definition, worked example, decisions, and code |
| docs/operators.md | Every operator: intensities, default levels, rules, and versioning |
| docs/results.md | The run directory and the results.json format |
| docs/fixtures.md | Recording and replaying judge responses |
| docs/corpus-v1.md | How corpus v1 was chosen, filtered, and frozen |
| docs/spike-effect-size.md | The feasibility study's method, results, and data |
| docs/fdd/ | This document's text, diagrams, charts, and build script |

# **Appendix B. Glossary** {#appendix-b.-glossary}

*Table 56\. Glossary*

| Term | Meaning |
| :---- | :---- |
| Adapter | A small class that wraps a judge behind MTLJ's common Judge interface |
| Battery | The list of operators and intensities an audit runs |
| Degrading operator | An edit that makes an answer worse, so a good judge's score should drop |
| Detection rate | The share of testable degrading mutants whose score dropped by more than the threshold |
| Dose-response curve | A curve fitted through an operator's hit rate at each intensity; its onset is where the judge starts to react |
| Gold set | The 20 corpus records checked by hand in the feasibility study, used for development and tests |
| Intensity | A number from 0 to 1 that sets how strong an operator's edit is |
| Judge | An LLM-based scoring function, such as DeepEval's faithfulness metric |
| Mutant | An edited copy of a known-good answer, with full provenance |
| Noise floor (σ) | The judge's pooled run-to-run standard deviation on unchanged originals |
| Paired delta | An original's mean score minus its mutant's mean score |
| Preserving operator | An edit that changes an answer's form but not its quality, so a good judge's score should not move |
| Provenance | Everything needed to explain and regenerate a mutant: record, operator and version, intensity, parameters, seed, and what changed |
| RAG | Retrieval-augmented generation: answering a question from retrieved passages |
| Spurious sensitivity | The share of testable preserving mutants whose score moved, in either direction, by more than the threshold |
| Threshold (τ) | The smallest change in mean score that counts as a reaction, derived from the noise floor and N |
| Validity filter | A check that rejects degrading mutants that are garbled rather than contradictory |

# **Appendix C. Copyright Permissions** {#appendix-c.-copyright-permissions}

This appendix lists the third-party material the project uses and the terms that permit its use.

* RAGTruth corpus: released under the MIT license, which permits use, modification, and redistribution with attribution. Corpus v1, a filtered subset, is redistributed in the project repository with its source and filter chain recorded in a manifest.  
* MS MARCO: the questions and passages underlying RAGTruth's question-answering records are provided by Microsoft for non-commercial research use. MTLJ is an academic, non-commercial project.  
* Software: every dependency is open source under a permissive license (MIT, BSD, or Apache 2.0), including DeepEval, Ragas, spaCy and its en\_core\_web\_sm model, FastAPI, Nuxt, and PrimeVue. Llama 3.1, the local judge model for every audit, is distributed under Meta's Llama 3.1 Community License, which permits research use with attribution.  
* Figures: every diagram and chart in this document was created by the team with PlantUML or Matplotlib, the dashboard mockups were designed by the team in Figma, and the Jira screenshots show the team's own project. No third-party images are reproduced.  
* MTLJ itself: released under the MIT license (Jira MTLJ-107).

# **References** {#references}

\[1\]Beller, M., Wong, C.-P., Bader, J., Scott, A., Machalica, M., Chandra, S., and Meijer, E. "What It Would Take to Use Mutation Testing in Industry: A Study at Facebook." Proceedings of ICSE-SEIP 2021\. https\://doi.org/10.1109/ICSE-SEIP52600.2021.00036

\[2\]Benjamini, Y., and Hochberg, Y. "Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing." Journal of the Royal Statistical Society, Series B, 57(1), 1995, pp. 289-300.

\[3\]Bird, S., Klein, E., and Loper, E. Natural Language Processing with Python. O'Reilly Media, 2009\. NLTK available at https\://www\.nltk.org

\[4\]Cohen, J. "A Coefficient of Agreement for Nominal Scales." Educational and Psychological Measurement, 20(1), 1960, pp. 37-46.

\[5\]Confident AI. DeepEval: The LLM Evaluation Framework. Open-source software, Apache License 2.0. https\://github.com/confident-ai/deepeval

\[6\]Efron, B., and Tibshirani, R. J. An Introduction to the Bootstrap. Chapman and Hall/CRC, 1993\.

\[7\]Es, S., James, J., Espinosa-Anke, L., and Schockaert, S. "RAGAS: Automated Evaluation of Retrieval Augmented Generation." Proceedings of EACL 2024 (System Demonstrations). https\://arxiv.org/abs/2309.15217

\[8\]Explosion AI. spaCy: Industrial-Strength Natural Language Processing in Python, and the en\_core\_web\_sm 3.8 model card. Open-source software, MIT License. https\://spacy.io/models/en

\[9\]FastAPI contributors. FastAPI framework documentation. https\://fastapi.tiangolo.com

\[10\]Jia, Y., and Harman, M. "An Analysis and Survey of the Development of Mutation Testing." IEEE Transactions on Software Engineering, 37(5), 2011, pp. 649-678.

\[11\]Krippendorff, K. Content Analysis: An Introduction to Its Methodology, 4th ed. SAGE Publications, 2018\.

\[12\]Kwon, W., et al. "Efficient Memory Management for Large Language Model Serving with PagedAttention." Proceedings of SOSP 2023\. vLLM available at https\://github.com/vllm-project/vllm

\[13\]Li, J., Cheng, X., Zhao, W. X., Nie, J.-Y., and Wen, J.-R. "HaluEval: A Large-Scale Hallucination Evaluation Benchmark for Large Language Models." Proceedings of EMNLP 2023\. https\://arxiv.org/abs/2305.11747

\[14\]Liu, Y., Iter, D., Xu, Y., Wang, S., Xu, R., and Zhu, C. "G-Eval: NLG Evaluation Using GPT-4 with Better Human Alignment." Proceedings of EMNLP 2023\. https\://arxiv.org/abs/2303.16634

\[15\]Meta. Llama 3.1 model card and Llama 3.1 Community License Agreement, 2024\. https\://huggingface.co/meta-llama/Llama-3.1-8B-Instruct

\[16\]muteval contributors. muteval: Mutation Testing for LLM Evaluation Pipelines. Python package. https\://pypi.org/project/muteval/

\[17\]Nguyen, T., Rosenberg, M., Song, X., Gao, J., Tiwary, S., Majumder, R., and Deng, L. "MS MARCO: A Human Generated Machine Reading Comprehension Dataset." 2016\. https\://arxiv.org/abs/1611.09268

\[18\]Niu, C., Wu, Y., Zhu, J., Xu, S., Shum, K., Zhong, R., Song, J., and Zhang, T. "RAGTruth: A Hallucination Corpus for Developing Trustworthy Retrieval-Augmented Language Models." Proceedings of ACL 2024\. https\://arxiv.org/abs/2401.00396

\[19\]Nuxt contributors. Nuxt 4 documentation. https\://nuxt.com/docs

\[20\]Ollama. Ollama: Run Large Language Models Locally, and the llama3.1 model library page. Open-source software. https\://ollama.com/library/llama3.1

\[21\]OpenAI. GPT-4o mini model documentation, API pricing, and API data usage policies. https\://platform.openai.com/docs/models

\[22\]Panickssery, A., Bowman, S. R., and Feng, S. "LLM Evaluators Recognize and Favor Their Own Generations." Advances in Neural Information Processing Systems 37 (NeurIPS 2024). https\://arxiv.org/abs/2404.13076

\[23\]Petrović, G., and Ivanković, M. "State of Mutation Testing at Google." Proceedings of ICSE-SEIP 2018\. https\://doi.org/10.1145/3183519.3183521

\[24\]PlantUML contributors. PlantUML language reference guide. https\://plantuml.com

\[25\]PrimeTek. PrimeVue 4 documentation, including the accessibility guide and the Aura theme. https\://primevue.org

\[26\]Promptfoo contributors. Promptfoo: Test Your LLM App. Open-source software. https\://github.com/promptfoo/promptfoo

\[27\]Schwaber, K., and Sutherland, J. The Scrum Guide. 2020\. https\://scrumguides.org

\[28\]Thorne, J., Vlachos, A., Christodoulopoulos, C., and Mittal, A. "FEVER: A Large-Scale Dataset for Fact Extraction and VERification." Proceedings of NAACL-HLT 2018\. https\://arxiv.org/abs/1803.05355

\[29\]W3C. Web Content Accessibility Guidelines (WCAG) 2.2. W3C Recommendation, 2023\. https\://www\.w3.org/TR/WCAG22/

\[30\]Wang, P., Li, L., Chen, L., et al. "Large Language Models Are Not Fair Evaluators." Proceedings of ACL 2024\. https\://arxiv.org/abs/2305.17926

\[31\]Wilson, E. B. "Probable Inference, the Law of Succession, and Statistical Inference." Journal of the American Statistical Association, 22(158), 1927, pp. 209-212.

\[32\]Yang, Z., Qi, P., Zhang, S., Bengio, Y., Cohen, W. W., Salakhutdinov, R., and Manning, C. D. "HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering." Proceedings of EMNLP 2018\. https\://arxiv.org/abs/1809.09600

\[33\]Zheng, L., Chiang, W.-L., Sheng, Y., et al. "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena." Advances in Neural Information Processing Systems 36 (NeurIPS 2023), Datasets and Benchmarks Track. https\://arxiv.org/abs/2306.05685
