# WARP3

**Path:** `WARP3/README.md`
**Used by:** anyone reading this repository for the first time.
**Uses:** `docs/CODE_MAP.md` (every package and file, made from the code's own headers), `docs/BUILD_LOG.md`
(every change, in order), `design/ANDREW_DESIGN.md` (the owner's words), `design/RULES_FOR_EVERY_WORKER.md`.
**User intention (Andrew, 2026-12-02):** "we need to get the source code in a format a computer science engineer
can easily read ... make it more visible and understandable."

WARP3 is a research system that runs by itself on one Windows PC with an 8 GB graphics card and 16 GB of memory.
It keeps a knowledge graph of everything it is asked, reads, builds and measures; it runs small local language and
picture models; it trains them, and its own vision model ("the Eye"), on its own checked work; and it keeps
everything it holds in a small exact form it can read back byte for byte. It is one person's research, not a
product. Numbers on this page were read from the tree on 2026-12-02.

## Size

| | |
|---|---|
| Code | 1,724 Python files, about 331,000 lines, in 64 packages |
| Tests | 1,313 test files |
| Changes on record | 2,551 numbered entries in `docs/BUILD_LOG.md` |
| Knowledge graph | about 13.4 million facts (kept outside the repository, in `state/`) |

## What runs

Five kinds of process, each started and watched by the next one up:

| Process | Module | What it does |
|---|---|---|
| Watcher | `warp2.control.watcher` | Starts the runner when it is missing, takes restart requests, keeps the window open. |
| Runner | `warp2.control.preflight` then `warp2.run` | Checks the tree (tests and the fault scan must pass), then runs the loop. Holds the graphics card. |
| Web lane | `warp2.run web` | Research, new questions and dataset search, beside the runner. |
| Model house | `warp2.house.server` | Holds the local models and answers the other processes. |
| Window | `warp2.app` | The one window (PySide6): what the warp is doing, the knowledge graph, the Eye, tasks. |

Spare memory is given to small "odd jobs" (`warp2/room/odd_jobs.py`): mining for smaller forms, keeping files
small, and side steps that need nothing from the runner.

## The loop

`warp2/work/loop.py`. One pass is one of:

- **Work** - index the tree, derive what is owed, then build or test one unit (`do_work`). A unit is only closed
  when the gate (`warp2/gate/`) accepts the artifact against its stated intention and its tests.
- **A phase** - research reviewed as a task, the knowledge graph wired, self-improvement, or a training round.
- **Side steps** (`warp2/work/side/`, 60 of them) - upkeep and practice, one turn each: 28 train something (code,
  logic, maths, chat, the Eye's lessons), the rest keep things (the graph kept small, papers read whole, the seed
  grown, the judging of what the graph holds).

What goes next is chosen by measurement, not by a schedule: training by "worst at its job, nearest the front"
(`warp2/train/worst_first.py`), upkeep by how many of its own usual waits a step has waited.

## The knowledge graph

`warp2/store/`. Facts are appended to one lane and never edited; a changed value ends the old fact and states a new
one, so "what did it believe last Tuesday" stays answerable. Every fact carries a grade for how it is known
(`warp2/tags/grounding.py`: stated by the owner, proven by a test, checked, judged by models, said by one model,
not known) and that grade, not a typed confidence, is what context and training are weighed by.

On top of the facts:

- **Tags and webs** (`warp2/tags/`, `warp2/webs/`) - the graph's own vocabulary and the connections formed by use.
- **Notes in layers** (`warp2/store/own_notes.py`, `combine.py`) - for each source, the smallest note of what it
  says, proves, does not prove and tells; higher layers are combined from the notes below.
- **Judging** (`warp2/sweep/`, `warp2/integrity/`, `warp2/store/sureness.py`, `calibration.py`) - what the graph
  holds is read by several models, their readings kept, and each judge scored later against what turned out true.
- **Retiring** (`warp2/store/retiring.py`) - a user's intention is never retired; gathered data only when it tells
  nothing that something else does not.

## Kept small, read back exactly ("dehydrated")

Everything the system holds - the graph's record, model weights, pictures, papers, its own files - is kept in the
smallest form found for it that reads back the same bytes (`warp2/tags/dehydrated/`, `warp2/corpus/`,
`warp2/equation_book/`, `warp2/pieces_book/`, `warp2/mines/`). Nothing is kept in a smaller form until it has been
read back and compared. The "mines" search continuously for smaller exact forms and keep what pays.

## The Eye

`projects/behemoth_eye/` (572 Python files). The system's own model. Every kind of input is treated as an image in some
number of dimensions; text is an image whose pixels are tokens. Small paired networks ("concept pairs") each answer
is / is-not for one concept; an attention layer chooses which act; what they find is written as tags on the input
and into a shared competitive vector space; a master pair reads that, and an action side mirrors it for doing
things. It grows new pairs from what the known ones leave wrong. `eye/NOTES.md` has the detail.

## Models, training and skills

- `warp2/models/`, `warp2/house/` - the roster of local models (about 1.5 to 3 billion parameters each, plus picture
  models), which one is asked, and how its standing changes with results.
- `warp2/train/` - datasets written from the system's own checked work, LoRA training, held-out checks, and the
  rule that a failed answer sets a weight and is never the lesson.
- `warp2/make/` - the make cycle: how a thing gets made, judged by every model, and learned from.
- `warp2/given/` - skills given and held back: each model is tried on each kind of work with a skill's text given
  and with it held, and the text is held back more as the evidence shows the model no longer needs it.

## Memory

`warp2/room/`. No memory size is typed anywhere. Each piece of work is sized to what is free at that moment, long
holders let go of what they can get back, and the window goes first for the processor, the disk and memory while
the system's own work stands behind (`priority.py`).

## How the code is written

These are enforced, not suggested: the runner will not start on a tree that breaks them
(`design/tests/test_no_new_faults.py`, `warp2/builders/faults.py`).

- Every file opens with a header: its path, what uses it, what it uses, what it is, and the owner's intention.
- Every class and function has an intention note saying why it is there.
- No typed limits or magic numbers. A bound comes from a measurement; one that must exist is marked on its line.
- Nothing unmeasured is ever a number: a missing score is `None` or an error, never 0.
- An error is said where it happens; only a missing file is a fresh start.
- Every change: the old file archived, a test that fails before and passes after, a plain-words entry in
  `docs/BUILD_LOG.md`, the test added to `CHECK_FIXES.bat`.

`design/RULES_FOR_EVERY_WORKER.md` is the full list. Several AI coding sessions and the system's own repair work on
this tree; the rules are what keeps them from undoing each other.

## Where to read

| To understand | Read |
|---|---|
| How it runs, in pictures | `docs/ARCHITECTURE.md` |
| The system's own words beside the usual ones | `docs/GLOSSARY.md` |
| Every package and file, in the code's own words | `docs/CODE_MAP.md` and `docs/code_map/` |
| What the knowledge graph says it was asked to do | `docs/FROM_THE_GRAPH.md` |
| Every side step and what it is for | `docs/SIDE_STEPS.md` |
| Every outside package and its version | `docs/DEPENDENCIES.md` |
| What was built, when, and what was measured | `docs/BUILD_LOG.md` |
| What the owner asked for, in his words | `design/ANDREW_DESIGN.md` |
| The plans behind the larger parts | `docs/*_PLAN.md`, `design/plans/` |
| The research each part answers to | `docs/research/`, `design/research/` |
| Notes handed from one session to the next | `docs/handoffs/` |

## Running it

Windows 11, Python 3.11, an NVIDIA card. `setup.ps1` installs what it needs.

    WARP3.bat            start the watcher, the runner and the window
    OPEN_WINDOW.bat      the window alone, onto a running warp
    ALL_STOP.bat         stop everything now
    CHECK_FIXES.bat      the tests every change has added, and the design checks
    RUN_TESTS.bat        the whole suite (long)

    python -m warp2.run doctor     what is wrong, in one screen
    python -m warp2.run skills     skills given and held, per model
    python bench/code_map.py       write the code map again
    python bench/clarity_maps.py   write the needs page and the side steps page again
    python bench/graph_page.py     write the page read out of the knowledge graph again
    python bench/repo_behind.py    how many build log entries this repository is behind the tree

## What is not in this repository

`state/` (the knowledge graph, model weights, the Eye's trained pairs, pictures and papers - tens of gigabytes),
`archive/` (every file as it was before each change), and public datasets. The code here is complete; a fresh
copy starts with an empty graph and untrained models.

## Honest state

It runs unattended, day and night. Open on
2026-12-02: one long work step can hold up training and upkeep for hours; the judging is thin (few things read by
more than one judge yet); the window still opens the knowledge graph for itself, which costs memory. The build log says what was measured, including what did not work.
