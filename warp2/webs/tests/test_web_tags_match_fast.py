# WARP3/warp2/webs/tests/test_web_tags_match_fast.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_web_tags_match_fast.py
#  Used by   : pytest (warp2/run_tests.py).
#  Uses      : warp2/webs/web_tags.py (match).
#  Description:
#    BUILD_LOG 696. assemble_webs grew from 4 min to 20 min to stuck (2026-10-26),
#    inside web_tags.match, which compared every group with every old web.
#    1) match must not compare a group with old webs it shares nothing with.
#    2) match must give the same answer as the old every-pair matching.
#  User intention (Andrew, 2026-10-16): the warp keeps working; Claude fixes
#    what stalls it.
# ============================================================================
import importlib.util
import pathlib
import random

from warp2.webs import web_tags

OLD = pathlib.Path(__file__).resolve().parents[3] / "archive" / "2026-10-26_web_tags_match_speed" / "web_tags.py"


def _old_match():
    """Intention: the archived every-pair match, as the reference answer."""
    spec = importlib.util.spec_from_file_location("old_web_tags", OLD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.match


def test_match_skips_webs_that_share_nothing(monkeypatch):
    calls = []
    real = web_tags.overlap
    monkeypatch.setattr(web_tags, "overlap", lambda a, b: calls.append(1) or real(a, b))
    before = {f"old{i}": {f"a{i}", f"b{i}"} for i in range(200)}
    groups = [[f"x{i}", f"y{i}"] for i in range(200)] + [["a5", "b5"]]
    out = web_tags.match(before, groups, 0.5, "meaning", 1)
    assert out[-1] == ("old5", "")
    assert len(calls) < 1000, f"{len(calls)} overlap checks for 201 groups x 200 webs"


def test_match_gives_the_old_answer():
    if not OLD.exists():
        return
    old = _old_match()
    rnd = random.Random(7)
    things = [f"t{i}" for i in range(40)]
    for trial in range(60):
        before = {f"w{j}": set(rnd.sample(things, rnd.randint(1, 8))) for j in range(rnd.randint(0, 15))}
        groups = [rnd.sample(things, rnd.randint(0, 8)) for _ in range(rnd.randint(0, 15))]
        for vig in (0.3, 0.5, 0.9, 0.0):
            assert web_tags.match(before, groups, vig, "use", trial) == old(before, groups, vig, "use", trial)
