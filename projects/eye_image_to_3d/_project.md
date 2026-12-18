# Project: eye_image_to_3d

**Path:** projects/eye_image_to_3d/_project.md

- **What it is for:** Make the WARP's Eye able to do Image-to-3D — what models trained for Image-to-3D do: Image-to-3D models take in image input and produce 3D output.. Why: after 1 tries the Eye is no better than guessing.
- **State:** open
- **Areas:** 3 (0 files present, 0%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| check | measure the Eye's Image-to-3D part on examples it has not seen, against always guessing, and write it in state/capability/notes.jsonl | `projects/eye_image_to_3d/check.py` | no |
| input | read the input of Image-to-3D examples from the task's datasets into pieces the Eye's heads can take | `projects/eye_image_to_3d/input.py` | no |
| part | the Eye's part for Image-to-3D: learn from the task's datasets and answer the way models trained for Image-to-3D answer | `projects/eye_image_to_3d/part.py` | no |

This card is written from the store every time it changes, so it cannot say something the store does not.
