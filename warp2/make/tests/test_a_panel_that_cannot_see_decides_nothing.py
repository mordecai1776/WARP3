# WARP3/warp2/make/tests/test_a_panel_that_cannot_see_decides_nothing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_panel_that_cannot_see_decides_nothing.py
#  Used by   : pytest (and WARP3/CHECK_FIXES.bat).
#  Uses      : warp2/make/judges.py (Judges), warp2/make/judge_sight.py
#              (JudgeSight, sight_of, TRUE_QUESTIONS, FALSE_QUESTIONS),
#              warp2/make/ledger.py (make_ledger).
#  Description:
#    BUILD_LOG 1715. A judge's sight counts only past its own probe noise,
#    and the verdict is a temperature over the whole panel: a judge's unseen
#    part gives one half. So a panel whose sight is all noise sits at one
#    half and passes nothing; before, its weights were scaled by the noise
#    and divided by their own total, so the noise decided (23:31 UTC 11-17).
#  User intention (Andrew, 2026-10-16): temperatures, not bars. (2026-09-25):
#    a judge's output "should be weighted by their competence in said
#    thing". Relay: Muse-1961/1962, Grok-607 - the 23:31 row must not be
#    decided by qwen3's coin flip.
# ============================================================================
from __future__ import annotations

import json

from warp2.make.judge_sight import FALSE_QUESTIONS, TRUE_QUESTIONS, JudgeSight, sight_of
from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger

# Intention: qwen3-1.7b's real probe chances, state/judges/sight.json 2026-11-17 (gap 0.014, noise 0.024).
QWEN3_TRUE = [0.689968, 0.772005, 0.740878, 0.71605, 0.755431]
QWEN3_FALSE = [0.702937, 0.739977, 0.654228, 0.762035, 0.744663]
# Intention: qwen2.5-coder's real probe chances, same book (gap 0.0017, noise 0.0035).
CODER_TRUE = [0.823918, 0.819722, 0.826305, 0.822945, 0.830725]
CODER_FALSE = [0.83121, 0.817568, 0.825792, 0.814721, 0.825814]


class NoisyPanel:
    """Intention: stand-in judges with unreadable text whose probe chances are the house judges' real ones."""

    def __init__(self, on_the_work, probes):
        """Intention: each judge's chance on the work, and its (true, false) probe chances."""
        self.on_the_work, self.probes = on_the_work, probes

    def names(self, kind=""):
        """Intention: every stand-in judge, by name."""
        return sorted(self.on_the_work)

    def ask(self, model, prompt):
        """Intention: words no one can read, so the chances decide."""
        return "I am not sure."

    def chance(self, model, prompt):
        """Intention: a probe answered from the judge's real probe chances; the work by its set chance."""
        true_chances, false_chances = self.probes[model]
        if prompt in TRUE_QUESTIONS:
            return true_chances[TRUE_QUESTIONS.index(prompt)]
        if prompt in FALSE_QUESTIONS:
            return false_chances[FALSE_QUESTIONS.index(prompt)]
        return self.on_the_work[model]


def test_a_gap_inside_its_own_noise_is_no_sight():
    """Intention: qwen3's and the coder's real gaps are smaller than their probe noise; clean probes keep their gap."""
    assert sight_of(QWEN3_TRUE, QWEN3_FALSE) == 0.0
    assert sight_of(CODER_TRUE, CODER_FALSE) == 0.0
    assert abs(sight_of([0.95] * 5, [0.05] * 5) - 0.9) < 1e-9
    print("\n  [OK] qwen3 0.014 and coder 0.0017 inside their noise -> sight 0; clean probes keep 0.90")


def test_the_2331_panel_no_longer_fails_the_work_by_a_coin_flip(tmp_path):
    """Intention: the 23:31 UTC row - coder 0.7048, qwen3 0.4957, both blind - sits at one half, nothing decided."""
    panel = NoisyPanel({"coder": 0.7048, "qwen3": 0.4957},
                       {"coder": (CODER_TRUE, CODER_FALSE), "qwen3": (QWEN3_TRUE, QWEN3_FALSE)})
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("review", "x", "answer", [])
    assert verdict["sight"] == {"coder": 0.0, "qwen3": 0.0}
    assert verdict["score"] == 0.5 and verdict["right"] == 0.5 and verdict["seeing"] == 0.0
    assert verdict["passed"] is False
    print(f"\n  [OK] blind panel: score {verdict['score']}, right {verdict['right']}, seeing {verdict['seeing']}")


def test_a_blind_panel_cannot_pass_work_by_noise(tmp_path):
    """Intention: the old code passed this (noise-scaled weights, 0.9 dominating); the new one sits at one half."""
    panel = NoisyPanel({"qwen3": 0.9, "coder": 0.2},
                       {"coder": (CODER_TRUE, CODER_FALSE), "qwen3": (QWEN3_TRUE, QWEN3_FALSE)})
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [])
    assert verdict["passed"] is False and verdict["score"] == 0.5
    print(f"\n  [OK] blind 0.9 vs blind 0.2: score {verdict['score']}, not passed")


def test_a_judge_that_sees_moves_the_temperature_only_by_what_it_sees(tmp_path):
    """Intention: a keen judge (sight 0.9) at 0.9 beside a blind one at 0.1: 0.5 + 0.9*0.4/2 = 0.68, passed."""
    panel = NoisyPanel({"keen": 0.9, "qwen3": 0.1},
                       {"keen": ([0.95] * 5, [0.05] * 5), "qwen3": (QWEN3_TRUE, QWEN3_FALSE)})
    verdict = Judges(panel, make_ledger(tmp_path), state_dir=tmp_path).judge("part", "x", "answer", [])
    assert abs(verdict["score"] - 0.68) < 1e-3 and abs(verdict["seeing"] - 0.45) < 1e-3
    assert verdict["passed"] is True
    print(f"\n  [OK] keen 0.9 + blind 0.1: score {verdict['score']}, seeing {verdict['seeing']}, passed")


def test_a_sight_kept_before_the_rule_is_read_by_the_rule(tmp_path):
    """Intention: a fresh kept row with sight 0.014 and its probes is read as 0 now, not after six hours."""
    import time
    book = tmp_path / "judges" / "sight.json"
    book.parent.mkdir(parents=True)
    book.write_text(json.dumps({"qwen3": {"sight": 0.014098, "true": QWEN3_TRUE, "false": QWEN3_FALSE,
                                          "at": time.time()}}))

    def no_reader(model, prompt):
        """Intention: the kept row must be used; asking again would be a failure of the test."""
        raise AssertionError("a fresh row must not be asked again")

    assert JudgeSight(tmp_path).of("qwen3", no_reader) == 0.0
    print("\n  [OK] kept 0.014 read again by the noise rule -> 0.0, not asked again")
