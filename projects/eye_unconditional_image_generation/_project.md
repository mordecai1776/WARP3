# Project: eye_unconditional_image_generation

**Path:** projects/eye_unconditional_image_generation/_project.md

- **What it is for:** Make the WARP's Eye able to do Unconditional Image Generation — what models trained for Unconditional Image Generation do: Unconditional image generation is the task of generating images with no condition in any context (like a prompt text or another image). Once trained, the model will create images that resemble its training data distribution.. Why: the Eye cannot take this task's data yet: CelebA: the hub's viewer could not read any split (gated, private or too big).
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Unconditional Image Generation part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_unconditional_image_generation/check.py` | no |
| input | read the input of Unconditional Image Generation examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_unconditional_image_generation/input.py` | no |
| part | the Eye's part for Unconditional Image Generation: learn from the task's datasets and answer the way models trained for Unconditional Image Generation answer | `projects/eye_unconditional_image_generation/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
