# WARP3/warp2/make/tests/test_a_torn_sight_book_is_left_as_it_is.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_torn_sight_book_is_left_as_it_is.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/make/judges.py, warp2/make/judge_sight.py, warp2/make/ledger.py.
#  Description:
#    BUILD_LOG 1712. The judges' sight book (state/judges/sight.json) is a kept
#    file: when it cannot be read it is left exactly as it is - never written
#    over with a fresh book - and the verdict still comes, with that judge's
#    weight as it was. A reader that fails is noted by Judges._sight, not
#    swallowed inside judge_sight.py. And judge_sight.py adds no fault of the
#    known kinds (the start gate stopped the warp on 1708's two quiet catches).
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind."
#    (2026-11-07 04:01): look for errors like these "and make sure that all of
#    the automations follow that."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger

ROOT = Path(__file__).resolve().parents[3]


class Panel:
    """Intention: stand-in judges read only by their chances; "broken" fails when asked."""

    def __init__(self, on_the_work):
        """Intention: each judge's chance of yes on the work itself."""
        self.on_the_work = on_the_work

    def names(self, kind=""):
        """Intention: every stand-in judge, by name."""
        return sorted(self.on_the_work)

    def ask(self, model, prompt):
        """Intention: words no one can read, so the chances decide."""
        return "I am not sure."

    def chance(self, model, prompt):
        """Intention: probes answered by habit; "broken" cannot be read at all."""
        from warp2.make.judge_sight import FALSE_QUESTIONS, TRUE_QUESTIONS
        if prompt in TRUE_QUESTIONS or prompt in FALSE_QUESTIONS:
            if model == "broken":
                raise RuntimeError("the house did not answer")
            return 0.9
        return self.on_the_work[model]


def test_a_torn_sight_book_is_not_written_over_and_the_verdict_still_comes(tmp_path):
    """Intention: an unreadable sight.json stays byte for byte; the verdict is given with no sight read."""
    book = tmp_path / "judges" / "sight.json"
    book.parent.mkdir(parents=True)
    book.write_text('{"keen": {"sight": 0.9', encoding="utf-8")
    verdict = Judges(Panel({"blind": 0.9, "keen": 0.2}), make_ledger(tmp_path), state_dir=tmp_path).judge(
        "part", "x", "answer", [])
    assert book.read_text(encoding="utf-8") == '{"keen": {"sight": 0.9', "the torn book was written over"
    assert verdict["sight"] == {}
    print(f"\n  [OK] torn book left as it was; verdict {verdict['score']:.2f} with no sight")


def test_a_judge_whose_reader_fails_is_left_out_of_the_sight(tmp_path):
    """Intention: the failing reader rises to Judges._sight (noted there); the other judge's sight is kept."""
    verdict = Judges(Panel({"blind": 0.9, "broken": 0.2}), make_ledger(tmp_path), state_dir=tmp_path).judge(
        "part", "x", "answer", [])
    assert "broken" not in verdict["sight"] and verdict["sight"]["blind"] == 0.0
    print(f"\n  [OK] sight {verdict['sight']}")


def test_judge_sight_adds_no_fault_of_the_known_kinds():
    """Intention: no quiet catch and no kept file read by hand in judge_sight.py."""
    from warp2.builders import faults
    found = faults.faults_in(ROOT / "warp2" / "make" / "judge_sight.py")
    assert found == [], found
    print("\n  [OK] judge_sight.py: no faults")
