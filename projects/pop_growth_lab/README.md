# WARP3/projects/pop_growth_lab

**What this is.** A place to try every idea we have for how a pop-up network adds a new node to the next
level, on the Eye's real networks (`behemoth_eye/pairs/pop_net.py` PopNet - nothing is copied or stood in for).

**Andrew, 2026-11-27 00:39:** "could we find a better way to add a new node to the next level?"
**00:50:** "Let's get it into a project where we can test as many ideas as we can and then once it is done we
can have it change all of the eye networks to that form."

**How it works.**
1. A task is taught to a real PopNet, with growth held, until it stops getting better (`lab/stuck.py`).
2. That stuck network is kept once. Every way starts from that very same network.
3. Each way (`lab/ways/`, one small file an idea) grows ONE node its way (`lab/grow.py`).
4. The network is taught on, the same batches for every way, and measured as it goes (`lab/measure.py`):
   the loss at birth (did the answer change), the loss after, on batches it never saw, and how much of the
   answer the new node carries.
5. `lab/run.py` runs every way on every task and seed and writes `results/results.jsonl` and a table.

**To add an idea:** one new file in `lab/ways/` with a class that has `name`, `level`, `proposal`, `start`.
It is found by itself.

**Run:** `python -m pop_growth_lab.lab.run [seconds for the whole run]` from `WARP3/projects`, with PYTHONPATH
`WARP3;WARP3\projects;WARP3\projects\behemoth_eye`. A line is said for every task, seed and way as it goes.

**Not yet:** changing the Eye's networks to the way that wins. That is done only after the table says which.

**The plan of 2026-11-27 15:57 (all ten in):** moves `grow_every_direction:<way>`, `tidy`, `drop:folded_into_all`,
`speed:twice`, `speed:half`; rule `grow_then_tidy`; `lab/eye_rungs.py` (a dial named `eye:<rank>` is one of the Eye's
own pairs, read only); `ladder_run <seconds> <seeds> <more seconds for close calls>`;
`python -m pop_growth_lab.lab.summary` writes `results/SUMMARY.md` - one line a task: one node, the least nodes as
good as the best, how it was reached, and how sure.

**One network a concept (2026-11-27 17:02):** a rung is a concept; ONE network - the Eye's concept pair, made as
the Eye makes it (`lab/eye_path.py`) - is taught it from text, pictures, sound and 3-D together, each piece brought
down the Eye's own road (head, looks, adapter) into the shared space (`lab/modalities.py`). `3_band/concept`,
`corner_opens/concept@1.000`; `ladder_run <seconds> <seeds> <more> concepts`. No network is made for a modality.
