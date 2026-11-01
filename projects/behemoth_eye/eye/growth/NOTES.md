# WARP2/projects/behemoth_eye/eye/growth/NOTES.md

# Growth — built 2026-09-19 (#108)

Andrew: "This will all grow out with the growth things for it laid out in the
knowledge for the eye." Index: `../NOTES.md`.

## Built
- `cycle.py` — the creation cycle. For every change:
  1. reserve the name;
  2. fork the parts it touches (`fork.py`);
  3. make the change;
  4. measure on held-back pieces (`measure.py`);
  5. keep it if the Eye does at least as well, otherwise undo it exactly;
  6. write a receipt.

  With nothing held back, a change that needs proof (a setting, a
  retirement, a merge) is undone. A pair made straight from evidence in the
  data is kept, and its receipt says it was not measured.
- `gaps.py` — where to grow or shrink:
  - **retire:** a hidden or synthetic pair activated at least as often as
    pairs usually are, and never fired;
  - **merge:** two pairs that fired together every time the rarer one
    fired, more than once. A person's concept is never retired this way.
- `retire.py` — a retired pair leaves the book and is never activated
  again. A merged pair's held-back examples teach the pair kept, and its
  old name becomes an alias.
- `meta.py` — one meta pair per setting (`fire_point`, `activation_point`).
  It reads how the Eye is doing and proposes lower, keep or raise. The step
  is set by its own confidence. It is tried through the cycle and learns
  from the result.
- `../growing.py` — one round of growth: self-training, then every gap,
  then every meta proposal.

## The families (Hidden and Synthetic as Andrew corrected them)
| Pair | Created when | Retired / merged |
|---|---|---|
| Concept | a person defines it | only by measured replacement or merge |
| Hidden | a pattern comes back in the data with no word for it | named by a person; merged; retired if it never fires |
| Synthetic | a token is given with no concept | becomes a concept when defined; merged; retired if it never fires |
| Meta | a setting needs a controller from evidence | when its setting is gone |
| Master | bootstrap | only with a checkpoint and rollback proof (not automated) |
| Action | a person approves a need that keeps coming back | lost authorisation, unsafe, beaten, replaced (not automated) |

## Open
- Replacing the master and retiring actions are not automated. Both need a
  person's say (the rules call for proof and authorisation).
- More settings for meta pairs (retina, rung step, place frequencies) change
  input widths, so they need a new Eye made from the old one. Not built.
