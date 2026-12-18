# Project: eye_image_to_video

**Path:** projects/eye_image_to_video/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-to-Video — what models trained for Image-to-Video do: Image-to-video models take a still image as input and generate a video. These models can be guided by text prompts to influence the content and style of the output video.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are List, Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_video/check.py` | no |
| input | read the input of Image-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_video/input.py` | no |
| part | the Eye's part for Image-to-Video: learn from the task's datasets and answer the way models trained for Image-to-Video answer | `projects/eye_image_to_video/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
