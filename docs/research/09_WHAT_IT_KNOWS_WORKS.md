# Research survey — piece 9: what it knows works

**Path:** `WARP2/docs/research/09_WHAT_IT_KNOWS_WORKS.md`

**Header**
- *Used by:* the build of `warp2/store/cookbook.py` and `warp2/store/learned.py`; the `BUILD_LOG.md` entry for ledger item 9.
- *Uses:* WARP's `warp/kg/{cookbook,learned,tagtest}.py` and `warp/harness/policy.py`; WARP's record — `state/archive/dehydrated_ledger.jsonl` (1,517,274 records) and `state/graph.json` (681 MB); `docs/SAFEGUARDS_LEDGER.md` rows 7.5, 7.6, 7.7.
- *Description:* The three things a system keeps about competence — code it knows works, how much each model has learned each tag, and when that counts as mastered.
- *User intention:* Andrew, 2026-07-17 — *"a series of code snippets that the models know work and can be used whenever it is coding just like a human coder would use."* And 2026-07-12 — *"each tag should have a learned tag for each model to note how much that model has learned that tag … and be able to test them after training as well."*

---

## 0. What WARP actually produced

### The cookbook was written 640 times and read zero times

    cookbook_recipe records in the ledger                 640
    distinct recipes                                       15
    recipes with status PROVEN_WORKED                      15  (100%)
    recipes with status EXPERIMENTAL                        0
    span                        2026-07-17 → 2026-08-13
    ---------------------------------------------------------
    total recorded uses across all 15 recipes               0
    total recorded worked                                   0
    total recorded failed                                   0

Every recipe node in the graph reads `"uses": 0, "worked": 0, "failed": 0`.
Five weeks, 752 judgements, 84.2% of them refused — and **the store of code
the system had proved works was never once reached for.**

The proof side worked. Each recipe carries a real hash-bound receipt —
`code_sha256`, `test_sha256`, `exit_code: 0`, the pytest tail. That is not the
failure. The failure is the other half:

```python
def find_recipes(kg, graph, query, *, budget=8, proven_only=True):
```

It is a **verb a model had to know to call, with a query it had to think of.**
Nothing in the work pipeline offered a recipe. Nothing put proven code in front
of a worker about to write the same thing again. The cookbook sat there,
complete, correct, and out of the way.

**And 628 of the 640 records are three files, re-preserved.**

    recipe_harvested_state_py                  225
    recipe_harvested_candidate_promotion_py    202
    recipe_harvested_impl_discovery_front_py   201
    the other 12 recipes                    1 each

Same bytes, same sha256, 225 ledger rows. The content store deduplicated; the
ledger row did not.

### The learned measure never wrote a single record into the tag network

    tags in the graph carrying a `learned` companion         0
    tags whose reason is "per-model learned measure"         0

Zero, across 681 MB. The measure Andrew asked for — *every tag carries how much
each model has learned it* — produced nothing in the network it was built for.

What it did produce went to the ledger instead:

    tag_test_result records                                293
    distinct tags tested                                     1   arena_qualification
    distinct candidates                                     93
    passed                                                 207   (70.6%)
    span                        2026-07-15 → 2026-08-20
    distinct score values ever recorded                      5   0, 850, 883.33, 916.67, 950

**One tag.** A per-model, per-tag measure for a network of hundreds of
thousands of tags, exercised against exactly one of them — and that one
(`arena_qualification`) does not appear in the graph at all. The records are
keyed by `candidate_id`, not by model.

And the "continuous magnitude, 0..1000, never a pass/fail flag" took **five
values in five weeks**, because each score was the mean of three items that
could each only be 850 or 950 (or the whole test zero). A continuous scale fed
by a three-item rubric is a five-point scale wearing a thousand-point label.

### Mastery had two definitions and a knob that did nothing

    warp/kg/learned.py       mastered(min_score=800.0, min_streak=5)
    warp/harness/policy.py   EMA_THRESHOLD = 900.0, MIN_STREAK = 3

Two answers to "has this model mastered this tag" in one tree. **Which one you
got depended on which door you came in** — `kg/client.py:330` passes no
thresholds, so everything through the KG door used 800/5, while the policy
class used 900/3. Nothing compared them, and nothing could: `AdvancementCriteria`
has **zero production callers**. Its only caller is its own test.

    AdvancementCriteria.DECAY_RATE = 0.1

Declared, documented, and **never read anywhere in the tree.** A knob that
does nothing is worse than no knob: it says a thing is adjustable that is not,
and it makes a design look implemented that was not.

---

## 1. What that says

**A proven thing nobody is handed is a thing that does not exist.** This is the
same finding as WARP's never-produced deep verify receipt and the self-analysis
scores that never reached the graph, arriving a third time. The pattern:
building the capability, exposing it as a verb, and calling it done. Recall is
not a capability — **being offered it at the moment it matters** is.

**Proof and use are two different scoreboards, and WARP only kept one.** All 15
recipes proved; none served. "Is it correct" was measured; "did it help" was
never asked. The counters existed — `uses`, `worked`, `failed` — and stayed at
zero, which is exactly the reading that should have raised an alarm and raised
nothing.

**One measure, one owner, or the measure means nothing.** Two mastery
thresholds in one tree is not a configuration choice; it is two systems that
will disagree and never find out.

**A knob that is never read is a lie about what is adjustable.** `DECAY_RATE`
promised that a learned score fades if it is not retested — which is the whole
reason the measure would be worth trusting months later — and nothing decayed.

**A measure exercised on one case has not been exercised.** 293 tests on one
tag says nothing about whether the measure works on a tag network.

---

## 2. What the current thinking says

**Retrieval belongs in the pipeline, not in the vocabulary.** The whole point
of a proven-snippet store is that it arrives unasked, the way a coder's memory
of an idiom does. WARP2 already does this for context: the loop slices the
overgraph and hands the worker what is relevant. Recipes are the same shape and
belong in the same slice.

**Spaced repetition is the honest form of a learned measure.** Knowledge decays
without retest, so a score that only ever moves on a test is a score that
overstates by exactly the age of its last test. The correction is not a new
subsystem — it is the decay term WARP declared and never applied. Applying it
makes "still knows it" mean something and makes retesting worth scheduling.

**Mastery is properly a conjunction of level and consistency.** A high average
with a fresh failure is not mastery, and a streak at a mediocre level is not
either — which is why the threshold and the streak both exist. Andrew's numbers
(900, 3) are the operating point; what matters is that there is exactly one
copy of them.

**And a scale should be as fine as its evidence, not finer.** Five distinct
values from a three-item rubric is not a flaw in the rubric; it is a scale
claiming a precision its inputs cannot support. The honest move is to report
how many trials a score rests on beside the score.

---

## 3. What WARP2 does, and which measured failure each part answers

| WARP2 | Answers |
|---|---|
| A recipe is a **promotion of something the tree already proved** — the proof facts `verified_by` / `verified_bytes` already exist | Nobody has to remember to add recipes, and "proven" cannot be a vibe |
| Recipes are **offered in the context slice**, unasked, alongside everything else the worker is shown | **0 uses in five weeks** — a verb a model had to know to call |
| `offered` and `used` are both counted, and the ratio is reportable | Counters that sat at zero and raised nothing |
| Use feeds the tagnet weight — used, and **how well it did** | Andrew's rule, and the missing second scoreboard |
| Content-addressed: the same bytes are one recipe, and re-promoting writes no new row | 640 records for 15 recipes; 225 rows for one file |
| A recipe whose bytes changed since its proof **stops being offered** — `proof.restate` already asks this | A proof bound to hashes and never looked at again |
| **One** mastery definition, in one place, read by everyone | 800/5 and 900/3 in the same tree |
| **Decay is applied**, per day since the last test | `DECAY_RATE = 0.1`, declared, never read |
| Learned scores are facts in the store, keyed `(subject, attr)` and superseded | **0 learned tags in 681 MB** |
| The report says how many **distinct tags** have been tested, and how many trials each score rests on | 293 tests on one tag, reading as a working measure |

---

## 4. What is deliberately not built

- **A curriculum planner.** Choosing what to teach next is the queue's job, and
  the queue already ranks by learning progress. A second ranker would be a
  second opinion nobody arbitrates.
- **Training itself.** That is row 7.8, last, and gated on generation clearing
  the gate.
- **A recipe language or template system.** The 15 recipes that existed were
  plain Python. Adding a language before anything has used a recipe once is
  building the second version of a thing with no first version.

---

## 5. Sources

Recomputable on this machine:

- `WARP/state/archive/dehydrated_ledger.jsonl` — 640 `cookbook_recipe` and 293 `tag_test_result` records; payloads are zlib+b85 in `dehydrated.payload_b85`.
- `WARP/state/graph.json` — 681 MB; recipe node `uses`/`worked`/`failed`, and the absence of any `learned` companion tag, by byte scan.
- `WARP/warp/kg/{cookbook,learned,tagtest}.py`; `WARP/warp/harness/policy.py:73-97`; `WARP/warp/kg/client.py:321-389`.
- `WARP2/docs/AUDIT_2026_08_27.md` — the 752 judgements and 15.8% acceptance the cookbook sat beside.
