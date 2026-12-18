# WARP3/warp2/models/tests/test_only_internal_models_are_used.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_only_internal_models_are_used.py
#  Used by   : pytest.
#  Uses      : warp2/models/{internal,roster}.py, warp2/models/lifecycle/tend.py,
#              warp2/ask/subconcepts.py, warp2/record/children.py,
#              projects/centering_image/readers.py.
#  Description:
#    With "internal_only": true in models.json:
#      - no Ollama entry is enlisted (each is skipped with its reason) and the
#        internal ones are;
#      - the fleet's tending enlists and pulls nothing from Ollama, and cycles
#        through models the HOUSE can run instead (Andrew 2026-12-17 20:14);
#      - the sub-concept guesses are asked of internal models only, through
#        their own children;
#      - an empty list of picture readers means none (Ollama is not looked for);
#      - rewriting the roster keeps the setting.
#    A child run by children.run_watched is handed the room there is.
#  User intention (Andrew, 2026-11-09 18:49): "we should not use ollama we need
#    to use only internal models from this point that way we have better
#    control of the ram use of the program." (BUILD_LOG 1483.)
# ============================================================================
from __future__ import annotations

import json
import sys
import types

from warp2.models.internal import internal_only, outside

ROSTER = {"internal_only": True, "models": [
    {"name": "qwen3-1.7b", "how": "direct", "path": "C:/m/qwen3-1.7b", "kinds": ["build", "practice"]},
    {"name": "qwen3:1.7b", "how": "ollama", "path": "http://127.0.0.1:11434/api/chat", "kinds": ["build", "practice"]},
    {"name": "off", "how": "direct", "path": "C:/m/off", "kinds": ["practice"], "enabled": False}]}


def _root(tmp_path, roster=ROSTER):
    """Intention: a WARP root holding only a roster."""
    (tmp_path / "models.json").write_text(json.dumps(roster), encoding="utf-8")
    return tmp_path


def test_the_setting_is_read_and_outside_models_are_known(tmp_path):
    """Intention: true only when written true; Ollama is outside, direct is not."""
    assert internal_only(_root(tmp_path))
    assert not internal_only(_root(tmp_path, {"models": []})) and not internal_only(tmp_path / "nowhere")
    assert outside({"how": "ollama"}) and not outside({"how": "direct"})


def test_no_ollama_model_is_enlisted(tmp_path):
    """Intention: the Ollama entry is skipped with its reason; the internal one is enlisted."""
    from warp2.models.roster import assemble
    from warp2.store.store import Store
    from warp2.store.tagnet import TagNet
    root = _root(tmp_path)
    built = assemble(root, TagNet(Store(tmp_path / "store")), with_worker=False)
    fleet, skipped = built["fleet"], built["skipped"]
    assert "qwen3-1.7b" in fleet.names() and "qwen3:1.7b" not in fleet.names()
    assert any(row.get("entry") == "qwen3:1.7b" and "internal" in row.get("why", "") for row in skipped)


def test_tending_takes_nothing_from_ollama(tmp_path):
    """Intention: Ollama is never asked, and with nothing to retire the turn goes to the house's own cycle
    (Andrew 2026-12-17 20:14: "that should be cycling through models"). Before, it said "nothing" and stopped."""
    from warp2.models.lifecycle.tend import Tending
    none_found = types.SimpleNamespace(term_for=lambda kind: "instruct", find=lambda *a, **k: [])
    tend = Tending(_root(tmp_path), tmp_path / "state",
                   fleet=types.SimpleNamespace(names=lambda: [], standing=lambda kind: []),
                   house_scout=none_found)
    tend._job = lambda: {}
    tend._retire_one = lambda: {}
    tend._enlist_held = lambda: (_ for _ in ()).throw(AssertionError("Ollama was asked"))
    tend._scout_one = lambda: (_ for _ in ()).throw(AssertionError("the Ollama scout was asked"))
    said = tend.turn()
    assert said["did"] == "nothing" and "open licence" in said["why"]


def test_guesses_are_asked_of_internal_models_only(tmp_path):
    """Intention: only the internal practice model is offered, and it is asked through its own path."""
    from warp2.ask.subconcepts import LocalAsker
    asked = []
    asker = LocalAsker(_root(tmp_path), opener=lambda *a, **k: (_ for _ in ()).throw(AssertionError("HTTP used")),
                       inside=lambda entry, prompt: asked.append(entry["name"]) or "paw\nclaw")
    assert asker.models() == ["qwen3-1.7b"]
    assert asker.ask("qwen3-1.7b", "parts of a cat") == "paw\nclaw" and asked == ["qwen3-1.7b"]


def test_an_empty_list_of_readers_is_none(tmp_path, monkeypatch):
    """Intention: no reader handed in is "nobody looked"; Ollama is not looked for."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    monkeypatch.syspath_prepend(str(root / "projects" / "centering_image"))
    import readers
    monkeypatch.setattr(readers, "available_readers", lambda *a, **k: (_ for _ in ()).throw(AssertionError("looked")))
    picture = tmp_path / "p.png"
    picture.write_bytes(b"not really a picture")
    said = readers.test_searched_image(picture, "cat", readers=[])
    assert said["passed"] is False and said.get("readers", []) == []


def test_rewriting_the_roster_keeps_the_setting(tmp_path):
    """Intention: write_roster changes the models and keeps "internal_only"."""
    from warp2.models.roster import write_roster
    root = _root(tmp_path)
    write_roster(root / "models.json", [{"name": "x", "how": "direct", "path": "p"}])
    assert internal_only(root) and json.loads((root / "models.json").read_text())["models"][0]["name"] == "x"


def test_a_watched_child_is_handed_the_room(tmp_path, monkeypatch):
    """Intention: the room measured in the parent reaches the child's environment."""
    from warp2.record import children
    import warp2.room.mine as mine
    monkeypatch.setattr(mine, "my_room", lambda: 777 * 2 ** 20)
    monkeypatch.delenv(mine.ROOM_ENV, raising=False)
    got = children.run_watched([sys.executable, "-c", "import os; print(os.environ.get('WARP3_ROOM_BYTES'))"], 60)
    assert str(777 * 2 ** 20) in got["said"]
