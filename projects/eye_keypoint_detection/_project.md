# Project: eye_keypoint_detection

**Path:** projects/eye_keypoint_detection/_project.md

- **What it is for:** Make the WARP's Eye able to do Keypoint Detection — what models trained for Keypoint Detection do: Keypoint detection is the task of identifying meaningful distinctive points or features in an image.. Why: the Eye cannot take this task's data yet: ACERobotics/ACE-Data-0: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Keypoint Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_keypoint_detection/check.py` | no |
| input | read the input of Keypoint Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_keypoint_detection/input.py` | no |
| part | the Eye's part for Keypoint Detection: learn from the task's datasets and answer the way models trained for Keypoint Detection answer | `projects/eye_keypoint_detection/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
