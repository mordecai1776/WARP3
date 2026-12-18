# WARP3/warp2/record/tests/test_a_body_with_no_card_work_takes_no_card_turn.py
# Pathway   : warp2/record/tests/test_a_body_with_no_card_work_takes_no_card_turn.py
#
# Used by   : CHECK_FIXES.bat; pytest warp2/record/tests.
# Uses      : warp2/record/supervisor.py (Supervisor.run - the card turn), warp2/pieces_book/warp_turn.py (PiecesTurn,
#       the body that says it has no card work).
#
# Description: holds the law that a body which says it never touches the graphics card takes no turn on it, so a
# start gate is not held behind processor work - and that a body which says nothing still takes its turn, as before.
# It also holds the declaration true: nothing under warp2/pieces_book/ imports torch.
#
# User intention (Andrew): the start gate keeps the warp from going down on broken code and must judge the code, not
# the machine (BUILD_LOG 1471). Measured 2026-12-16 (3024): a pure-processor step held the card for nearly three
# hours with the gate and every other step behind it, and the gate exists for CUDA memory, which that step cannot
# touch.
from pathlib import Path

from warp2.record.supervisor import Supervisor


class Asked:
    """A stand-in for the card, which records whether a turn on it was asked for."""

    def __init__(self) -> None:
        """Intention: nothing asked yet."""
        self.verbs: list = []

    def step(self, verb: str, stop) -> tuple:
        """Intention: a turn asked for; no mark is given back, which the supervisor takes as nothing to let go."""
        self.verbs.append(str(verb))
        return None, 0.0, []


def _nothing() -> str:
    """Intention: a body that says nothing about the card - the old way."""
    return "done"


class NoCard:
    """Intention: a body that says it never touches the card."""

    uses_card = False

    def __call__(self) -> str:
        """Intention: the work, which is none."""
        return "done"


def _supervisor(tmp_path) -> tuple:
    """Intention: a supervisor of its own, with the card stood in for."""
    from warp2.record.deadline import Deadlines
    from warp2.record.stop import Stop
    sup = Supervisor(Deadlines(tmp_path / "deadlines.json"), Stop(mirror=tmp_path / "stop.flag"),
                     tmp_path / "diagnostics")
    asked = Asked()
    sup.turn = asked
    return sup, asked


def test_a_body_that_says_nothing_still_takes_its_turn_on_the_card(tmp_path):
    """Intention: the old way is untouched - a body that does not say is treated as if it uses the card."""
    sup, asked = _supervisor(tmp_path)
    assert sup.run("says_nothing", _nothing, isolate=True)["outcome"] == "ok"
    assert asked.verbs == ["says_nothing"]


def test_a_body_with_no_card_work_takes_no_turn(tmp_path):
    """Intention: processor work does not hold the card, so a start gate is not held behind it."""
    sup, asked = _supervisor(tmp_path)
    assert sup.run("no_card_work", NoCard(), isolate=True)["outcome"] == "ok"
    assert asked.verbs == []


def test_the_pieces_book_turn_says_it_has_no_card_work_and_that_is_true():
    """Intention: the declaration is only safe while nothing under it reaches for the card - so the law is held here,
    on the files themselves, and a worker who adds torch to the pieces book breaks this test and not the warp."""
    from warp2.pieces_book.warp_turn import PiecesTurn
    assert PiecesTurn.uses_card is False
    # Intention: an IMPORT of torch, not the word - this very law is written out in the pieces book's own note.
    import re
    reaches = re.compile(r"^\s*(?:import torch|from torch)", re.M)
    here = Path(__file__).resolve().parents[2] / "pieces_book"
    reaching = [f.name for f in here.rglob("*.py") if reaches.search(f.read_text(encoding="utf-8", errors="replace"))]
    assert reaching == []
