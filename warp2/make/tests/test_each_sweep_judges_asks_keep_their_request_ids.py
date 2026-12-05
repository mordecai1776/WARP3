# WARP3/warp2/make/tests/test_each_sweep_judges_asks_keep_their_request_ids.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_each_sweep_judges_asks_keep_their_request_ids.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/make/judges.py (Judges, AskReceipts), warp2/make/ledger.py, warp2/sweep/kg_sweep.py.
#  Description:
#    BUILD_LOG 2632 (Codex 785). Every panel's verdict carries each judge's receipt - its model asks, their
#    seconds and the NEW house request ids they were given - and the panel's own seconds; the KG sweep sums them
#    over its batches into "judge_receipts". So a long sweep_out_slop can be joined to the house residency lines
#    by request id alone, without counting house work that was not its own. Fails on the archived judges.py and
#    kg_sweep.py (no "receipts", no "judge_receipts", no add_receipts).
#  User intention (Andrew, 2026-10-16): get everything in working order - measure first.
# ============================================================================
"""Each judge's asks on a sweep's panel keep their seconds and house request ids, summed over the turn."""
from __future__ import annotations

from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger
from warp2.sweep import kg_sweep


class _House:
    """Intention: a stand-in fleet whose every ask is given the next request id, as a house ask is; "quiet"
    never reaches the house, so its last id stays the same old one."""

    def __init__(self) -> None:
        self.sent = 0
        self.last = {"quiet": "old-id"}

    def names(self, kind=""):
        """Intention: two judges that reach the house and one that does not."""
        return ["a", "b", "quiet"]

    def chance(self, model, prompt):
        """Intention: a chance of yes; a new house id for any judge but "quiet"."""
        self._sent(model)
        return 0.9

    def ask(self, model, prompt):
        """Intention: a readable verdict; a new house id for any judge but "quiet"."""
        self._sent(model)
        return '{"score": 0.9, "right": true, "why": "x", "tags": []}'

    def _sent(self, model):
        """Intention: the house gives this ask the next id."""
        if model != "quiet":
            self.sent += 1
            self.last[model] = f"id-{self.sent}"

    def request_id_of(self, model):
        """Intention: the id of this model's last house ask, as the fleet keeps it."""
        return self.last.get(model, "")


def test_each_judge_on_the_panel_leaves_its_asks_seconds_and_new_ids(tmp_path):
    """Intention: two asks per judge (chance and text), each with its own new id; the stale id is never charged."""
    verdict = Judges(_House(), make_ledger(tmp_path)).judge("whole", "x", "answer", [], everyone=True)
    got = verdict["receipts"]
    assert sorted(got) == ["a", "b", "quiet"]
    for model in ("a", "b"):
        assert got[model]["model_asks"] == 2 and len(got[model]["request_ids"]) == 2
        assert got[model]["model_seconds"] >= 0.0
    assert got["quiet"]["model_asks"] == 2 and got["quiet"]["request_ids"] == []
    every = got["a"]["request_ids"] + got["b"]["request_ids"]
    assert len(set(every)) == 4
    assert verdict["panel_seconds"] >= 0.0


def test_the_turns_receipts_are_the_sum_of_its_panels():
    """Intention: asks and seconds summed, request ids kept in order, a judge new to the turn added."""
    total = {}
    kg_sweep.add_receipts(total, {"a": {"model_asks": 2, "model_seconds": 1.5, "request_ids": ["id-1", "id-2"]}})
    kg_sweep.add_receipts(total, {"a": {"model_asks": 1, "model_seconds": 0.5, "request_ids": ["id-3"]},
                                  "b": {"model_asks": 1, "model_seconds": 2.0, "request_ids": ["id-4"]}})
    assert total == {"a": {"model_asks": 3, "model_seconds": 2.0, "request_ids": ["id-1", "id-2", "id-3"]},
                     "b": {"model_asks": 1, "model_seconds": 2.0, "request_ids": ["id-4"]}}


class _Store:
    """Intention: a store of a few named concepts - the one thing the KG sweep's batching reads."""

    def current(self, subject=None, attr=None, obj=None, relation=None) -> list:
        if attr == "name" and subject is None and relation is None:
            return [{"subject": f"concept:{n:04d}", "value": f"a thing {n}", "valid_from": "2026-11-01"}
                    for n in range(25)]
        return []

    def assert_fact(self, *args, **kinds) -> None:
        pass

    def pairs(self, relation: str) -> list:
        return []

    def invalidate(self, *args, **kinds) -> None:
        pass


class _Panel:
    """Intention: a panel that answers at once with a receipt of one ask per judge."""

    asked = 0

    def __init__(self, fleet, ledger, state_dir=None) -> None:
        pass

    def judge(self, level, what, answer, checks, **kinds) -> dict:
        type(self).asked += 1
        n = type(self).asked
        return {"score": 0.9, "by": {"a": 0.9}, "wrong_items": [], "wrong_by": {}, "why": {},
                "receipts": {"a": {"model_asks": 1, "model_seconds": 1.0, "request_ids": [f"id-{n}"]}},
                "panel_seconds": 1.25}


def test_the_kg_sweeps_turn_carries_every_batchs_receipts(tmp_path, monkeypatch):
    """Intention: three batches in one turn - three request ids, three asks, the panels' seconds summed."""
    monkeypatch.setattr("warp2.make.judges.Judges", _Panel)
    monkeypatch.setattr("warp2.store.calibration.reckon", lambda *a, **k: {"reckoned": 0})
    monkeypatch.setattr("warp2.store.sureness.grade_what_is_judged", lambda *a, **k: {"graded": 0})
    monkeypatch.setattr("warp2.store.sureness.measure_again", lambda *a, **k: {"restated": 0})
    monkeypatch.setattr("warp2.sweep.kg_sweep._keep_the_readings", lambda store, batch, verdict: len(batch))
    _Panel.asked = 0
    said = kg_sweep.by_models(tmp_path, _Store(), object(), object(), room=0, seconds=30.0)
    assert said["batches"] == _Panel.asked >= 2
    got = said["judge_receipts"]["a"]
    assert got["request_ids"] == [f"id-{n}" for n in range(1, _Panel.asked + 1)]
    assert got["model_asks"] == _Panel.asked
    assert said["panel_seconds"] == round(1.25 * _Panel.asked, 3)
