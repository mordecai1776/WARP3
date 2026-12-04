# WARP3/warp2/corpus/kinds/tests/test_the_keeping_says_which_file_and_way_it_is_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tests/test_the_keeping_says_which_file_and_way_it_is_on.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/corpus/kinds/{keep,doing}.py.
#  Description:
#    While a way runs on a big file, state/corpus/kinds/doing.json already
#    names that file, its bytes, the way and which of how many - so a turn
#    that runs past its time or grows in memory can be traced to its file
#    and way without stopping it. Small files are not noted; the end of the
#    turn is said.
#  User intention (Andrew, 2026-11-14 22:25): "a system to look for
#    nondehydrated things and dehydrates them and puts them in the smaller
#    kg". Seen 2026-12-03 (Codex 760): the dehydration child held 22 GB with
#    nothing saying which file or way. BUILD_LOG 2565.
# ============================================================================
"""The keeping of files says which file and which way it is on, before the way runs."""
import json
import os

from warp2.corpus.kinds.doing import DOING, NOTED_FROM
from warp2.corpus.kinds.keep import KindsTurn, kinds_home


def _turn_seeing(tmp_path, size):
    """Intention: a turn whose every way records what doing.json says at the moment the way is run."""
    turn = KindsTurn(tmp_path / "state", say=lambda _line: None)
    note = kinds_home(turn.state) / DOING
    seen = []

    class Watching:
        """Intention: a way that only looks at the note and keeps nothing."""
        def keep(self, raw, hints):
            """Intention: the note as it stands while this way runs."""
            seen.append(json.loads(note.read_text(encoding="utf-8")) if note.exists() else None)
            return None

    turn.keeping = {number: Watching() for number in turn.keeping}
    path = tmp_path / "big.weights"
    path.write_bytes(os.urandom(size))
    old = path.stat().st_mtime_ns - 10 ** 12
    os.utime(path, ns=(old, old))
    return turn, path, seen


def test_a_way_on_a_big_file_is_named_before_it_runs(tmp_path):
    """Intention: each way run on a file of a megabyte or more finds the note already naming the file and the way."""
    turn, path, seen = _turn_seeing(tmp_path, NOTED_FROM + 10)
    seen_ns = path.stat().st_mtime_ns
    turn.keep([("state", path.name, path, seen_ns, path.stat().st_size)])
    assert seen and all(one is not None for one in seen)
    assert all(one["state"] == "working" and one["file"] == str(path) and one["bytes"] == NOTED_FROM + 10
               and one["pid"] == os.getpid() for one in seen)
    assert [one["way_at"] for one in seen] == list(range(1, len(seen) + 1))
    assert {one["ways"] for one in seen} == {len(turn.keeping)}
    turn.close()
    assert json.loads((kinds_home(turn.state) / DOING).read_text(encoding="utf-8"))["state"] == "ended"


def test_a_small_file_is_not_noted(tmp_path):
    """Intention: small files pass in moments and cost no note."""
    turn, path, seen = _turn_seeing(tmp_path, 4096)
    turn.keep([("state", path.name, path, path.stat().st_mtime_ns, path.stat().st_size)])
    assert seen and all(one is None for one in seen)
