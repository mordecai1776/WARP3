# WARP3/warp2/work/side/tests/test_a_turn_gives_out_the_parts_and_reads_one.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_turn_gives_out_the_parts_and_reads_one.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/worker_areas.py (WorkerAreasStep).
#  Description:
#    The parts of the tree were given out by a reading nothing ever ran, so
#    nobody was ever actually handed one. This turn runs it: every part given
#    to whoever has held the most work in it, and ONE part a turn read against
#    its own headers - the part looked at longest ago, so a turn's work does
#    not grow with the tree and no part is forgotten.
#  User intention (Andrew, 2026-12-17 21:58): "segregate models to continuous
#    task ... We need to get to a continuous improvement cycle."
# ============================================================================
from __future__ import annotations

import types

from warp2.work.side.worker_areas import WorkerAreasStep


class _Shared:
    """Intention: the little a side step needs of the loop - the tree, the state, and somewhere to say a line."""

    def __init__(self, root, state) -> None:
        """Intention: the folders, and the lines said kept for the test to read."""
        self.root, self.state = root, state
        self.said = []

    def tell(self, line) -> None:
        """Intention: a line the loop would show."""
        self.said.append(line)


def _step(tmp_path, rows):
    """Intention: the step over a tree that holds one small part and a record handed in."""
    part = tmp_path / "warp2" / "thing"
    part.mkdir(parents=True)
    (part / "one.py").write_text("# WARP3/warp2/thing/one.py\n#  Uses      : nothing.\nimport numpy\n",
                                 encoding="utf-8")
    (part / "__init__.py").write_text("#  Pathway   : x\n#  User intention: keep it plain\n", encoding="utf-8")
    step = WorkerAreasStep(_Shared(tmp_path, tmp_path / "state"))
    reading = types.SimpleNamespace(areas=lambda: list(rows), best_at=lambda area: list(rows.get(area, [])))
    from warp2.builders import owners as owners_mod
    step._owners_for_test = reading
    original = owners_mod.Owners.by_area
    owners_mod.Owners.by_area = lambda self: reading
    return step, (lambda: setattr(owners_mod.Owners, "by_area", original))


def test_a_turn_gives_out_every_part_and_reads_one(tmp_path):
    """Intention: the whole turn - the parts given out, one read, and a line said about it."""
    step, undo = _step(tmp_path, {"warp2/thing": [{"worker": "Claude", "held": 3, "entries": 4, "score": 0.6}]})
    try:
        said = step.body()
    finally:
        undo()
    assert said["parts"] == 1 and said["answered_for"] == 1 and said["workers"] == ["Claude"]
    assert said["read"]["area"] == "warp2/thing" and said["read"]["files"] == 2
    assert said["read"]["drifted"] == 1 and said["owner_of_read"] == "Claude"
    assert "1 answered for by 1 worker(s)" in step.shared.said[0]


def test_the_part_read_is_the_one_looked_at_longest_ago(tmp_path):
    """Intention: one part a turn, and no part forgotten."""
    rows = {"warp2/thing": [{"worker": "Claude", "held": 3, "entries": 4, "score": 0.6}],
            "warp2/other": [{"worker": "Claude", "held": 1, "entries": 2, "score": 0.3}]}
    (tmp_path / "warp2" / "other").mkdir(parents=True, exist_ok=True)
    step, undo = _step(tmp_path, rows)
    try:
        first = step.body()["read"]["area"]
        second = step.body()["read"]["area"]
        third = step.body()["read"]["area"]
    finally:
        undo()
    assert {first, second} == {"warp2/other", "warp2/thing"}
    assert third == first


def test_a_tree_the_record_names_no_part_of_reads_nothing(tmp_path):
    """Intention: nothing to give out is not an error - the turn says so and goes on."""
    step, undo = _step(tmp_path, {})
    try:
        said = step.body()
    finally:
        undo()
    assert said["parts"] == 0 and said["read"]["area"] == "" and said["owner_of_read"] == ""
    assert "read nothing" in step.shared.said[0]
