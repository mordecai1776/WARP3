# WARP3/projects/behemoth_eye/eye/key_receipt.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/key_receipt.py
#  Used by   : projects/behemoth_eye/eye/concept_web_key.py (KeptWeb),
#              projects/behemoth_eye/eye/hierarchy/kept_relations.py
#              (KeptRelations), projects/behemoth_eye/eye/warp_eye.py
#              (WarpEye._write_all writes the concept web's receipt);
#              eye/tests/test_save_keys_are_receipted_and_checked_by_trust.py.
#  Uses      : stdlib hashlib, json, sys, datetime, pathlib.
#  Description:
#    A RECEIPT FOR EVERY KEYED SAVE, AND A CROSS-CHECK PACED BY TRUST.
#    Codex 580 / Muse 2262: the save's timings cannot tell a skip, a
#    cross-check and a make apart, nor show which build did it. So every save
#    of a keyed part (the concept web, each side of hierarchy.json's
#    relations) writes one line in save_keys.jsonl beside the Eye: the build
#    loaded in this process, the prior key, the current key, whether they
#    match, what was done (kept, made, checked) and why, and for a
#    cross-check whether the bytes moved.
#    Codex 580: the fixed CHECK_EVERY = 10 of BUILD_LOG 2213 is a set number,
#    against the rule of measured settings. Now the gap between cross-checks
#    is earned: a part with no clean cross-check behind it is checked after
#    one save left alone; each clean cross-check in a row doubles the gap; a
#    miss sets it back to the start. The number of checks follows what the
#    checks have found, not a number chosen ahead.
#  User intention (Andrew, 2026-10-24): temperatures, not bars - a setting
#    that moves with what is measured. Keep everything: receipts are added
#    to, never cut.
# ============================================================================
"""Receipts for the keyed saves, and the cross-check's gap earned by clean checks."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Intention: the code that decides what a keyed save does and writes; its bytes as loaded name the build.
_BUILD_FILES = ("concept_web_key.py", "concept_web_parts.py", "relations/web_edges.py", "piece_json.py",
                "hierarchy/summary.py", "hierarchy/kept_relations.py", "key_receipt.py")


def _build_of(files=_BUILD_FILES) -> str:
    """Intention: one short fingerprint of the deciding code, read once when this process loads it."""
    here = Path(__file__).resolve().parent
    taking = hashlib.sha256()
    for name in files:
        try:
            data = (here / name).read_bytes()
        except OSError:
            data = b"missing"
        taking.update(f"{name}:{len(data)}:".encode("utf-8"))
        taking.update(data)
    return taking.hexdigest()[:16]


# Intention: the build this process loaded (a file changed on disk later shows as a new build only after a reload).
LOADED_BUILD = _build_of()


def gap(clean) -> int:
    """Intention: saves left alone before the next cross-check - 1 with no clean check behind it, doubled by each."""
    return 1 << max(0, int(clean or 0))


def check_due(record: dict) -> bool:
    """Intention: true when this part has been left alone for its earned gap, so this save makes it in full."""
    return int(record.get("skipped", 0)) >= gap(record.get("clean", 0))


def clean_after(record: dict, checked: bool, moved: bool) -> int:
    """Intention: the clean checks in a row after this save - one more for a clean check, none after a miss,
    unchanged when the save was not a check."""
    clean = int(record.get("clean", 0) or 0)
    if not checked:
        return clean
    return 0 if moved else clean + 1


class KeyReceipts:
    """save_keys.jsonl beside the Eye: one line per keyed part per save."""

    def __init__(self, home) -> None:
        """Intention: the Eye's home, where the receipts are kept."""
        self.path = Path(home) / "save_keys.jsonl"

    def add(self, part: str, prior, key: str, action: str, reason: str, record: dict, moved=None,
            extra=None) -> None:
        """Intention: one receipt - build, prior and current key, match, action and why, the count toward the next
        check and the gap it was against. A receipt that cannot be written is said, never stops the save."""
        line = {"at": datetime.now(timezone.utc).isoformat(), "build": LOADED_BUILD, "part": part,
                "prior_key": prior, "key": key, "match": prior == key, "action": action, "reason": reason,
                "skipped": int(record.get("skipped", 0)), "clean": int(record.get("clean", 0) or 0),
                "gap": gap(record.get("clean", 0))}
        if moved is not None:
            line["moved"] = bool(moved)
        # Intention (BUILD_LOG 2222): what else the part says of this save (the concept web: inputs_moved).
        if extra:
            line.update(extra)
        try:
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(json.dumps(line) + "\n")
        except OSError as exc:  # fault: ok a lost receipt costs only the record of this save; said
            print(f"[WARP3] a save's key receipt was not kept: {exc}", file=sys.stderr, flush=True)
