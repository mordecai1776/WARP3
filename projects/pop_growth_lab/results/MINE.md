# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)
- train.epochs = 2 (the mine, 2026-12-10 21:11: nowhere worse on 74 seat-seeds (37 seats), better past the noise on 1)

The panel: 41 seats - 3 made-up rungs and 38 of the Eye's pairs (1540 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 100 of 82 seat-seeds; 2398 of candidates (60 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (18 begun, 18 finished): told from the best in 6, passed as better in 0. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 82 |
| data.batch_size: 16 x 2 -> 32 | 0 | 0 | 82 |
| data.num_workers: 0 x 2 -> 1 | 0 | 0 | 82 |
| data.val_split: 0.1 x 0.5 -> 0.05 | 0 | 0 | 82 |
| data.val_split: 0.1 x 2 -> 0.2 | 0 | 0 | 82 |
| data.image_size: 32 x 0.5 -> 16 | 0 | 0 | 82 |
| data.image_size: 32 x 2 -> 64 | 0 | 1 | 82 |
| data.augment_rotation_deg: 2.9480806174681398 x 0.5 -> 1.4740403087340699 | 0 | 1 | 82 |
| data.augment_rotation_deg: 2.9480806174681398 x 2 -> 5.8961612349362795 | 0 | 1 | 82 |
| data.augment_color_jitter: 0.01790125600395509 x 0.5 -> 0.008950628001977545 | 0 | 1 | 82 |
| data.augment_color_jitter: 0.01790125600395509 x 2 -> 0.03580251200791018 | 0 | 1 | 82 |
| data.augment_vflip: True -> False | 0 | 1 | 82 |
| grouping.attention_weight: 0.4009335277717969 x 0.5 -> 0.20046676388589846 | 0 | 1 | 11 |
