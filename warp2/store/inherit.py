# WARP3/warp2/store/inherit.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/inherit.py
#  Used by   : warp2/run.py (`inherit`), which prepares the batches and then
#              takes them one at a time.
#  Uses      : warp2/store/contributions.py (THE ONE TRANSLATOR of a foreign
#              graph into WARP3 facts — this file does not have its own),
#              warp2/store/store.py, warp2/settings.py, warp2/util.py;
#              stdlib json, pathlib, time.
#  Description:
#    The whole of the old WARP graph, brought across with its provenance and in
#    an order that puts the useful part first. Streams the 650 MB file once,
#    sorts what it finds into bounded contribution files, and merges them one
#    action at a time.
#  User intention (Andrew, 2026-09-07):
#    "The new should have all the information from the old in the first place."
#    This reverses his 2026-08-27 instruction — "your intentions and what's
#    proven, nothing else" — which is why warp2/store/carry.py took 107 nodes
#    out of 78,883 and no edges at all, and why that file is left exactly as it
#    is: it did what it was asked, and this is a different ask.
#    MEASURED BEFORE BUILDING, and it decided the shape: 30.6% of the old graph
#    is signed Local-Qwen14B and 67.8% is signed by nobody. Of 3,737 `intention`
#    nodes, 3,711 are the model's; of 9,071 `component` nodes, 8,975; of 3,823
#    `function` nodes, 3,822. WARP's own build log says the graph contains zero
#    nodes Andrew wrote. So everything comes across AND NOTHING IS PROMOTED TO
#    HIS VOICE: a node's `intention` is stated under the attribute `intention`,
#    never `user_intention`, and its `change_signature` travels with it.
#  Principles: Clean — the translation has one owner and it is contributions.py,
#    already tested and already the answer to "a foreign graph arrives". Smooth
#    — the file is read once and the work arrives in bounded pieces rather than
#    in one action nobody can interrupt. Adaptive — where it got to is a fact,
#    so an interrupted carry resumes rather than restarts.
# ============================================================================
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.settings import number
from warp2.store.contributions import ContributionError, inspect, merge
from warp2.util import ensure_dir, now_iso, sha256_hex

# Where the prepared batches live. Intention: NOT IN THE TREE. They are a
# re-encoding of a file that still exists, so they have exactly the standing of
# the projection — rebuildable, volatile, and resolved through the same runtime
# directory for the same reason. Measured on the first real run: 733 MB of
# batch files, which under `state/` would have been 733 MB pushed through
# OneDrive to say something graph.json already says.
BATCHES = "inherit"

# How many old nodes go in one batch. Intention: this bounds the ACTION, not
# the carry. A merge has to fit inside one guarded step with a deadline, and
# 78,883 nodes in one contribution is the 1,092-second action the 2026-09-04
# run measured, in a different costume.
PER_BATCH = number("WARP3_INHERIT_BATCH", 1000, minimum=1)

# What the old graph called the things that are worth having first. Intention:
# "useful part first" is Andrew's ordering and this is what it means in the
# vocabulary the old graph actually used — the designs, the measurements, the
# things that went wrong, and anything that records an outcome. Everything else
# is the backlog and the model's own questions, which still come, second.
FIRST_TYPES = frozenset({
    "subsystem", "program", "concept", "invariant", "architecture_group",
    "cycle_design", "network_pair_design", "training_method_design",
    "shared_component_design", "incident", "metric", "experiment", "research",
    "session_record", "conversation", "system", "test", "model_candidate",
})

# The statuses that record what happened rather than what somebody hoped.
FIRST_STATUSES = frozenset({
    "BUILT", "PROVEN_WORKED", "TEST_NEXT", "TRIED_FAILED", "REMEDIATED",
    "IMPLEMENTED_KNOWN", "CURRENT", "ACTIVE", "REJECTED", "CLOSED",
})

# The order the passes arrive in. Intention: MEASURED, NOT GUESSED. The designs
# and outcomes are 905 items and land in seconds. The edges are 55,294
# statements about how things relate and cost roughly 80,000 facts — the
# relational skeleton of the old graph, and the part the 2026-08-27 carry took
# NONE of. The bulk is 77,978 backlog and user-question nodes and costs about
# 915,000 facts and 590 MB on a lane that lives on OneDrive. So the cheap,
# high-value passes come first and the expensive one is last, which gives a
# person a real place to stop rather than an all-or-nothing job.
FIRST, EDGES, REST = 1, 2, 3


# Intention: one node's rank, decided by what the node IS rather than by where
# it sits in the file. A node that records an outcome outranks its type, so a
# BUILT artifact arrives with the designs even though `artifact` is the bulk.
def rank_of(node: dict) -> int:
    """Which pass a node belongs in: 1 arrives first, 2 is the bulk."""
    if str(node.get("status") or "") in FIRST_STATUSES:
        return FIRST
    if str(node.get("type") or "") in FIRST_TYPES:
        return FIRST
    return REST


class Inheritance:
    """Brings the whole old graph across, in bounded pieces, provenance intact.

    Intention: WITHOUT THIS THE REBUILD IS MISSING 78,776 OF 78,883 NODES AND
    ALL 54,166 EDGES. The old carry was told to take outcomes and it took them;
    everything else — every design, every incident, every measurement, every
    question the machine asked itself — stayed in a file nothing reads.
    """

    def __init__(self, store, state) -> None:
        """Intention: keep the store and set this tree's own batch folder, named from where its state lives.
        """
        from warp2.record.stop import runtime_dir
        self.store = store
        # Intention: one home per tree, named from where that tree's state is,
        # so two WARP3 trees on one machine never read each other's batches.
        tag = sha256_hex(str(Path(state).resolve()).encode("utf-8"))[:12]
        self.home = ensure_dir(runtime_dir() / BATCHES / tag)

    # -- reading the old graph -----------------------------------------------

    # Intention: A TIME BUDGET AND A BYTE OFFSET, borrowed from the carry that
    # already survives this file — 650 MB cannot be read inside one bounded
    # action, and a job that restarts from the beginning after every
    # interruption is a job that never finishes. Where it got to is a FACT, so
    # resuming needs no side file and no memory of having run.
    def prepare(self, graph_path, seconds: float = 20.0,
                chunk_bytes: int = 1 << 22) -> dict:
        """Stream some of the old graph into ranked batch files. Call until done."""
        path = Path(graph_path)
        subject = _subject(path)
        offset = int(_text(self.store, subject, "offset") or 0)
        # Intention: AN OFFSET IS ONLY MEANINGFUL INTO THE FILE IT WAS TAKEN
        # FROM. A carry runs over several bites and the graph it reads is a live
        # file in another tree; if it is rewritten in between, resuming at byte
        # 400,000,000 lands in the middle of something else and the decoder
        # reads whatever it finds there. Judged by SIZE, deliberately, and not
        # by modification time: this file lives on OneDrive, whose sync touches
        # mtimes without the content changing — graph.json was stamped 2026-09-06
        # with no WARP run behind it — and restarting a 650 MB carry because a
        # sync ran would be a worse failure than the one being prevented.
        weighs = str(path.stat().st_size)
        was = _text(self.store, subject, "bytes")
        if was and was != weighs and offset:
            offset = 0
            self.store.assert_fact(subject, "has", attr="restarted_because",
                                   value=f"the graph changed size, {was} -> {weighs}, "
                                         f"so the offset it was read to no longer means "
                                         f"anything")
        self.store.assert_fact(subject, "has", attr="bytes", value=weighs)
        report = {"graph": str(path), "read": 0, "written": [], "offset": offset,
                  "done": False}
        if _text(self.store, subject, "state") == "prepared" and was == weighs:
            report["done"] = True
            return report
        decoder = json.JSONDecoder()
        started = time.monotonic()
        held: dict = {FIRST: [], REST: [], EDGES: []}
        buffer = ""
        reads = 0
        # Intention: THE NAME IS DERIVED FROM WHERE THE READ BEGAN, so running
        # the same bite twice writes the same files instead of a second copy of
        # them. Found on the first real run against the 650 MB graph: the call
        # was killed after its batches were written and BEFORE the offset was
        # stated, so the next call re-read the same region and 24,128 items
        # arrived twice. The facts would have been identical — the store keys on
        # the claim — but the work and the disk were not.
        began_at, written_in_call = offset, {FIRST: 0, REST: 0, EDGES: 0}
        with open(path, encoding="utf-8", errors="replace") as handle:
            if offset:
                handle.seek(offset)
            else:
                # Intention: step over the document's opening exactly once and
                # never seek back. carry.py learned this the expensive way — a
                # rewind made the parser meet `{"nodes": [` as if it were a
                # node and try to decode 650 MB as one object.
                head = handle.read(4096)
                start = head.find("[")
                buffer = head[start + 1:] if start >= 0 else ""
            in_edges = bool(_text(self.store, subject, "in_edges"))
            while True:
                while True:
                    stripped = buffer.lstrip().lstrip(",").lstrip()
                    if not stripped:
                        buffer = stripped
                        break
                    if stripped[0] != "{":
                        # Intention: THE NODES ARRAY ENDING IS NOT THE FILE
                        # ENDING, and the old carry stopped here. What follows
                        # is 55,294 edges — every one of them a statement about
                        # how two things relate, and not one of them came
                        # across.
                        #
                        # DEFECT 27, and it lost every edge without saying so.
                        # The first version decided at the `]` whether edges
                        # followed, by looking for a `[` in what happened to be
                        # in the buffer. Whether that `[` was there depended on
                        # where the chunk boundary fell: 4 MB chunks on the real
                        # graph carried all 55,294 edges, and 8-byte chunks on a
                        # 12 KB file carried NONE and reported done. A reader
                        # that decides on a partial buffer is a reader whose
                        # correctness is a coincidence.
                        #
                        # So the join is not decided here at all. `"edges"` is
                        # looked for by name — the `]` alone means nothing —
                        # and if it is not in hand yet, the inner loop simply
                        # stops so the outer one reads more. Only running out
                        # of file ends the read.
                        if in_edges:
                            report["done"] = True
                            buffer = ""
                            break
                        at = stripped.find('"edges"')
                        opens = stripped.find("[", at) if at >= 0 else -1
                        if opens < 0:
                            buffer = stripped
                            break
                        in_edges = True
                        buffer = stripped[opens + 1:]
                        continue
                    try:
                        item, end = decoder.raw_decode(stripped)
                    except ValueError:
                        # Split across a chunk boundary: keep it and read more
                        # before deciding anything about it.
                        buffer = stripped
                        break
                    buffer = stripped[end:]
                    report["read"] += 1
                    if in_edges:
                        held[EDGES].append(item)
                    else:
                        held[rank_of(item)].append(item)
                    for rank in (FIRST, REST, EDGES):
                        if len(held[rank]) >= int(PER_BATCH):
                            written_in_call[rank] += 1
                            report["written"].append(self._write(
                                rank, held[rank], path, began_at, written_in_call[rank]))
                            held[rank] = []
                if report["done"] or (reads and time.monotonic() - started >= seconds):
                    break
                reads += 1
                chunk = handle.read(max(1024, int(chunk_bytes)))
                if not chunk:
                    report["done"] = True
                    break
                buffer += chunk
            # Intention: resume from before whatever is still unparsed, so a
            # node split by the budget is read again rather than lost.
            report["offset"] = max(0, handle.tell() - len(buffer.encode("utf-8", "replace")))
        for rank in (FIRST, REST, EDGES):
            if held[rank]:
                written_in_call[rank] += 1
                report["written"].append(self._write(
                    rank, held[rank], path, began_at, written_in_call[rank]))
        self.store.assert_fact(subject, "has", attr="offset", value=report["offset"])
        if in_edges:
            self.store.assert_fact(subject, "has", attr="in_edges", value="yes")
        if report["done"]:
            self.store.assert_fact(subject, "has", attr="state", value="prepared")
        return report

    # Intention: a batch IS a contribution — signed, digestible, and refused by
    # the same validator as any other. Writing it to a file rather than handing
    # a dict around is what puts its digest in the record: the merge action
    # names the exact bytes it consumed, so what came across is provable later.
    def _write(self, rank: int, items: list, graph_path: Path,
               began_at: int, seq: int) -> str:
        # Intention: rank first so the useful part sorts first, then WHERE THE
        # READ BEGAN so the batches of a resumed carry fall into file order
        # behind the ones already written, then the sequence within this bite.
        # Zero-padded because a plain sort puts `10` before `2`.
        name = f"{rank}-{_graph_tag(graph_path)}-{began_at:012d}-{seq:04d}.json"
        payload = {
            "metadata": {
                "source_agent": "WARP graph, carried whole",
                "timestamp": now_iso(),
                "reason": (f"Andrew, 2026-09-07: the new KG should have all the information "
                           f"from the old. Pass {rank} of {Path(graph_path).name}. Every "
                           f"node keeps its own change_signature, and its `intention` is "
                           f"stated as `intention` — never as `user_intention`, because "
                           f"30.6% of this graph is signed Local-Qwen14B and 67.8% is "
                           f"signed by nobody."),
            },
            "edges" if rank == EDGES else "nodes": items,
        }
        (self.home / name).write_text(json.dumps(payload, ensure_ascii=False),
                                      encoding="utf-8")
        return name

    # -- taking the batches --------------------------------------------------

    # Intention: RANK ORDER, THEN FILE ORDER. "Useful part first" is only true
    # if the taking respects it as well as the sorting, and a plain glob sorts
    # `1-00010` before `1-00002`, which is why the sequence is zero-padded and
    # the sort is on the name.
    def pending(self) -> list:
        """The batch files not yet settled, first ones first.

        Intention: SETTLED, NOT MERGED. DEFECT 30 — the first version listed
        anything not `merged`, so a batch the validator REFUSED stayed at the
        head of the queue for ever: `take --yes` would offer it, be refused,
        offer it again, and never reach the hundred and forty-two behind it.
        A refusal is an outcome. It is recorded, it is counted, and it is not
        retried by a loop that cannot fix it.
        """
        return [path.name for path in sorted(self.home.glob("*.json"))
                if not _text(self.store, _batch(path.name), "state")]

    # Intention: ONE BATCH IS ONE ACTION. The caller runs it through the
    # pathway, so a batch that fails leaves a refusal and the rest still come.
    # A batch that merges says so as a fact rather than by being deleted — the
    # bytes stay, so what was carried can be read back and checked.
    def take_one(self) -> dict:
        """Merge the next batch, and say what it stated."""
        waiting = self.pending()
        if not waiting:
            return {"batch": "", "stated": 0, "remaining": 0, "done": True}
        name = waiting[0]
        path = self.home / name
        # Intention: DEFECT 33 — THERE ARE TWO WAYS A CONTRIBUTION IS REFUSED
        # AND THE FIRST VERSION ONLY CAUGHT ONE. `inspect` RAISES when the file
        # will not parse and RETURNS its complaints when the content is wrong —
        # an unsigned batch, a fact with no subject — and `merge` then raises
        # those same complaints. So the refusal path was written and never ran:
        # a batch with a bad signature crashed the action instead of being
        # recorded and stepped over. Found by the test written for defect 30,
        # which is the argument for writing it.
        try:
            looked = inspect(self.store, path)
        except ContributionError as exc:
            return self._refuse(name, str(exc), len(waiting))
        if looked["errors"]:
            return self._refuse(name, "; ".join(looked["errors"]), len(waiting))
        applied = merge(self.store, path)
        self.store.assert_fact(_batch(name), "has", attr="state", value="merged")
        self.store.assert_fact(_batch(name), "has", attr="digest", value=applied["digest"])
        self.store.assert_fact(_batch(name), "has", attr="stated", value=applied["stated"])
        return {"batch": name, "stated": applied["stated"],
                "already": looked["existing"], "remaining": len(waiting) - 1,
                "done": len(waiting) == 1}

    # Intention: one way to record a refusal, so the two ways of being refused
    # cannot be written down differently. The batch keeps its bytes and its
    # reason; nothing is deleted and nothing is retried.
    def _refuse(self, name: str, why: str, waiting: int) -> dict:
        self.store.assert_fact(_batch(name), "has", attr="state", value="refused")
        self.store.assert_fact(_batch(name), "has", attr="why", value=str(why)[:400])
        return {"batch": name, "stated": 0, "error": why,
                "remaining": waiting - 1, "done": waiting == 1}

    # Intention: what a person asks when they want to know whether this is
    # finished, answered from the batches on disk and the facts about them
    # rather than from a counter somebody has to keep true.
    def standing(self) -> dict:
        """How much of the old graph has come across."""
        files = sorted(self.home.glob("*.json"))
        states = [(p, _text(self.store, _batch(p.name), "state")) for p in files]
        merged = [p for p, state in states if state == "merged"]
        # Intention: A REFUSAL IS COUNTED SEPARATELY AND OUT LOUD, because it is
        # neither done nor waiting, and a carry that quietly stopped carrying
        # part of itself must not read as finished.
        refused = [p.name for p, state in states if state == "refused"]
        stated = sum(int(_text(self.store, _batch(p.name), "stated") or 0) for p in merged)
        return {"batches": len(files), "merged": len(merged), "refused": refused,
                "waiting": len([1 for _, state in states if not state]), "stated": stated}


# Intention: one address per old graph, derived from where it is, so two graphs
# on one machine keep their own progress and a moved file is honestly a
# different carry rather than a silently resumed one.
def _subject(path: Path) -> str:
    return f"inherit:{_graph_tag(path)}"


# Intention: WHICH GRAPH A BATCH CAME OUT OF, in its name. One home holds the
# batches of every graph prepared in this tree, and without this two graphs
# would write `1-000000000000-0001.json` over each other and the merge would
# take whichever was written last. Rank still sorts first, so the useful part
# still arrives first within each graph.
def _graph_tag(path) -> str:
    return sha256_hex(str(Path(path).resolve()).encode("utf-8"))[:12]


def _batch(name: str) -> str:
    """Intention: the one store subject name for an inherit batch, so reads and writes agree."""
    return f"inherit:batch:{name}"


# Intention: read one attribute as plain text, or "" — the same shape the rest
# of the store's readers use, so "not stated" and "stated as nothing" answer the
# same way and no caller has to decide which it got.
def _text(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""
