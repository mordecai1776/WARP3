# Research survey — piece 7: research

**Path:** `WARP2/docs/research/07_THE_RESEARCH.md`

**Header**
- *Used by:* the build of `warp2/research/`; the `BUILD_LOG.md` entry for piece 7.
- *Uses:* WARP's `state/history/research_index.json` (469 records, 3.0 MB) and `warp/research/` (2,050 lines); the sources at the end.
- *Description:* When the system should go and look something up, what counts as having found it, and what a found thing is allowed to become.
- *User intention:* Andrew — research is need-gated and capped below certainty. Outside evidence informs; it never proves.

---

## 0. The numbers this piece answers to

WARP's own research index, **469 records**:

    verified          34    7.2%
    insufficient     433   92.3%
    blocked            2    0.4%

    source URLs fetched          1,164
    records with a source          467
    claims recorded                192
    "novel" claims                 140

Hosts, by how often they were fetched:

    arxiv.org                        606
    www.socialscienceregistry.org    452
    en.wikipedia.org                 228
    link.springer.com                125
    linkinghub.elsevier.com           62

**And then read one.** Here is a real question WARP asked, verbatim:

> *"What current external evidence should inform intention `alternate`: {"alt_research": "OUTSIDE-SOURCE ALT RESEARCH unavailable this run; for its stated purpose: `alternate`: {"alt_research": "OUTSIDE-S…"*

That is an error message, quoted into itself, asked as a question. It was recorded as **verified**, and the evidence attached to it is an excerpt about *"Hierarchical Compression Reveals Sub-Second to Day-Long Structure in Larval Zebrafish Behavior"*.

Three things follow, and they are the whole shape of this piece:

**1. The question came from a machine-invented intention.** The audit already found WARP wrote **198,047 model-invented user-intention tags against 220 real ones**. Research asked its questions from those, so the questions inherited the invention. A pipeline that turns a malformed string into a literature search will find literature — there is always literature.

**2. Nothing checked that the answer was about the question.** Zebrafish behaviour was accepted as evidence for a question that had no subject. 452 fetches went to a registry of social-science trial pre-registrations. The relevance step existed (`relevance.py`) and it did not stop this.

**3. And the 7.2% is the honest number.** 433 of 469 came back *insufficient*, which is the pipeline working correctly on questions that were never answerable. The cost is 1,164 fetches and 3 MB to learn that.

---

## 1. Where the field is, 2026

### 1.1 Retrieval is a decision, not a default

*TARG* (2026) makes the retrieve/don't-retrieve call from a short prefix decoded without retrieval, using the top-1/top-2 logit margin as the uncertainty signal, and retrieves only when `U(q) > τ`:

- **70–90% fewer retrieval calls** than always retrieving;
- **the same or better accuracy** (EM/F1);
- latency near the never-retrieve baseline.

The margin signal beats entropy for instruction-tuned models, because as models sharpen, entropy "compresses and may lose discriminative power".

The finding that matters here is not the specific signal — WARP2 has no logits to read at the point where this decision is made. It is that **retrieving always is worse than retrieving sometimes, on accuracy as well as on cost.** Andrew's rule already said need-gated; the measurement says need-gating is not merely thrifty, it is *better*.

### 1.2 Having a search tool makes fabricated sources MORE likely, not less

The 2026 study of reference hallucination across ten models and two benchmarks:

- **3–13% of citation URLs are hallucinated** — fabricated, with no historical record — and **5–18% do not resolve at all**;
- and the part that should change any design: **deep research agents WITH web search hallucinated more than search-augmented models — 10.7% against 4.8%.**

The mitigation is mechanical and it works: an HTTP HEAD request plus a Wayback lookup, classifying every URL as LIVE, DEAD, LIKELY_HALLUCINATED or UNKNOWN. Post-mitigation non-resolving rates fell **below 1%** in every model tested — a **26×** reduction for one, **79×** for another.

**A source that was not checked is not a source.** That is the same sentence as "a test that was not run is not proof", one piece over.

---

## 2. What this means for WARP2's research

### 2.1 A need may only come from a stated intention

Not from a generated one, not from a summary of one, not from a string that happens to be lying around. The store already distinguishes these: a `user_intention` Andrew wrote is carried; the machine-written ones were left behind on purpose. **Research inherits that line rather than crossing it.**

### 2.2 The question has to be readable by a person before it is asked

WARP's question above would have been stopped by one rule: *a question that is not a sentence is not a question.* No braces, no quoted error text, no fragment of JSON. It costs a length check and a shape check, and it would have prevented all 469 records.

### 2.3 Every source is checked before it counts

Per §1.2, and by the same rule the rest of this tree runs on. A URL that does not resolve is not evidence; the bytes that were actually fetched go into the evidence store by digest, so what was read can be read again — and a claim whose source has gone dark says so rather than continuing to stand.

### 2.4 A finding is capped below certainty, and it is a fact like any other

Andrew's rule, kept. Outside evidence enters the store as a fact with a confidence that cannot reach the level a verification receipt reaches. **Research informs; the gate and the test prove.** In WARP2's vocabulary that is easy to state, because confidence is already a number on a fact and a verification is already a different thing entirely.

### 2.5 Insufficient is a real answer and it is recorded

92.3% of WARP's records were `insufficient` and that is the pipeline being honest. What was missing is that nothing read the number. Here it goes on the gate's kind of scoreboard: a need that keeps coming back insufficient is a question that cannot be answered this way, and after a stated number of attempts it is set down like any other unit of work.

### 2.6 The fetcher is injected

Same reason as the model backend: this tree is tested on a machine with no network, and a piece that cannot be tested without one is a piece that is not tested. What arrives is bytes and a URL; where they came from is not this file's business.

---

## Sources

- *Retrieval as a Decision: Training-Free Adaptive Gating for Efficient RAG* (TARG, 2026) — https://arxiv.org/html/2511.09803v2
- *Detecting and Correcting Reference Hallucinations in Commercial LLMs and Deep Research Agents* (2026) — https://arxiv.org/html/2604.03173v1
- *BibTeX Citation Hallucinations in Scientific Publishing Agents* (2026) — https://arxiv.org/abs/2604.03159
- WARP, `state/history/research_index.json` (469 records) and `warp/research/` (2,050 lines), measured 2026-08-28.
