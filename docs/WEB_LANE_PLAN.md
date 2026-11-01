# WARP2/docs/WEB_LANE_PLAN.md
#
# Pathway   : WARP2/docs/WEB_LANE_PLAN.md
# Used by   : Andrew and whoever builds the web lane.
# Uses      : nothing (a plan).
# Description: The plan for a second lane — web work running while the card works.
# User intention (Andrew, 2026-09-24): "plan it out first and make sure that it
#   will work and be the best that can be done."

# The web lane — plan

## The problem, measured

- Research asked 108 questions in two days and answered 6. One research answer
  costs about **8 seconds** (web reads, checking sources, writing facts) and uses
  no model and no graphics card.
- Since the card fixes, each sitting does **one** work item, then training takes
  the loop for 8–40 minutes (the round and its check). Everything that is not
  training waits — including work that never touches the card.
- The dataset search and the capability hunt's reading are the same: web and
  CPU, waiting behind the card.

## The idea

Two lanes, each its own process:

| Lane | Does | Uses |
|---|---|---|
| **Card lane** (the loop as it is) | building, testing, models, training and its check, the Eye, Blender, capability tries | the graphics card |
| **Web lane** (new) | research items, asking new questions (frontier), the dataset search and refining | web and CPU only |

While the card lane trains for 30 minutes, the web lane answers the research
backlog (~200 answers an hour at 8 s each) and fetches datasets.

## Why a second PROCESS, not a thread

Checked in the code:

- **The store** (`store/store.py _serialized`) takes a **cross-process file
  lock** for every write and re-syncs its view to the lane first. It was built
  for more than one process.
- **Journals and receipts** (`record/journal.py append`) lock across processes
  and catch up before each append; `test_two_processes_appending_leave_a_chain_that_still_verifies`
  already proves the chain holds with two writers.
- **The cockpit already opens its own Pathway** (`run_id="cockpit"`) beside the
  running loop, and a test holds that it leaves the loop's steps alone.
- File locks are per PROCESS on Windows and Linux, so two threads in one
  process would NOT keep each other out. A thread would be the unsafe choice.

## Who does what — no item done twice

- The work queue already takes a filter (`queue.next(can_do=...)`).
- A **Lane** object says which work kinds and which side steps a lane owns:
  web = `research` items + `refine_datasets` + `read_the_frontier`/`read_while_quiet`.
- **While the web lane is alive**, the card lane skips those kinds and steps.
  "Alive" = its beat file (`state/lanes/web.beat`) changed within the
  machine's silence bound (`heartbeat.SILENT_SECONDS`) — the same rule every
  child already lives by.
- **If the web lane dies**, its beat goes stale and the card lane takes the
  work back by itself. Nothing is lost: an item it was on is still open.

## The web lane's loop

```
until ALL_STOP:
    beat
    derive, research kind only (derive(kinds=("research",)))
    item = queue.next(can_do=research only)
    if item: do it through the same pathway, hands.research, settle it — the
             same do_work / settle_work the loop uses, so the record reads the same
    else:   one web side step (dataset search, frontier), then
            wait — doubling while there is nothing, back to none when there is
```

Built by reusing `Loop` with `lane=WEB`: no indexing, no models, no training,
no card side steps. One code path for doing and settling a unit, not two.

## Starting and stopping

- `warp2.run go` starts the web lane as a watched child (`warp2.run web`),
  registered so **ALL_STOP kills it** with everything else.
- The GUI runner's restart covers it: the parent restarts, the child comes
  with it. A crash of the web lane alone is restarted by the card lane seeing
  a stale beat and starting it again (bounded by the same crash pause).

## What could go wrong, and the answer

| Risk | Answer |
|---|---|
| Two processes write the store at once | the cross-process lock already orders them (above) |
| The card lane's cached queue view is stale | its memo is keyed on its own lane position; it catches up on its next write (every step writes). Research items are not its business while the web lane lives, so a stale view cannot double-dispatch them |
| Both lanes raise the same question | `Wonder` already refuses a question already asked (`_already_asked_alternatives`) |
| Web lane hammers sites | the research governor and the refinery's own pacing still apply; the wait doubles when idle |
| OneDrive slows two writers | writes are small and already batched; measured after build, not assumed |

## How it is proven before it runs live

1. **Unit tests:** Lane filters; card lane skips web kinds only while the beat is
   fresh; web lane takes only research; a stale beat hands work back.
2. **Two-process test:** a real card-lane process and a real web-lane process on
   one temp store, each writing facts and settling units; afterwards the fact
   lane, journals and receipts all verify and no unit was settled twice.
3. **Probe on the live tree, warp stopped:** the web lane alone for a few
   minutes — how many research items it answers, how long each took.
4. **Live:** both lanes; watched through a training round — research answered
   while training runs, and the card lane's round unaffected.

## What it will not do

- It never loads a model or touches the card, so it cannot slow training.
- It does not replace the queue, the gate or the pathway — it is one more
  process going through the same doors.

## Status — built 2026-09-24 (BUILD_LOG 167)

Built as planned: `warp2/work/lanes.py`, `warp2/work/web_lane.py`, `Loop(lane=...)`,
`derive(wanted=...)`, lane-filtered side turns, `python -m warp2.run web`, and
`go --continuous` keeps one running. Plus the eighth research source,
`warp2/research/weak_spots.py` (gate refusals and Eye capability gaps, asked
first and ranked highest). Proof steps 1 and 2 pass (test_lanes.py, 8 tests);
a smoke run on a scratch tree beat, derived research only, read the frontier,
ran the dataset search, and ended on ALL_STOP. Step 3 is
RUN_WEB_LANE_PROBE.bat on the live tree; step 4 is the live watch.
