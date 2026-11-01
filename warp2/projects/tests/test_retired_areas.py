# WARP2/warp2/projects/tests/test_retired_areas.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/tests/test_retired_areas.py
#  Used by   : pytest.
#  Uses      : warp2/projects/retired.py, warp2/work/loop.py (a real loop's
#              projects, queue and sources).
#  Description:
#    An area whose artifact was moved to archive/ with a RETIRED.json is
#    retired, open work about it is set down, and the build detector no longer
#    raises it — so the loop does not build again what a person took out.
#  User intention (Andrew, 2026-09-19):
#    "rip all the eye parts out except for the project"; and 2026-09-18:
#    build the prevention into the system so loose ends cannot recur.
# ============================================================================
from __future__ import annotations

import json

from warp2.projects.retired import RetiredAreas
from warp2.work import sources
from warp2.work.loop import Loop


def test_an_archived_area_is_retired_and_not_raised_again(tmp_path):
    """Intention: before the manifest the area is build work; after, it is not, and its open unit is set down."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: x.\ndef hold(n):\n    return n\n",
                                           encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="retired")
    try:
        machine.projects.open("eye", intention="the eye", source="test")
        machine.projects.add_area("eye", "old part", "an old part", artifact="projects/eye/old/part.py")
        machine.projects.add_area("eye", "kept part", "a kept part", artifact="projects/eye/kept.py")
        raised = {row["target"] for row in sources.unbuilt_areas(machine.projects)}
        assert raised == {"projects/eye/old/part.py", "projects/eye/kept.py"}
        machine.queue.offer("build:projects/eye/old/part.py", "build", "projects/eye/old/part.py",
                            "exists")
        manifest = root / "archive" / "2026-09-19_test" / "RETIRED.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"why": "taken out", "paths": ["projects/eye/old"]}),
                            encoding="utf-8")
        done = RetiredAreas(machine.projects, machine.queue, root).sweep()
        assert done["retired"] == ["projects/eye/old/part.py"] and len(done["set_down"]) == 1
        raised = {row["target"] for row in sources.unbuilt_areas(machine.projects)}
        assert raised == {"projects/eye/kept.py"}
        again = RetiredAreas(machine.projects, machine.queue, root).sweep()
        assert again["retired"] == [] and again["set_down"] == []
    finally:
        machine.close()


def test_a_manifest_that_will_not_read_is_reported(tmp_path):
    """Intention: an unreadable manifest is named, never read as "nothing is retired"."""
    bad = tmp_path / "archive" / "x" / "RETIRED.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{not json", encoding="utf-8")
    from warp2.projects.retired import manifests
    rules, unreadable = manifests(tmp_path)
    assert rules == [] and unreadable == [bad.as_posix()]
