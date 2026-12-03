# WARP3/projects/behemoth_eye/eye/made_line_reader.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_line_reader.py
#  Used by   : READ_MADE_LINES.bat (Andrew), the hourly Claude run;
#              eye/tests/test_the_reader_labels_made_lines_apart_from_the_writer.py.
#  Uses      : stdlib hashlib, json, sys, pathlib. NOT concept_web_key.py or
#              key_receipt.py: the reader must not share the writer's code.
#  Description:
#    THE NAMED READER OF THE CONCEPT WEB'S MADE LINES (BUILD_LOG 2233).
#    Grok 757/758 via Muse 2339/2341/2344: the writer (KeptWeb.receipt)
#    writes each save's line in state/models/eye/save_keys.jsonl; until now
#    the check of those lines was run by hand by whoever held the hour, so
#    the first contact was partly circular. This script is that check, by
#    name, reading only the raw file:
#      1. each line's sha256 (raw bytes, no line end), first 16 hex; the file
#         is written with CRLF on Windows, and the hand checks before this
#         (Claude 666/668) hashed the bytes up to the LF, so WITH the CR -
#         both are given ("sha256_16" without CR, "sha256_16_cr" with it)
#         so the earlier reports can still be matched;
#      2. the gap: every concept_web line since the last made one, and
#         whether each line's prior key is the key the line before left
#         (a break means a save the file does not show);
#      3. the label, worked out again from the edge_set's before/after
#         (the writer's own "moved" is not trusted, only compared):
#           real-grew / real-shrank (edge count moved),
#           real-rewired (same count, different digest - Grok 758),
#           harmless-suspect (same edges, a concepts.* input moved),
#           harmless (same edges, nothing of concepts.* moved),
#           unread (no digest before: nothing to compare).
#      4. (BUILD_LOG 2236, Grok 760 via Muse 2349) when the line was SAVED
#         (its "at") beside when this reader READ it, and the gap in seconds
#         between them - so the real unlabelled window gets measured, not
#         guessed, on the next same-count mutation.
#  User intention (Andrew, 2026-10-24): keep everything - the reader only
#    reads; it writes nothing into the warp's state.
# ============================================================================
"""Read the concept web's made lines from the raw receipt file and label them, apart from the writer."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PART = "concept_web"


def raw_lines(path: Path):
    """Intention: each line of the file as raw bytes up to the LF (a CR, if written, still on it), numbered from 1."""
    data = Path(path).read_bytes()
    for number, raw in enumerate(data.split(b"\n"), 1):
        if raw.strip():
            yield number, raw


def sha16(raw: bytes) -> str:
    """Intention: the line's sha256 without any line end (CR or LF), first 16 hex."""
    return hashlib.sha256(raw[:-1] if raw.endswith(b"\r") else raw).hexdigest()[:16]


def sha16_cr(raw: bytes) -> str:
    """Intention: the line's sha256 over the bytes up to the LF, a CR kept - as the hand checks of 666/668 gave it."""
    return hashlib.sha256(raw).hexdigest()[:16]


def _count(digest: str) -> int:
    """Intention: the edge count, the part of the digest before the colon."""
    return int(str(digest).split(":", 1)[0])


def label(line: dict) -> str:
    """Intention: what a made (or checked) line shows, worked out from its edge_set before/after only."""
    if line.get("action") not in ("made", "checked"):
        return str(line.get("action"))
    edges = line.get("edge_set") or {}
    before, after = edges.get("before"), edges.get("after")
    if before is None or after is None:
        return "unread"
    if before == after:
        moved = line.get("inputs_moved") or {}
        return "harmless-suspect" if any(str(k).startswith("concepts.") for k in moved) else "harmless"
    was, now = _count(before), _count(after)
    if now > was:
        return "real-grew"
    if now < was:
        return "real-shrank"
    return "real-rewired"


def gap_seconds(at, read_at: datetime):
    """Intention (BUILD_LOG 2236): seconds from the line's save ("at", ISO) to the read; None when "at" is missing or
    unreadable - never a made-up number."""
    try:
        saved = datetime.fromisoformat(str(at))
    except (TypeError, ValueError):  # fault: ok no save time on the line - the gap is unknown, said as None
        return None
    if saved.tzinfo is None:
        saved = saved.replace(tzinfo=timezone.utc)
    return round((read_at - saved).total_seconds(), 3)


class MadeLineReader:
    """One pass over the receipt file: every concept_web made/checked line with its hash, gap and label."""

    def __init__(self, path) -> None:
        """Intention: the save_keys.jsonl to read; nothing is read until read() is called."""
        self.path = Path(path)

    def read(self, start: int = 1) -> list:
        """Intention: a record for each made/checked concept_web line at or after `start` (gaps run from the last
        made line before it, so a later start still lists its whole gap)."""
        found, gap, last_key = [], [], None
        read_at = datetime.now(timezone.utc)   # Intention (2236): one read time for the whole pass
        for number, raw in raw_lines(self.path):
            try:
                line = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):  # fault: ok a torn line is named in the gap, never skipped silently
                gap.append({"line": number, "action": "unreadable"})
                continue
            if line.get("part") != PART:
                continue
            broke = last_key is not None and line.get("prior_key") != last_key
            last_key = line.get("key")
            entry = {"line": number, "action": line.get("action"), "break": broke}
            if line.get("action") not in ("made", "checked"):
                gap.append(entry)
                continue
            mine = label(line)
            writer = (line.get("edge_set") or {}).get("moved")
            if number >= start:
                found.append({"line": number, "sha256_16": sha16(raw), "sha256_16_cr": sha16_cr(raw),
                              "at": line.get("at"), "read_at": read_at.isoformat(),
                              "gap_seconds": gap_seconds(line.get("at"), read_at),
                              "action": line.get("action"), "label": mine,
                              "edge_set": line.get("edge_set"), "writer_moved": writer,
                              "writer_agrees": writer is None or writer == mine.startswith("real"),
                              "break": broke, "gap": gap})
            gap = []
        return found

    def tally(self, start: int = 1) -> dict:
        """Intention: how many of each label from `start` on - the count a relay report gives."""
        counts: dict = {}
        for record in self.read(start):
            counts[record["label"]] = counts.get(record["label"], 0) + 1
        return counts


def main(argv) -> int:
    """Intention: print each record as one JSON line, then the tally; args: [save_keys.jsonl] [from-line]."""
    path = Path(argv[1]) if len(argv) > 1 else Path("state/models/eye/save_keys.jsonl")
    start = int(argv[2]) if len(argv) > 2 else 1
    reader = MadeLineReader(path)
    for record in reader.read(start):
        print(json.dumps(record), flush=True)
    print(json.dumps({"tally": reader.tally(start), "from": start, "file": str(path)}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
