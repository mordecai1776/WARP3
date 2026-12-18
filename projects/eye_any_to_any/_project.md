# Project: eye_any_to_any

**Path:** projects/eye_any_to_any/_project.md

- **What it is for:** Make the WARP's Eye able to do Any-to-Any — what models trained for Any-to-Any do: Any-to-any models can understand two or more modalities and output two or more modalities.. Why: the Eye cannot take this task's data yet: OpenMOSS-Team/OmniAction: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Any-to-Any part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_any_to_any/check.py` | no |
| input | read the input of Any-to-Any examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_any_to_any/input.py` | no |
| part | the Eye's part for Any-to-Any: learn from the task's datasets and answer the way models trained for Any-to-Any answer | `projects/eye_any_to_any/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
