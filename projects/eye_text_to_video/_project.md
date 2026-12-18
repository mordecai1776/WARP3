# Project: eye_text_to_video

**Path:** projects/eye_text_to_video/_project.md

- **What it is for:** Make the WARP's Eye able to do Text-to-Video — what models trained for Text-to-Video do: Text-to-video models can be used in any application that requires generating consistent sequence of images from text. . Why: the Eye cannot take this task's data yet: quchenyuan/UCF101-ZIP: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Text-to-Video part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_video/check.py` | no |
| input | read the input of Text-to-Video examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_video/input.py` | no |
| part | the Eye's part for Text-to-Video: learn from the task's datasets and answer the way models trained for Text-to-Video answer | `projects/eye_text_to_video/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
