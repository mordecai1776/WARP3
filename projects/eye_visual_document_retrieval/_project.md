# Project: eye_visual_document_retrieval

**Path:** projects/eye_visual_document_retrieval/_project.md

- **What it is for:** Make the WARP's Eye able to do Visual Document Retrieval — what models trained for Visual Document Retrieval do: Visual document retrieval is the task of searching for relevant image-based documents, such as PDFs. These models take a text query and multiple documents as input and return the top-most relevant documents and relevancy scores as output.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are Image, Value) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Visual Document Retrieval part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_visual_document_retrieval/check.py` | no |
| input | read the input of Visual Document Retrieval examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_visual_document_retrieval/input.py` | no |
| part | the Eye's part for Visual Document Retrieval: learn from the task's datasets and answer the way models trained for Visual Document Retrieval answer | `projects/eye_visual_document_retrieval/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
