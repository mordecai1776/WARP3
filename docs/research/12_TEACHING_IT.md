# Research survey — piece 12: teaching it

**Path:** `WARP2/docs/research/12_TEACHING_IT.md`

**Header**
- *Used by:* the build of `warp2/models/harvest.py`; the `BUILD_LOG.md` entry for ledger item 12; the standing reason row 7.8 remains open.
- *Uses:* WARP's `warp/train/` (1,904 lines) and its live training state — `state/train/` (2.0 GB); `docs/AUDIT_2026_08_27.md`.
- *Description:* What it would take to train a model on this tree's own work, and whether the precondition for doing so has been met.
- *User intention:* Andrew — the models are on his machine, they are the ones that should be doing the work, and they should get better at it by doing it.

---

## 0. What WARP actually produced

**Training ran, extensively, and produced 2.0 GB of adapters.**

    state/train/checkpoints/qwen-coder-1_5b            1.3 GB, 15 skills, to epoch 107
    state/train/checkpoints/qwen3-1.7b                 580 MB,  8 skills, to epoch  13
    state/train/checkpoints/qwen2.5-coder-3b-instruct   86 MB,  2 skills of 12 non-empty
    state/train/projects                               121 practice projects
    state/train/dataset/net_tokens.jsonl               45.4 MB

One of the qwen3 runs is preserved under the name `build.diverged_20260814`. It
was kept, which is right, and it is a run that diverged.

**And the data it was trained on is 82% examples of failing.**

    train.jsonl                                402 rows
    test.jsonl                                 101 rows

    weight  1.50    21     strong positive
    weight  1.00    51     positive
    weight -1.00   285     negative
    weight -1.25    45     strong negative
    ----------------------------------------
    positive        72     17.9%
    negative       330     82.1%

    rows hash-bound to a verified artifact      20   (source: verified_ground_truth)

**Twenty rows out of 402 are actually tied to something that passed** — with a
`sha256` and a `verified_at`. The other 382 are attempts.

That 17.9% positive share is not a coincidence: the gate accepted **15.8% of 752
judgements**. The training set is a faithful mirror of the gate's verdict
distribution. Which is honest, and is exactly the problem — **you cannot teach a
model to do a thing from 72 examples of doing it, 20 of which are proven.**

**The last harvest, on the tree's final day, found one.**

    state/train/dataset/harvest_stats.json, 2026-08-24
    {"failed": 132, "passed": 1, "total_harvested": 503, ...}

    skills marked "ready":  build, patch, revise, test
    skills not ready:       artifact, component, function, practice

**And the prompts it was trained on are 450 times smaller than the inputs it
was served.**

    training prompt, average                          164 characters
    training prompt, largest                          330 characters
    model input at inference, average               74,000 characters
    model input at inference, largest            1,260,000 characters

This is the finding from row 7.22 arriving from the other side. The model was
fine-tuned on 164-character prompts and then handed 74 KB. Whatever those
adapters learned, they did not learn it about the thing they were asked to do.

Set beside this project's standing measurements — **759 model attempts, best
error rate 79.5%, the biggest model worst at 97.3%** — the picture is complete.

---

## 1. What that says

**The gate never cleared, so there was nothing to learn from.** The ledger has
said from the start that 7.8 is last "because it is gated on generation clearing
the gate". That was a judgement. It is now a measurement: 1 pass and 132 failures
in the final harvest, 20 hash-bound examples in the whole dataset.

**Training on failure teaches the shape of failure.** An 82% negative set with
no counterweight does not teach a model what good work looks like; at best it
teaches what this particular gate rejects, which is a different and much smaller
thing.

**A train/serve mismatch of 450x makes the adapters irrelevant whatever the data
was.** This is worth stating on its own, because it means the 2.0 GB of
checkpoints cannot be salvaged by improving the dataset — the mismatch is in the
shape of the task, not in the examples.

**And the honest conclusion is that WARP2 must not build this yet.** Building a
LoRA trainer now would produce the same 2.0 GB of adapters from the same 72
positive examples. The precondition is not a missing file; it is a missing
supply of proven work.

---

## 2. What the current thinking says

**The scarce thing is verified examples, not training machinery.** Fine-tuning
on a few hundred rows is a solved, commodity operation; the reason it fails here
is upstream. So the useful thing to build is not the trainer — it is the thing
that says whether there is anything to train on, in the terms that would have
stopped WARP's runs before they produced a diverged adapter from 72 positives.

**A harvest should be able to refuse.** WARP's marked four skills "ready" on the
day it harvested one passing example. Ready meant "has some rows", which is not
what anybody reading the word would think it meant. A harvest that cannot say
*there is not enough here* is a harvest that will always say yes.

**Negative examples are worth keeping and worth counting separately.** They are
real evidence and they should not be thrown away — but the positive share is the
number that decides whether training is possible, and it has to be the number on
the front of the report.

**And the prompt a model is trained on must be the prompt it is served.** That is
one comparison, it costs nothing, and nothing in WARP ever made it.

---

## 3. What WARP2 does

| WARP2 | Answers |
|---|---|
| `models/harvest.py` — gathers what the gate actually proved, from the store's own `verified_by` / `verified_bytes` facts | 20 hash-bound rows out of 402 |
| **It refuses.** Under a stated positive share, it reports *not enough to learn from* and produces no dataset | 4 skills marked "ready" on the day 1 example passed |
| Positives and negatives counted separately, and **the positive share is the headline** | 17.9% positive, reported as 503 harvested |
| It compares the **harvested prompt size against what the loop actually serves**, and says the ratio | 164 characters trained, 74,000 served — a 450x mismatch nothing measured |
| **No trainer, no LoRA, no practice projects — deliberately** | 2.0 GB of adapters, one of them diverged, from 72 positive examples |

**Row 7.8 stays open, and the ledger now carries the measurement rather than the
judgement.** It opens when the harvest stops refusing.

---

## 4. Sources

- `WARP/state/train/dataset/{train.jsonl,test.jsonl,harvest_stats.json}` — 402 + 101 rows, the weight distribution, and `{"failed": 132, "passed": 1}`.
- `WARP/state/train/checkpoints/` — 2.0 GB across three models, including `qwen3-1.7b/build.diverged_20260814`.
- `WARP/state/archive/dehydrated_ledger.jsonl` — 2,516 nested-memory records, 187.2 MB, for the served input size.
- `WARP2/docs/AUDIT_2026_08_27.md` — 752 judgements at 15.8% accepted; 759 model attempts, best error rate 79.5%.
