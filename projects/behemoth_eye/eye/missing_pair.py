# WARP3/projects/behemoth_eye/eye/missing_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/missing_pair.py
#  Used by   : eye/concept_cycle.py (ConceptCycle.run, before a pair is read).
#  Uses      : eye/keeping.py (pair_file, where_to_load), eye/held_small/door.py
#              (read_beside, kept_beside), eye/concepts.py
#              (ConceptPair), pairs/pop_pair.py (PopPair) — all read only
#              when a pair is really missing; torch; (stdlib) json, shutil,
#              time, uuid, pathlib.
#  Description:
#    The activation layer can name a pair the concept book no longer holds
#    (seen 2026-11-15 and 2026-11-16: train_chat failed twice with
#    KeyError('skill: update_test: update_test') inside ConceptCycle.run; the
#    pair's file had been moved to pairs_retired by a save whose book lacked
#    it). Before, the whole cascade died. Now, once per name per run:
#      1. the pair is reloaded from its saved file — state/models/eye/pairs,
#         else the newest copy in pairs_retired (copied back into pairs, the
#         retired copy kept) — and put back in the book, counted "healed";
#      2. if no saved pair can be read, the name is skipped and counted.
#    A second miss of the same name in the same run is skipped with no
#    second try. Every heal and every skip writes a finding
#    (missing_pair_findings.jsonl beside eye.pt). Nothing is built fresh.
#    Later misses of the same name in the same run (third and on) are
#    counted, not written again: seen 2026-11-16, 'task: skill: update_test'
#    wrote ~110 identical lines per run, 447 lines in four minutes
#    (BUILD_LOG 1694). Repeats per name are on MissingPairs.repeats.
#  User intention (Andrew, 2026-10-25): "Concept pairs are SAVED AND
#    RETRAINED, not thrown away" — a saved pair is reloaded, never rebuilt.
#    Guard shape agreed on the relay: Muse 1865/1867/1869/1871, Claude
#    540/541 (BUILD_LOG 1688).
# ============================================================================
"""Reload, once per run, a pair the activation layer names but the concept book has lost."""
from __future__ import annotations

import json
import shutil
import time
import uuid
from pathlib import Path

# Intention: the folders beside eye.pt that hold pair files (eye/keeping.py PAIRS and RETIRED).
PAIRS = "pairs"
RETIRED = "pairs_retired"
# Intention: where every heal and skip is written, beside eye.pt.
FINDINGS = "missing_pair_findings.jsonl"
# Intention: the kinds a saved pair's own name can carry before its first ':' (eye/concepts.py, concept_cycle.py).
KINDS = ("concept", "hidden", "synthetic", "holder")


def _file_name(name: str) -> str:
    """Intention: the pair's own file name, exactly as eye/keeping.py writes it."""
    from .keeping import pair_file
    return pair_file(name)


def _restore(path: Path, name: str, device: str):
    """Intention: the saved pair read back, as a book entry of the kind its own saved name says."""
    import torch
    from .concepts import ConceptPair
    from .keeping import where_to_load
    from ..pairs.pop_pair import PopPair
    from .held_small.door import read_beside
    saved = read_beside(path)   # Intention (2026-11-22): the pair from the Eye's book first; its file only if it has one
    if saved is None:
        saved = torch.load(path, weights_only=False, map_location=where_to_load(device))
    pair = PopPair.restore(saved, device)
    own = str(getattr(pair, "name", "") or "")
    kind = own.split(":", 1)[0] if own.split(":", 1)[0] in KINDS else "concept"
    return ConceptPair(name, kind, pair)


class MissingPairs:
    """One cascade's handling of pairs the activation layer names and the book does not hold."""

    def __init__(self, home=None, restore=_restore, file_name=_file_name, run_id: str = "") -> None:
        """Intention: empty at the start of each run; `home` is the folder holding eye.pt (None: nothing on disk)."""
        self.home = Path(home) if home is not None else None
        self.restore, self.file_name = restore, file_name
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.tried: set = set()
        self.counts = {"healed": 0, "skipped": 0}
        # Intention: how many times each name was missed again this run, so a repeat is counted without a new line.
        self.repeats: dict = {}

    def ready(self, name: str, book) -> bool:
        """Intention: True when the book holds `name` (as it is, or reloaded now); False means skip this pair."""
        if name in book.pairs:
            return True
        if name in self.tried:
            self._again(name)
            return False
        self.tried.add(name)
        tried, found = self._saved(name)
        if found is None:
            self._skip(name, tried, "reload from the saved pair files", "no saved pair file for this name")
            return False
        try:
            entry = self.restore(found, name, getattr(book, "device", ""))
        except Exception as exc:  # fault: ok - a broken saved file is a finding and a skip, never the cascade's end
            self._skip(name, [str(found)], "reload from the saved pair file", f"{type(exc).__name__}: {exc}")
            return False
        book.pairs[name] = entry
        self.counts["healed"] += 1
        pair = entry.peek_pair() if hasattr(entry, "peek_pair") else getattr(entry, "pair", None)
        self._write({"what": "healed", "name": name, "file": str(found),
                     "steps": self._steps(pair), "kind": getattr(entry, "kind", "")})
        return True

    def _again(self, name: str) -> None:
        """Intention: a repeat miss is always counted; only the first repeat of a name in a run is written down."""
        seen = self.repeats.get(name, 0) + 1
        self.repeats[name] = seen
        if seen == 1:
            self._skip(name, [], "nothing: already tried once this run; later repeats this run are counted, not written",
                       "missing again in the same run")
        else:
            self.counts["skipped"] += 1

    def _saved(self, name: str):
        """Intention: (files looked at, the file to read) — the pair's own file, else its newest retired copy brought back."""
        if self.home is None:
            return [], None
        own = self.home / PAIRS / self.file_name(name)
        from .held_small.door import kept_beside
        if kept_beside(own):   # Intention (2026-11-22): kept as a file or only in the Eye's book
            return [str(own)], own
        stem = Path(own.name).stem
        retired = sorted((self.home / RETIRED).glob(f"{stem}.*.pt")) if (self.home / RETIRED).is_dir() else []
        tried = [str(own), str(self.home / RETIRED / f"{stem}.*.pt")]
        if not retired:
            return tried, None
        newest = retired[-1]
        try:
            own.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(newest, own)  # Intention: copied, never moved — the retired copy stays where it was.
            return tried, own
        except OSError:
            return tried, newest

    @staticmethod
    def _steps(pair) -> dict:
        """Intention: the training steps the reloaded pair carries, as its two networks count them."""
        if pair is None:
            return {}
        return {side: int(getattr(getattr(pair, side, None), "batches", 0) or 0) for side in ("normal", "inverse")}

    def _skip(self, name: str, files: list, tried: str, broke: str) -> None:
        """Intention: a skip is counted and written first — never silent."""
        self._write({"what": "skipped", "name": name, "files": files, "tried": tried, "broke": broke})
        self.counts["skipped"] += 1

    def _write(self, finding: dict) -> None:
        """Intention: one line per heal or skip beside eye.pt; a finding that cannot be written never ends the cascade."""
        finding = {**finding, "run": self.run_id, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self.last = finding
        if self.home is None:
            return
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            with open(self.home / FINDINGS, "a", encoding="utf-8") as out:
                out.write(json.dumps(finding, ensure_ascii=False) + "\n")
        except OSError:
            pass
