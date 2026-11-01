# Research survey — piece 13: the rows nobody numbered

**Path:** `WARP2/docs/research/13_THE_ROWS_NOBODY_NUMBERED.md`

**Header**
- *Used by:* the build of `warp2/integrity/agree.py` and the placement refusal in `warp2/record/guards.py`; the `BUILD_LOG.md` entry for the rows outside §8's numbered list.
- *Uses:* WARP's `warp/scoring.py`, `warp/integrity/{refutation,conformance,capabilities}.py`, `warp/console/work_actions.py`, `warp/kg/tag_health.py`; WARP's live state — `state/scoring/scores.sqlite3` and `state/activity/events.sqlite3`.
- *Description:* The six rows that were never given a number in the ordered list — 5.4, 7.12, 7.15, 7.16, 7.19, 7.23 — and what the record says about each.
- *User intention:* Andrew — put every safeguard from the old WARP in place.

---

## 0. What WARP actually produced

### 5.4 — the refusal that never once fired

`change_is_permitted` was to refuse a model-authored change to a thing that is
not yet fully placed: not described by the required tags, or described and never
woven into the web so nothing reaches it.

    events in the activity projection                   52,412
    events mentioning "change_is_permitted"                  0
    events mentioning "tags and parts first"                 0
    events mentioning "not yet described"                    0
    events mentioning "not woven"                            0
    ---------------------------------------------------------
    events mentioning "tag_gap"                            869
      of which verb = repair_tag_web                       707

**The repair ran 707 times. The refusal never ran at all.** The thing that goes
and fixes an unplaced node fired constantly; the thing that was supposed to stop
work on one fired zero times.

The reason is in the first ten lines of it:

```python
if str(item.get("kind")) not in MODEL_AUTHORED_KINDS:
    return None
...
if node is None:
    return None
```

**Two ways out before it can refuse anything** — and the second one is
unbounded, because "not every target is a graph node".

### 7.12 — 84,899 subjects registered for scoring, 39 ever scored

    subjects registered in scores.sqlite3               84,899
    subjects that were ever scored                          39     0.046%
    scores recorded                                        115
    scorers registered                                      17
    scorers that ever produced a score                       4

    scorer availability, all 17:
        registered (and nothing more)                        8
        model weights unavailable                            4
        blocked                                              3
        connected                                            2

    ScoreConflict raised, ever                               0

**And yet these are the most honest numbers in the entire tree.**

    confidence: 36 distinct values, 75 to 950, mean 671.6

Set that beside the action scores from row 7.25 — 45,533 of them taking 12
distinct values with 80.4% at exactly 1000. The scoring subsystem's numbers
actually vary and actually mean something. It just never covered anything.

### 7.15 — the scorers did not agree, and nothing looked

On the **34** subjects that more than one scorer assessed:

    confidence spread across scorers, out of 1000:
        median                                             815
        mean                                               564
        minimum                                             25
        maximum                                            825
        subjects with spread >= 300                     26 of 34
        subjects with spread >= 500                     20 of 34

    subjects where the scorers saw different bytes           0
    (target_fingerprint is identical across every score)

**Two judges looking at the identical bytes disagreed by 815 points out of 1000
on the median subject.** Not on the hard ones — on the median one.

    events mentioning "refute" in 52,412                     0
    refutation records in 1,517,274 ledger rows              4
    conformance records                                      6

WARP had 506 lines of refutation and 216 of conformance. **The disagreement sat
in a SQLite file, complete and unread, for the tree's whole life.**

### 7.16, 7.19, 7.23 — the smaller three

    capability-related events                              300
    the capability_repair actor's first recorded action:
        {"verb": "upsert", "outcome": "halted",
         "extra": {"reason": "STOP active"}, "trigger": "manual"}

    events mentioning ALL_STOP                               7
    events mentioning "render"                              19
    events mentioning "merge_graph"                          0

The capability audit ran when somebody triggered it by hand, and the first thing
the record has of it is a repair correctly refusing to run because ALL_STOP was
up. Nothing merged a graph, ever.

---

## 1. What that says

**A guard with an escape hatch is not a guard.** 5.4's two early returns are the
whole reason it never fired. This is the same shape as the twin scores dropped
by a tag-name collision and the socratic check that was never reached: the
mechanism was correct and something upstream meant it never got a turn.

**Coverage is a property of a measurement, and an uncovered measurement is not
a measurement of anything.** 39 of 84,899 is not a sample; it is an anecdote
with a schema. WARP2's tagnet avoids this by construction — a weight only exists
because something used the thing — and that is worth stating as the reason
rather than leaving it as luck.

**AND THE 815-POINT SPREAD IS THE MOST IMPORTANT SINGLE NUMBER IN THIS SURVEY.**
It says, from production, that a lone model's confidence score about a piece of
work is worth very little: another model looking at the identical bytes will
typically land 815 points away. Every design in WARP2 that refuses to let one
judgement settle anything — the gate's clauses, hash-bound proof, the twin
scores being read rather than declared — is vindicated by this number. It should
be measured continuously and said out loud, because the one thing WARP never did
with it was look.

**Disagreement is a finding about the judges, not only about the work.** Two
scorers 815 apart are not both slightly wrong; at least one of them is not
measuring what it claims to. That is a fact about a scorer, and it belongs on
the scorer's record.

---

## 2. What the current thinking says

**Inter-rater agreement is the standard way to ask whether a rubric means
anything**, and the useful part here is not the exact statistic but the
discipline: report the spread beside the score, always, and treat a wide spread
as evidence that the question is underspecified rather than as noise to average
away.

**A verdict needs a signer.** A score with no accountable author cannot be
argued with, cannot be weighted by past accuracy, and cannot be caught rewriting
itself. WARP had this — `identity_signature` on every row — and it is worth
carrying.

**And a judge may not change its mind about unchanged evidence without saying
so.** That is what `ScoreConflict` protects: the fingerprint pins what was
judged, so a second, different score on the same bytes from the same judge is
either a correction that must be recorded as one, or a defect.

**On placement: the honest definition is "the store can say what this is part
of".** WARP2 already has three independent answers to that — the index knows
what contains and defines what, the overgraph knows what describes it, and
projects know what area it belongs to. So the refusal can be built on what
exists, which is what the ledger was waiting for, and it must be built **with no
escape hatch**.

---

## 3. What WARP2 does

| Row | WARP2 | Answers |
|---|---|---|
| 7.15 | `integrity/agree.py` — the **spread** across judgements of the same bytes, reported beside the score | median 815 out of 1000, unread for the tree's life |
| 7.15 | **A lone judgement is not a verdict** and says so in words | one model's score treated as settled |
| 7.15 | A judge whose readings are consistently far from the others is **named** | disagreement as a fact about the judge |
| 7.12 | Every judgement carries **who said it** and **the digest of what they judged** | `identity_signature`, carried across |
| 7.12 | **`Disputed`** — the same judge, the same bytes, a different answer, unless recorded as a correction | `ScoreConflict`, never once raised |
| 7.12 | Coverage is reported with the measurement, and **a measurement covering almost nothing says so** | 39 of 84,899 reading as a working subsystem |
| 5.4 | `Guards.placed` — an altering action on a target the store cannot place is refused, **and there is no early return** | 707 repairs, 0 refusals |
| 5.4 | The refusal **names which of the three placements is missing** | a refusal that cannot be acted on is a dead end |
| 7.16 | A test that runs **every entry-surface command** on a bare tree | "is the tree still able to do what it could", asked mechanically |
| 7.19 | The window states the stop plainly and says whether it is raised — **still no button, and the row stays PARTLY** | a static page cannot POST, and a server would break NO DAEMONS |
| 7.23 | `doctor` validates and the window renders; **merge stays out** | 0 merges ever, and there is no second store to merge |

---

## 4. Sources

- `WARP/state/scoring/scores.sqlite3` — 84,899 subjects, 115 scores, 17 scorers, and the per-subject spread.
- `WARP/state/activity/events.sqlite3` — the zero occurrences of every 5.4 string against 707 `repair_tag_web` runs; the capability and ALL_STOP counts.
- `WARP/warp/console/work_actions.py:45-70` and `WARP/warp/kg/tag_health.py:100-130`.
- `WARP/warp/scoring.py:90` (`ScoreConflict`), `WARP/warp/integrity/{refutation,conformance}.py`.
