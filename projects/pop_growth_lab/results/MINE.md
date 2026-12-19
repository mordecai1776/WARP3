# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)
- train.epochs = 2 (the mine, 2026-12-10 21:11: nowhere worse on 74 seat-seeds (37 seats), better past the noise on 1)

The panel: 95 seats - 3 made-up rungs and 92 of the Eye's pairs (2708 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 452 of 190 seat-seeds; 6566 of candidates (124 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (18 begun, 18 finished): told from the best in 17, passed as better in 3. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 190 |
| grouping.merge_threshold: 0.7069425970316139 x 0.5 -> 0.35347129851580694 | 0 | 1 | 70 |
| grouping.merge_threshold: 0.7069425970316139 x 2 -> 1.4138851940632278 | 0 | 1 | 69 |
| grouping.split_threshold: 0.5046399978231648 x 0.5 -> 0.2523199989115824 | 0 | 1 | 69 |
| grouping.split_threshold: 0.5046399978231648 x 2 -> 1.0092799956463296 | 0 | 1 | 69 |
| grouping.tier2_growth_floor: 0.2 x 0.5 -> 0.1 | 0 | 1 | 69 |
| grouping.tier2_growth_floor: 0.2 x 2 -> 0.4 | 0 | 1 | 54 |
| grouping.nursery_novelty_min: 0.35 x 0.5 -> 0.175 | 0 | 1 | 44 |
| grouping.nursery_novelty_min: 0.35 x 2 -> 0.7 | 0 | 1 | 44 |
| grouping.nursery_max_epochs: 8 x 0.5 -> 4 | 0 | 1 | 44 |
| grouping.nursery_max_epochs: 8 x 2 -> 16 | 0 | 1 | 44 |
| grouping.nursery_graduate_cofire: 0.3 x 0.5 -> 0.15 | 0 | 1 | 44 |
| grouping.nursery_graduate_cofire: 0.3 x 2 -> 0.6 | 0 | 1 | 44 |
| signals.novelty_weight: 0.12031915614811206 x 0.5 -> 0.06015957807405603 | 0 | 1 | 44 |
| signals.group_size_weight: 0.14686116739173183 x 0.5 -> 0.07343058369586591 | 0 | 1 | 44 |
| signals.group_size_weight: 0.14686116739173183 x 2 -> 0.29372233478346366 | 0 | 1 | 44 |
| signals.node_pull_weight: 1.0227378766904873 x 0.5 -> 0.5113689383452437 | 0 | 1 | 44 |
| signals.node_pull_weight: 1.0227378766904873 x 2 -> 2.0454757533809746 | 0 | 1 | 45 |
| signals.overlap_pull_weight: 1.110073121822509 x 0.5 -> 0.5550365609112545 | 0 | 1 | 45 |
| signals.overlap_pull_weight: 1.110073121822509 x 2 -> 2.220146243645018 | 0 | 1 | 45 |
