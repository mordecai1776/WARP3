# Project: eye_image_text_to_video

**Path:** projects/eye_image_text_to_video/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-Text-to-Video — what models trained for Image-Text-to-Video do: Image-text-to-video models take an reference image and a text instructions as and generate a video based on them. These models are useful for animating still images, creating dynamic content from static references, and generating videos with specific motion or transformation guidance.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value, Video) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-Text-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_video/check.py` | no |
| input | read the input of Image-Text-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_video/input.py` | no |
| part | the Eye's part for Image-Text-to-Video: learn from the task's datasets and answer the way models trained for Image-Text-to-Video answer | `projects/eye_image_text_to_video/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
