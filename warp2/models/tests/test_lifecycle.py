# WARP2/warp2/models/tests/test_lifecycle.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_lifecycle.py
#  Used by   : pytest.
#  Uses      : warp2/models/lifecycle/{worth,scout,cold,roster_edit,tend}.py.
#  Description:
#    A model is only unworthy when it fails at everything it is for with a
#    capable peer in each; the scout only offers untried models that fit; the
#    cold store keeps scores for good and clears the worst weights first; a
#    turn makes at most one change.
#  User intention (Andrew, 2026-09-23): "look for new models ... and remove
#    models that are deemed not worthy to keep."
# ============================================================================
from __future__ import annotations

import gzip
import json

from warp2.models.lifecycle.cold import ColdStore
from warp2.models.lifecycle.roster_edit import RosterEdit
from warp2.models.lifecycle.scout import Scout
from warp2.models.lifecycle.tend import Tending
from warp2.models.lifecycle.worth import Worth


class Fleet:
    """Intention: a scoreboard from a table — {model: {kind: (trials, performance)}}."""

    def __init__(self, table) -> None:
        self.table = table

    def names(self, kind=""):
        return sorted(m for m, kinds in self.table.items() if not kind or kind in kinds)

    def standing(self, kind=""):
        return [{"model": m, "trials": self.table[m][kind][0], "performance": self.table[m][kind][1],
                 "weight": 0} for m in self.names(kind)]


def roster(*names, role="worker"):
    return [{"name": n, "kinds": ["build"], "role": role, "how": "ollama"} for n in names]


def test_failing_everywhere_with_a_capable_peer_is_unworthy():
    fleet = Fleet({"bad": {"build": (9, 120)}, "good": {"build": (9, 700)}})
    assert Worth(fleet, roster("bad", "good")).verdict("bad")["verdict"] == "unworthy"
    assert Worth(fleet, roster("bad", "good")).verdict("good")["verdict"] == "keep"


def test_still_learning_and_last_one_standing_are_kept():
    few = Fleet({"new": {"build": (2, 50)}, "good": {"build": (9, 700)}})
    assert Worth(few, roster("new", "good")).verdict("new")["verdict"] == "learning"
    alone = Fleet({"bad": {"build": (9, 120)}, "also": {"build": (9, 150)}})
    assert Worth(alone, roster("bad", "also")).verdict("bad")["verdict"] == "keep"


def test_the_fallback_is_never_retired():
    fleet = Fleet({"fallback": {"build": (9, 10)}, "good": {"build": (9, 700)}})
    rows = roster("good") + [{"name": "fallback", "kinds": ["build"], "role": "emergency_fallback"}]
    assert Worth(fleet, rows).verdict("fallback")["verdict"] == "keep"


def test_the_scout_offers_only_untried_models_that_fit():
    pages = {
        "list": [{"id": "big/Coder-GGUF", "downloads": 9}, {"id": "small/Coder-GGUF", "downloads": 5},
                 {"id": "tried/Coder-GGUF", "downloads": 3}],
        "big/Coder-GGUF": [{"path": "c-Q4_K_M.gguf", "lfs": {"size": 9_000}}],
        "small/Coder-GGUF": [{"path": "c-Q8_0.gguf", "size": 900}, {"path": "c-Q4_K_M.gguf", "size": 500}],
    }

    def get(url):
        for key, value in pages.items():
            if key != "list" and key in url:
                return value
        return pages["list"]
    found = Scout(get=get).find("coder", 1_000, known={"hf.co/tried/Coder-GGUF:Q4_K_M"})
    assert found == [{"name": "hf.co/small/Coder-GGUF:Q4_K_M", "repo": "small/Coder-GGUF", "quant": "Q4_K_M",
                      "bytes": 500, "downloads": 5, "term": "coder"}]


def test_cold_keeps_scores_and_clears_the_worst_weights_first(tmp_path):
    cold = ColdStore(tmp_path / "cold")
    for name, perf in (("worst", 50), ("better", 180)):
        weights = tmp_path / f"{name}.gguf"
        weights.write_bytes(b"x" * 10_000)
        cold.keep(name, str(weights), {"build": {"performance": perf}}, {"name": name})
    rows = json.loads((tmp_path / "cold" / "index.json").read_text())
    assert gzip.open(rows["worst"]["file"]).read() == b"x" * 10_000
    cleared = cold.make_room(needed=1, free_now=0)
    assert cleared == ["worst"]
    rows = json.loads((tmp_path / "cold" / "index.json").read_text())
    assert rows["worst"]["scores"] == {"build": {"performance": 50}} and rows["better"]["file"]


def _tree(tmp_path, rows):
    (tmp_path / "models.json").write_text(json.dumps({"models": rows}), encoding="utf-8")
    return tmp_path


class Server:
    """Intention: an Ollama that holds what it is told to and starts nothing."""
    base = "http://127.0.0.1:11434"

    def __init__(self, held=None):
        self._held = held or {}

    def held(self):
        return dict(self._held)


def test_a_model_ollama_already_holds_is_enlisted_before_anything_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr("warp2.models.lifecycle.cold.cold_home", lambda: tmp_path / "cold")
    root = _tree(tmp_path, roster("good"))
    fleet = Fleet({"good": {"build": (9, 700)}})
    said = Tending(root, tmp_path / "state", fleet, ollama=Server({"good": 1, "phi5:mini": 2})).turn()
    assert said == {"did": "enlisted", "model": "phi5:mini", "why": "Ollama held it and the roster did not"}
    names = [r["name"] for r in RosterEdit(root).entries()]
    assert names == ["good", "phi5:mini"]


def test_an_unworthy_model_is_turned_off_with_its_reason(tmp_path, monkeypatch):
    monkeypatch.setattr("warp2.models.lifecycle.cold.cold_home", lambda: tmp_path / "cold")
    root = _tree(tmp_path, [{"name": "bad", "kinds": ["build"], "how": "direct"},
                            {"name": "good", "kinds": ["build"], "how": "direct"}])
    fleet = Fleet({"bad": {"build": (9, 120)}, "good": {"build": (9, 700)}})
    said = Tending(root, tmp_path / "state", fleet, ollama=Server()).turn()
    assert said["did"] == "retired" and said["model"] == "bad"
    bad = [r for r in RosterEdit(root).entries() if r["name"] == "bad"][0]
    assert bad["enabled"] is False and "failing" in bad["disabled_reason"]
    assert "bad" in ColdStore(tmp_path / "cold").names()


def test_nothing_new_is_pulled_while_a_candidate_is_still_being_tried(tmp_path, monkeypatch):
    monkeypatch.setattr("warp2.models.lifecycle.cold.cold_home", lambda: tmp_path / "cold")
    rows = roster("good") + roster("hf.co/x/y:Q4_K_M", role="candidate")
    root = _tree(tmp_path, rows)
    fleet = Fleet({"good": {"build": (9, 700)}, "hf.co/x/y:Q4_K_M": {"build": (1, 500)}})
    said = Tending(root, tmp_path / "state", fleet, ollama=Server({"good": 1, "hf.co/x/y:Q4_K_M": 1})).turn()
    assert said["did"] == "nothing" and "still being tried" in said["why"]
