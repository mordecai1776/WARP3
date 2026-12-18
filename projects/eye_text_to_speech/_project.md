# Project: eye_text_to_speech

**Path:** projects/eye_text_to_speech/_project.md

- **What it is for:** Make the WARP's Eye able to do Text-to-Speech — what models trained for Text-to-Speech do: Text-to-Speech (TTS) is the task of generating natural sounding speech given text input. TTS models can be extended to have a single model that generates speech for multiple speakers and multiple languages.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Audio, Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Text-to-Speech part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_text_to_speech/check.py` | no |
| input | read the input of Text-to-Speech examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_text_to_speech/input.py` | no |
| part | the Eye's part for Text-to-Speech: learn from the task's datasets and answer the way models trained for Text-to-Speech answer | `projects/eye_text_to_speech/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
