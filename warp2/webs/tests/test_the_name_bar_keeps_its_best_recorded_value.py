# WARP2/warp2/webs/tests/test_the_name_bar_keeps_its_best_recorded_value.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/tests/test_the_name_bar_keeps_its_best_recorded_value.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/settings.py, warp2/webs/home.py.
#  Description:
#    The name bar is not drawn fresh each turn: it takes the value with the
#    best record so far and stays put on a tie, because a wrong name-bar value
#    splits names and that does not undo next turn. Other settings still draw.
#  User intention (muse-1263 / claude-351, 2026-11-06; BUILD_LOG 1273): "Use
#    the best-recorded value, not a fresh draw each turn" for the name bar.
# ============================================================================
from __future__ import annotations

import json
import random


def _write(state, name, data):
    """Intention: put a small json file in state/webs."""
    from warp2.webs.home import folder
    (folder(state) / name).write_text(json.dumps(data), encoding="utf-8")


def test_with_no_record_the_name_bar_stays_at_its_start_every_turn(tmp_path):
    """Intention: with nothing learned yet, every turn keeps 0.3; no turn draws 0.2 or 0.4 by chance."""
    from warp2.webs import settings
    state = tmp_path / "state"
    got = {settings.choose(state, random.Random(seed))["name_bar"] for seed in range(40)}
    assert got == {0.3}


def test_the_name_bar_moves_only_to_a_better_record(tmp_path):
    """Intention: 0.4 with the better record is taken every turn; the other settings still vary by draw."""
    from warp2.webs import settings
    state = tmp_path / "state"
    _write(state, "settings.json", {"name_bar": {"0.3": [2.0, 6.0], "0.4": [6.0, 2.0]}})
    turns = [settings.choose(state, random.Random(seed)) for seed in range(40)]
    assert {t["name_bar"] for t in turns} == {0.4}
    assert len({t["vigilance"] for t in turns}) > 1


def test_on_a_tie_the_value_in_force_stays(tmp_path):
    """Intention: a tie does not move the bar; the value in force now is kept."""
    from warp2.webs import settings
    state = tmp_path / "state"
    for seed in range(20):
        _write(state, "tried.json", {"name_bar": 0.2})
        assert settings.choose(state, random.Random(seed))["name_bar"] == 0.2
