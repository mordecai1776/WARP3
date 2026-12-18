# Project: eye_image_text_to_text

**Path:** projects/eye_image_text_to_text/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-Text-to-Text — what models trained for Image-Text-to-Text do: Image-text-to-text models take in an image and text prompt and output text. These models are also called vision-language models, or VLMs. The difference from image-to-text models is that these models take an additional text input, not restricting the model to certain use cases like image captioning, and may also be trained to accept a conversation as input.. Why: the Eye cannot take this task's data yet: DAMO-NLP-SG/multimodal_textbook: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_text_to_text/check.py` | no |
| input | read the input of Image-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_text_to_text/input.py` | no |
| part | the Eye's part for Image-Text-to-Text: learn from the task's datasets and answer the way models trained for Image-Text-to-Text answer | `projects/eye_image_text_to_text/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
