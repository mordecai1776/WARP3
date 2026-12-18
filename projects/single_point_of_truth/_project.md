# Project: single_point_of_truth

**Path:** projects/single_point_of_truth/_project.md

- **What it is for:** Can one network, trained per-pixel on a single generated figure against generated negatives, become a *measure of difference* from that figure rather than a detector for it — and does that ordering strengthen with training depth?
- **State:** open
- **Areas:** 5 (5 files present, 100%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| balance | Fluid loss weighting across positive footprint and negative void | `projects/single_point_of_truth/spot/balance.py` | yes |
| complexity | Figure and scene complexity bounds and scale metrics | `projects/single_point_of_truth/spot/complexity.py` | yes |
| device | Hardware accelerator and device allocation abstraction for training | `projects/single_point_of_truth/spot/device.py` | yes |
| figures | Floating wireframe figures at random scale, position, and orientation on void background | `projects/single_point_of_truth/spot/figures.py` | yes |
| reform | Picture re-forming in the mask assertion and measurement across training depth | `projects/single_point_of_truth/spot/reform.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
