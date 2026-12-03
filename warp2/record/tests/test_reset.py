# WARP3/warp2/record/tests/test_reset.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_reset.py
#  Used by   : pytest.
#  Uses      : warp2/record/reset.py, warp2/run.py (_plain).
#  Description:
#    That the machine can be put back to a clean start, in named parts, without
#    anything being destroyed.
#  User intention (Andrew, 2026-09-12):
#    "you need to be able to reset all of the systems."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.record.reset import EVERYTHING, KEPT, PARTS, Reset, named


def _state(tmp_path) -> Path:
    """A state folder with something written by every system."""
    state = tmp_path / "state"
    for names in PARTS.values():
        for name in names:
            here = state / name
            if name.endswith(".json") or name.endswith(".html"):
                here.parent.mkdir(parents=True, exist_ok=True)
                here.write_text("{}", encoding="utf-8")
            else:
                here.mkdir(parents=True, exist_ok=True)
                (here / "something.jsonl").write_text("x" * 100, encoding="utf-8")
    return state


def test_a_preview_changes_nothing(tmp_path):
    """Intention: PREVIEW BY DEFAULT. A tool that is only safe in an emergency
    is only ever run in one."""
    state = _state(tmp_path)
    before = sorted(p.name for p in state.iterdir())
    plan = Reset(state).would()
    assert plan["items"] and plan["bytes"] > 0
    assert sorted(p.name for p in state.iterdir()) == before


def test_every_system_can_be_reset_on_its_own(tmp_path):
    """Intention: named for the system a person would say they want back.
    Resetting the pictures must not take the record with it."""
    state = _state(tmp_path)
    Reset(state).take(["images"])
    assert not (state / "visual_learning").exists()
    assert (state / "journals").exists(), "resetting images took the record too"
    assert (state / "facts").exists()


def test_nothing_is_deleted(tmp_path):
    """Intention: this tree's own rule — dehydrate, never delete — and a reset
    is exactly the moment somebody most wants it to have been followed."""
    state = _state(tmp_path)
    (state / "journals" / "something.jsonl").write_text("the only copy", encoding="utf-8")
    done = Reset(state).take(["record"])
    kept = Path(done["into"]) / "journals" / "something.jsonl"
    assert kept.is_file()
    assert kept.read_text(encoding="utf-8") == "the only copy"
    assert (Path(done["into"]) / "why.txt").is_file()


def test_two_resets_never_collide(tmp_path):
    """Intention: dated, so the order they happened in is readable from the
    names alone and the second never lands on the first."""
    state = _state(tmp_path)
    first = Reset(state).take(["timing"])
    (state / "deadlines.json").write_text("{}", encoding="utf-8")
    second = Reset(state)
    second.__dict__["_forced"] = True
    done = second.take(["timing"])
    assert (Path(first["into"]) / "deadlines.json").is_file()
    assert (Path(done["into"]) / "deadlines.json").is_file()


def test_a_reset_never_reaches_outside_the_state(tmp_path):
    """Intention: the machine's own code, the projects it works on and the
    roster are not state and are not a reset's business."""
    state = _state(tmp_path)
    (tmp_path / "models.json").write_text("{}", encoding="utf-8")
    (tmp_path / "warp2").mkdir()
    (tmp_path / "warp2" / "run.py").write_text("# source", encoding="utf-8")
    Reset(state).take()
    assert (tmp_path / "models.json").is_file()
    assert (tmp_path / "warp2" / "run.py").is_file()


def test_a_typo_resets_nothing(tmp_path):
    """Intention: "reset facs" resetting nothing while reporting success is how
    somebody concludes the reset does not work."""
    good, unknown = named(["facts", "facs"])
    assert good == ("facts",) and unknown == ("facs",)
    plan = Reset(_state(tmp_path)).would(["facs"])
    assert plan["unknown"] == ["facs"]
    assert plan["items"] == []


def test_asking_for_nothing_means_everything(tmp_path):
    assert named([])[0] == EVERYTHING
    assert named(["all"])[0] == EVERYTHING
    state = _state(tmp_path)
    Reset(state).take()
    left = [p.name for p in state.iterdir() if p.name != KEPT]
    assert left == [], f"a full reset left {left}"


def test_a_system_that_wrote_nothing_is_not_a_failure(tmp_path):
    """Intention: a fresh tree has most of these missing, and resetting it must
    read as "there is nothing to reset" rather than as an error."""
    state = tmp_path / "state"
    state.mkdir()
    done = Reset(state).take()
    assert done["items"] == [] and done["moved"] == [] and done["refused"] == []


def test_a_switch_does_not_swallow_the_option_after_it():
    """FOUND BY THE RESET, 2026-09-12.

    Intention: `_plain` skipped the word after EVERY `--flag`, so in
    `reset timing --yes --state <dir>` the switch `--yes` ate `--state` and the
    directory arrived as the name of a system to reset. Any switch followed by
    an option did it, and `go --continuous --state <dir>` had been quietly
    handing the loop a stray word for as long as both existed.
    """
    from warp2.run import _plain
    assert _plain(["timing", "--yes", "--state", "/tmp/x"]) == ["timing"]
    assert _plain(["--continuous", "--state", "/tmp/x"]) == []
    assert _plain(["plan", "--apply", "--root", "/tmp/r", "extra"]) == ["plan", "extra"]
    assert _plain(["--state=/tmp/x", "facts"]) == ["facts"]
