# Project: eye_zero_shot_object_detection

**Path:** projects/eye_zero_shot_object_detection/_project.md

- **What it is for:** Make the WARP's Eye able to do Zero-Shot Object Detection — what models trained for Zero-Shot Object Detection do: Zero-shot object detection is a computer vision task to detect objects and their classes in images, without any prior training or knowledge of the classes. Zero-shot object detection models receive an image as input, as well as a list of candidate classes, and output the bounding boxes and labels where the objects have been detected.. Why: the Eye cannot take this task's data yet: Amar-S/MOVi-MC-AC: the hub's viewer could not read any split (Not supported: dataset viewer is disabled in Amar-S/MOVi-MC-AC configuration.); not made from search: its card names no classes to search for.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Zero-Shot Object Detection part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_zero_shot_object_detection/check.py` | no |
| input | read the input of Zero-Shot Object Detection examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_zero_shot_object_detection/input.py` | no |
| part | the Eye's part for Zero-Shot Object Detection: learn from the task's datasets and answer the way models trained for Zero-Shot Object Detection answer | `projects/eye_zero_shot_object_detection/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
