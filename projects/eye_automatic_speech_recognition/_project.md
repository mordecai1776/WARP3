# Project: eye_automatic_speech_recognition

**Path:** projects/eye_automatic_speech_recognition/_project.md

- **What it is for:** Make the WARP's Eye able to do Automatic Speech Recognition — what models trained for Automatic Speech Recognition do: Automatic Speech Recognition (ASR), also known as Speech to Text (STT), is the task of transcribing a given audio to text. It has many applications, such as voice user interfaces.. Why: the Eye cannot take this task's data yet: amphion/Emilia-Dataset: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Automatic Speech Recognition part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_automatic_speech_recognition/check.py` | no |
| input | read the input of Automatic Speech Recognition examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_automatic_speech_recognition/input.py` | no |
| part | the Eye's part for Automatic Speech Recognition: learn from the task's datasets and answer the way models trained for Automatic Speech Recognition answer | `projects/eye_automatic_speech_recognition/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
