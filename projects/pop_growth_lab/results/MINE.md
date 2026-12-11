# The mine: configurations read against the current best

## The best now

- graph.node_bank_size = 3 (the mine, 2026-12-03 21:12: nowhere worse on 6 seat-seeds (3 seats), better past the noise on 2)
- model.stage_widths = [56, 112, 224] (the mine, 2026-12-08 07:25: nowhere worse on 44 seat-seeds (22 seats), better past the noise on 1)
- train.weight_decay = 0.00043754062014018355 (the mine, 2026-12-07 20:13: nowhere worse on 34 seat-seeds (17 seats), better past the noise on 1)
- train.epochs = 2 (the mine, 2026-12-10 21:11: nowhere worse on 74 seat-seeds (37 seats), better past the noise on 1)

The panel: 37 seats - 3 made-up rungs and 34 of the Eye's pairs (1453 rows never shown in all; most on one seat 128).
Readings against this best: the best itself on 74 of 74 seat-seeds; 206 of candidates (3 candidates begun).
Smallest step reached: x2.
The mine's check on itself - settings that cannot matter (3 begun, 2 finished): told from the best in 0, passed as better in 0. Any of either is the noise the measure lets through.

## Candidates still standing (not yet lost), the most seats better first

| the change | better on | worse (inside the noise) on | read on |
|---|---|---|---|
| data.batch_size: 16 x 0.5 -> 8 | 0 | 0 | 74 |
| data.batch_size: 16 x 2 -> 32 | 0 | 0 | 74 |
| data.num_workers: 0 x 2 -> 1 | 0 | 0 | 58 |
