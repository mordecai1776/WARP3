# Project: eye_object_detection

**Path:** projects/eye_object_detection/_project.md

- **What it is for:** Make the WARP's Eye able to do Object Detection — what models trained for Object Detection do: Object Detection models allow users to identify objects of certain defined classes. Object detection models receive an image as input and output the images with bounding boxes and labels on detected objects.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Object Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_object_detection/check.py` | no |
| input | read the input of Object Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_object_detection/input.py` | no |
| part | the Eye's part for Object Detection: learn from the task's datasets and answer the way models trained for Object Detection answer | `projects/eye_object_detection/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
