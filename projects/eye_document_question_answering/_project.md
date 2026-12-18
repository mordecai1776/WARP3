# Project: eye_document_question_answering

**Path:** projects/eye_document_question_answering/_project.md

- **What it is for:** Make the WARP's Eye able to do Document Question Answering — what models trained for Document Question Answering do: Document Question Answering (also known as Document Visual Question Answering) is the task of answering questions on document images. Document question answering models take a (document, question) pair as input and return an answer in natural language. Models usually rely on multi-modal features, combining text, position of words (bounding-boxes) and image.. Why: the Eye cannot take this task's data yet: eliolio/docvqa: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Document Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_document_question_answering/check.py` | no |
| input | read the input of Document Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_document_question_answering/input.py` | no |
| part | the Eye's part for Document Question Answering: learn from the task's datasets and answer the way models trained for Document Question Answering answer | `projects/eye_document_question_answering/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
