# Project: eye_video_text_to_text

**Path:** projects/eye_video_text_to_text/_project.md

- **What it is for:** Make the WARP's Eye able to do Video-Text-to-Text — what models trained for Video-Text-to-Text do: Video-text-to-text models take in a video and a text prompt and output text. These models are also called video-language models.. Why: the Eye cannot take this task's data yet: lmms-lab/VideoChatGPT: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Video-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_video_text_to_text/check.py` | no |
| input | read the input of Video-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_video_text_to_text/input.py` | no |
| part | the Eye's part for Video-Text-to-Text: learn from the task's datasets and answer the way models trained for Video-Text-to-Text answer | `projects/eye_video_text_to_text/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
