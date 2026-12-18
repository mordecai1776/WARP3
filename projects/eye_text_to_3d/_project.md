# Project: eye_text_to_3d

**Path:** projects/eye_text_to_3d/_project.md

- **What it is for:** Make the WARP's Eye able to do Text-to-3D — what models trained for Text-to-3D do: Text-to-3D models take in text input and produce 3D output.. Why: the Eye cannot take this task's data yet: tiange/Cap3D: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Text-to-3D part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_3d/check.py` | no |
| input | read the input of Text-to-3D examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_3d/input.py` | no |
| part | the Eye's part for Text-to-3D: learn from the task's datasets and answer the way models trained for Text-to-3D answer | `projects/eye_text_to_3d/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
