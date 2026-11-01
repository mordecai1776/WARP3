# WARP2/warp2/wise_men/book.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/wise_men/book.py
#  Used by   : warp2/wise_men/rounds.py (WiseRound).
#  Uses      : warp2/chat_learning/files.py (read_json, write_json),
#              warp2/util.py (sha256_hex, now_iso).
#  Description:
#    Every question ever asked, kept in state/wise_men/questions.json: its
#    words, who asked it, its score in each voted category, its overall
#    score, and how many times it has been tried. The same question asked
#    twice is one question. `choices` gives the questions to vote on for the
#    next try: least tried first, then best scored — as many as fit in the
#    smallest prompt room any voter has (no room said: all of them).
#  User intention (Andrew, 2026-10-08):
#    "Then it chose from all known questions to try by all of them voting."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.chat_learning.files import read_json, write_json
from warp2.util import now_iso, sha256_hex


def key_of(text: str) -> str:
    """Intention: one key per question, whatever its spacing or case."""
    return sha256_hex(" ".join(str(text).lower().split()).encode("utf-8"))[:16]


class QuestionBook:
    """All known questions, their votes, and how often each was tried."""

    def __init__(self, home) -> None:
        """Intention: read from its file when it has one."""
        self.path = Path(home) / "questions.json"
        self.questions: dict = read_json(self.path, {}, dict)

    def add(self, text: str, by: str) -> str:
        """Intention: a question kept once; asking it again adds the asker, not a copy."""
        key = key_of(text)
        row = self.questions.setdefault(key, {"text": " ".join(str(text).split()), "by": [],
                                              "categories": {}, "overall": 0.0, "tried": 0,
                                              "added_at": now_iso()})
        if by not in row["by"]:
            row["by"].append(by)
        return key

    def text(self, key: str) -> str:
        """Intention: the words of one question."""
        return self.questions[key]["text"]

    def score(self, key: str, categories: dict, overall: float) -> None:
        """Intention: the latest vote on a question, kept with it."""
        row = self.questions[key]
        row["categories"], row["overall"] = dict(categories), float(overall)

    def tried(self, key: str) -> None:
        """Intention: one more try of this question."""
        self.questions[key]["tried"] = int(self.questions[key].get("tried", 0)) + 1

    def choices(self, room: int, overhead: int) -> list:
        """The questions to vote on for the next try, least tried then best scored, as many as fit.

        Intention: no fixed count — the smallest voter's prompt room decides
        (`room` characters, 0 meaning no limit). At least two are kept when
        there are two, so there is always a choice.
        """
        order = sorted(self.questions, key=lambda k: (self.questions[k].get("tried", 0),
                                                      -float(self.questions[k].get("overall", 0.0)),
                                                      self.questions[k].get("added_at", ""), k))
        if room <= 0:
            return order
        out, used = [], int(overhead)
        for key in order:
            cost = len(self.questions[key]["text"]) + 8
            if out and len(out) >= 2 and used + cost > room:
                break
            out.append(key)
            used += cost
        return out

    def save(self) -> None:
        """Intention: written whole, atomically."""
        write_json(self.path, self.questions, sort_keys=True)
