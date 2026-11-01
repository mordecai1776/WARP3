# WARP2/warp2/models/tests/test_roster.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_roster.py
#  Used by   : pytest.
#  Uses      : warp2/models/roster.py.
#  Description:
#    The roster held to one rule: a machine with no models, or a roster with a
#    mistake in it, still starts.
#  User intention (Andrew):
#    Which models exist is a fact about his machine, not about the system, so
#    it lives in a file he edits — and a file a person edits by hand is the one
#    most likely to have a mistake in it.
# ============================================================================
from __future__ import annotations

import json

from warp2.models.roster import ROSTER, assemble, read
from warp2.store.store import Store
from warp2.store.tagnet import TagNet


def _tagnet(tmp_path):
    store = Store(tmp_path / "state", run="roster", view_path=tmp_path / "view.sqlite3")
    return TagNet(store)


def _write(root, models):
    root.mkdir(parents=True, exist_ok=True)
    (root / ROSTER).write_text(json.dumps({"models": models}), encoding="utf-8")


def test_a_machine_with_no_models_still_starts(tmp_path):
    """Intention: most of this tree is tested where there are no models at all,
    and a system that refused to start without one would be untestable
    everywhere except the single place it runs."""
    root = tmp_path / "tree"
    root.mkdir()
    built = assemble(root, _tagnet(tmp_path))
    assert built["models"] == []
    assert built["worker"] is None
    assert read(root) == []
    # And it says what to write, rather than making a person read the code.
    assert built["write_this_to"].endswith(ROSTER)
    assert built["example"]["models"][0]["how"] == "http"


def test_the_roster_becomes_a_fleet(tmp_path):
    root = tmp_path / "tree"
    _write(root, [
        {"name": "local-7b", "how": "http",
         "url": "http://127.0.0.1:8080/v1/chat/completions",
         "kinds": ["build", "test"]},
        {"name": "a-script", "how": "command", "argv": ["true"], "kinds": ["describe"]},
    ])
    built = assemble(root, _tagnet(tmp_path))
    assert built["models"] == ["a-script", "local-7b"]
    assert built["worker"] is not None
    assert built["fleet"].names("build") == ["local-7b"]


def test_one_bad_line_does_not_take_the_whole_thing_down(tmp_path):
    """Intention: the same rule as everywhere else here, applied to the file a
    person edits by hand. A model that cannot be understood is skipped WITH ITS
    REASON, and the ones that can be understood still run."""
    root = tmp_path / "tree"
    _write(root, [
        {"name": "fine", "how": "command", "argv": ["true"]},
        {"name": "no-way-to-reach-it", "how": "carrier-pigeon"},
        {"how": "command", "argv": ["true"]},
    ])
    built = assemble(root, _tagnet(tmp_path))
    assert built["models"] == ["fine"]
    assert [entry["why"] for entry in built["skipped"]] == [
        "cannot reach it: how='carrier-pigeon'", "no name"]


def test_a_roster_that_is_not_json_is_not_a_crash(tmp_path):
    # Intention: a half-saved file is a thing that happens. It means "no
    # models", which is a state the system already knows how to be in.
    root = tmp_path / "tree"
    root.mkdir()
    (root / ROSTER).write_text("{ this is not json", encoding="utf-8")
    assert read(root) == []
    assert assemble(root, _tagnet(tmp_path))["worker"] is None


def test_the_roster_is_written_whole_or_not_at_all(tmp_path):
    """DEFECT 42 — A TORN ROSTER LOOKS LIKE A FORGOTTEN ONE.

    Intention: it was written with `write_text`, which truncates before it
    writes, so an interrupted write leaves an empty or half-written
    models.json. The machine then reports "no models, so nothing can do the
    work" — which reads like a configuration somebody never made rather than a
    file that was torn, and on a tree that lives on OneDrive that is not
    hypothetical.
    """
    from warp2.models.roster import ROSTER, read, write_roster

    path = tmp_path / ROSTER
    write_roster(path, [{"name": "first", "how": "direct"}])
    assert [entry["name"] for entry in read(tmp_path)] == ["first"]
    # The replacement is atomic: the old content is never a truncated file.
    write_roster(path, [{"name": "second", "how": "direct"}])
    assert [entry["name"] for entry in read(tmp_path)] == ["second"]


def test_the_roster_has_one_owner(tmp_path):
    """DEFECT 41 — TWO OWNERS OF THE FILE EVERYTHING DEPENDS ON.

    Intention: `train/projects.py` hardcoded the name `models.json`,
    re-implemented reading it, and wrote it back itself — so the roster had two
    parsers and a change to its shape in one was invisible to the other. It
    goes through the roster's own door now, which is the boundary rule this
    tree already holds for the store, applied to the other file the machine
    cannot run without.
    """
    from warp2.models.roster import ROSTER, read
    from warp2.train.projects import register_candidate_model

    (tmp_path / ROSTER).write_text('{"models": [{"name": "already", "how": "direct"}]}',
                                   encoding="utf-8")
    register_candidate_model(tmp_path, "new-one", "qwen3-1.7b")
    names = [entry["name"] for entry in read(tmp_path)]
    assert names == ["already", "new-one"]
