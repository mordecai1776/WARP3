# Project: eye_token_classification

**Path:** projects/eye_token_classification/_project.md

- **What it is for:** Make the WARP's Eye able to do Token Classification — what models trained for Token Classification do: Token classification is a natural language understanding task in which a label is assigned to some tokens in a text. Some popular token classification subtasks are Named Entity Recognition (NER) and Part-of-Speech (PoS) tagging. NER models could be trained to identify specific entities in a text, such as dates, individuals and places; and PoS tagging would identify, for example, which words in a text are verbs, nouns, and punctuation marks.. Why: the Eye cannot take this task's data yet: no column is a named class (columns are List) — the answer is not a label the Eye's parts can learn yet.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Token Classification part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_token_classification/check.py` | no |
| input | read the input of Token Classification examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_token_classification/input.py` | no |
| part | the Eye's part for Token Classification: learn from the task's datasets and answer the way models trained for Token Classification answer | `projects/eye_token_classification/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
