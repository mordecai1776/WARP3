# Project: eye_question_answering

**Path:** projects/eye_question_answering/_project.md

- **What it is for:** Make the WARP's Eye able to do Question Answering — what models trained for Question Answering do: Question Answering models can retrieve the answer to a question from a given text, which is useful for searching for an answer in a document. Some question answering models can generate answers without context!. Why: the Eye cannot take this task's data yet: natural_questions: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_question_answering/check.py` | no |
| input | read the input of Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_question_answering/input.py` | no |
| part | the Eye's part for Question Answering: learn from the task's datasets and answer the way models trained for Question Answering answer | `projects/eye_question_answering/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
