# Project: eye_image_classification

**Path:** projects/eye_image_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Image Classification — what models trained for Image Classification do: Image classification is the task of assigning a label or class to an entire image. Images are expected to have only one class for each image. Image classification models take an image as input and return a prediction about which class the image belongs to.. Why: the Eye cannot take this task's data yet: fashion_mnist: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_classification/check.py` | no |
| input | read the input of Image Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_classification/input.py` | no |
| part | the Eye's part for Image Classification: learn from the task's datasets and answer the way models trained for Image Classification answer | `projects/eye_image_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
