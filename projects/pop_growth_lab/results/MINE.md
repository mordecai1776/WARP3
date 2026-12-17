# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)
- train.epochs = 2 (the mine, 2026-12-10 21:11: nowhere worse on 74 seat-seeds (37 seats), better past the noise on 1)

The panel: 82 seats - 3 made-up rungs and 79 of the Eye's pairs (2194 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 282 of 164 seat-seeds; 3273 of candidates (60 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (18 begun, 18 finished): told from the best in 17, passed as better in 3. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 164 |
| grouping.target_group_size: 11 x 0.5 -> 6 | 0 | 1 | 30 |
| grouping.target_group_size: 11 x 2 -> 22 | 0 | 1 | 29 |
| grouping.min_group_size: 6 x 0.5 -> 3 | 0 | 1 | 29 |
| grouping.min_group_size: 6 x 2 -> 12 | 0 | 1 | 29 |
| grouping.max_group_size: 60 x 0.5 -> 30 | 0 | 1 | 29 |
| grouping.max_group_size: 60 x 2 -> 120 | 0 | 1 | 29 |
| grouping.tightness: 0.7848032253801661 x 0.5 -> 0.39240161269008306 | 0 | 1 | 29 |
| grouping.tightness: 0.7848032253801661 x 2 -> 1.5696064507603322 | 0 | 1 | 29 |
| grouping.attention_weight: 0.4009335277717969 x 0.5 -> 0.20046676388589846 | 0 | 1 | 11 |
