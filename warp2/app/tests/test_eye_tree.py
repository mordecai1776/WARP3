# WARP2/warp2/app/tests/test_eye_tree.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/app/tests/test_eye_tree.py
#  Used by   : pytest.
#  Uses      : warp2/app/pages/eye_tree.py, warp2/app/parts/{tree_view,
#              relation_bars,tiles}.py, projects/behemoth_eye/eye/hierarchy
#              (summary), eye/relations/ (RelationBook), PySide6,
#              qfluentwidgets (skipped where they are not installed).
#  Description:
#    The Eye tree tab reads the hierarchy the Eye writes and draws it: every
#    group a dot, the opposite cut marked, a picked group's facts and ties,
#    the strongest relations, one name with its mix; and down the right,
#    what the Eye uses now — its group ringed in the tree, and a click on a
#    name going there; and a web in use too big to read is walked one name
#    at a time, found by name, and drawn whole on ask.
#  User intention (Andrew, 2026-09-25): "Add an Eye tree tab" — "with more of
#    a visuals centered concept".
# ============================================================================
from __future__ import annotations

import json
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "projects"), str(ROOT / "projects" / "behemoth_eye" / "eye" / "tests")]


@pytest.fixture(scope="module")
def app():
    """Intention: one Qt application, as the other window tests make it."""
    pytest.importorskip("PySide6")
    pytest.importorskip("qfluentwidgets")
    pytest.importorskip("torch")
    from PySide6.QtWidgets import QApplication
    application = QApplication.instance() or QApplication([])
    from warp2.app import theme
    theme.apply()
    return application


def _written(state: Path) -> None:
    """Intention: the hierarchy of two kinds with their opposites, written where the Eye writes it."""
    from behemoth_eye.eye.hierarchy import Hierarchy, summary
    from behemoth_eye.eye.relations import RelationBook
    from test_hierarchy import _book, _Deps
    book = _book()
    h = Hierarchy("concepts")
    h.update(book, _Deps())
    from behemoth_eye.eye.relations.link import Link
    eye = types.SimpleNamespace(concept_relations=book, concept_hierarchy=h,
                                action_relations=RelationBook(), action_hierarchy=Hierarchy("actions"),
                                concepts=types.SimpleNamespace(pairs={}), concept_link=Link())
    home = state / "models" / "eye"
    home.mkdir(parents=True, exist_ok=True)
    (home / "hierarchy.json").write_text(json.dumps(summary(eye)), encoding="utf-8")


def test_the_eye_tree_tab_draws_the_hierarchy_the_eye_wrote(app, tmp_path):
    from warp2.app.pages.eye_tree import EyeTreePage
    state = tmp_path / "state"
    _written(state)
    feed = types.SimpleNamespace(state=state, root=ROOT)
    from PySide6.QtCore import QObject, Signal

    class Standing(QObject):
        """Intention: the feed's quick reading, as the window has it."""
        standing = Signal(dict)
    ticks = Standing()
    feed.standing = ticks.standing
    (state / "models" / "eye" / "now.json").write_text(json.dumps(
        {"at": time.time(), "kind": "look", "piece": "piece 9", "gap": 0.2, "quiet": False, "made": [],
         "cycles": [[0, ["hot", "warm"]]], "actions": []}), encoding="utf-8")
    whole = EyeTreePage(feed)
    whole.show()
    whole.now.show()
    page = whole.view
    page.draw({})
    end = time.time() + 20
    while time.time() < end and not page.tree.dots:
        app.processEvents()
        time.sleep(0.05)
    assert len(page.tree.dots) == 7
    assert page.cards["opposite"].value.text() == "2"
    assert page.ties.rows and any(v < 0 for _w, v in page.ties.rows) and any(v > 0 for _w, v in page.ties.rows)
    ties = len(page.ties.rows)
    ticks.standing.emit({})
    end = time.time() + 20
    while time.time() < end and not whole.now.in_use_groups:
        app.processEvents()
        time.sleep(0.05)
    heat = next(u for u, d in page.tree.dots.items() if d.pen().color().name() == "#facc15")
    assert whole.now.in_use_groups == [heat] and "cycle 0" in whole.now.used.text()
    whole.now._went("n:cold")
    assert page.name_pick.currentText() == "cold"
    page.name_pick.setCurrentText("hot")
    assert page.name_ties.rows and page.mix_bars.rows
    page.switch.setCurrentItem("actions")
    page._side("actions")
    assert not page.tree.dots
    print(f"\n  [OK] {7} groups drawn, 2 opposite cuts, {ties} ties as bars; hot's mix shown; "
          f"in use now: hot and warm ringed, and a click on cold went there")
    whole.close()


def test_a_large_web_in_use_is_walked_one_name_at_a_time_and_found_by_name(app, tmp_path):
    from warp2.app.parts.eye_now import EyeNow
    state = tmp_path / "state"
    home = state / "models" / "eye"
    home.mkdir(parents=True)
    names = [f"part: thing {i}" for i in range(120)]
    relations = [[names[i], names[(i * 7 + 3) % 120], 0.6 if i % 2 else -0.5, 40.0] for i in range(120)]
    view = EyeNow(state)
    view.resize(320, 900)
    view.show()
    view.set_side({"tree": {"uid": 0, "members": names, "sides": []}, "relations": relations})
    view._fill({"at": time.time(), "kind": "look", "piece": "piece 1", "gap": 0.5, "made": [],
                "cycles": [[0, names[:60]], [1, names[60:]]], "actions": []})
    app.processEvents()
    first = view.web.focus
    assert first and len(view.web.dots) < 120, "too many to read: the web is walked"
    assert "fired" in view.used.text() and view.names.count() == 120
    other = next(n for n in view.web.dots if n != first)
    view._walk(other)
    assert view.web.focus == other
    view.find.setText("thing 11")
    shown = [view.names.item(i).text() for i in range(view.names.count()) if not view.names.item(i).isHidden()]
    assert shown and all("thing 11" in s for s in shown)
    view._went("w:whole")
    assert len(view.web.dots) == 120
    print(f"\n  [OK] 120 names in use: walked from {first} to {other} ({len(shown)} found by 'thing 11'); whole on ask")
    view.close()


def test_signed_web_keeps_one_edge_per_pair_and_refreshes_values(app):
    """Intention: repeated and reverse relations draw once, and redraws use the new observations."""
    from warp2.app.parts.eye_web import EyeWeb, SignedLink
    view = EyeWeb()
    relations = [["a", "b", -0.5, 1], ["b", "a", -0.5, 1], ["a", "b", -0.5, 1]]
    view.show_web(["a", "b"], relations, ["a", "b"], whole=True)
    links = [item for item in view.scene().items() if isinstance(item, SignedLink)]
    assert len(links) == 1 and links[0].value == -0.5
    view.show_web(["a", "b"], [["a", "b", 0.75, 1]], ["a", "b"], whole=True)
    links = [item for item in view.scene().items() if isinstance(item, SignedLink)]
    assert len(links) == 1 and links[0].value == 0.75
    view.close()


def test_signed_web_can_expand_again_after_collapsing(app):
    """Intention: drawing-time deduplication must not hide an edge removed by navigation."""
    from warp2.app.parts.eye_web import EyeWeb
    view = EyeWeb()
    view.show_web(["a"], [], ["a"], whole=True)
    nodes, edges = [{"id": "b", "label": "b"}], [("a", "b", "tie")]
    assert view.expand("a", nodes, edges) == 1
    view.expand("a", [], [("b", "a", "tie")])
    assert len(view.dots["a"].links) == 1
    assert view.collapse("a") == 1
    assert not view.dots["a"].links
    assert view.expand("a", nodes, edges) == 1
    assert len(view.dots["a"].links) == 1
    view.close()


def test_deferred_scale_is_shown_as_prior_or_unknown(app, tmp_path):
    """Intention: a retained display measurement cannot appear newly measured after a lazy save."""
    from warp2.app.pages.eye_tree import EyeTreeView
    view = EyeTreeView(types.SimpleNamespace(state=tmp_path, root=ROOT))
    known = {"closest_real": 0.4, "usual_real": 0.8, "too_close": [],
             "current": False, "deferred_pairs": 7}
    view._fill({"concepts": {"space": known}})
    assert view.cards["spacing"].value.text() == "0.40"
    assert "prior scale" in view.cards["spacing"].caption.text()
    assert "7 pairs deferred" in view.cards["close"].caption.text()
    known["closest_real"] = None
    view._fill({"concepts": {"space": known}})
    assert view.cards["close"].value.text() == "—"
    assert "unmeasured" in view.cards["spacing"].caption.text()
    known["current"] = True
    view._fill({"concepts": {"space": known}})
    assert view.cards["close"].caption.text() == "models to merge"
    view.close()
