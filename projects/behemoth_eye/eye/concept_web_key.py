# WARP3/projects/behemoth_eye/eye/concept_web_key.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concept_web_key.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._write_all: the
#              concept web is made only when its key moved);
#              eye/tests/test_the_concept_web_is_not_made_when_nothing_moved.py.
#  Uses      : eye/concept_web_parts.py (WebParts), eye/key_receipt.py (the
#              earned gap, the receipts), warp2/record/kept_file.py
#              (read_kept, write_kept), eye/relations/pair_table.py (PairTable - a table held as its pairs is
#              fingerprinted as held), stdlib hashlib, json, sys, pathlib; numpy.
#  Description:
#    THE CONCEPT WEB'S KEY: one fingerprint of everything the saved
#    concept_web.json is made from - the code that makes it, the side and
#    least weight, every node (kind, definition, defined_by, holds, pattern,
#    signature, group, tasks with their uses and proven), every group, the
#    two counts read from the book (sets, mean gap), and for each book the
#    names, each reading table and the load order with its index. When the
#    key is the one last written and the file on disk is the one written
#    then (same size, same time), the web is not made again.
#    Measured 2026-11-23 (state/models/eye/save_phases.jsonl): the web took
#    80-90 s of every save, while concept_web.json (495 MB) last changed at
#    17:04 UTC and was found the same at the 17:18 and 18:49 saves - made
#    whole only to learn nothing moved.
#    Codex 578 / Muse 2251-2252: a key on the edges alone is wrong - a node,
#    group or task change moves the file with every edge the same. This key
#    takes every input the writer reads, and the writer's own source, so it
#    never skips a web that would come out different. It may make the web
#    again when the bytes would come out the same (a reading moved below
#    the 4th place); that only costs the old time.
#    BUILD_LOG 2213 (Grok 735 via Muse 2255): a standing cross-check - after
#    CHECK_EVERY - 1 saves left alone on the same key, the next one makes the
#    web in full anyway. If that full make writes different bytes while the
#    key was the same, the key missed an input: it is said and kept, one line
#    each, in concept_web.json.key_misses.jsonl beside the file.
#    BUILD_LOG 2215 (Codex 580 / Muse 2262): the gap is no longer the set
#    CHECK_EVERY but earned (eye/key_receipt.py: 1 save, doubled by each
#    clean check in a row, back to 1 after a miss), and decide() names what
#    a save does and why, for the receipt in save_keys.jsonl.
#    BUILD_LOG 2222 (Grok 743 via Muse 2286: counts do not bind which inputs
#    entered the key): each labelled input also has its own digest, kept in
#    the key record; a save's receipt names the inputs whose digest moved
#    since the last kept key ("inputs_moved"), so "why did the key move" is
#    read, not inferred.
#    BUILD_LOG 2228 (Grok 747 via Muse 2299: input-move is not output-move):
#    a save that makes the web keeps its edge-set digest (eye/edge_set_digest.py)
#    with the key, and its receipt line carries "edge_set": before, after and
#    whether it moved.
#    BUILD_LOG 2444 (Claude, 2026-11-30): measured in save_phases.jsonl, a
#    moved key made the 720 MB web again in ~150 s on every train_eye save,
#    even 8-17 min after the last make, and no code reads the file back (the
#    live web is WarpEye.concept_web). A moved key now waits out the web's
#    own earned gap - its last measured make time times (1 - share) / share
#    (eye/save_pace.py save_share), kept in the key record so it holds across
#    processes - then the next save makes it. The file on disk stays the one
#    written with the kept key, so the record never claims a web it lacks.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time." (BUILD_LOG 1574)
#    Keep everything: the file is kept whole; only the work of making it
#    again unchanged is left out.
# ============================================================================
"""The concept web's key: made again only when something it is made from moved."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

# Intention: the files whose code decides the web's bytes; a change to any of them makes the web again.
_MAKERS = ("concept_web_parts.py", "relations/web_edges.py", "piece_json.py", "concept_web_key.py",
           "concept_web_arrays.py",  # Intention (BUILD_LOG 2863): the arrays form decides the web's files too
           "relations/pair_rows.py")  # Intention (BUILD_LOG 2931): which twos are drawn is decided there
# Intention: the reading tables each_edge_of reads.
_KINDS = ("value", "synonym", "opposite", "broader", "shared", "stands")
from .relations.pair_table import PairTable
from .key_receipt import KeyReceipts, check_due, clean_after, gap


def _raw(x) -> np.ndarray:
    """Intention: a table's own numbers as they are held, without changing them."""
    if hasattr(x, "detach"):
        x = x.detach().cpu().contiguous()
        try:
            return x.numpy()
        except TypeError:
            # Intention: a kind numpy has no type for (bfloat16) is widened; the same numbers give the same bytes.
            return x.float().numpy()
    return np.ascontiguousarray(np.asarray(x))


def table_bytes(x) -> tuple:
    """Intention (BUILD_LOG 2931): a table as (its kind and shape as text, its bytes) for a fingerprint. A table
    held as its pairs (relations/pair_table.py) gives its pairs and their numbers as held - never the full table
    made only to be fingerprinted (six of them, each as wide as every name squared, were the first thing a full
    save made). A table held in full gives what it always gave."""
    if isinstance(x, PairTable):
        return x.raw()
    a = _raw(x)
    return f"{a.dtype.str}{a.shape}", a.tobytes()


class WebKey:
    """One fingerprint of every input of one concept web."""

    def __init__(self, parts) -> None:
        """Intention: the web's parts (WebParts) whose inputs are taken."""
        self.parts = parts
        self.taking = hashlib.sha256()
        # Intention (BUILD_LOG 2222, Grok 743): each labelled input's own digest, so a moved key names what moved.
        self.inputs: dict = {}

    def _put(self, label: str, data: bytes) -> None:
        """Intention: one input, labelled and its length given, so two inputs never run together."""
        self.taking.update(f"{label}:{len(data)}:".encode("utf-8"))
        self.taking.update(data)
        self.inputs[label] = hashlib.sha256(data).hexdigest()

    def _put_json(self, label: str, value) -> None:
        """Intention: a small input (nodes, groups, counts) as its text, in the order it is written."""
        self._put(label, json.dumps(value, ensure_ascii=False, default=repr).encode("utf-8"))

    def _put_array(self, label: str, x) -> None:
        """Intention: a table as its kind, shape and bytes."""
        said, data = table_bytes(x)
        self._put(label + ".shape", said.encode("utf-8"))
        self._put(label, data)

    def _put_makers(self) -> None:
        """Intention: the code that makes the web; a missing file still counts, as missing."""
        here = Path(__file__).resolve().parent
        for name in _MAKERS:
            try:
                self._put("code:" + name, (here / name).read_bytes())
            except OSError:
                self._put("code:" + name, b"missing")

    def _put_book(self, label: str, book) -> None:
        """Intention: one relation book's names, readings and load order - all each_edge_of reads."""
        names = list(book.train.names)
        self._put_json(label + ".names", names)
        if not names:
            return
        table = book.table()
        for kind in _KINDS:
            self._put_array(f"{label}.{kind}", table[kind])
        self._put_array(label + ".order", book.order.of())
        self._put_json(label + ".order_index", sorted((str(k), int(v)) for k, v in book.order.index.items()))

    def digest(self) -> str:
        """The key: everything the web is made from, taken once. Intention: same key, same web."""
        parts, eye, side = self.parts, self.parts.eye, self.parts.side
        self._put_makers()
        self._put_json("how", [side, repr(float(parts.min_weight))])
        self._put_json("nodes", parts.nodes())
        self._put_json("groups", parts.groups())
        relations = eye.concept_relations
        self._put_json("counts", [repr(getattr(relations, "sets", None)),
                                  repr(float(getattr(relations, "gaps", {}).get("mean", 0.0)))])
        if side in ("concepts", "both"):
            self._put_book("concepts", relations)
        if side in ("actions", "both"):
            self._put_book("actions", eye.action_relations)
        return self.taking.hexdigest()


def inputs_moved(before, now: dict):
    """Intention (BUILD_LOG 2222, Grok 743): the inputs whose digest is not the kept one, label -> [before, after];
    None when no digests were kept before (the first save after this change), so "unknown" is never read as "none"."""
    if not isinstance(before, dict):
        return None
    labels = sorted(set(before) | set(now))
    return {label: [before.get(label), now.get(label)] for label in labels if before.get(label) != now.get(label)}


class KeptWeb:
    """The key the web on disk was last written with, kept beside it.

    Intention: the web is left alone only when its key is the same AND the
    file is still the one written then - a file changed, cut or gone is
    made again.
    """

    def __init__(self, path: Path) -> None:
        """Intention: the web's file; its key lives in <name>.key.json beside it."""
        self.path = Path(path)
        self.key_path = self.path.with_name(self.path.name + ".key.json")
        # Intention (BUILD_LOG 2222): the digest of each input of this save's key (WebKey.inputs), set by the save.
        self.inputs = None
        # Intention (BUILD_LOG 2228, Grok 747 via Muse 2299): the made web's edge-set digest (eye/edge_set_digest.py),
        # set by the save after a make; None on a save that left the web alone.
        self.edges = None
        # Intention (BUILD_LOG 2444): how long this save's make took, set by the save after a make; None otherwise.
        self.make_seconds = None

    def _stat(self):
        """Intention: the file's size and time, or None when it is not there."""
        if not self.path.is_file():
            return None
        s = self.path.stat()
        return [int(s.st_size), int(s.st_mtime_ns)]

    def still(self, key: str) -> bool:
        """Intention: true only when the kept key is this key and the file is the one written with it."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            kept = read_kept(self.key_path, None)
        except UnreadableKept as exc:  # fault: ok an unreadable key only means the web is made again, as before; said
            print(f"[WARP3] the concept web's key could not be read, so the web is made again: {exc}",
                  file=sys.stderr, flush=True)
            return False
        here = self._stat()
        return isinstance(kept, dict) and kept.get("key") == key and here is not None and kept.get("file") == here

    def _kept(self) -> dict:
        """Intention: the kept key's record, or an empty one when it cannot be read (still() has said so)."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            kept = read_kept(self.key_path, None)
        except UnreadableKept:  # fault: ok still() reads it first and says it; here an empty record only means no skips counted
            return {}
        return kept if isinstance(kept, dict) else {}

    def check_due(self) -> bool:
        """Intention (BUILD_LOG 2213, 2215): true when the web has been left alone for its earned gap
        (eye/key_receipt.py), so this save makes it in full as a cross-check of the key."""
        return check_due(self._kept())

    def decide(self, key: str):
        """Intention (BUILD_LOG 2215): what this save does with the web - "kept", "checked" or "made" - and why,
        in words; the record before it is held for the receipt."""
        self.before = dict(self._kept())
        if self.still(key):
            if self.check_due():
                return "checked", (f"cross-check due: same key and file, left alone {self.before.get('skipped', 0)} "
                                   f"saves against a gap of {gap(self.before.get('clean', 0))}")
            return "kept", "same key and file"
        if not self.before.get("key"):
            return "made", "no key kept"
        if self.before.get("key") != key:
            # Intention (BUILD_LOG 2444): a moved key waits for the web's earned gap while the file is the kept one.
            wait = self.wait_left()
            if wait > 0.0:
                return "waited", (f"key moved; the last make took {self.before.get('make_seconds')} s, "
                                  f"so {wait:.0f} s of its earned gap are left")
            return "made", "key moved"
        return "made", "file not the one written with the key"

    def wait_left(self, now=None) -> float:
        """Intention (BUILD_LOG 2444): seconds left of the web's earned gap since its last make - its measured
        make time times (1 - share) / share - or 0 when no make was timed or the file is not the one written then."""
        from .save_pace import save_share
        made_at, cost = self.before.get("made_at"), self.before.get("make_seconds")
        if not isinstance(made_at, (int, float)) or not isinstance(cost, (int, float)) or cost <= 0:
            return 0.0
        if self._stat() != self.before.get("file"):
            return 0.0
        share = save_share()
        now = time.time() if now is None else now
        return max(0.0, made_at + cost * (1.0 - share) / share - now)

    def receipt(self, key: str, action: str, reason: str, moved=None, inputs=None) -> None:
        """Intention (BUILD_LOG 2215, Codex 580): this save's line in save_keys.jsonl beside the web.
        Intention (BUILD_LOG 2222, Grok 743): with `inputs` (WebKey.inputs), the line also names each input whose
        digest moved since the kept key, its digest before and after (None where it was not there)."""
        before = getattr(self, "before", {})
        inputs = inputs if inputs is not None else getattr(self, "inputs", None)
        extra = None
        if inputs is not None:
            extra = {"inputs_moved": inputs_moved(before.get("inputs"), inputs)}
        # Intention (BUILD_LOG 2228, Grok 747 via Muse 2299): on a save that made the web, whether its edge set moved -
        # the digest kept with the last key and this one (None where none was kept), so an input that moved can be
        # read against whether the web's edges did.
        if self.edges is not None:
            was = before.get("edges")
            extra = dict(extra or {})
            extra["edge_set"] = {"before": was, "after": self.edges,
                                 "moved": None if was is None else was != self.edges}
        KeyReceipts(self.path.parent).add("concept_web", before.get("key"), key, action, reason, self._kept(), moved,
                                          extra)

    def left_alone(self) -> None:
        """Intention: one more save left the web alone on its key; counted toward the next cross-check."""
        kept = self._kept()
        if not kept:
            return
        from warp2.record.kept_file import write_kept
        kept["skipped"] = int(kept.get("skipped", 0)) + 1
        write_kept(self.key_path, kept)

    def mark(self, key: str, checked: bool = False, moved: bool = False, inputs=None, seconds=None) -> None:
        """Intention: the key the file on disk now holds, written beside it (under another name, then moved).

        `checked` is true when the web was made only as the cross-check (the key was the same); `moved` is true when
        that make wrote different bytes. Both together mean the key missed an input: said and kept, never hidden.
        """
        if checked and moved:
            self._missed(key)
        here = self._stat()
        if here is None:
            return
        from warp2.record.kept_file import write_kept
        clean = clean_after(self._kept(), checked, moved)
        record = {"key": key, "file": here, "skipped": 0, "clean": clean}
        # Intention (BUILD_LOG 2444): when and how long this make took, for the next moved key's earned gap.
        seconds = seconds if seconds is not None else self.make_seconds
        if isinstance(seconds, (int, float)) and seconds > 0:
            record["made_at"] = time.time()
            record["make_seconds"] = round(float(seconds), 3)
        inputs = inputs if inputs is not None else getattr(self, "inputs", None)
        # Intention (BUILD_LOG 2222): each input's digest kept with the key, for the next save's inputs_moved.
        if inputs is not None:
            record["inputs"] = dict(inputs)
        # Intention (BUILD_LOG 2228): the made web's edge-set digest kept with the key; when this make did not take one,
        # the last one kept is carried on, so the next made line still compares against the last known set.
        edges = self.edges if self.edges is not None else self._kept().get("edges")
        if edges is not None:
            record["edges"] = edges
        write_kept(self.key_path, record)

    def _missed(self, key: str) -> None:
        """Intention: a cross-check found the web changed under the same key - one line kept, and said."""
        from datetime import datetime, timezone
        line = {"at": datetime.now(timezone.utc).isoformat(), "key": key,
                "said": "the concept web came out different under the same key: the key misses an input"}
        miss_path = self.path.with_name(self.path.name + ".key_misses.jsonl")
        with open(miss_path, "a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
        print(f"[WARP3] {line['said']} (kept in {miss_path.name})", file=sys.stderr, flush=True)
