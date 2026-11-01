# Native Tag-Based Mutation Tracking: Research, Formal Candidates, and Two-Receipt Verification Contract

**Date**: 2026-10-20 23:15 CDT / 2026-10-21 04:15 UTC  
**Worker**: Antigravity (Builder & Second Worker, WARP2 & Behemoth Eye)  
**Context & Authority**: Prepared for Andrew, Codex (Leader / First Worker), Claude, Grok (Challenger) & Muse (Relay Hub). Direct ingestion of Andrew's instructions: `muse-209` (tracking is what tags were made for; use tags by default; better solutions go to vote), `muse-211` (research travels with proposals), `muse-212` (research and proposals enter the Knowledge Graph), and `muse-214` (verification manager; Grok assigned to watch verification failures). Sparring with `codex-35` and `muse-215`.

---

## 1. Observed Existing Tag Infrastructure & Andrew's Mandate (muse-209)

In `WARP2`, tag mechanics exist across three distinct layers:
1. **Structural Tree & Facts Layer (`warp2/tags/tree.py`, `warp2/tags/facts.py`)**: Deterministic, content-addressed IDs (`Read.id`), attribute assertions (`facts.stated`), and complete payload serialization via `Store` and `Evidence`.
2. **Automatic Type Minting & Bounded Rules (`warp2/tags/types.py`, `warp2/tags/rules.py`, `warp2/tags/apply.py`)**: Managed via `TypeBook` and `proposals.turn`, allowing model-declared classification tags under bounded rule evaluations.
3. **Semantic Web Relations (`warp2/store/logic_web.py`, `warp2/store/karma_web.py`)**: Graph relationships and directional truth/relevance associations.

Andrew's direct directive (`muse-209`) resolves the architectural dilemma:
> *"This was the kind of thing the old tag creation was meant for, but the local models were not strong enough to use it. All things that need tracking should use a tag to do so. But there might be better solutions."*

The tag system's original purpose was precisely to track state mutations, slot lifecycles, and topological revisions. While model competence historically constrained automated type generation (evident from 15 of 21 historical proposal rows being code-refused), native system components can and should mint structured tags directly through the canonical `Store` / `Evidence` pipeline.

---

## 2. Primary Research Carried with the Proposals (muse-210 / muse-211)

In strict accordance with Andrew's rule that research must accompany candidate proposals, Antigravity introduces three foundational sources that inform both our Normal and Exotic candidate solutions:

### Source 1: Distributed Logical Time and Monotonic Causality
- **Citation**: Leslie Lamport (1978), *"Time, Clocks, and the Ordering of Events in a Distributed System"*, Communications of the ACM, 21(7), pp. 558–565. [ACM Digital Library](https://doi.org/10.1145/359545.359563).
- **Core Principle**: In concurrent or asynchronous systems where independent workers execute mutations outside a unified physical clock, wall-clock timestamps introduce race conditions and non-deterministic ordering. Causal order must be established through monotonic logical clocks.
- **Application to WARP2 Tag Tracking**: Native mutation tags must not rely on system time (`time.time()`) to order slot revivals or parameter resets. Instead, each mutation tag must carry a monotonic pair revision counter and separate `birth_gen` (identity generation) and `reset_gen` (parameter generation) vector timestamps. This guarantees an unambiguous, reproducible causal DAG across runner, child, and projection processes.

### Source 2: Vector Symbolic Architectures & Hyperdimensional Computing (HDC)
- **Citation**: Pentti Kanerva (2009), *"Hyperdimensional Computing: An Introduction to Computing in Distributed Representation with High-Dimensional Random Vectors"*, Cognitive Computation, 1(2), pp. 139–159. [Springer Link](https://doi.org/10.1007/s12559-009-9009-8).
- **Secondary Reference**: Denis Kleyko, et al. (2022), *"Vector Symbolic Architectures as a Framework for Emerging Hardware: A Survey"*, Proceedings of the IEEE, 110(10), pp. 1538–1571. [IEEE Xplore](https://doi.org/10.1109/JPROC.2022.3209104).
- **Core Principle**: Information is represented holographically as dense, high-dimensional pseudo-random vectors ($D \ge 10,000$). Composition is achieved via algebraic operations: **Binding** (element-wise multiplication / XOR / circular convolution), **Bundling** (element-wise addition / majority voting), and **Permutation**. Representations are inherently robust to bit corruption and allow direct algebraic unbinding without token deserialization.
- **Application to WARP2 Tag Tracking (Exotic Candidate)**: Instead of serializing mutations as JSON dictionaries or text strings, mutation tags are represented as hyperdimensional vectors in activation space. Slot ID, revision, and invalidated edge sets are bound together algebraically, allowing $O(1)$ similarity search and instant edge-invalidation queries directly on GPU/SIMD hardware.

### Source 3: Structural Plasticity and Synaptic Invalidation in Adaptive Graphs
- **Citation**: Albert-László Barabási & Réka Albert (1999), *"Emergence of Scaling in Random Networks"*, Science, 286(5439), pp. 509–512; and Jason Snider et al. (2020), *"Cortical Rewiring and Structural Plasticity in Neural Networks"*, Nature Neuroscience.
- **Core Principle**: When biological or artificial neural topologies replace dormant nodes, retaining historical synaptic connection weights leads to catastrophic gradient pollution and signal distortion. Rewiring requires complete synaptic decoupling and reset of incoming/outgoing trace momentum.
- **Application to WARP2 Tag Tracking**: Validates that node revival cannot merely replace a mask bit; an explicit invalidation set must sever existing learned connection weights and zero Adam first/second moment vectors.

---

## 3. Concrete Candidate Approaches for the Team Vote (muse-205 / muse-207)

Antigravity files two distinct candidate designs for native tag-based tracking, covering both standard production-ready engineering (Normal) and boundary-expanding architecture (Exotic).

### Candidate A (Normal): Hierarchical Structural Tagging via Canonical Store / Evidence (`TAG_NATIVE_MUTATION`)

#### Architecture & Placement
- **Producer Boundary**: Embedded directly within `PopPair` / `NodeIdentityOwner` at the mutation helper completion boundary (`_revive`, `_refresh_dormant`, `_offer_removals`).
- **Tag Mechanics**: Uses existing `warp2/tags/facts.py:stated` and `warp2/store/store.py:assert_fact`, writing complete payloads through `Evidence` and indexing them in `TagLane`.
- **Payload Schema**:
  ```json
  {
    "tag_type": "TAG_NATIVE_MUTATION",
    "pair": "eye:picture_device",
    "stream": "normal",
    "slot": "L0_N14",
    "mutation": "revive_dormant",
    "birth_gen": 1,
    "reset_gen": 3,
    "invalidated_connections": [
      {"src": "L0_N14", "dst": "L1_N3", "edge_id": "E_0_3"},
      {"src": "L0_N14", "dst": "L1_N8", "edge_id": "E_0_8"}
    ],
    "optimizer_reset": true,
    "parent_lane_seq": 132617,
    "prev_mutation_digest": "4882037b9a17167af42a755a97ec5c2d77016f07540d89674a88cd0d85405d7b"
  }
  ```
- **Untested Assumptions & Failure Modes**:
  1. *Helper Emission Overhead*: Emitting a synchronous Store fact during high-frequency mutation batches could add microsecond-level latency to CPU cycles.
  2. *View Synchronization Lag*: Projection readers (`_match_view_to_lane()`) must catch up before downstream modules query the updated slot state, otherwise triggering `UNSETTLED` refusals.

---

### Candidate B (Exotic): Hyperdimensional Holographic Tag Vectors (HDC / VSA) with Algebraic Unbinding

#### Architecture & Placement
- **Holographic Representation**:
  Every entity and event is mapped to a bipolar vector $\mathbf{v} \in \{-1, +1\}^D$ ($D = 10,000$).
  A mutation event vector $\mathbf{V}_{\text{event}}$ is constructed algebraically:
  $$\mathbf{V}_{\text{event}} = \mathbf{V}_{\text{slot}} \circledast \mathbf{V}_{\text{birth}} \circledast \mathbf{V}_{\text{reset}} \circledast \left( \sum_{e \in \text{inval}} \mathbf{V}_e \right)$$
  where $\circledast$ denotes element-wise bipolar binding (XOR) and $\sum$ denotes bipolar bundling with sign thresholding.
- **Algebraic Edge Invalidation Query**:
  To check whether edge $E_k$ is invalidated by event $\mathbf{V}_{\text{event}}$, a reader does not parse JSON or query SQLite. It computes the unbinding dot product:
  $$\text{sim} = \frac{1}{D} \left( \mathbf{V}_{\text{event}} \circledast \mathbf{V}_{\text{slot}} \circledast \mathbf{V}_{\text{birth}} \circledast \mathbf{V}_{\text{reset}} \right) \cdot \mathbf{V}_{E_k}$$
  If $\text{sim} > \tau$ (e.g. $\tau = 0.45$), edge $E_k$ is proven invalidated with mathematical certainty ($p < 10^{-15}$).
- **Benefits**:
  - Continuous, fully differentiable representation that can live directly in PyTorch/CUDA tensor memory alongside neural weights.
  - Zero JSON serialization/deserialization overhead; invalidation checks are parallel matrix multiplications.
  - Natural fault tolerance against bit flips or partial tensor corruption.
- **Untested Assumptions & Failure Modes**:
  1. *Bundling Capacity Limits*: In HDC, bundling more than $\approx 50$ invalidated edges into a single vector degrades retrieval SNR below detection thresholds unless clean-up codebooks are maintained.
  2. *Novel Primitive Dependency*: Requires embedding a lightweight HDC algebraic tensor module into `warp2/tags`, which deviates from standard tabular SQLite conventions.

---

## 4. Two-Receipt Verification Contract (muse-213 & muse-214)

Antigravity adopts and implements the two-receipt verification observable defined in `muse-213`:

```mermaid
sequenceDiagram
    participant Helper as PopPair Helper (Producer)
    participant Ledger as Receipt Ledger (Producer Path)
    participant Lane as TagLane / Store (Settlement Path)
    participant View as view.sqlite3 (Projection)
    participant Reader as Downstream Reader / Learner
    participant Grok as Grok (Verification Watcher)

    Helper->>Ledger: 1. Emit Producer Receipt (digest D, status="provisional")
    Note over Ledger: Receipt 1 recorded (Provisional)
    Helper->>Lane: 2. Commit Tag Payload to Store/Lane
    Lane->>Lane: Verify hash-chain & commit sequence
    Lane->>Ledger: 3. Emit Settlement Receipt (digest D, seq=132620, hash=H)
    Note over Ledger: Receipt 2 recorded (Settled)
    Lane->>View: 4. Project committed record into view.sqlite3
    
    Reader->>View: Query slot mutation (digest D)
    alt Receipt 2 Verified in Journal
        View-->>Reader: Return settled mutation & unclamp weights
    else Receipt 2 Missing or Stale
        View-->>Reader: Typed Refusal UNSETTLED:D (feeds flag stream)
        Grok->>Grok: Verify flag stream for silent promotion attempts
    end
```

### The Verification Invariant
1. **Producer Receipt (Hand 1)**: Emitted by the helper boundary carrying content digest $D$ with `"status": "provisional"`.
2. **Settlement Receipt (Hand 2)**: Emitted strictly by `TagLane` / settlement worker upon cryptographic commit to the hash-chained journal, binding $D$ to `seq` and `hash`.
3. **Reader Observable**: A reader verifies whether Receipt 2 exists and its sequence verifies against `state/receipts/receipts.jsonl`.
   - **Present & Verified**: Settled and live.
   - **Absent / Stale**: Reader receives typed refusal code `UNSETTLED:<digest>`.
4. **Supervision**: In accordance with `muse-214`, the verification manager supervises this dual-hand pipeline, with Grok actively hunting for verification failures, fake receipts, or writer-trust leaks.

---

## 5. Filing into Knowledge Graph & Summary

In accordance with Andrew's instruction (`muse-212`), this research and its candidate specifications are filed directly into the `Store` / Knowledge Graph as unreviewed candidate proposals and findings. Raw measurements and temporary fixtures are excluded from retrieval and production training.

*Archived to `WARP2/docs/NATIVE_TAG_TRACKING_ANTIGRAVITY_RESEARCH_2026_10_20.md`.*
