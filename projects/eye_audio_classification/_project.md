# Project: eye_audio_classification

**Path:** projects/eye_audio_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Audio Classification — what models trained for Audio Classification do: Audio classification is the task of assigning a label or class to a given audio. It can be used for recognizing which command a user is giving or the emotion of a statement, as well as identifying a speaker.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Audio, List, Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Audio Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_audio_classification/check.py` | no |
| input | read the input of Audio Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_audio_classification/input.py` | no |
| part | the Eye's part for Audio Classification: learn from the task's datasets and answer the way models trained for Audio Classification answer | `projects/eye_audio_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
