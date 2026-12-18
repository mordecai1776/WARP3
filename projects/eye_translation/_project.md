# Project: eye_translation

**Path:** projects/eye_translation/_project.md

- **What it is for:** Make the WARP's Eye able to do Translation — what models trained for Translation do: Translation is the task of converting text from one language to another.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Translation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_translation/check.py` | no |
| input | read the input of Translation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_translation/input.py` | no |
| part | the Eye's part for Translation: learn from the task's datasets and answer the way models trained for Translation answer | `projects/eye_translation/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
