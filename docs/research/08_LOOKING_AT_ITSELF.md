# Research survey — piece 8: looking at itself

**Path:** `WARP2/docs/research/08_LOOKING_AT_ITSELF.md`

**Header**
- *Used by:* the build of `warp2/integrity/`; the `KEEPS_ITS_CONTRACT` clause in `warp2/gate/checks.py`; the `BUILD_LOG.md` entry for ledger item 8.
- *Uses:* WARP's `warp/integrity/{self_analysis,deepening,reactor,socratic}.py`; WARP's own record — `state/archive/dehydrated_ledger.jsonl` (1,517,274 records) and `state/graph.json` (681 MB); `docs/SAFEGUARDS_LEDGER.md` rows 5.12, 7.13, 7.14.
- *Description:* How a system reads its own work — how complex a thing is, how sure anyone is that it is right, why it is weak when it is, and whether a rewrite kept the promises the old version made.
- *User intention:* Andrew — put every safeguard from the old WARP in place, and *"use more simple wording."* A judgement nobody can read is not a judgement.

---

## 0. What WARP actually produced

The three parts existed and had callers. This is what came out of them in production.

**Self-analysis wrote nothing into the graph. Not once.**

    tags whose reason is "self-analysis: complexity"        0
    tags whose reason is "self-analysis: confidence"        0
    tags named "confidence" from any source           281,737
    tags named "complexity" from any source            57,837
    tags named "user_intention"                       425,927

Scanned over all 681 MB of `state/graph.json`. The scores were computed —
`harness/hand.py` and `console/session.py` both call them — and then dropped
on the way in. The line that drops them:

```python
additions = [tag for tag in twin if tag.get("name") not in existing]
```

A twin tag is called `confidence`. Something else in the tree also writes a
tag called `confidence`, 281,737 times. So `existing` almost always already
held the name, `additions` came out empty, and the score was thrown away by
a name collision with an unrelated tag. **The measurement was never wrong. It
was never saved.**

**The reactor and the deepening engine fired 110 times in eleven days.**

    self_failure records                                  110
    of 1,517,274 records in the ledger                 0.007%
    span                        2026-08-09 → 2026-08-20
    distinct things complained about                       26

And of those 110:

    weakness level SEVERE                            110  (100%)
    weakness level MODERATE or MINOR                   0
    distinct probe types                               1   input_boundary_probe
    distinct suggested remedies                        1
    probes per record                                  1
    trust_score                     0.0 on every one of them

**One severity, one hypothesis, one remedy, 110 times.** A grade with a single
value is not a grade. It was always SEVERE because the trust score arriving at
the engine was always `0.0`, and it was always `0.0` because the reactor built
its probe like this:

```python
node_probe = thing if isinstance(thing, dict) else {
    "id": str(thing)[:100],
    "tags": [{"name": "confidence",
              "data": {"score": conf if conf is not None else 0}}]}
```

`conf` was `None` every single time, so the default fired every single time.

**The `risk` field held a sentence.** Across all 110 records the values were
strings — `"build produced nothing"`, `"test produced nothing"` — not scores.
The path that fed the reactor put a complaint where a number belonged, and
nothing on the way in ever checked.

**The one hypothesis did not match the failures.** The labels were
`status_needs_build`, `artifact_is_not_present`, `windowspath_has_an_empty_name`,
`build produced nothing`. The hypothesis, every time, was:

> *"Component lacks boundary guards for empty, None, or unexpected input payloads."*

**And the remedy closed a loop.** All 110 said *"schedule targeted practice
generation … via `warp/train/projects.py`"* — while 38 of the 110 complaints
were `unmastered_practice_project`. The answer to a failed practice project
was more practice projects.

**The socratic check never ran.** `socratic_violation` and `socratic_check`
appear zero times in the graph, in a tree whose gate refused 84.2% of 752
judgements. The one check meant to ask whether passing work broke a promise
was never reached.

---

## 1. What that says about the design, not about the bugs

Every one of those is fixable line by line, and fixing them line by line would
have produced the same system again. The failures have four shapes:

**A judgement that is not written down did not happen.** The scores were real
and were dropped by a key collision. Anything stored under a name someone else
may use is stored at the mercy of that someone else.

**A grade with one value carries no information.** SEVERE 110 times out of 110
is the same as no severity field at all, and it cost a field, a code path and
eleven days of looking like it worked.

**A hypothesis with no test is a story.** `input_boundary_probe` was a
plausible sentence about software in general and said nothing about the thing
in front of it. Nobody could check it, so nobody did, so it was never wrong.

**A remedy that feeds its own failure is a loop, not a fix.** The system's one
answer to any weakness was to make more work of the kind that was failing.

And underneath all four: **nothing ever reported that the self-analysis was
producing nothing.** 0.007% of the ledger, one distinct remedy, zero graph
tags — all of that was visible in the record the whole time and no surface
said it.

---

## 2. What the current thinking says

Little of this needs new research; it needs the discipline the rest of WARP2
already runs on. Three things are worth stating.

**Two numbers, not one.** A single "quality score" collapses two independent
questions: how much room does this have to be wrong, and how sure is anyone
that it is right. They point in opposite directions — a complex thing that is
well understood is fine, a trivial thing nobody has checked is not — so they
must stay apart, and the product of complexity and unsureness is what deserves
attention. This is the twin-score idea WARP had and never recorded.

**Continuous, not pass/fail.** A boundary invites gaming and hides the
distance from it. A saturating curve toward a ceiling (`1000·(1−e^(−x/scale))`)
means more evidence always moves the number and nothing is ever "as complex as
possible", so there is always room above.

**Declared against measured is itself a signal.** When a maker says how
confident it is and the thing measures far lower, the gap is a fact about the
maker, not about the work — and it is measurable at no extra cost, because
both numbers already exist.

On root cause, the useful literature is not about generating hypotheses. It is
about *discriminating* between them: a hypothesis earns its place by naming an
observation that would tell it apart from the others. WARP's engine generated;
it never discriminated. That is the whole gap.

---

## 3. What WARP2 does, and which measured failure each part answers

| WARP2 | Answers |
|---|---|
| `integrity/twin.py` — complexity and confidence, 0..1000 each, `risk = complexity × (1 − confidence)` | The twin scores WARP had |
| Scores written to the store as facts on the subject, keyed `(subject, attr)`, superseded rather than skipped | **0 twin tags in 681 MB** — a new reading always lands, and cannot be dropped by another writer's tag name |
| A saturating curve, never a cap | A grade with one value; 110/110 SEVERE |
| `overconfident` when declared exceeds measured by 400 | Free signal WARP computed and discarded |
| Broken code scores complexity 1000, not 0 | Nobody knows how complex a thing is that cannot be read |
| `integrity/deepen.py` — **every guess carries `settled_by`** | 110 hypotheses, none checkable |
| Guesses read from the thing's own body (swallowed failures, broad excepts, globals) | One canned hypothesis unrelated to the failure in front of it |
| Guesses read from the complaint history: *fails the same way* vs *fails differently* | 26 distinct things, one distinct diagnosis |
| `weakness()` derived from risk **and** how often it happened | Severity that was a constant |
| `"nothing about this looks wrong from here"` is an allowed answer | A prober that always finds something is one nobody believes when it finds the right thing |
| It changes nothing and starts nothing | Andrew's NO DAEMONS, and a remedy that fed its own failure |
| `run.py why <thing>` | The reading was only ever visible to the loop |
| Clause `KEEPS_ITS_CONTRACT` in the gate, naming the exact dropped names | The socratic check that never ran; a rewrite silently losing a public name |
| `put_down` reads the previous bytes so the clause has something to compare | A check with nothing to check passes everything — which is how a verifier lets 56–87% of bad work past |

---

## 4. What is deliberately not built

- **The reactor.** WARP's reacted to a failure by scheduling work. WARP2 writes
  the risk down and stops. What is done about it is the queue's business, and
  the queue ranks by learning progress — not by whoever shouted last.
- **Trust trajectory as a separate store.** The fleet's tagnet weights already
  are trust over actors, measured by use and by how well it did.
- **`catch_report` against labelled samples.** It is a good measure and there
  are no labelled samples yet. Building the measure before the data is the
  mistake row 7.17 was set down for.

---

## 5. Sources

The numbers above are all from this machine and can be recomputed:

- `WARP/state/archive/dehydrated_ledger.jsonl` — 1,517,274 records; the 110 `self_failure` payloads are zlib+b85 inside each record's `dehydrated.payload_b85`.
- `WARP/state/graph.json` — 681 MB; tag-name and reason-string counts by byte scan.
- `WARP/warp/integrity/{self_analysis,deepening,reactor}.py`, `WARP/warp/console/session.py:761`, `WARP/warp/harness/hand.py:1627`.
- `WARP2/docs/AUDIT_2026_08_27.md` — the gate's 752 judgements and 15.8% acceptance, for the surrounding rates.
