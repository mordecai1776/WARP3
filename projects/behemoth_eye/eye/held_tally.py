# WARP3/projects/behemoth_eye/eye/held_tally.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_tally.py
#  Used by   : eye/warp_eye.py (WarpEye._write_all, right after parts.json is written);
#              eye/tests/test_the_held_tally_shows_both_writes.py.
#  Uses      : nothing outside what it is given (the Eye's held pieces, parts.json as a dict, a folder) - numpy only to
#              read a piece's bytes; no torch here.
#  Description:
#    THE TWO HOLD WRITES, SEEN ON DISK. A KG block example that is held writes twice: the piece goes into the Eye's
#    held set (saved with eye.pt), the counters and key go into parts.json (kg_hold.py). Grok 989 asked what
#    observation shows the two agreed; Claude 906 named the checks. The Eye's held set lives in the tensor book on
#    the PC, out of reach of a reader without torch, so the warp writes the tally itself, at the save, from the same
#    memory both writes came from: for each part that counts KG examples, (1) kg_counted against kg_held plus the
#    kept keys; for each of its class concepts, the held pieces, how many are byte-equal repeats (2a: a piece held
#    twice), and - against the tally before - how many pieces were added beside the rise in kg_held (2b: fewer added
#    than held while under the cap). The newest tally is held_tally.json; every tally is kept, one per line, in
#    held_tally.jsonl.
#    THE REPEAT RULE (decided by the protocol, Claude 2026-12-05; Grok 990 asked it be set before the first
#    repeat is seen): a repeated piece is KEPT (Andrew: nothing is thrown away) and COUNTED ONCE when measuring
#    (an honest measure scores one example once). The tally reports both numbers ("pieces", "distinct") so the
#    first repeat is seen against this rule, not left open.
#  User intention (Andrew, 2026-11-01): the held-back pieces, never trained on, are how training is judged.
#    Standing rule: nothing is thrown away.
# ============================================================================
"""What the Eye holds back from the KG, tallied at each save, so the two hold writes can be checked."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

REPEAT_RULE = "a repeated held piece is kept and counted once when measuring"


class PieceMark:
    """Intention: one held piece as a short mark of its bytes, its shape and its is-it - equal marks, equal pieces."""

    @staticmethod
    def of(taken, is_it: bool) -> str:
        """Intention: the same piece held twice gives the same mark; any byte, shape or is-it difference does not."""
        data = getattr(taken, "data", taken)
        if hasattr(data, "detach"):
            data = data.detach().cpu().numpy()
        import numpy as np
        raw = np.ascontiguousarray(np.asarray(data))
        mark = hashlib.sha1()
        mark.update(str(getattr(taken, "modality", "")).encode())
        mark.update(str(raw.dtype).encode() + str(raw.shape).encode())
        mark.update(raw.tobytes())
        mark.update(b"1" if is_it else b"0")
        return mark.hexdigest()[:16]


class PartTally:
    """Intention: one KG-counting part's numbers from parts.json and its class concepts' held pieces."""

    @staticmethod
    def of(name: str, record: dict, held: dict, named, before: dict, cap: int) -> dict:
        """Intention: check 1 from parts.json alone; 2a and 2b from the held set, against the tally `before`."""
        counted = int(record.get("kg_counted", 0))
        held_n = int(record.get("kg_held", 0))
        kept = len(record.get("kg_kept_keys") or [])
        out = {"kg_counted": counted, "kg_held": held_n, "kg_kept_keys": kept,
               "held_keys": len(record.get("held_keys") or []),
               "check_1": counted == held_n + kept, "concepts": {}}
        old = (before or {}).get("concepts", {})
        rise = held_n - int((before or {}).get("kg_held", 0)) if before else None
        for label in record.get("classes") or []:
            concept = named(f"{name}: {label}")
            pieces = list(held.get(concept, ()))
            marks = [PieceMark.of(t, bool(i)) for t, i in pieces]
            row = {"pieces": len(marks), "distinct": len(set(marks)), "repeats": len(marks) - len(set(marks)),
                   "marks": marks}
            if rise is not None and concept in old:
                added = len([m for m in marks if m not in set(old[concept].get("marks", []))])
                row["added"] = added
                # Intention (906 check 2b): under the cap, every rise in kg_held is one new piece in each class.
                row["check_2b"] = "full, not judged" if len(marks) >= cap else (added >= rise)
            out["concepts"][concept] = row
        return out


class HeldTally:
    """Intention: writes the tally of KG-held pieces beside parts.json - newest whole, every one kept in a log."""

    def __init__(self, home, cap: int = 32) -> None:
        """Intention: the Eye's home folder (where parts.json is) and the held cap per concept (eye.py HELD_PIECES)."""
        self.home = Path(home)
        self.cap = int(cap)

    def write(self, eye, parts: dict) -> dict:
        """Intention: tally every part that has counted a KG example; write it; return it."""
        try:
            before = json.loads((self.home / "held_tally.json").read_text(encoding="utf-8")).get("parts", {})  # fault: ok the Eye's own tally, read back inside the Eye, which uses nothing outside what it is given
        except (OSError, ValueError):  # fault: ok no earlier tally, or one that cannot be read, makes this the first tally
            before = {}
        named = getattr(eye, "named", lambda n: n)
        held = getattr(eye, "held", {}) or {}
        tally = {"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rule": REPEAT_RULE, "parts": {}}
        for name, record in parts.items():
            if isinstance(record, dict) and "kg_counted" in record:
                tally["parts"][name] = PartTally.of(name, record, held, named, before.get(name), self.cap)
        text = json.dumps(tally, sort_keys=True)
        part = self.home / "held_tally.json.part"
        part.write_text(text, encoding="utf-8")
        part.replace(self.home / "held_tally.json")
        with open(self.home / "held_tally.jsonl", "a", encoding="utf-8") as log:
            log.write(text + "\n")
        return tally

    def write_safely(self, eye, parts: dict) -> dict:
        """Intention: the tally never stops the Eye's save; a failure is written down beside it, not hidden."""
        try:
            return self.write(eye, parts)
        except Exception as error:  # noqa: BLE001 - any failure here is reported, the save goes on
            try:
                with open(self.home / "held_tally.errors.txt", "a", encoding="utf-8") as log:
                    log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {type(error).__name__}: {error}\n")
            except OSError:
                pass
            return {}
