# What works, what does not, and what the research says fits — 2026-09-23

Measured from the record (`state/journals`, `state/receipts`, the fact lane,
`state/training`, `state/evaluations`) and from two probe runs on the RTX 5060.
Papers are in `docs/research/papers_2026-09-23.json` and in the KG as findings.

## What works

- **The build lane.** Work units closed: 0 (08-31) → 299 (09-08) → 769 (09-11)
  → 1,017 (09-22). About 50 a day lately.
- **The gate.** It refuses on merit. The top reasons are real defects: unused
  parameters (42 a week), returning the argument unchanged (29), undefined
  names (27).
- **Gate acceptance rose once.** 0% of recent work on 09-12, 32% on 09-20,
  33% now. It has been flat since 09-20.
- **The Eye trains on the card again.** Probe at 07:12: 163 s turn, code parts
  went from 80% → 100% and 64% → 100% right. The fix was the other session's
  change in `eye/keeping.py` (load the saved Eye onto the CPU, move only the
  networks to the card) plus the time budget in `tensegrity/trainable.py`.
- **The KG grows.** About 47,000 facts a day. 367 concepts, 377 findings,
  386 skills, 92 recipes in total.

## What did not work, and why

| Part | What happened | Why | State now |
|---|---|---|---|
| Training | 26 rounds, 0 kept | The check after a round asked for "qwen3-1.7b" (no such roster name → 0 of 3), then an alias reached Ollama's untrained qwen3:1.7b | Fixed: `train/candidate_check.py` checks base + the new adapter in its own process, against the base's own score |
| Training | Nothing learned was ever kept | Only a 3-of-3 pass was carried; none ever passed, so every round restarted from the base | Fixed: a round that beats what it started from is carried (`train/cycle.py`) |
| Training | Every round since 02:59 out of memory | qwen3-1.7b loaded in float32 (6.8 GB on a 7.96 GB card) | Fixed: bf16 (`train/finetune.py`), not yet seen on a real round |
| Live model | Served a 10-day-old adapter | `newest_adapter` picked the newest FOLDER, and a checkpoint.json rewrite made an old copy look new | Fixed: newest by the weights file |
| Eye | Every train failed 09-20 → 09-23 | cuda/cpu mix after load | Fixed (other session), verified on the card |
| Centering practice | 0 of 5 subjects ever passed | Six rounds, then "out_of_rounds" and a new subject | Fixed: its own practice carries on until a reader says yes |
| Chat training | Never finished (8 errors, 1 crash) | Same device error | Being re-checked by probe |
| Restarts | Warp stayed down after a crash | GUI runner stopped on any exit but 3 | Fixed |
| Action Centre | Opened the whole store and model roster at start, read the map every 10 s | Built to wake at once | Fixed: wakes on the first message, map read only while shown |

## What the research says fits

- **The check must be outside the model and strong.** Small models cannot
  judge their own work (arXiv 2404.17140). The gate and tests are that check —
  never let a model's own report decide a pass.
- **Build on the round that got better.** rStar-Math (2501.04519) and
  Think-Prune-Train carry the improved model into the next round, with an
  outside correctness check each time. Collapse (2305.17493) is what happens
  without the check.
- **The benchmark is too small.** Three fixed jobs can only say 0, 1, 2 or 3.
  Absolute Zero (2505.03335) makes its own tasks and checks them by running
  code. The warp's own gate-accepted work, held out, could be the benchmark.
- **Reward both halves.** Unit tests plus lint, together, gave +13 points on
  MBPP for 0.6B–1B models with LoRA (2605.30478). Lint alone was gamed.
- **Images: many candidates, train on the accepted ones.** DreamSync
  (2311.17946) makes several images a prompt, lets vision readers pick, and
  LoRA-trains on the picks. Centering practice makes one image a round.
- **Choose practice by learning progress.** Curriculum survey (2003.04664),
  Voyager (2305.16291). The Eye's `pace.py` already measures it.
- **Tensegrity's map has cheap estimates.** TRAK and TracIn estimate what each
  example does to every other; real trainings could check the estimate.
- **The two KGs and the dehydrated tags.** RAPTOR (2401.18059): an overview
  built in levels above the raw data. HippoRAG (2405.14831): the graph as the
  index over the deep store. Matryoshka (2205.13147): one code readable at any
  depth. Language Modeling Is Compression (2309.10668): a model that predicts
  the data well, plus arithmetic coding, is the bottom level — bits, read back
  exactly.

## Still open

- The benchmark is three jobs; graduation asks all three.
- The Eye on disk is 946 MB and `maps.json` (322 MB) is rewritten on every save.
- 21 old adapters (about 460 MB) sit in `state/checkpoints/qwen3-1.7b`, each
  with its own tokenizer copy.
- Most loop steps still run on a timer, not because something they read changed.
