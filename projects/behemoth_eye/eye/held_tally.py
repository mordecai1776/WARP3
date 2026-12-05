# WARP3/projects/behemoth_eye/eye/held_tally.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_tally.py
#  Used by   : eye/warp_eye.py (WarpEye._write_all, right after parts.json is written);
#              eye/tests/test_the_held_tally_shows_both_writes.py, eye/tests/test_the_held_tally_lists_every_part.py.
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
#    EVERY PART, WITH ZEROS (Claude 909 asked, Muse 3145 answered, Claude 2026-12-05): a part that counts no KG
#    example is still listed, "counts_kg": false and its counters 0, so a missing line never reads as "not checked".
#    Its concepts' marks are not written (513 classes would make each line hundreds of KB); only its count of keys.
#    JUDGED WHEN FULL (the cap-32 question, Grok via Muse 3139/3145): at the cap the held set drops its oldest piece
#    for each new one, in order. The marks are written in that order, so the start of today's list that matches the
#    end of the list before is what survived, and the rest is what was held since. While anything survived, every
#    piece held since is still in the list and 2b is judged on it (no ejected keys need recording); only when nothing
#    survived (a whole cap or more held between two saves) is it "full, not judged".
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


class Survived:
    """Intention: how many of the marks before are still at the start of the marks now (a full held set drops its
    oldest first), so what was held since can be told apart from what survived."""

    @staticmethod
    def count(before: list, now: list) -> int:
        """Intention: the longest end of `before` that is the start of `now`; 0 when nothing survived."""
        for k in range(min(len(before), len(now)), 0, -1):
            if list(before[-k:]) == list(now[:k]):
                return k
        return 0


class PartTally:
    """Intention: one part's numbers from parts.json and, for a KG-counting part, its class concepts' held pieces."""

    @staticmethod
    def zero(record: dict) -> dict:
        """Intention: a part that counts no KG example, listed with zeros - checked, nothing held back from the KG."""
        return {"counts_kg": False, "kg_counted": 0, "kg_held": 0, "kg_kept_keys": 0,
                "held_keys": len(record.get("held_keys") or []), "check_1": True, "concepts": {}}

    @staticmethod
    def of(name: str, record: dict, held: dict, named, before: dict, cap: int) -> dict:
        """Intention: check 1 from parts.json alone; 2a and 2b from the held set, against the tally `before`."""
        counted = int(record.get("kg_counted", 0))
        held_n = int(record.get("kg_held", 0))
        kept = len(record.get("kg_kept_keys") or [])
        out = {"counts_kg": True, "kg_counted": counted, "kg_held": held_n, "kg_kept_keys": kept,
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
                if len(marks) < cap:
                    row["check_2b"] = added >= rise
                else:
                    # Intention (cap-32 question): at the cap, what survived tells what was held since, in order.
                    kept_from_before = Survived.count(old[concept].get("marks", []), marks)
                    row["held_since"] = len(marks) - kept_from_before
                    row["check_2b"] = ("full, not judged" if kept_from_before == 0
                                       else row["held_since"] >= rise)
            out["concepts"][concept] = row
        return out


class HeldTally:
    """Intention: writes the tally of KG-held pieces beside parts.json - newest whole, every one kept in a log."""

    def __init__(self, home, cap: int = 32) -> None:
        """Intention: the Eye's home folder (where parts.json is) and the held cap per concept (eye.py HELD_PIECES)."""
        self.home = Path(home)
        self.cap = int(cap)

    def write(self, eye, parts: dict) -> dict:
        """Intention: tally every part - one that has counted a KG example in full, any other with zeros; write it."""
        try:
            before = json.loads((self.home / "held_tally.json").read_text(encoding="utf-8")).get("parts", {})  # fault: ok the Eye's own tally, read back inside the Eye, which uses nothing outside what it is given
        except (OSError, ValueError):  # fault: ok no earlier tally, or one that cannot be read, makes this the first tally
            before = {}
        named = getattr(eye, "named", lambda n: n)
        held = getattr(eye, "held", {}) or {}
        tally = {"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rule": REPEAT_RULE, "parts": {}}
        for name, record in parts.items():
            if not isinstance(record, dict):
                continue
            if "kg_counted" in record:
                tally["parts"][name] = PartTally.of(name, record, held, named, before.get(name), self.cap)
            else:
                tally["parts"][name] = PartTally.zero(record)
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
