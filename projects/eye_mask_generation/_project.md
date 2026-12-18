# Project: eye_mask_generation

**Path:** projects/eye_mask_generation/_project.md

- **What it is for:** Make the WARP's Eye able to do Mask Generation — what models trained for Mask Generation do: Mask generation is the task of generating masks that identify a specific object or region of interest in a given image. Masks are often used in segmentation tasks, where they provide a precise way to isolate the object of interest for further processing or analysis.. Why: the Eye cannot take this task's data yet: rocky93/BraTS_segmentation: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Mask Generation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_mask_generation/check.py` | no |
| input | read the input of Mask Generation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_mask_generation/input.py` | no |
| part | the Eye's part for Mask Generation: learn from the task's datasets and answer the way models trained for Mask Generation answer | `projects/eye_mask_generation/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
