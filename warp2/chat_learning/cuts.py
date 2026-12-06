# WARP3/warp2/chat_learning/cuts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/cuts.py
#  Used by   : warp2/chat_learning/lessons.py (see, speak - each response's history cut, written down),
#              warp2/chat_learning/learning.py (_eye_answer - the cut the Eye answered from),
#              warp2/work/side/turn_judge.py (the judge reads the cuts and writes its word on each),
#              warp2/chat_learning/tests/test_a_conversation_cut_is_written_and_judged_later.py.
#  Uses      : (stdlib) json, pathlib.
#  Description:
#    THE HISTORY A RESPONSE IS GIVEN IS A CUT OF THE CONVERSATION, AND EVERY CUT IS JUDGED LATER. Each time the Eye
#    looks at a response, or answers, the turns it was given as history (eye/conversation_look.py ConversationCut)
#    are written down here a line each - which conversation, which turns of how many, how the cut was made, the
#    response and what was agreed of it. The judge step reads the cuts it has not seen (since its place) and its
#    word on each - IMPROVED, BEST POSSIBLE or FAILED, with its reason - is written beside the cuts
#    (cut_verdicts.jsonl), keyed by the cut's own key, so how well each kind of cut does can be read and the cut
#    made better from it.
#  User intention (Andrew, 2026-12-05 22:54): "The history should be a cut of the conversation and that should be
#    something that is judged later." BUILD_LOG 2718.
# ============================================================================
"""Each response's history cut, written down and judged later."""
from __future__ import annotations

import json
from pathlib import Path

CUTS = "cuts.jsonl"
VERDICTS = "cut_verdicts.jsonl"


class CutRecord:
    """Intention: the cuts, a line each, and the judge's word on them, beside the chat's other records."""

    def __init__(self, home) -> None:
        """Intention: the chat learning's folder."""
        self.home = Path(home)

    def add(self, conversation: str, turns: list, start: int, how: str, response: str, agreed, by: str) -> dict:
        """Intention: one cut written: of the conversation's `turns` (their words, in order), those from `start` on
        were the history for `response`; the left-out turns are kept too, so the judge can say whether the cut was
        right. Its key is its place in the file, so the judge's word finds it again."""
        self.home.mkdir(parents=True, exist_ok=True)
        path = self.home / CUTS
        at = self._count(path)
        words = [str(t) for t in turns]
        row = {"key": f"cut:{at}", "conversation": str(conversation), "turns": len(words), "start": int(start),
               "kept": len(words) - int(start), "how": str(how), "history": words[int(start):],
               "left_out": words[:int(start)], "response": str(response),
               "agreed": [str(a) for a in (agreed or ())], "by": str(by)}
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    @staticmethod
    def _count(path: Path) -> int:
        """Intention: how many cuts are written - the next one's number."""
        if not path.is_file():
            return 0
        with path.open("rb") as rows:
            return sum(1 for _ in rows)

    def since(self, at: int, most: int) -> tuple:
        """Intention: (the cuts after line `at`, at most `most`; the line the reading now stands at)."""
        path = self.home / CUTS
        if not path.is_file() or most <= 0:
            return [], int(at)
        found = []
        with path.open(encoding="utf-8") as rows:
            for number, line in enumerate(rows):
                if number < int(at) or not line.strip():
                    continue
                if len(found) >= most:
                    return found, number
                found.append(json.loads(line))
        return found, int(at) + len(found)

    def waiting(self, at: int) -> bool:
        """Intention: whether a cut has been written that the judge has not read."""
        return self._count(self.home / CUTS) > int(at)

    def judged(self, key: str, verdict: str, why: str, judge: str) -> None:
        """Intention: the judge's word on one cut, kept beside the cuts."""
        self.home.mkdir(parents=True, exist_ok=True)
        with (self.home / VERDICTS).open("a", encoding="utf-8") as out:
            out.write(json.dumps({"key": str(key), "verdict": str(verdict), "why": str(why), "judge": str(judge)},
                                 ensure_ascii=False) + "\n")


def line_for(cut: dict, room: int) -> str:
    """Intention: what the judge reads of one cut."""
    said = (f"HISTORY CUT: turns {cut['start'] + 1}-{cut['turns']} of {cut['turns']} were kept as the history for a "
            f"response ({cut['how']}). Left out: {' | '.join(cut.get('left_out') or []) or 'nothing'}. Kept: "
            f"{' | '.join(cut.get('history') or [])}. The response, by {cut['by']}: \"{cut['response']}\"; agreed of "
            f"it: {', '.join(cut['agreed']) or 'nothing'}")
    return " ".join(said.split())[:max(1, int(room))]
