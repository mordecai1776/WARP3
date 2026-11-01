# WARP2/warp2/work/side/tests/test_skills_are_honest.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_skills_are_honest.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/work/side/{code,logic,skill_work,
#              turns}.py, warp2/ask/{code,logic}_learning.py (web stubbed).
#  Description:
#    A topic is proven only by code written for exactly it. A topic with no
#    such code becomes build work once, gets no training block, and is
#    proven — with its own code as the training text — only after a test
#    verifies what the build lane wrote. Logic claims no proof backs are
#    taken back from the KG.
#  User intention (Andrew, 2026-09-19):
#    "If shit like that is wrong fix it."
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import pytest

from warp2.work.loop import Loop
from warp2.work.side.code import CodeStep
from warp2.work.side.logic import LogicStep
from warp2.work.side.skill_work import artifact_of


class _Blocks:
    """Intention: catches what would be written as training, instead of writing it."""

    def __init__(self) -> None:
        self.code, self.logic = [], []

    def ingest_code(self, **row):
        self.code.append(row)

    def ingest_logic(self, **row):
        self.logic.append(row)


@pytest.fixture
def machine(tmp_path):
    """Intention: a loop on a tiny tree; no step reaches the web."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: x.\ndef hold(n):\n    return n\n",
                                           encoding="utf-8")
    loop = Loop(root, tmp_path / "state", run_id="honest")
    yield loop
    loop.close()


def _step(cls, loop, topic, monkeypatch):
    """Intention: the real step, with the topic fixed and the thread and blocks caught."""
    import warp2.ask.code_learning as code
    import warp2.ask.logic_learning as logic
    for module, learner in ((code, code.CodeLearning), (logic, logic.LogicLearning)):
        monkeypatch.setattr(learner, "search_online_concept", lambda self, t, timeout=4.0: None)
        monkeypatch.setattr(learner, "pick_next_concept_to_learn", lambda self: ("d", topic))
    shared = SimpleNamespace(loop=loop, root=loop.root, state=loop.state,
                             ingestor=_Blocks(), tell=lambda *a, **k: None)
    return cls(shared), shared.ingestor


def test_a_topic_with_no_recipe_is_built_not_called_proven(machine, monkeypatch):
    """Intention: Bellman-Ford becomes build work once; no training block, no "proven"."""
    step, blocks = _step(CodeStep, machine, "Bellman-Ford algorithm", monkeypatch)
    first, second = step(), step()
    assert first["status"] == "commissioned" and second["status"] == "being_built"
    assert blocks.code == []
    where = artifact_of("code", "Bellman-Ford algorithm")
    assert machine.store.current(subject=where, attr="user_intention")
    assert "skills" in machine.projects.names()


def test_a_built_topic_is_proven_only_once_a_test_verifies_it(machine, monkeypatch):
    """Intention: on disk is a draft; verified_by makes it proven, and its code is the block."""
    step, blocks = _step(CodeStep, machine, "Trie", monkeypatch)
    step()
    where = artifact_of("code", "Trie")
    (machine.root / where).parent.mkdir(parents=True, exist_ok=True)
    (machine.root / where).write_text("def trie():\n    return {}\n", encoding="utf-8")
    assert step()["status"] == "being_built" and blocks.code == []
    machine.store.assert_fact(where, "has", attr="verified_by", value="test_trie.py")
    got = step()
    assert got["status"] == "proven" and got["recipe"] == where
    assert blocks.code[-1]["proven"] is True and "def trie" in blocks.code[-1]["code"]


def test_a_real_recipe_is_proven_with_its_own_code(machine, monkeypatch):
    """Intention: the block says proven, and carries the recipe that ran — it said neither."""
    step, blocks = _step(CodeStep, machine, "Flood fill", monkeypatch)
    assert step()["status"] == "proven"
    assert blocks.code[-1]["proven"] is True
    assert "def prove_flood_fill" in blocks.code[-1]["code"]


def test_logic_claims_no_proof_backs_are_taken_back(machine, monkeypatch):
    """Intention: the old "registry test supports Rule of inference" leaves the live graph."""
    from warp2.store.logic import LogicStore
    logic = LogicStore(machine.store)
    logic.attach("proof:Higher Inverse Logic Web Connector", "concept:Rule of inference",
                 "supports", temp=1.0)
    logic.attach("proof:DPLL Boolean SAT Solver", "concept:Boolean satisfiability problem",
                 "supports", temp=1.0)
    step, blocks = _step(LogicStep, machine, "Modus tollens", monkeypatch)
    got = step()
    assert got["status"] == "commissioned" and got["taken_back"] == 1 and blocks.logic == []
    left = {(t.source, t.target) for t in logic.all_tags() if t.type_name == "supports"}
    assert left == {("proof:DPLL Boolean SAT Solver", "concept:Boolean satisfiability problem")}
