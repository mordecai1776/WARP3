# WARP3/warp2/make/tests/test_a_blind_judge_gives_its_tags_at_the_end.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_blind_judge_gives_its_tags_at_the_end.py
#  Used by   : pytest (and WARP3/CHECK_FIXES.bat).
#  Uses      : warp2/make/judges.py (Judges), warp2/make/judge_sight.py
#              (SightBook, TRUE_QUESTIONS, FALSE_QUESTIONS),
#              warp2/make/ledger.py (make_ledger).
#  Description:
#    A judge whose kept sight is 0 is read by its chances only on a usual
#    judging call; its text answer (tags) is asked only when everyone is
#    asked - the final evaluation. A judge that can see is asked its text as
#    before, and a blind judge with no chance to read is asked its text too.
#  User intention (Andrew, 2026-10-16): "the tag phase should be more shifted
#    to the end in one big lump to speed it up". (2026-11-26): "Then lets go
#    with your decision on 6 and get it like that." - granite (sight 0, ~20
#    min per text answer) gives its tags only at the final evaluation.
#    BUILD_LOG 2256.
# ============================================================================
from __future__ import annotations

import time

from warp2.make.judge_sight import FALSE_QUESTIONS, TRUE_QUESTIONS, SightBook
from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger


class Panel:
    """Intention: stand-in judges; "keen" sees, "blind" says yes to everything; every text ask is kept."""

    def __init__(self, chances=True):
        """Intention: whether the judges give token chances at all; who was asked for text."""
        self.chances, self.texts = chances, []

    def names(self, kind=""):
        """Intention: the two stand-in judges."""
        return ["blind", "keen"]

    def ask(self, model, prompt):
        """Intention: a readable text verdict with a tag, and the ask kept."""
        self.texts.append(model)
        return '{"score": 0.8, "right": true, "tags": ["t"], "why": "", "wrong_items": []}'

    def chance(self, model, prompt):
        """Intention: probes answered by sight (keen) or by habit (blind); the work at 0.8."""
        if not self.chances:
            return None
        if prompt in TRUE_QUESTIONS or prompt in FALSE_QUESTIONS:
            if model == "keen":
                return 0.95 if prompt in TRUE_QUESTIONS else 0.05
            return 0.9
        return 0.8


def _blind_book(state):
    """Intention: the kept sights as the live book holds them - blind at 0, keen seeing, both fresh."""
    now = time.time()
    SightBook(state).write({
        "blind": {"sight": 0.0, "true": [0.9] * 5, "false": [0.9] * 5, "at": now},
        "keen": {"sight": 0.9, "true": [0.95] * 5, "false": [0.05] * 5, "at": now}})


def test_a_blind_judge_is_not_asked_its_text_on_a_usual_call(tmp_path):
    """Intention: the fix - blind gives its chance only; keen is asked its text; the verdict names blind."""
    _blind_book(tmp_path)
    panel = Panel()
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [])
    assert "blind" not in panel.texts and "keen" in panel.texts
    assert verdict["tags_later"] == ["blind"]
    assert verdict["paths"]["blind"] == "options" and "blind" in verdict["by"]
    print(f"\n  [OK] text asked of {panel.texts}; tags later: {verdict['tags_later']}")


def test_at_the_final_evaluation_every_judge_gives_its_tags(tmp_path):
    """Intention: when everyone is asked, the blind judge's text and tags come too."""
    _blind_book(tmp_path)
    panel = Panel()
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [],
                                                                             everyone=True)
    assert "blind" in panel.texts and "blind" in verdict["tags"] and verdict["tags_later"] == []
    print(f"\n  [OK] final evaluation: text asked of {sorted(set(panel.texts))}")


def test_a_blind_judge_with_no_chance_is_asked_its_text(tmp_path):
    """Intention: no chance to read it by - its text is asked as before, so it is not listed unread."""
    _blind_book(tmp_path)
    panel = Panel(chances=False)
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [])
    assert "blind" in panel.texts and "blind" not in verdict["unread"]
    print(f"\n  [OK] no chances: text asked of {sorted(set(panel.texts))}")


def test_with_no_kept_sight_everyone_is_asked_as_before(tmp_path):
    """Intention: no book yet - nobody waits; with no state at all, the same."""
    panel = Panel()
    Judges(panel, make_ledger(tmp_path)).judge("part", "x", "answer", [])
    assert sorted(set(panel.texts)) == ["blind", "keen"]
    print("\n  [OK] no state: both asked their text")
