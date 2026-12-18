# Project: eye_sentence_similarity

**Path:** projects/eye_sentence_similarity/_project.md

- **What it is for:** Make the WARP's Eye able to do Sentence Similarity — what models trained for Sentence Similarity do: Sentence Similarity is the task of determining how similar two texts are. Sentence similarity models convert input texts into vectors (embeddings) that capture semantic information and calculate how close (similar) they are between them. This task is particularly useful for information retrieval and clustering/grouping.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Sentence Similarity part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_sentence_similarity/check.py` | no |
| input | read the input of Sentence Similarity examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_sentence_similarity/input.py` | no |
| part | the Eye's part for Sentence Similarity: learn from the task's datasets and answer the way models trained for Sentence Similarity answer | `projects/eye_sentence_similarity/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
