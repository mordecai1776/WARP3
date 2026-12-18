# Project: eye_table_question_answering

**Path:** projects/eye_table_question_answering/_project.md

- **What it is for:** Make the WARP's Eye able to do Table Question Answering — what models trained for Table Question Answering do: Table Question Answering (Table QA) is the answering a question about an information on a given table.. Why: the Eye cannot take this task's data yet: wikisql: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Table Question Answering part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_table_question_answering/check.py` | no |
| input | read the input of Table Question Answering examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_table_question_answering/input.py` | no |
| part | the Eye's part for Table Question Answering: learn from the task's datasets and answer the way models trained for Table Question Answering answer | `projects/eye_table_question_answering/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
