# WARP3/warp2/control/tests/test_the_supervisor_reads_the_runner_s_start_itself.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_the_supervisor_reads_the_runner_s_start_itself.py
#  Used by   : pytest (CHECK_FIXES.bat); also runs as plain functions.
#  Uses      : warp2/control/restart.py and warp2/control/runner_born.py with a stand-in for Windows.
#  Description:
#    After a restart sees the new runner beat, its answer carries a "runner_born" step: the pid, the start time to
#    the second (UTC) as the supervisor's own hands read it, when it was read and by whom. Hands that cannot read a
#    start time, or a read that fails, give None with the reason - never a guess. Fails on the old restart.py, which
#    filed only the pid.
#  User intention (Andrew, standing): measure and say plainly what is known. Muse 3664: the start time needs a
#    second, separate reader - the supervisor's own read at launch, to the second.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.control.restart import Restart

STARTED = 1797105515.0  # 2026-12-12T19:58:35Z, the start the house filed for runner 15996


class Clock:
    """Intention: time that moves only when slept, so waits are instant."""
    def __init__(self):
        """Intention: the clock starts at zero."""
        self.now = 0.0

    def __call__(self):
        """Intention: the time now."""
        return self.now

    def sleep(self, seconds):
        """Intention: a wait moves the clock, instantly."""
        self.now += seconds


class Hands:
    """Intention: a pretend Windows whose new runner and lane beat at once; `read` stands in for the start read."""
    def __init__(self, state: Path, read="none"):
        """Intention: hands over this state; a `read` given becomes the start reader."""
        self.state = state
        if read != "none":
            self.started = read

    def registered(self):
        """Intention: no registered runner."""
        return []

    def by_command(self, fragments):
        """Intention: no python process found by command."""
        return []

    def launcher_of(self, pid):
        """Intention: no launcher known."""
        return None

    def alive(self, pid):
        """Intention: nothing old is alive."""
        return False

    def end(self, pid, force, tree):
        """Intention: ending says nothing."""
        return ""

    def launch(self, root, *, headless=False):
        """Intention: the new runner and web lane beat at once; the launcher pid."""
        (self.state / "lanes" / "card.beat").write_text("15996 1.0")
        (self.state / "lanes" / "web.beat").write_text("24756 1.0")
        return 77


def _born(tmp_path: Path, read="none") -> dict:
    """Intention: one restart over a fresh state; its single runner_born step."""
    state = tmp_path / "state"
    (state / "lanes").mkdir(parents=True)
    (state / "lanes" / "card.beat").write_text("11 0.0")
    (state / "lanes" / "web.beat").write_text("12 0.0")
    clock = Clock()
    said = Restart(tmp_path, state, Hands(state, read), clock=clock, sleep=clock.sleep).run(
        {"why": "test", "background": True})
    assert said["outcome"] == "restarted"
    born = [s for s in said["steps"] if s["step"] == "runner_born"]
    assert len(born) == 1, "the restart answer must carry one runner_born step"
    return born[0]


def test_the_start_time_is_read_for_the_new_runner_to_the_second(tmp_path):
    """Intention: the new runner's start is read once, by pid, and filed to the second with who read it."""
    asked = []
    born = _born(tmp_path, read=lambda pid: asked.append(pid) or STARTED)
    assert asked == [15996]
    assert born["pid"] == 15996
    assert born["started"] == "2026-12-12T19:58:35Z"
    assert "supervisor" in born["read_by"] and born["read_at"].endswith("Z")
    assert "why_not" not in born


def test_hands_that_cannot_read_say_so_and_guess_nothing(tmp_path):
    """Intention: no reader -> started None with the reason; nothing guessed."""
    born = _born(tmp_path)
    assert born["pid"] == 15996 and born["started"] is None
    assert "cannot read" in born["why_not"]


def test_a_failed_or_empty_read_is_filed_with_its_reason(tmp_path):
    """Intention: a failing or empty read is None with its reason."""
    def broken(pid):
        """Intention: a start reader that fails."""
        raise OSError("powershell not found")
    born = _born(tmp_path, read=broken)
    assert born["started"] is None and "powershell not found" in born["why_not"]
    born = _born(tmp_path / "again", read=lambda pid: None)
    assert born["started"] is None and "no start time" in born["why_not"]
