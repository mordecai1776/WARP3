# Project: eye_tabular_classification

**Path:** projects/eye_tabular_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Tabular Classification — what models trained for Tabular Classification do: Tabular classification is the task of classifying a target category (a group) based on set of attributes.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Tabular Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_tabular_classification/check.py` | no |
| input | read the input of Tabular Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_tabular_classification/input.py` | no |
| part | the Eye's part for Tabular Classification: learn from the task's datasets and answer the way models trained for Tabular Classification answer | `projects/eye_tabular_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
