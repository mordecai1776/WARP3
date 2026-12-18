# Project: eye_video_classification

**Path:** projects/eye_video_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Video Classification — what models trained for Video Classification do: Video classification is the task of assigning a label or class to an entire video. Videos are expected to have only one class for each video. Video classification models take a video as input and return a prediction about which class the video belongs to.. Why: the Eye cannot take this task's data yet: zdbfv/M3_VOS: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Video Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_video_classification/check.py` | no |
| input | read the input of Video Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_video_classification/input.py` | no |
| part | the Eye's part for Video Classification: learn from the task's datasets and answer the way models trained for Video Classification answer | `projects/eye_video_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
