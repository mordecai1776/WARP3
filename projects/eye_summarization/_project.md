# Project: eye_summarization

**Path:** projects/eye_summarization/_project.md

- **What it is for:** Make the WARP's Eye able to do Summarization — what models trained for Summarization do: Summarization is the task of producing a shorter version of a document while preserving its important information. Some models can extract text from the original input, while other models can generate entirely new text.. Why: the Eye cannot take this task's data yet: samsum: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Summarization part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_summarization/check.py` | no |
| input | read the input of Summarization examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_summarization/input.py` | no |
| part | the Eye's part for Summarization: learn from the task's datasets and answer the way models trained for Summarization answer | `projects/eye_summarization/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
