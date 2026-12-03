# WARP3 - Andrew's self-improving AI system. Test file.
# Intention (BUILD_LOG 2321): an odd job's work may say its lines as print does (flush=True); the child's own voice
# must take that, or the job stops on its first line (dig_the_mine stopped 45 times on 2026-11-27).
from pathlib import Path

from warp2.room import odd_jobs


class _Says:
    """Intention: a job that says a line the way the vault's mine does, then is done."""
    name = "says_with_flush"
    adapts = True

    def waits(self, state) -> bool:
        return True

    def work(self, state, stop, say) -> None:
        say("a line", flush=True)


def test_the_child_voice_takes_flush(tmp_path: Path, capsys) -> None:
    odd_jobs.run(tmp_path, "says_with_flush", jobs=(_Says(),))
    out = capsys.readouterr().out
    assert "a line" in out
    assert "nothing left to do now" in out
