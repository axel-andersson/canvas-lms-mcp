# datasets/

One JSONL file per category: `logistics`, `contents`, `quiz`, `high_level`.
Each line is a `Question` (see `src/canvas_eval/dataset.py`):

```json
{"id": "log-001", "category": "logistics", "question": "When is the deadline for assignment 2?",
 "golden_answer": "...", "source_refs": ["assignment:12345"], "judge": "llm",
 "generated_by": "human", "verified": true, "notes": ""}
```

- `source_refs`: item ids holding the answer, for measuring retrieval separately from answers.
- `generated_by` / `verified`: LLM-generated questions stay `verified: false` until a human checks them.
- `judge`: `llm` by default; `exact` for answers like dates or numbers.
