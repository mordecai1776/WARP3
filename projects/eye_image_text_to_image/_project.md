# Project: eye_image_text_to_image

**Path:** projects/eye_image_text_to_image/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-Text-to-Image — what models trained for Image-Text-to-Image do: Image-text-to-image models take an image and a text prompt as input and generate a new image based on the reference image and text instructions. These models are useful for image editing, style transfer, image variations, and guided image generation tasks.. Why: the Eye cannot take this task's data yet: GilgameshYX/WeatherSynthetic: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-Text-to-Image part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_image/check.py` | no |
| input | read the input of Image-Text-to-Image examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_image/input.py` | no |
| part | the Eye's part for Image-Text-to-Image: learn from the task's datasets and answer the way models trained for Image-Text-to-Image answer | `projects/eye_image_text_to_image/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
