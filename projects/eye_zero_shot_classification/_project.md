# Project: eye_zero_shot_classification

**Path:** projects/eye_zero_shot_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Zero-Shot Classification — what models trained for Zero-Shot Classification do: Zero-shot text classification is a task in natural language processing where a model is trained on a set of labeled examples but is then able to classify new examples from previously unseen classes.. Why: after 1 tries the Eye is no better than guessing.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Zero-Shot Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_zero_shot_classification/check.py` | no |
| input | read the input of Zero-Shot Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_zero_shot_classification/input.py` | no |
| part | the Eye's part for Zero-Shot Classification: learn from the task's datasets and answer the way models trained for Zero-Shot Classification answer | `projects/eye_zero_shot_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
