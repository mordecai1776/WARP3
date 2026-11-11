# WARP2/warp2/share/held.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/share/held.py
#  Used by   : warp2/share/feed.py (FeedWriter), warp2/share/tests/.
#  Uses      : warp2/share/home.py (ShareHome: the state folder); stdlib json.
#  Description:
#    The public facts the feed held back because their evidence blob was gone
#    (BUILD_LOG 1197, 1200). Each is named on file — its lane seq, its key,
#    the missing evidence digest, and the row itself — in
#    state/share/held_back.jsonl, which is only ever added to: a "held" line
#    when a fact is held back, a "sent" line when it is later sent. A held
#    fact is tried again every turn; when its blob is back it is sent whole,
#    so "held back" means "not this turn", not "gone".
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg".
#  Keep-everything ruling: nothing held back is dropped from the record.
# ============================================================================
"""The public facts held back from the feed for a missing evidence blob, kept on file and tried again."""
from __future__ import annotations

import json

from warp2.share.home import ShareHome


class HeldBack:
    """Held-back public facts: named on file, tried again each turn, marked sent when they go out."""

    def __init__(self, home: ShareHome) -> None:
        """Intention: the add-only file in this machine's share state."""
        self.path = home.state / "share" / "held_back.jsonl"

    def _lines(self) -> list:
        """Intention: every line on file, oldest first; a broken line is skipped, never fatal."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError:
            return []
        lines = []
        for raw in text.splitlines():
            try:
                lines.append(json.loads(raw))
            except ValueError:
                continue
        return lines

    def waiting(self) -> list:
        """Intention: the held facts not yet sent, each once, in the order they were held."""
        sent = {str(line.get("key")) for line in self._lines() if line.get("event") == "sent"}
        seen, out = set(), []
        for line in self._lines():
            key = str(line.get("key"))
            if line.get("event") == "held" and key not in sent and key not in seen:
                seen.add(key)
                out.append(line)
        return out

    def add(self, lines: list) -> None:
        """Intention: new held or sent lines appended, never rewritten, so the record keeps everything."""
        if not lines:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            for line in lines:
                out.write(json.dumps(line, ensure_ascii=False, sort_keys=True, default=str) + "\n")
