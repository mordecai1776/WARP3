# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)
- train.epochs = 2 (the mine, 2026-12-10 21:11: nowhere worse on 74 seat-seeds (37 seats), better past the noise on 1)

The panel: 83 seats - 3 made-up rungs and 80 of the Eye's pairs (2266 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 312 of 166 seat-seeds; 4041 of candidates (72 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (18 begun, 18 finished): told from the best in 17, passed as better in 3. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 166 |
| grouping.attention_weight: 0.4009335277717969 x 0.5 -> 0.20046676388589846 | 0 | 1 | 43 |
| grouping.attention_weight: 0.4009335277717969 x 2 -> 0.8018670555435938 | 0 | 1 | 28 |
| grouping.max_memberships_per_node: 4 x 0.5 -> 2 | 0 | 1 | 28 |
| grouping.max_memberships_per_node: 4 x 2 -> 8 | 0 | 1 | 28 |
| grouping.cofire_threshold: 0.47277555402974675 x 0.5 -> 0.23638777701487337 | 0 | 1 | 28 |
| grouping.cofire_threshold: 0.47277555402974675 x 2 -> 0.9455511080594935 | 0 | 1 | 28 |
| grouping.level_fanout: 5 x 0.5 -> 2 | 0 | 1 | 28 |
| grouping.level_fanout: 5 x 2 -> 10 | 0 | 1 | 28 |
| grouping.merge_threshold: 0.7069425970316139 x 0.5 -> 0.35347129851580694 | 0 | 1 | 28 |
| grouping.merge_threshold: 0.7069425970316139 x 2 -> 1.4138851940632278 | 0 | 1 | 28 |
| grouping.split_threshold: 0.5046399978231648 x 0.5 -> 0.2523199989115824 | 0 | 1 | 28 |
| grouping.split_threshold: 0.5046399978231648 x 2 -> 1.0092799956463296 | 0 | 1 | 28 |
| grouping.tier2_growth_floor: 0.2 x 0.5 -> 0.1 | 0 | 1 | 6 |
