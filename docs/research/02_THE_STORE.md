# Research survey — piece 2: the store

**Path:** `WARP2/docs/research/02_THE_STORE.md`

**Header**
- *Used by:* the build of `warp2/store/`; the `WARP2/docs/BUILD_LOG.md` entry for piece 2.
- *Uses:* `WARP2/docs/AUDIT_2026_08_27.md` (the measured defects), `WARP2/docs/research/01_THE_RECORD.md` (the lanes this store sits on), the current `WARP/warp/kg/` implementation, and the sources at the end.
- *Description:* What the current research says about how an agent should hold what it knows — memory architectures, graph versus vector retrieval, temporal validity, consolidation and forgetting, provenance vocabularies, and the storage engineering underneath — measured against WARP's 680 MB graph, 399,128 tags and 105 GB of state.
- *User intention:* Andrew, 2026-08-27 — **everything is open**. The dehydrated-tag / named-web design is judged on its measured cost like anything else, and may be replaced. This is the deepest defect in the audit, so it gets the fullest survey.

---

## 0. What the store has to fix

Three numbers set the brief.

**~1.7 KB per fact.** 399,128 tags over ~56,150 nodes in 680,649,989 bytes. The content is not the cost — the boilerplate is: a token list on 315,980 tags, a `descends_from` link on 377,115, and one identical sentence repeated 67,947 times.

**105 GB of state**, inside a synced folder, of which the ledger meant to *prevent* bloat is 2.1 GB with a 233 MB index beside it.

**Nothing to show for it.** 30,446 LISTED, 20,172 NEEDS_BUILD, 185 BUILT. The store is enormous and the system it feeds cannot act on it. That is the actual failure: not size, but size without leverage.

---

## 1. Where the field is, 2026

### 1.1 Memory is now its own engineering discipline, and the shape is settled

The 2026 survey of memory for autonomous agents organises the field on three axes — temporal scope (working / episodic / semantic / procedural), substrate (context-resident text, vector-indexed, structured database, executable skill repository), and control policy (heuristic, prompted, learned) — around one loop: **write → consolidate → retrieve → forget**.

Findings that bear directly on WARP:

- **"Long context is not memory."** Purpose-built retrieval beats brute-force context windows.
- **LoCoMo / MemoryArena:** systems scoring near-perfect on passive recall **drop to 40–60% when memory must actually drive decisions across interdependent tasks.** Holding the fact and acting on it are different capabilities, and WARP is a demonstration: 30,446 facts held, 185 acted on.
- **The write path is where quality is won**: filtering, canonicalising, deduplicating, priority scoring, and metadata tagging *before* storage. Raw history degrades retrieval.
- **Consolidation is unsolved** and current systems "oscillate between hoarding everything and aggressive compression that loses rare but critical details." WARP is at the hoarding end.
- **Forgetting barely exists** in practice — crude time expiry or storage-limit eviction.
- Recommended starting architecture is deliberately modest: working memory plus one external store; graduate to learned multi-tier control only when data justifies the burden.
- Two open problems are exactly WARP2's situation: **principled consolidation**, and **causally grounded retrieval — traversing causal links rather than semantic similarity, for debugging and root-cause analysis**. Piece 1's `slice.backward` is already a small instance of the second.
- And a line worth pinning above the desk: *memory operation logging, replay tools and regression suites are "standard in databases but nearly absent in agent practice."*

### 1.2 Graphs win where WARP actually asks questions — and only there

The systematic comparisons are consistent:

| Question type | Graph | Vector |
|---|---|---|
| Multi-hop | **87.8% Recall@5** | 73.4% |
| Cross-document | **+28–31 points** | — |
| Complex reasoning | **53.4** | 42.9 |
| Contextual summarisation | **64.4** | 51.3 |
| Simple fact lookup | 60.1 | **60.9** (tie) |
| Single-hop F1 | 63.0 | **64.8** |

The recommendation everywhere is the same: **route by question type, or fuse both — hybrid beats either alone.** Cost matters: full graph extraction ran ~$48 per moderate corpus, and LazyGraphRAG cut that to *roughly 0.1%* by deferring extraction to query time. Graph summaries used **up to 97% fewer tokens** than raw source.

WARP's real questions — *what still needs building, what depends on this, what did this attempt consume, what has been tried and failed* — are structural and multi-hop. That is the graph's home ground, and it is also plain relational querying. It is not an embedding problem.

### 1.3 For a code agent, structure beats embeddings, measured

The most directly relevant result of the year. A structural codebase index inside a coding agent — **three parallel indexes: chunk embeddings, BM25 lexical over identifiers, and a call graph from tree-sitter ASTs**, built once and updated incrementally by **Merkle-tree diffs over the working copy** — against the same harness without it:

| | Without | With |
|---|---|---|
| File localisation, top-5 | 44.3% | **84.5%** |
| Task resolution | 41.9% | **50.4%** (p=0.003) |
| Cost per solved | $2.84 | **$2.30** |
| Agent turns | 36.2 | **28.3** |
| Tokens | 11.1k | **10.1k** |

Supporting practice: AST-aware chunking improves retrieval precision ~40% over naive character chunking; the classic failures are stale indexes after refactors, chunks that split functions mid-body, and dependency blindness across module boundaries.

### 1.4 Temporal validity, not mutation

Temporal knowledge graphs (Graphiti/Zep and the wider literature) hold facts with validity intervals and handle contradiction by **invalidating** a fact rather than overwriting it: what was believed, when it was believed, and when it stopped being true. The alternative — updating in place — destroys the ability to ask why a decision was made with the information available at the time, which is the question a build log exists to answer.

### 1.5 Governance: evolving memory rots in named ways

The SSGM framework catalogues the failure modes of a memory that keeps changing: **semantic drift** (iterative summarisation quietly loses nuance and hardens mild statements into strong ones), **procedural drift** (bad workflows reinforced), **goal drift**, **memory hallucination** (fabrications stored as fact), **temporal obsolescence**, **index bloat**, and **memory poisoning**. Its four mechanisms:

1. **Pre-consolidation validation** — a truth-maintenance check against protected core facts; contradictions are rejected at the door.
2. **Temporal grounding** — decay that downweights stale entries, with provenance on every fact.
3. **Access-scoped retrieval.**
4. **Reversible reconciliation — dual-track storage: an immutable episodic log plus a mutable semantic view**, so drift can be corrected by rebuilding from the log.

(It is a framework paper, not an empirical one — the mechanisms are principled, not measured.)

### 1.6 Provenance has a settled vocabulary, and it answers WARP's oldest open question

The 2026 survey on evidence tracing and execution provenance defines seven relation types linking evidence, actions and claims: **support, derive, depend-on, contradict, invalidate, trigger, update** — distinguishing *evidence units* (what justified a belief) from *execution units* (what actually ran).

WARP has carried an open item since 2026-07-12: *"exact action-vs-logic web membership `(confirm)`"* — a hand-drawn split of forty-odd relation names into named webs, never settled. The literature settles it: seven relations with defined meanings, and a web is then just a query over relation type rather than a separate structure to maintain.

### 1.7 The storage engineering: SQLite is the boring, correct answer

`sqlite3` is in the Python standard library, so it keeps the stdlib-only floor piece 1 was built on. FTS5 gives lexical search; `sqlite-vec` adds vectors *if and when* they are wanted; reciprocal-rank fusion combines them. The scrydb work makes the whole case in its title — *"SQLite is Enough"* — for lexical, semantic and hybrid retrieval in one embedded file.

Against WARP's current arrangement — one 680 MB JSON document loaded whole, which has already produced a `MemoryError` at 177 MB, an 89 MB parse that froze a GUI, and a wipe that reduced the graph to three nodes — the case does not need arguing.

---

## 2. Measured against what WARP has

| Finding | WARP today | Verdict |
|---|---|---|
| Dual-track: immutable log + rebuildable view | `graph.json` is BOTH the log and the working view; the ledger is a third, separate 2.1 GB thing | **Rebuild.** This is the root of the bloat and of the wipe risk. |
| Facts small, content addressed once | ~1.7 KB per tag, boilerplate repeated 67,947 times | **Rebuild.** |
| Structural index for a code agent (AST + lexical + call graph) | Structure is implied by node types and edges; no AST index, no incremental Merkle diff | **Build — the best-measured win available (44.3% → 84.5% localisation).** |
| Hybrid routing by question type | One attention mechanism (spreading activation over `connection` tags) for every question | **Rebuild as routing.** |
| Temporal validity + invalidation | Status fields mutated in place; 30,446 LISTED with no notion of "no longer true" | **Build.** |
| Provenance relation vocabulary | ~40 relation names split by hand into webs, membership unresolved for 13 months | **Adopt the seven-relation vocabulary; webs become queries.** |
| Pre-write validation | Shrink guard (refuses <25% shrink) and schema validation | **Carry — genuinely good — and extend to contradiction.** |
| Exact, reversible preservation | Dehydration proven byte-identical | **Carry — into piece 1's evidence lane, which already does exactly this.** |
| Consolidation / forgetting | Dehydrate-on-close exists; 11 nodes ARCHIVED out of 56,150 | **Build. Effectively absent.** |
| Embeddings | None | **Defer, deliberately** — the questions WARP asks are structural, and single-hop lookup is where vectors tie anyway. |

---

## 3. The proposal for `warp2/store/`

**The store is a projection, not the original.** Facts are written to the append-only lanes of piece 1 and *projected* into a queryable SQLite view. If the view is ever corrupted, bloated or wrong, it is **dropped and rebuilt from the record**. That single decision dissolves three of WARP's incidents at once: a wipe becomes recoverable by construction, canonical-versus-archive stops being a distinction anyone has to maintain, and "never delete" is guaranteed by the ledger rather than by everything being kept live.

**A fact is a row, not a document.** `(subject, relation, object, value, valid_from, valid_to, confidence, source_entry, stamp)`. Anything larger than a fact is a digest into the evidence lane. The per-fact cost becomes a measured budget with a test, in the way the 4 KB value cap already is.

**Seven relations, from the literature.** `supports`, `derives`, `depends_on`, `contradicts`, `invalidates`, `triggers`, `updates` — plus the structural pair a code agent cannot do without, `contains` and `defines`. A "web" becomes `WHERE relation IN (...)`, not a structure to build and keep consistent.

**Nothing is overwritten.** A contradicting fact invalidates its predecessor with a timestamp and a reason; both stay readable. Status stops being a mutable field and becomes the latest valid fact about a thing.

**A structural index of the code, because that is the job.** Symbols, definitions, call edges and imports from the AST, updated incrementally by content digest per file. This is the single best-measured improvement available to a code-building agent, and WARP has never had it.

**Retrieval routes by question.** Exact lookup → index; structural or multi-hop → recursive query over relations; text → FTS5. Embeddings are left out until a question appears that the other three answer badly, at which point `sqlite-vec` slots into the same fusion.

**Forgetting is designed in from the first line, not added at 105 GB.** Every fact carries validity and provenance; superseded facts are compacted out of the view (never out of the record); the store reports its own bytes-per-fact so the budget is watched rather than discovered.

---

## 4. Sources

- [Memory for Autonomous LLM Agents: Mechanisms, Evaluation, and Emerging Frontiers (2026)](https://arxiv.org/html/2603.07670v1)
- [Governing Evolving Memory in LLM Agents: the SSGM framework (2026)](https://arxiv.org/html/2603.11768v1)
- [Code Isn't Memory: A Structural Codebase Index Inside a Coding Agent (2026)](https://arxiv.org/pdf/2606.22417)
- [From Agent Traces to Trust: Evidence Tracing and Execution Provenance in LLM Agents (2026)](https://arxiv.org/html/2606.04990v1)
- [Stop graphing everything: when GraphRAG actually beats vector RAG — VentureBeat](https://venturebeat.com/orchestration/stop-graphing-everything-when-graphrag-actually-beats-vector-rag)
- [RAG vs GraphRAG: A Systematic Evaluation and Key Insights](https://arxiv.org/html/2502.11371v3)
- [State of AI Agent Memory 2026 — Mem0](https://mem0.ai/blog/state-of-ai-agent-memory-2026)
- [Graphiti: knowledge graph memory for an agentic world — Neo4j](https://neo4j.com/blog/developer/graphiti-knowledge-graph-memory/)
- [SQLite is Enough: Lexical, Semantic, and Hybrid Search with scrydb (2026)](https://arxiv.org/abs/2608.24060)
- [Hybrid full-text search and vector search with SQLite — Alex Garcia](https://alexgarcia.xyz/blog/2024/sqlite-vec-hybrid-search/index.html)
- [Large-Repo Coding Agent Memory Bottleneck (2026) — Supermemory](https://supermemory.ai/blog/memory-bottleneck-large-repo-coding-agents/)
