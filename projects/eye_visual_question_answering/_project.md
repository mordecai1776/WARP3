# Project: eye_visual_question_answering

**Path:** projects/eye_visual_question_answering/_project.md

- **What it is for:** Make the WARP's Eye able to do Visual Question Answering — what models trained for Visual Question Answering do: Visual Question Answering is the task of answering open-ended questions based on an image. They output natural language responses to natural language questions.. Why: the Eye cannot take this task's data yet: facebook/textvqa: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Visual Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_visual_question_answering/check.py` | no |
| input | read the input of Visual Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_visual_question_answering/input.py` | no |
| part | the Eye's part for Visual Question Answering: learn from the task's datasets and answer the way models trained for Visual Question Answering answer | `projects/eye_visual_question_answering/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
