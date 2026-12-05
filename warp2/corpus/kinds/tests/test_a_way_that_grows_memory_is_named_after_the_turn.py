# WARP3/warp2/corpus/kinds/tests/test_a_way_that_grows_memory_is_named_after_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tests/test_a_way_that_grows_memory_is_named_after_the_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/corpus/kinds/{keep,doing}.py.
#  Description:
#    A way that grows the keeping process's memory by half a gigabyte or
#    more leaves a line in state/corpus/kinds/doing_growth.jsonl naming the
#    file, the way, how long it ran and the memory before and after - a line
#    that is still there after the turn has ended. Small growth leaves none,
#    and the doing note carries the memory each way starts with.
#  User intention (Andrew, 2026-11-14 22:25): "a system to look for
#    nondehydrated things and dehydrates them and puts them in the smaller
#    kg". Asked for by Codex 803 and Grok 1000 (carried by Muse 3172/3174):
#    worker 31308 held 26 GB and no line on disk named the allocation.
#    BUILD_LOG 2688.
# ============================================================================
"""A way that grows memory is named on disk after the turn."""
import json
import os

from warp2.corpus.kinds.doing import DOING, GREW, GREW_NOTED, NOTED_FROM, Doing
from warp2.corpus.kinds.keep import KindsTurn, kinds_home


def _turn(tmp_path, grows_by):
    """Intention: a turn whose ways each raise a pretend memory by the given bytes; the turn's notes read it."""
    turn = KindsTurn(tmp_path / "state", say=lambda _line: None)
    held = {"private": 1 << 30, "peak": 1 << 30}
    turn.doing = Doing(kinds_home(turn.state), memory=lambda: (held["private"], held["peak"]))

    class Growing:
        """Intention: a way that takes memory and gives none of it back, keeping nothing."""
        def __init__(self, number):
            """Intention: which way this is, so the first one alone can grow."""
            self.number = number

        def keep(self, raw, hints):
            """Intention: the first way grows the peak; the others take nothing."""
            if self.number == first:
                held["peak"] += grows_by
            return None

    first = sorted(turn.keeping)[0]
    turn.keeping = {number: Growing(number) for number in turn.keeping}
    path = tmp_path / "big.weights"
    path.write_bytes(os.urandom(NOTED_FROM + 10))
    old = path.stat().st_mtime_ns - 10 ** 12
    os.utime(path, ns=(old, old))
    turn.keep([("state", path.name, path, path.stat().st_mtime_ns, path.stat().st_size)])
    turn.close()
    return turn, path, first


def test_a_way_that_grew_memory_is_named_after_the_turn(tmp_path):
    """Intention: the growing way, its file and the memory before and after are on disk once the turn has ended."""
    turn, path, first = _turn(tmp_path, GREW_NOTED * 4)
    lines = [json.loads(line) for line in (kinds_home(turn.state) / GREW).read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    assert lines[0]["file"] == str(path) and lines[0]["way"] == first and lines[0]["pid"] == os.getpid()
    assert lines[0]["grew_mb"] == (GREW_NOTED * 4) >> 20
    assert lines[0]["peak_mb_after"] - lines[0]["peak_mb_before"] == (GREW_NOTED * 4) >> 20
    assert json.loads((kinds_home(turn.state) / DOING).read_text(encoding="utf-8"))["state"] == "ended"


def test_small_growth_leaves_no_line(tmp_path):
    """Intention: ways that grow memory less than half a gigabyte write nothing."""
    turn, _path, _first = _turn(tmp_path, GREW_NOTED - 1)
    assert not (kinds_home(turn.state) / GREW).exists()


def test_private_growth_below_an_old_lifetime_peak_is_named(tmp_path):
    """Intention: a later way can take a gigabyte without exceeding a previous way's lifetime peak (2689)."""
    readings = iter([(1 << 30, 10 << 30), (2 << 30, 10 << 30)])
    doing = Doing(tmp_path, memory=lambda: next(readings))
    doing.on(tmp_path / "x.bin", NOTED_FROM, ".bin", "kept")
    doing.way(2, 0, 4)
    doing.ended()
    line = json.loads((tmp_path / GREW).read_text(encoding="utf-8"))
    assert line["grew_mb"] == 1024
    assert line["peak_mb_after"] == line["peak_mb_before"] == 10240


def test_the_note_carries_the_memory_a_way_starts_with(tmp_path):
    """Intention: while a way runs, the doing note says the process's memory as it began."""
    doing = Doing(tmp_path, memory=lambda: (3 << 30, 5 << 30))
    doing.on(tmp_path / "x.bin", NOTED_FROM, ".bin", "kept")
    doing.way(2, 0, 4)
    note = json.loads((tmp_path / DOING).read_text(encoding="utf-8"))
    assert note["private_mb"] == 3072 and note["peak_mb"] == 5120 and note["way"] == 2
