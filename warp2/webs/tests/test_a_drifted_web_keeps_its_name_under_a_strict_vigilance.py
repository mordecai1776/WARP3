# WARP3/warp2/webs/tests/test_a_drifted_web_keeps_its_name_under_a_strict_vigilance.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_a_drifted_web_keeps_its_name_under_a_strict_vigilance.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/web_tags.py, warp2/webs/settings.py, warp2/webs/meaning_webs.py.
#  Description:
#    The name-keeping bar is its own learned setting, apart from the vigilance
#    (the join bar), and never stricter than it. A web that only drifted keeps
#    its name when this turn's vigilance draw is strict.
#  User intention (muse-1261 / claude-350, 2026-11-05; BUILD_LOG 1271): "the
#    name-keeping bar should be its own learned setting, separate from the
#    vigilance draw" - start forgiving, one number, slow to move.
# ============================================================================
from __future__ import annotations

import json


def test_match_keeps_a_name_at_the_name_bar_not_the_vigilance():
    """Intention: a group sharing 0.5 with an old web keeps its name at name bar 0.3 though the vigilance is 0.7."""
    from warp2.webs import web_tags
    before = {"meaning:old": {"a", "b", "c", "d", "e", "f"}}
    group = ["a", "b", "c", "d", "x", "y"]  # shares 4 of 8 -> 0.5
    tied = web_tags.match(before, [group], 0.7, "meaning", 2)
    assert tied[0][0] != "meaning:old" and tied[0][1] == "meaning:old"
    apart = web_tags.match(before, [group], 0.7, "meaning", 2, name_bar=0.3)
    assert apart == [("meaning:old", "")]


def test_the_name_bar_is_its_own_setting_and_never_above_the_vigilance(tmp_path):
    """Intention: it starts forgiving (0.3), is drawn and learned like the others, and is capped by the vigilance."""
    from warp2.webs import settings
    from warp2.webs.home import folder
    state = tmp_path / "state"
    assert "name_bar" in settings.CANDIDATES and settings.START["name_bar"] == 0.3
    assert settings.name_bar(state, 0.7) == 0.3
    assert settings.name_bar(state, 0.25) == 0.25
    (folder(state) / "tried.json").write_text(json.dumps({"name_bar": 0.4, "vigilance": 0.9}), encoding="utf-8")
    assert settings.name_bar(state, 0.9) == 0.4
    assert "name_bar" in settings.choose(state)


def test_a_meaning_turn_uses_and_records_the_name_bar(tmp_path, monkeypatch):
    """Intention: the meaning turn passes the name bar to match and says it in its record."""
    from warp2.webs import home, meaning_webs, settings, web_tags
    state = tmp_path / "state"
    con = home.db(state)
    with con:
        con.executemany("INSERT OR REPLACE INTO term VALUES (?, ?)",
                        [(f"thing:{i}", "tag:a") for i in range(10)] + [(f"thing:{i}", "tag:b") for i in range(5)])
    con.close()
    monkeypatch.setattr(settings, "value", lambda state_dir, name: {"iceberg": 0.2, "vigilance": 0.9}[name])
    seen = []
    real = web_tags.match
    monkeypatch.setattr(web_tags, "match", lambda *a, **k: seen.append(k.get("name_bar")) or real(*a, **k))
    got = meaning_webs.write(state)
    assert seen == [0.3] and got["name_bar"] == 0.3 and got["vigilance"] == 0.9
