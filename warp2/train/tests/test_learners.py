# WARP2/warp2/train/tests/test_learners.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_learners.py
#  Used by   : pytest.
#  Uses      : warp2/train/learners.py, warp2/store/store.py.
#  Description:
#    The default base and every roster entry marked a learner take turns,
#    longest waiting first, each once per corpus; a learner without weights on
#    the machine never gets a turn; the default keeps the skill's own name.
#  User intention (Andrew, 2026-10-08): one more trainable model.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.learners import Learners

ROSTER = [{"name": "qwen2.5-coder-1.5b-instruct", "learner": True},
          {"name": "gemma2:2b", "trainable": False}, {"name": "far-away", "learner": True}]


def _learners(tmp_path, monkeypatch):
    """Intention: a store, the roster above, and weights for every learner but `far-away`."""
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state / "store.db")
    monkeypatch.setattr(Learners, "has_weights", lambda self, name: name != "far-away")
    return Learners(tmp_path, state, store, roster=ROSTER)


def test_who_learns_and_their_keys(tmp_path, monkeypatch):
    """Intention: the default first, marked entries after; the default keeps the plain skill name."""
    learners = _learners(tmp_path, monkeypatch)
    assert learners.names() == ["qwen3-1.7b", "far-away", "qwen2.5-coder-1.5b-instruct"]
    assert Learners.skill_for("qwen3-1.7b", "gate_compliance") == "gate_compliance"
    assert Learners.skill_for("qwen2.5-coder-1.5b-instruct", "gate_compliance") == \
        "gate_compliance__qwen2.5-coder-1.5b-instruct"


def test_they_take_turns_once_per_corpus(tmp_path, monkeypatch):
    """Intention: never-turned first, then the other, then nobody until the corpus changes."""
    learners = _learners(tmp_path, monkeypatch)
    first = learners.next("gate_compliance", "corpus-1")
    learners.took_turn(first[1], "corpus-1")
    second = learners.next("gate_compliance", "corpus-1")
    learners.took_turn(second[1], "corpus-1")
    assert {first[0], second[0]} == {"qwen3-1.7b", "qwen2.5-coder-1.5b-instruct"}
    assert learners.next("gate_compliance", "corpus-1") == ("", "")
    again = learners.next("gate_compliance", "corpus-2")
    assert again[0] == first[0]


def test_the_loop_trains_the_chosen_learner():
    """Intention: wired — the loop asks Learners and passes the base model to the round."""
    from pathlib import Path
    import warp2.work.loop as loop
    text = Path(loop.__file__).read_text(encoding="utf-8")
    assert 'learners.next("gate_compliance", signature)' in text
    assert '"base_model": base_model' in text
