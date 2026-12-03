# WARP3/warp2/make/tests/test_a_judge_that_cannot_tell_true_from_false_counts_little.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_judge_that_cannot_tell_true_from_false_counts_little.py
#  Used by   : pytest (and WARP3/CHECK_FIXES.bat).
#  Uses      : warp2/make/judges.py (Judges), warp2/make/judge_sight.py
#              (JudgeSight, TRUE_QUESTIONS, FALSE_QUESTIONS),
#              warp2/make/ledger.py (make_ledger).
#  Description:
#    A judge read by its chances counts as far as it can tell plainly true
#    questions from plainly false ones (its sight). Two judges that say "yes"
#    to everything no longer outvote one that can see; the sight is kept in
#    the state and not asked again while it is fresh; with no state the
#    verdict is weighed as before.
#  User intention (Andrew, 2026-09-25): a judge's output "should be weighted
#    by their competence in said thing". (2026-10-16): temperatures, not bars.
#    Measured 2026-11-17 (state/control/commands/out/hc_1910.txt): every house
#    judge said "yes" 0.70-0.98 to true and false alike (BUILD_LOG 1708).
# ============================================================================
from __future__ import annotations

from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger


class Panel:
    """Intention: stand-in judges whose text is unreadable; "keen" sees, "blind" ones say yes to everything."""

    def __init__(self, on_the_work):
        """Intention: each judge's chance of yes on the work itself; every question asked is kept."""
        self.on_the_work, self.asked = on_the_work, []

    def names(self, kind=""):
        """Intention: every stand-in judge, by name."""
        return sorted(self.on_the_work)

    def ask(self, model, prompt):
        """Intention: words no one can read, so the chances decide."""
        return "I am not sure."

    def chance(self, model, prompt):
        """Intention: a probe answered by sight (keen) or by habit (blind); the work by its set chance."""
        from warp2.make.judge_sight import FALSE_QUESTIONS, TRUE_QUESTIONS
        self.asked.append((model, prompt))
        if prompt in TRUE_QUESTIONS or prompt in FALSE_QUESTIONS:
            if model.startswith("keen"):
                return 0.95 if prompt in TRUE_QUESTIONS else 0.05
            return 0.9
        return self.on_the_work[model]


def test_two_blind_judges_no_longer_outvote_one_that_sees(tmp_path):
    """Intention: the fix - two yes-to-everything judges at 0.9 against a seeing one at 0.2: the seeing one decides."""
    panel = Panel({"blind_a": 0.9, "blind_b": 0.9, "keen": 0.2})
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [])
    assert verdict["sight"]["blind_a"] == 0.0 and verdict["sight"]["blind_b"] == 0.0
    assert abs(verdict["sight"]["keen"] - 0.9) < 1e-6
    assert verdict["passed"] is False and verdict["score"] < 0.5
    print(f"\n  [OK] sight keen {verdict['sight']['keen']:.2f}, blind 0.00; verdict {verdict['score']:.2f}, not passed")


def test_the_sight_is_kept_and_not_asked_again_while_fresh(tmp_path):
    """Intention: the probes are asked once per judge; a second verdict reads the kept sight."""
    from warp2.make.judge_sight import FALSE_QUESTIONS, TRUE_QUESTIONS
    panel = Panel({"blind_a": 0.9, "keen": 0.2})
    judges = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path)
    judges.judge("part", "x", "answer", [])
    probes = [p for _, p in panel.asked if p in TRUE_QUESTIONS or p in FALSE_QUESTIONS]
    assert len(probes) == 2 * (len(TRUE_QUESTIONS) + len(FALSE_QUESTIONS))
    judges.judge("part", "y", "answer two", [])
    again = [p for _, p in panel.asked if p in TRUE_QUESTIONS or p in FALSE_QUESTIONS]
    assert len(again) == len(probes), "a fresh sight is read from the state, not asked again"
    assert (tmp_path / "judges" / "sight.json").is_file()
    print(f"\n  [OK] {len(probes)} probes asked once; the second verdict read the kept sight")


def test_with_no_state_the_verdict_is_weighed_as_before(tmp_path):
    """Intention: no state, no sight - the same panel passes as it did before 1708."""
    panel = Panel({"blind_a": 0.9, "blind_b": 0.9, "keen": 0.2})
    verdict = Judges(panel, make_ledger(tmp_path)).judge("part", "x", "answer", [])
    assert verdict["sight"] == {} and verdict["passed"] is True
    print(f"\n  [OK] with no state: verdict {verdict['score']:.2f}, passed as before")
