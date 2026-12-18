# Project: eye_audio_text_to_text

**Path:** projects/eye_audio_text_to_text/_project.md

- **What it is for:** Make the WARP's Eye able to do Audio-Text-to-Text — what models trained for Audio-Text-to-Text do: Audio-text-to-text models take both an audio clip and a text prompt as input, and generate natural language text as output. These models can answer questions about spoken content, summarize meetings, analyze music, or interpret speech beyond simple transcription. They are useful for applications that combine speech understanding with reasoning or conversation.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Audio-Text-to-Text part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_audio_text_to_text/check.py` | no |
| input | read the input of Audio-Text-to-Text examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_audio_text_to_text/input.py` | no |
| part | the Eye's part for Audio-Text-to-Text: learn from the task's datasets and answer the way models trained for Audio-Text-to-Text answer | `projects/eye_audio_text_to_text/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
