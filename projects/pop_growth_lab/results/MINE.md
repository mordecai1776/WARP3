# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)

The panel: 36 seats - 3 made-up rungs and 33 of the Eye's pairs (1449 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 110 of 72 seat-seeds; 3170 of candidates (56 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (18 begun, 12 finished): told from the best in 0, passed as better in 0. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 72 |
| data.batch_size: 16 x 2 -> 32 | 0 | 0 | 72 |
| data.num_workers: 0 x 2 -> 1 | 0 | 0 | 72 |
| data.val_split: 0.1 x 0.5 -> 0.05 | 0 | 0 | 72 |
| data.val_split: 0.1 x 2 -> 0.2 | 0 | 0 | 72 |
| data.image_size: 32 x 0.5 -> 16 | 0 | 0 | 72 |
| data.image_size: 32 x 2 -> 64 | 0 | 0 | 72 |
| data.augment_rotation_deg: 2.9480806174681398 x 0.5 -> 1.4740403087340699 | 0 | 0 | 72 |
| data.augment_rotation_deg: 2.9480806174681398 x 2 -> 5.8961612349362795 | 0 | 0 | 72 |
| data.augment_color_jitter: 0.01790125600395509 x 0.5 -> 0.008950628001977545 | 0 | 0 | 72 |
| data.augment_color_jitter: 0.01790125600395509 x 2 -> 0.03580251200791018 | 0 | 0 | 72 |
| data.augment_vflip: True -> False | 0 | 0 | 72 |
| data.augment_cutout_prob: 0.43147889555685853 x 0.5 -> 0.21573944777842927 | 0 | 0 | 68 |
| data.augment_cutout_prob: 0.43147889555685853 x 2 -> 0.8629577911137171 | 0 | 0 | 50 |
| data.data_fraction: 0.5690443689615098 x 0.5 -> 0.2845221844807549 | 0 | 0 | 50 |
| data.data_fraction: 0.5690443689615098 x 2 -> 1.1380887379230196 | 0 | 0 | 50 |
| data.category_fraction: 0.9952820604325998 x 0.5 -> 0.4976410302162999 | 0 | 0 | 50 |
| data.category_fraction: 0.9952820604325998 x 2 -> 1.9905641208651996 | 0 | 0 | 50 |
| model.stage_widths: [56, 112, 224] x 0.5 -> [28, 56, 112] | 0 | 0 | 50 |
| model.stage_widths: [56, 112, 224] x 2 -> [112, 224, 448] | 0 | 0 | 50 |
