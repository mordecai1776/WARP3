# Project: eye_text_ranking

**Path:** projects/eye_text_ranking/_project.md

- **What it is for:** Make the WARP's Eye able to do Text Ranking — what models trained for Text Ranking do: Text Ranking is the task of ranking a set of texts based on their relevance to a query. Text ranking models are trained on large datasets of queries and relevant documents to learn how to rank documents based on their relevance to the query. This task is particularly useful for search engines and information retrieval systems.. Why: the Eye cannot take this task's data yet: mixed-modality-search/MixBench25: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Text Ranking part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_ranking/check.py` | no |
| input | read the input of Text Ranking examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_ranking/input.py` | no |
| part | the Eye's part for Text Ranking: learn from the task's datasets and answer the way models trained for Text Ranking answer | `projects/eye_text_ranking/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
