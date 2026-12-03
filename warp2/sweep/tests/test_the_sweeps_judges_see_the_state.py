# WARP3/warp2/sweep/tests/test_the_sweeps_judges_see_the_state.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/tests/test_the_sweeps_judges_see_the_state.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/sweep/{kg_sweep,work_sweep}.py.
#  Description:
#    BUILD_LOG 1714: the doctor's sweeps give the judges the warp's state, as
#    staging, the agents' review, the whole-file evaluation and practice do
#    (1713) - so each judge's sight (1708) counts in the sweeps' verdicts too.
#    Each test records what the judges were built with.
#  User intention (Andrew, 2026-10-16): "temperatures, not solid bars" - a
#    judge counts as far as it can tell true from false, everywhere it judges.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import warp2.make.judges as judges
import warp2.sweep.made_by_the_loop as made_by_the_loop
from warp2.sweep import kg_sweep, work_sweep


class Recorder:
    """Intention: stands in for the judges and keeps the state each was built with."""

    built: list = []

    def __init__(self, fleet, ledger, state_dir=None) -> None:
        """Intention: keep the state these judges were given."""
        Recorder.built.append(state_dir)

    def judge(self, *args, **kwargs) -> dict:
        """Intention: a verdict with no judge heard, so nothing is taken out or remade."""
        return {"score": 0.5, "right": 0.5, "passed": True, "by": {}, "wrong_items": []}


class OneConceptStore:
    """Intention: the smallest store the KG sweep reads: one named concept, nothing else."""

    def current(self, subject=None, attr=None, obj=None, relation=None) -> list:
        """Intention: the concept's name when names are asked for; nothing else is known.

        Intention (BUILD_LOG 2524): `relation` is asked for now - the sweep's turn reads the `supports` facts to
        find the ones still carrying a magnitude nobody measured. A stand-in has to answer what the code asks,
        and answering "nothing of that is known" is the truthful answer for a store holding one bare concept.
        """
        if attr == "name" and subject is None and relation is None:
            return [{"subject": "concept:a_thing", "value": "a thing", "valid_from": "2026-11-17"}]
        return []

    def assert_fact(self, *args, **kinds) -> None:
        """Intention: a write this store swallows - the sweep states a judge's reading and a refusal reason, and
        neither is what this test is about."""

    def pairs(self, relation: str) -> list:
        """Intention: nothing is linked in a store holding one bare concept."""
        return []


def test_the_kg_sweep_gives_the_judges_the_state(monkeypatch, tmp_path) -> None:
    """Intention: the KG's newest concepts are judged by judges who see the state."""
    Recorder.built = []
    monkeypatch.setattr(judges, "Judges", Recorder)
    said = kg_sweep.by_models(tmp_path, OneConceptStore(), object(), object())
    assert said["did"] == "judged"
    assert Recorder.built == [tmp_path]


def test_the_work_sweep_gives_the_judges_the_state(monkeypatch, tmp_path) -> None:
    """Intention: a file the loop made is judged by judges who see the state."""
    Recorder.built = []
    monkeypatch.setattr(judges, "Judges", Recorder)
    made = tmp_path / "projects" / "p" / "made.py"
    made.parent.mkdir(parents=True)
    made.write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(made_by_the_loop, "loop_made", lambda root, state: ["projects/p/made.py"])
    state = tmp_path / "state"
    state.mkdir()
    said = work_sweep.by_models(tmp_path, state, object(), object(), object(), object(), None)
    assert said["did"] == "kept"
    assert Recorder.built == [state]
