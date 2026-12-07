# Target result shape
This document outlines what kinds of results we want to get by showing the table shapes we want in the report.

The report is an ACL short paper: at most 4 pages of main text, so the results get about one
page (one table and one figure). Everything else goes in the appendix, which has no page limit.
Report due 2027-01-17, presentation 2027-01-12.

Markers used below:
- **[^stretch]** stretch goal: in the report only if it is ready in time.
- **[^drop]** dropped for now: only if everything else is done early.

### Terminology
| Label                            | browse tool | literal search | semantic search | graph navigation |
| -------------------------------- | :---------: | :------------: | :-------------: | :--------------: |
| `baseline`                       |     ❌      |       ❌       |       ❌        |        ❌        |
| `browse`                         |     ✅      |       ❌       |       ❌        |        ❌        |
| `hybrid`                         |     ❌      |       ✅       |       ✅        |        ❌        |
| `browse-hybrid`                  |     ✅      |       ✅       |       ✅        |        ❌        |
| `browse-hybrid-graph`[^stretch]  |     ✅      |       ✅       |       ✅        |        ✅        |
| `browse-bm25`[^drop]             |     ✅      |       ✅       |       ❌        |        ❌        |
| `browse-dense`[^drop]            |     ✅      |       ❌       |       ✅        |        ❌        |
| `hybrid-graph`[^drop]            |     ❌      |       ✅       |       ✅        |        ✅        |

The core comparison: no tools (`baseline`), an agent that browses (`browse`), classic RAG
(`hybrid`), and both together (`browse-hybrid`).

### Setup

**Models.**
- Claude Haiku 5.5 through the API: the cheapest commercial tier, a realistic production choice.
- A small open-weight model run on the Chalmers compute cluster (Qwen3.5-9B, Olmo 3 Instruct 7B or
  Gemma 4 E4B, to be decided after a smoke test of about 10 questions).
- A second size of the open-weight model.[^stretch]

**Questions.** 80–100 questions in four categories, each with a golden answer and the items that
hold it (`source_refs`), checked by a human:

| Category     | Asks about                                             | Example                                          |
| ------------ | ------------------------------------------------------ | ------------------------------------------------ |
| `logistics`  | Deadlines, grading, staff, rooms, rules                | When is the deadline for assignment 2?           |
| `contents`   | What a specific piece of course material says          | What loss function do the lecture 4 slides use?  |
| `quiz`       | Exam-style questions answered from the course material | Why is attention scaled by 1/√d_k?               |
| `high_level` | Questions that need several items put together         | Which lectures build on the transformer lecture? |

`quiz` questions can come from the in-class tests, whose official answers are posted as
announcements.

**Runs.** One run per question, setup and model. Setups are compared on the same questions
(paired tests).

**Scoring.** Claude Haiku 5.5 judges each answer against the golden answer (score 0–1); it sees
only the question, the golden answer and the agent's answer. Questions with one exact answer
(dates, numbers) are scored by exact match. The judge is checked against about 50 answers
labelled by hand.

**Metrics** (all per question, averaged over a category or the whole dataset):

| Metric             | Definition                                                                                   |
| ------------------ | -------------------------------------------------------------------------------------------- |
| Accuracy           | Mean judge score, 0–1.                                                                        |
| Retrieval hit rate | Share of questions where the agent opened, or got in a search result, at least one item in `source_refs`. Not defined for `baseline`. |
| Turns              | Number of model calls until the answer.                                                      |
| Tokens             | Input + output tokens. Comparable within one model only (tokenizers differ).                 |
| Cost               | Tokens × the API price (USD). API model only; reported as a total in the text.               |
| Stopped early      | Share of runs that hit the turn limit, the context limit, or an error instead of answering. Appendix. |

### Results (main text)

**Table 1. Main results.** One row per setup, one column group per model.

| Setup                           | Haiku acc. | Haiku hit rate | Haiku turns | Haiku tokens | Local acc. | Local hit rate | Local turns | Local tokens |
| ------------------------------- | :--------: | :------------: | :---------: | :----------: | :--------: | :------------: | :---------: | :----------: |
| `baseline`                      |            |       —        |             |              |            |       —        |             |              |
| `browse`                        |            |                |             |              |            |                |             |              |
| `hybrid`                        |            |                |             |              |            |                |             |              |
| `browse-hybrid`                 |            |                |             |              |            |                |             |              |
| `browse-hybrid-graph`[^stretch] |            |                |             |              |            |                |             |              |

Accuracy and hit rate with 95% confidence intervals (bootstrap over questions).

**Figure 1. Accuracy against effort.** One point per setup, one colour per model; x is mean
tokens (within one model) or turns, y is accuracy. Shows which setups buy accuracy cheaply.

### Appendix

**Table A1. Accuracy by question category,** one table per model. Shows which setups help which
kind of question. Per-category numbers are descriptive only (too few questions for tests).

| Setup                           | `logistics` | `contents` | `quiz` | `high_level` | All |
| ------------------------------- | :---------: | :--------: | :----: | :----------: | :-: |
| `baseline`                      |             |            |        |              |     |
| `browse`                        |             |            |        |              |     |
| `hybrid`                        |             |            |        |              |     |
| `browse-hybrid`                 |             |            |        |              |     |
| `browse-hybrid-graph`[^stretch] |             |            |        |              |     |

**Table A2. Judge check.** Agreement between the judge and the hand labels on about 50 answers.

**Table A3. Stopped early,** per setup and model.

**Table A4. Run-to-run noise.**[^stretch] 20 questions run 3 times on `browse` and
`browse-hybrid` with one model: how much accuracy varies between repeats.

### What we need to get there

- **Datasets:** 80–100 questions in all four categories, with golden answers and `source_refs`,
  checked by a human. `quiz` from the in-class tests.
- **Server:** the `search` tool (literal + semantic) and `canvas-mcp index`. Only browse exists.
  Graph context only if there is time.[^stretch]
- **Experiments:**
  - a provider for the open-weight model (only Anthropic exists); an OpenAI-compatible provider
    covers vLLM on the cluster;
  - the run → judge → report pipeline (the CLI is a stub);
  - metrics for hit rate, cost and stopped early (accuracy, tokens and turns exist);
  - the judge on Haiku 5.5, and about 50 hand-labelled answers to check it.

**Rough timeline:** search, dataset and judge check by about 2026-12-19; runs over the holidays;
analysis and presentation 2027-01-05 to 01-12; report 2027-01-12 to 01-17.

[^stretch]: Stretch goal: in the report only if it is ready in time (graph index by about
    2026-12-20; a second open-weight model size only if it is trivial to add).
[^drop]: Dropped for now. `browse-bm25` / `browse-dense` compare search types, a side question.
    `hybrid-graph` would show whether graph context and browsing do the same job; nice to have,
    but there is no room for it in 4 pages.
