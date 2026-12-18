# Project: eye_image_segmentation

**Path:** projects/eye_image_segmentation/_project.md

- **What it is for:** Make the WARP's Eye able to do Image Segmentation — what models trained for Image Segmentation do: Image Segmentation divides an image into segments where each pixel in the image is mapped to an object. This task has multiple variants such as instance segmentation, panoptic segmentation and semantic segmentation.. Why: the Eye cannot take this task's data yet: BodyMaps/CancerVerse: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image Segmentation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_segmentation/check.py` | no |
| input | read the input of Image Segmentation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_segmentation/input.py` | no |
| part | the Eye's part for Image Segmentation: learn from the task's datasets and answer the way models trained for Image Segmentation answer | `projects/eye_image_segmentation/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
