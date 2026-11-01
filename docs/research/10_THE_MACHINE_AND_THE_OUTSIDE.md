# Research survey — piece 10: the machine, and who else may work

**Path:** `WARP2/docs/research/10_THE_MACHINE_AND_THE_OUTSIDE.md`

**Header**
- *Used by:* the build of `warp2/models/leases.py` and `warp2/work/participants.py`; the `BUILD_LOG.md` entry for ledger item 10.
- *Uses:* WARP's `warp/models/{device,leases,placement}.py` (786 lines) and `warp/participants/{contract,gateway}.py` (1,398 lines); WARP's live state — `state/participants/{registry,requests,receipts}` — and its ledger.
- *Description:* Two questions that look unrelated and are the same question. How much of this machine may one piece of work hold, and how does something outside the tree become a worker inside it without becoming an unaccountable second writer.
- *User intention:* Andrew — *"internal models only … one process or thread holds the GPU or heavy lease at a time"*, and *"never let a model quietly crawl on CPU while the record calls it a generation attempt — a degraded run must name itself."*

---

## 0. What WARP actually produced

### The device and lease system recorded nothing at all

    warp/models/device.py            505 lines
    warp/models/leases.py            157 lines
    warp/models/placement.py         124 lines
    -----------------------------------------
    memory_phase.json on disk                          does not exist
    MODEL_LOADING / MODEL_ACTIVE / DAEMON_HEAVY records          0
    device decisions in the ledger ("device")                    0
    lease files anywhere in state                                0

A 786-line system for deciding which device a model runs on and who may hold
the machine, and **it never announced a phase, never took a lease, and never
recorded a single device decision** in 1,517,274 ledger records.

`cuda` does appear 1,074 times and `vram` 93 times — and every one of them is
imported text:

    external_entry_tag:BEHEMOTH_EYE     949
    legacy_node                          92
    external_entry_tag:THE_LOOM          20
    everything else                       5

Not one is a decision this tree made about its own hardware. The intention on
`device.py` was explicit — *"returns that decision as a record so the run log
can say which device ran"* — and no run log ever said.

Meanwhile the machine's actual contention problem left **37,983 abandoned lock
files**, which is what happens when the thing that coordinates heavy work is a
design and the thing that actually runs is not.

### The participants system worked, and then stopped being used

This is the one row in this ledger where WARP's production evidence is mostly
good, and it should be said plainly.

    participants registered                                        3
    requests submitted                                            10
    processed                                                      7
    failed                                                         3
    span                                    2026-08-09 → 2026-08-14

Every request carries `envelope_sha256`, `identity_signature`, `result_sha256`,
`session_id` and a `sequence`. Sequences ran **1, 2, 3, 4, 5 per participant,
strictly increasing, never reused.** The replay guard held.

**And all three failures were the right refusal.** Every one:

> `refused: target '…' is blocked by an open user debate question (question_c0689bc6 …). Resolve user intention first.`

The external door enforced **the same** refusal as the internal one — row 5.8,
the open-user-question hold, firing on a participant that came from outside the
tree. That is the property worth carrying across, and it is worth more than the
signing.

Two things are still wrong with the picture:

**A participant was registered and never once given work.**

    codex/openai/desktop                 issued 5, accepted 5
    claude-opus-5/anthropic/warp-turn-audit   issued 5, accepted 5
    claude-opus/anthropic/desktop        issued 0, accepted 0

Three registered, one never used — the same shape as this project's other
standing finding, that nothing was ever given a model.

**And participation stopped ten days before the tree did.** The last request is
2026-08-14; WARP ran to 2026-08-24. Nothing recorded that it had stopped,
because a registry that only ever grows cannot notice an absence. A participant
that has gone away and one that is idle look identical in `registry.json` —
both `"active": true`.

---

## 1. What that says

**Sizing what WARP2 does not load is building for a capability it does not
have.** WARP loaded model weights in-process, so probing CUDA and sizing a
checkpoint against VRAM was a real question for it. WARP2 reaches models over
an endpoint or a command; it does not import torch and has no checkpoint to
size. A 505-line CUDA prober here would be measuring something that never
happens — the same mistake row 7.17 was set down to avoid.

**But the question underneath row 7.9 is real and WARP2 does have it:** two
things must not hold the machine at once, and a run that got less than it asked
for must say so. That is a lease, and a lease is a lock with a size and a
deadline attached. WARP2 already has the lock.

**A lease that nothing announces is not a lease.** WARP's held no state on disk
and produced no record, so at no point could anything have answered "who is
holding the machine right now" — which is the only question a lease exists to
answer.

**An `active` flag that only ever gets set is not presence.** Presence has to
expire on its own, or "who is here" becomes "who has ever been here."

**And the external door must refuse for the same reasons as the internal one.**
WARP got this right and it is the whole safety argument for letting anything
outside the tree do work inside it.

---

## 2. What the current thinking says

**A lease is an admission decision, not a mutex.** The useful form states three
things: what is being held, how much of the machine it needs, and until when.
Admission then has an answer that is not merely yes or no — *there is room*,
*there is room but less than you asked for*, *there is no room*. The middle
answer is the one that matters, because it is where a degraded run comes from,
and a degraded run that does not name itself is how a system reports a
generation attempt for something that crawled.

**Expiry must be a property of the lease, not a job that cleans up.** WARP's
37,983 abandoned lock files are what a cleanup-based design produces when the
cleanup does not run. A lease whose deadline has passed is not held, whatever
the file says, and whoever asks next is the one who notices.

**Presence is a lease too.** This is the neat part: "which participants are
here" and "who is holding the GPU" are the same mechanism with different
resources. Renewal is how you stay present; silence is how you leave. That
removes the `active: true` forever problem without a heartbeat daemon, because
nothing has to run — the answer is computed when somebody asks.

**On signing, WARP's contract is sound and should be carried, not redesigned.**
HMAC-SHA256 over a canonically serialised envelope, with the request id
**derived from the content** rather than chosen by the caller — which is what
makes idempotency real, since a retry of the same directive is the same id by
construction and a different directive cannot claim to be a retry. Add to it a
monotonic per-participant sequence, which WARP had and which held.

---

## 3. What WARP2 does, and which measured failure each part answers

| WARP2 | Answers |
|---|---|
| `models/leases.py` — a lease is a **resource, a size and a deadline**, held in the record | 786 lines that recorded nothing; no phase file ever written |
| **An expired lease is not held**, decided when asked, with no sweeper | 37,983 abandoned lock files |
| Admission has **three** answers: room, less room than asked, no room | A degraded run reported as a generation attempt |
| A grant for less than was asked **is recorded as degraded**, by name | Andrew: *"a degraded run must name itself"* |
| `machine.py` — what this machine has, with **"unknown" as an allowed answer** | A CUDA prober for weights WARP2 never loads; guessing instead of saying |
| **No torch, no checkpoint sizing, no placement tier** — deliberately not built | Building the measure before there is anything to measure |
| `work/participants.py` — HMAC over a canonical envelope, content-derived `request_id`, monotonic sequence | Carried across intact; WARP's held over 10 requests with no replay |
| A submit that has been seen returns **the first result**, and does not run again | Idempotency, which the content-derived id makes real |
| **Every participant request goes through the same guards as internal work** | The 3 refusals WARP got right — the open-question hold, from outside |
| Presence is **a lease that expires**, so absence is visible | A participant idle for ten days still reading `"active": true` |
| A participant that has never been given work is **named in the report** | One of three registered and never used, and nothing said so |

---

## 4. What is deliberately not built

- **The CUDA probe, checkpoint sizing, and the placement tier.** WARP2 does not
  load weights. When it does, the question returns and the survey with it.
- **A heartbeat process.** Presence is computed at read time from the last
  renewal. Nothing runs; NO DAEMONS holds.
- **A capability score per participant.** WARP had eight per participant, all in
  the 900s, all self-declared, and nothing ever compared them to an outcome. The
  fleet's weights already measure a worker by what it did.

---

## 5. Sources

- `WARP/state/participants/{registry.json,requests.json,receipts.jsonl}` — 3 participants, 10 requests, 7 processed, 3 refused, sequences 1–5 per participant.
- `WARP/state/archive/dehydrated_ledger.jsonl` — the zero device decisions, and the categories every `cuda`/`vram` mention actually belongs to.
- `WARP/warp/models/{device,leases,placement}.py`; `WARP/warp/participants/contract.py:198-270`.
- `WARP2/docs/SAFEGUARDS_LEDGER.md` rows 4.1 (the 37,983 lock files) and 5.8 (the open-question hold).
