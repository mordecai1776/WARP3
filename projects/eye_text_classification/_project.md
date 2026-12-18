# Project: eye_text_classification

**Path:** projects/eye_text_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Text Classification — what models trained for Text Classification do: Text Classification is the task of assigning a label or class to a given text. Some use cases are sentiment analysis, natural language inference, and assessing grammatical correctness.. Why: after 2 tries the Eye is no better than guessing.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Text Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_classification/check.py` | no |
| input | read the input of Text Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_classification/input.py` | no |
| part | the Eye's part for Text Classification: learn from the task's datasets and answer the way models trained for Text Classification answer | `projects/eye_text_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
