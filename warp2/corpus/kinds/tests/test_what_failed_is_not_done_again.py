# WARP3/warp2/corpus/kinds/tests/test_what_failed_is_not_done_again.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tests/test_what_failed_is_not_done_again.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/corpus/kinds/{tried_before,keep,doing}.py; warp2/record/kept_file.py.
#  Description:
#    A turn that died inside a way is found from the doing note it left, named in the log, and that way is not tried
#    on that file again; every other way still is. A way whose form did not give the file back is not tried again.
#    Both hold only while the file and the keeping code are as they were: a file written again, or new keeping code,
#    starts clean. A live process's note is not taken for a dead one.
#  User intention (Andrew, 2026-12-07 22:17): "Let's add that and let's make it have a system where it makes sure
#    is dosnt keep doing the same work over and over again".
# ============================================================================
from __future__ import annotations

import os

from warp2.corpus.kinds.doing import DOING, NOTED_FROM
from warp2.corpus.kinds.keep import KindsTurn, kinds_home
from warp2.corpus.kinds.tried_before import DIED, NOT_BACK, TriedBefore
from warp2.record.kept_file import write_kept


def _big_file(tmp_path):
    """Intention: a file big enough to be noted, written long enough ago to be settled."""
    path = tmp_path / "big.weights"
    path.write_bytes(os.urandom(NOTED_FROM + 10))
    old = path.stat().st_mtime_ns - 10 ** 12
    os.utime(path, ns=(old, old))
    return path


def _died_on(state, path, way):
    """Intention: the doing note a turn leaves when it dies inside `way` on `path` (a process that is gone)."""
    folder = kinds_home(state)
    folder.mkdir(parents=True, exist_ok=True)
    write_kept(folder / DOING, {"state": "working", "pid": 999999999, "file": str(path),
                                "bytes": path.stat().st_size, "kind": ".weights", "phase": "kept",
                                "way": way, "way_since": "now", "private_mb": 10, "peak_mb": 32000})


def _watching_turn(state, said):
    """Intention: a turn whose ways only record that they were run."""
    turn = KindsTurn(state, say=said.append)
    ran = []

    class Watching:
        """Intention: a way that keeps nothing and says it ran."""
        def __init__(self, number):
            """Intention: its number."""
            self.number = number

        def keep(self, raw, hints):
            """Intention: noted as run."""
            ran.append(self.number)
            return None

    turn.keeping = {number: Watching(number) for number in turn.keeping}
    return turn, ran


def test_a_way_the_last_turn_died_in_is_named_and_not_run_again(tmp_path):
    """Intention: the dead turn's way is said by file and skipped; every other way still runs."""
    state, path = tmp_path / "state", _big_file(tmp_path)
    first = KindsTurn(state, say=lambda _line: None)
    dying = sorted(first.keeping)[0]
    _died_on(state, path, dying)
    said = []
    turn, ran = _watching_turn(state, said)
    assert any(str(path) in line and "died" in line for line in said)
    turn.keep([("state", path.name, path, path.stat().st_mtime_ns, path.stat().st_size)])
    assert dying not in ran and set(ran) == set(turn.keeping) - {dying}
    assert any(line.startswith("  on ") and str(path) in line for line in said)
    turn.close()
    again = TriedBefore(kinds_home(state), say=lambda _line: None)
    assert again.ways_failed(path, path.stat().st_mtime_ns) == {dying}


def test_a_live_process_is_not_taken_for_a_dead_one(tmp_path):
    """Intention: a note left by a process still running names nothing as failed."""
    state, path = tmp_path / "state", _big_file(tmp_path)
    tried = TriedBefore(kinds_home(state), alive=lambda pid: True, say=lambda _line: None)
    _died_on(state, path, 3)
    assert tried.from_last_turn(kinds_home(state) / DOING) is None
    assert tried.ways_failed(path, path.stat().st_mtime_ns) == set()


def test_a_file_written_again_or_new_code_starts_clean(tmp_path):
    """Intention: a failure holds for one writing of a file under one keeping code only."""
    path = _big_file(tmp_path)
    stamp = path.stat().st_mtime_ns
    tried = TriedBefore(tmp_path, say=lambda _line: None, print_now="one")
    tried.note(path, stamp, 5, NOT_BACK)
    tried.note(path, stamp, 7, DIED)
    assert tried.ways_failed(path, stamp) == {5, 7}
    assert tried.ways_failed(path, stamp + 1) == set()
    tried.save()
    assert TriedBefore(tmp_path, say=lambda _line: None, print_now="one").ways_failed(path, stamp) == {5, 7}
    assert TriedBefore(tmp_path, say=lambda _line: None, print_now="two").ways_failed(path, stamp) == set()


def test_every_way_failed_leaves_the_file_waiting_not_noted(tmp_path):
    """Intention: when every way failed before, nothing runs and its own form is not noted the smallest."""
    state, path = tmp_path / "state", _big_file(tmp_path)
    said = []
    turn, ran = _watching_turn(state, said)
    for number in turn.keeping:
        turn.tried_before.note(path, path.stat().st_mtime_ns, number, NOT_BACK)
    turn.keep([("state", path.name, path, path.stat().st_mtime_ns, path.stat().st_size)])
    assert ran == [] and turn.done["own_form_smaller"]["files"] == 0
