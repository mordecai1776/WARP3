# Research survey — piece 11: what happened, what a model is handed, and what is kept

**Path:** `WARP2/docs/research/11_WHAT_HAPPENED_AND_WHAT_IS_KEPT.md`

**Header**
- *Used by:* the build of `warp2/record/activity.py`, `warp2/store/formed.py` and the vault write side; the `BUILD_LOG.md` entry for ledger item 11.
- *Uses:* WARP's `warp/kg/{activity,nested,vault}.py` (2,200 lines); WARP's live state — `state/activity/events.sqlite3` (52,412 events), `state/archive/external_vault/` (25 GB, 691,585 entries), and the dehydrated ledger.
- *Description:* Three things that all answer "what is durable": what the tree did, what a model may be handed, and what whole trees are kept as.
- *User intention:* Andrew, 2026-08-09 — *"WARP must constantly add what it has done to a KG log that models can use."* And from the carry: *"your intentions and what's proven, nothing else."*

---

## 0. What WARP actually produced

### The activity projection worked, and it is the best evidence in this tree

    events                                              52,412
    event links                                         76,158
    journals projected                    251 files, 259 MB
    projection on disk                                   89 MB
    span                          2026-07-14 → 2026-08-24 (41 days)
    errors                                                   0

This is a row where WARP genuinely delivered: 259 MB of append-only journal made
queryable in 89 MB, with a cursor per file so a crash resumes rather than
re-reads. **Everything else in this survey is something the projection made
visible.** It should be built in WARP2 for that reason alone.

And what it makes visible is severe.

**Nearly one action in five stalled, and the stalls are two verbs.**

    outcome ok                        35,998
    outcome stalled                    9,312   (17.8%)
    outcome recorded                   6,352
    outcome error                        175

    source_work      5,378 total,  4,260 stalled   79.2%
    execute_work     4,758 total,  4,250 stalled   89.3%

The two verbs that do the actual work stalled four times in five and nine times
in ten. Everything else stalled almost never. And the record is precise enough
to say where:

    "still running after 120.0s at distill.py:258 in form_search_web;
     not finished, not failed"
    stack: action.py:182 → hand.py:329 _repair_tag_web
           → client.py:338 form_layers → distill.py:258 form_search_web

**The projection diagnosed the tree's biggest live failure, with a stack, and
the tree kept running for another five weeks.**

**The score field carried almost no information.**

    events with a score                                 45,533
    distinct score values ever recorded                     12
    score exactly 1000                                  36,626   (80.4%)
    mean score                                           962.3

Four scores in five were the maximum. **And the stalled event quoted above
carries `score: 1000`.** A stall scored full marks. A confidence number where
four in five are the ceiling is a formality, not a judgement.

**And the self-check ran two thousand times and produced nothing.**

    self_check_act        2,231 events, outcome "ok" on every one

Set beside item 8's findings — zero twin-score tags written into 681 MB of
graph, 110 reactor records with one severity and one remedy — this is the same
story from a third angle: it ran constantly, reported success constantly, and
left nothing behind.

### Nested tags: the input was, on average, 74 KB

    model_nested_memory records                          1,435
    work_nested_memory records                           1,081
    total                                                2,516
    total input bytes                                   187.2 MB
    average one input                                     74 KB
    largest one input                                   1.26 MB

And WARP's own `models/difficulty.py` names the consequence, dated:

> *"Whether the artifact can even reach the model intact, from
> `nested.artifact_fits_whole` — measured on 2026-08-16 to be **the real cause
> of every failed `revise`, not model weakness**."*

The same file records what was found the same day: the seated 7B scored **16/17
on the very tasks WARP was failing.** The model was not the problem. **What it
was handed was the problem** — a 74 KB average input, sometimes 1.26 MB, against
a window that could not hold it. The failures were being read as incompetence.

### The vault wrote once, correctly, and then never again

    captured 2026-07-17, two roots, zero errors

    other (BEHEMOTH_EYE)     49,278 entries    44,852 files    24.07 GB   18 min
    THE_LOOM                642,307 entries   640,860 files   126.16 GB    2h04
    ------------------------------------------------------------------------
    entries                 691,585
    distinct objects        645,951          (45,634 saved by content address)
    original                  90.0 GB of object bytes
    stored                    24.7 GB        3.6 : 1
    tag records            1,337,646

That is a real, verified, restorable capture of 150 GB of source trees, done in
one afternoon with no errors. **And it ran once.** WARP continued for five more
weeks; nothing was ever re-captured, and nothing ever asked whether the source
had drifted from what the vault holds.

---

## 1. What that says

**A projection over the record is worth more than any single feature it
reveals.** WARP's found a 79%/89% stall rate and pointed at a function. Nothing
acted on it, which is a separate failure — but the projection did its job, and
WARP2 has no equivalent. Its record is honest and append-only and there is no
way to ask it a question.

**A number that is nearly always the same is not a measurement.** 80.4% at 1000,
12 distinct values in 41 days, and a stall scoring full. This is the third time
in this ledger — the tag tests took five values, the deepening said SEVERE 110
times out of 110. The failure mode is systematic: a field is added, given a
default, and the default becomes the value.

**A stall is not an error and must not be counted as one.** WARP got this right
— `stalled` is its own outcome, distinct from `error` and from `ok`, and the
record says *"not finished, not failed."* That distinction is what let the 79%
be seen at all. It is worth carrying deliberately.

**And the biggest single finding in this whole audit is `artifact_fits_whole`:
the work was failing because the input did not fit, and it was being read as the
model being weak.** A system that hands a model more than it can hold and then
scores it on the answer is measuring its own packing, not the model. The bound
belongs at the boundary, and what was dropped to fit must be said.

**The vault's write side is not hard; running it again is.** A capture that
happens once is a snapshot, and a snapshot nobody compares against the source is
a claim that ages silently.

---

## 2. What the current thinking says

**Project, do not duplicate.** The lane is the record; a projection is a
question-answering copy that can be thrown away and rebuilt. WARP2 already
holds this rule for its store, and the same rule applies here: a cursor per
journal file, idempotent by entry hash, rebuildable from nothing.

**Compaction must be lossy out loud.** The useful shape is not "fit it in" but
"fit it in and return what was dropped": budget in, content out, plus a list of
what did not survive. That makes the packing auditable, and it makes the
difference between *the model failed* and *the model was not shown the thing*
visible at the moment it happens rather than a month later.

**Structure survives truncation better than prose does.** This is the case for
formed tags as the boundary: a tag can be dropped whole, with its identity and
its reason intact, and the remainder is still valid and still self-describing.
Truncated prose is neither. WARP had this right and its own protocol name —
"the serialized form stays valid JSON while it is compacted" — is the property
worth keeping.

**A capture is only as good as the last time it was compared.** Content
addressing makes re-capture cheap: only what changed is stored again. So the
honest design is not "archive once" but "archive, and be able to say what has
drifted since" — which the fingerprint WARP already computed makes a one-line
question.

---

## 3. What WARP2 does, and which measured failure each part answers

| WARP2 | Answers |
|---|---|
| `record/activity.py` — the lanes projected into a queryable view, cursor per file, idempotent by entry hash | WARP2 had no way to ask its record a question |
| Rebuildable from the lane, and **thrown away rather than repaired** | It is a projection, not a second record |
| **`stalled` is its own outcome**, never folded into error or ok | WARP got this right; 9,312 stalls only visible because of it |
| The report **names a verb whose stall rate is out of line**, not just a total | 79.2% and 89.3% sitting inside a 17.8% average |
| A score is refused if it is the ceiling on nearly everything — the report says so | 80.4% at 1000, 12 distinct values, a stall scoring full |
| `store/formed.py` — a model's input is formed tags with a **budget** | 74 KB average input, 1.26 MB largest |
| **Compaction returns what it dropped**, and the caller must carry it | *"the real cause of every failed revise, not model weakness"* |
| A tag is dropped **whole**, keeping identity and reason; the result stays valid | Truncated prose is neither valid nor self-describing |
| Vault write side: capture a tree, content-addressed, with a fingerprint | 150 GB captured once, correctly, in one afternoon |
| **`drifted()` — what has changed since the capture** | A capture that ran once and was never compared again |

---

## 4. What is deliberately not built

- **Windows reparse-point capture.** WARP's vault handled junctions and
  symlinks through a raw reparse buffer. That is real and it is Windows-only;
  it goes in when Andrew's machine needs it, and inventing it untested here
  would be a promise nobody has checked.
- **A second scoring subject per event.** WARP made every action a "universal
  score subject" and then scored 80.4% of them 1000. The tagnet and the gate
  already score what is worth scoring.
- **Acting on a stall.** The projection reports; what to do about a stall is
  the queue's business, and a projection that also intervenes is a second
  unaccountable writer.

---

## 5. Sources

- `WARP/state/activity/events.sqlite3` — 52,412 events, 76,158 links, 251 cursors; the outcome, verb and score breakdowns above.
- `WARP/state/archive/external_vault/index.sqlite3` — 2 roots, 691,585 entries, 645,951 objects, 90.0 GB in / 24.7 GB stored, 0 errors.
- `WARP/state/archive/dehydrated_ledger.jsonl` — 2,516 nested-memory records totalling 187.2 MB.
- `WARP/warp/models/difficulty.py:20-27` — the 2026-08-16 measurement, in WARP's own words.
- `WARP/warp/kg/{activity,nested,vault}.py`.
