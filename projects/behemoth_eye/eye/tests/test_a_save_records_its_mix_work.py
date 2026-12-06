# WARP3/projects/behemoth_eye/eye/tests/test_a_save_records_its_mix_work.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_save_records_its_mix_work.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye),
#              projects/behemoth_eye/eye/save_pace.py (SavePace),
#              warp2/work/side/chat.py (ChatStep — the receipt's "mixes").
#  Description:
#    A written save keeps, per side, how many names' mixes came due and how
#    long the mixes took (save_mixes), apart from the "hierarchy" part's
#    total; a save that was not due keeps none; the chat receipt carries it.
#    Fails on the old code: no save_mixes, and no "mixes" in the receipt.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts" (BUILD_LOG 1950; Codex-512).
# ============================================================================
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.save_pace import SavePace  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]


class Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        """Intention: time starts at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the current made-up time."""
        return self.now


def test_a_written_save_keeps_each_sides_mix_work_and_a_held_save_none(tmp_path):
    """Intention: the fix — the mix work was hidden inside "hierarchy"; now each side's count and seconds show."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    clock = Clock()
    warp.pace = SavePace(clock)
    warp.save(force=True)
    assert set(warp.save_mixes) == {"concepts", "actions"}
    for got in warp.save_mixes.values():
        # BUILD_LOG 2737 added the population total beside them; 2738 kept the test in step.
        assert set(got) == {"due", "seconds", "total"}
        assert isinstance(got["due"], int) and got["due"] >= 0
        assert got["seconds"] >= 0.0
    warp.pace.cost, warp.pace.last_end = 40.0, clock.now
    clock.now = 10.0
    warp.save()
    assert warp.unsaved and warp.save_mixes == {}
    WarpEye.forget(tmp_path)


def test_the_chat_receipt_carries_the_mix_work():
    """Intention: the chat turn's save receipt names the mix work beside the part timings."""
    text = (ROOT / "warp2" / "work" / "side" / "chat.py").read_text(encoding="utf-8")
    assert '"mixes": dict(getattr(warp, "save_mixes", None) or {})' in text
