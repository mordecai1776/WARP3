# WARP2/warp2/train/tests/test_held_out_guard.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_held_out_guard.py
#  Used by   : pytest.
#  Uses      : warp2/train/held_out_guard.py, warp2/train/skills.py,
#              warp2/store/store.py.
#  Description:
#    A round with no held-out jobs is refused and the reason is written to the
#    store; once there are jobs again, the round may go and the mark clears.
#  User intention (Andrew, 2026-10-08): build the prevention in.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.held_out_guard import HeldOutGuard
from warp2.train.skills import prepare_skill_dataset


def _rows(with_tests: bool) -> list:
    """Intention: 40 rows with artifacts; with tests, some will be held-out jobs."""
    return [{"kind": "test", "artifact": f"pkg/m{i}.py", "instruction": f"write m{i}", "response": "x",
             **({"test": f"pkg/tests/test_m{i}.py"} if with_tests else {})} for i in range(40)]


def test_no_jobs_refuses_and_says_why_then_clears(tmp_path):
    """Intention: the 09-27 shape (held rows, none usable) is refused; a usable split lets it go."""
    state = tmp_path / "state"
    state.mkdir()
    store = Store(state / "store.db")
    guard = HeldOutGuard(state, store)
    manifest = prepare_skill_dataset(state / "datasets", "gate_compliance", _rows(False))
    reason = guard.check("gate_compliance", manifest)
    assert reason.startswith("no held-out jobs")
    assert store.current(subject="training:gate_compliance", attr="blocked_by")[0]["value"] == reason
    manifest = prepare_skill_dataset(state / "datasets", "gate_compliance", _rows(True))
    assert guard.check("gate_compliance", manifest) == ""
    assert not store.current(subject="training:gate_compliance", attr="blocked_by")[0]["value"]


def test_the_runner_asks_the_guard():
    """Intention: the guard is wired where the split is written, not only defined."""
    from pathlib import Path
    import warp2.train.runner as runner
    text = Path(runner.__file__).read_text(encoding="utf-8")
    assert text.index("HeldOutGuard(") > text.index("manifest = prepare_skill_dataset(")
