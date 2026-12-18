# Project: eye_fill_mask

**Path:** projects/eye_fill_mask/_project.md

- **What it is for:** Make the WARP's Eye able to do Fill-Mask — what models trained for Fill-Mask do: Masked language modeling is the task of masking some of the words in a sentence and predicting which words should replace those masks. These models are useful when we want to get a statistical understanding of the language in which the model is trained in.. Why: the Eye cannot take this task's data yet: c4: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Fill-Mask part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_fill_mask/check.py` | no |
| input | read the input of Fill-Mask examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_fill_mask/input.py` | no |
| part | the Eye's part for Fill-Mask: learn from the task's datasets and answer the way models trained for Fill-Mask answer | `projects/eye_fill_mask/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
