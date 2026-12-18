# Project: eye_image_to_text

**Path:** projects/eye_image_to_text/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-to-Text — what models trained for Image-to-Text do: Image to text models output a text from a given image. Image captioning or optical character recognition can be considered as the most common applications of image to text.. Why: the Eye cannot take this task's data yet: datasets/conceptual_captions: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_text/check.py` | no |
| input | read the input of Image-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_text/input.py` | no |
| part | the Eye's part for Image-to-Text: learn from the task's datasets and answer the way models trained for Image-to-Text answer | `projects/eye_image_to_text/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
