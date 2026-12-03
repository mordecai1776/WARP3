# WARP3/warp2/store/tests/test_current_value.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_current_value.py
#  Used by   : pytest (warp2/run_tests.py).
#  Uses      : warp2/store/store.py (Store), warp2/store/projects.py (Projects).
#  Description: `current(attr=, value=)` answers one value of an attribute, with the last statement winning,
#    and Projects.names() asks that narrow question (BUILD_LOG 932).
#  User intention (Andrew, 2026-10-29): "make sure the dataset curation system is in and working" — the
#    picture pull spent its turns finding one project row among every kind row.
# ============================================================================
"""The narrow kind question."""
from warp2.store.store import Store
from warp2.store.projects import Projects


def _store(tmp_path):
    return Store(tmp_path / "state", view_path=tmp_path / "view.sqlite3")


def test_current_by_value_is_the_last_statement_only(tmp_path):
    store = _store(tmp_path)
    store.assert_fact("thing:a", "has", attr="kind", value="project")
    store.assert_fact("thing:b", "has", attr="kind", value="lease")
    store.assert_fact("thing:c", "has", attr="kind", value="project")
    store.assert_fact("thing:c", "has", attr="kind", value="recipe")
    got = sorted(f["subject"] for f in store.current(attr="kind", value="project"))
    assert got == ["thing:a"], got
    assert [f["subject"] for f in store.current(attr="kind", value="recipe")] == ["thing:c"]
    assert store.current(attr="kind", value="nothing") == []


def test_project_names_come_from_the_narrow_question(tmp_path, monkeypatch):
    store = _store(tmp_path)
    store.assert_fact("project:p", "has", attr="kind", value="project")
    store.assert_fact("project:p", "has", attr="name", value="P")
    store.assert_fact("thing:x", "has", attr="kind", value="lease")
    asked = []
    real = store.current

    def spy(*a, **k):
        asked.append(k)
        return real(*a, **k)
    monkeypatch.setattr(store, "current", spy)
    assert Projects(store, tmp_path).names() == ["P"]
    assert any(k.get("attr") == "kind" and k.get("value") == "project" for k in asked), asked
    assert not any(k.get("attr") == "kind" and "value" not in k for k in asked), asked
