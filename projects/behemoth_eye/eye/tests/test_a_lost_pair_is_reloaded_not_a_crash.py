# WARP3/projects/behemoth_eye/eye/tests/test_a_lost_pair_is_reloaded_not_a_crash.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_lost_pair_is_reloaded_not_a_crash.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/missing_pair.py (MissingPairs),
#              projects/behemoth_eye/eye/concept_cycle.py (its source).
#  Description:
#    A pair the activation layer names but the concept book lost is reloaded
#    from its saved file (or its newest retired copy, which is kept), counted
#    "healed", with a finding; with no saved file it is skipped, counted and
#    written down; a second miss in the same run is not tried again; and the
#    cascade asks before it reads a pair, so the KeyError seen on 2026-11-15
#    and 2026-11-16 (train_chat, 'skill: update_test: update_test') cannot end
#    it. Every test fails on the old code (no missing_pair.py; the cycle read
#    self.concepts.pairs[name] with no guard).
#  User intention (Andrew, 2026-10-25): "Concept pairs are SAVED AND
#    RETRAINED, not thrown away". Guard shape: Muse 1871 (BUILD_LOG 1688).
# ============================================================================
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.missing_pair import FINDINGS, PAIRS, RETIRED, MissingPairs  # noqa: E402

NAME = "skill: update_test: update_test"


class _Book:
    """Intention: the concept book's shape the guard reads — its pairs by name, and its device."""

    def __init__(self) -> None:
        self.pairs, self.device = {}, "cpu"


class _Net:
    def __init__(self, batches: int) -> None:
        self.batches = batches


class _Entry:
    """Intention: a reloaded book entry with its pair's two networks and their training steps."""

    def __init__(self, name: str, path: Path) -> None:
        self.name, self.kind, self.path = name, "concept", path
        self.pair = type("P", (), {"normal": _Net(7), "inverse": _Net(5)})()

    def peek_pair(self):
        return self.pair


def _restore(path, name, device):
    return _Entry(name, Path(path))


def _file_name(name: str) -> str:
    return "abc123.pt"


def _findings(home: Path) -> list:
    return [json.loads(line) for line in (home / FINDINGS).read_text(encoding="utf-8").splitlines()]


def test_cycle_heals_missing_pair_from_disk(tmp_path):
    """Intention: a saved pair dropped from memory comes back, counted healed once, with a finding and its steps."""
    (tmp_path / PAIRS).mkdir()
    (tmp_path / PAIRS / "abc123.pt").write_bytes(b"saved")
    book, guard = _Book(), MissingPairs(tmp_path, restore=_restore, file_name=_file_name)
    assert guard.ready(NAME, book) is True
    assert NAME in book.pairs and book.pairs[NAME].path == tmp_path / PAIRS / "abc123.pt"
    assert guard.counts == {"healed": 1, "skipped": 0}
    (found,) = _findings(tmp_path)
    assert found["what"] == "healed" and found["name"] == NAME and found["steps"] == {"normal": 7, "inverse": 5}
    assert found["run"] and found["time"] and found["file"].endswith("abc123.pt")


def test_a_retired_copy_is_brought_back_and_kept(tmp_path):
    """Intention: the newest retired copy is copied back into pairs; the retired copies all stay."""
    (tmp_path / RETIRED).mkdir()
    (tmp_path / RETIRED / "abc123.20261114T010101.pt").write_bytes(b"old")
    (tmp_path / RETIRED / "abc123.20261115T153013.pt").write_bytes(b"newest")
    book, guard = _Book(), MissingPairs(tmp_path, restore=_restore, file_name=_file_name)
    assert guard.ready(NAME, book) is True
    assert (tmp_path / PAIRS / "abc123.pt").read_bytes() == b"newest"
    assert len(list((tmp_path / RETIRED).glob("*.pt"))) == 2
    assert guard.counts["healed"] == 1


def test_cycle_skips_and_counts_when_no_saved_pair(tmp_path):
    """Intention: nothing saved — skipped, counted, and a finding says what was tried and what broke; nothing built."""
    book, guard = _Book(), MissingPairs(tmp_path, restore=_restore, file_name=_file_name)
    assert guard.ready(NAME, book) is False
    assert NAME not in book.pairs
    assert guard.counts == {"healed": 0, "skipped": 1}
    (found,) = _findings(tmp_path)
    assert found["what"] == "skipped" and found["tried"] and found["broke"] and found["files"]


def test_a_broken_saved_pair_is_a_skip_with_its_error(tmp_path):
    """Intention: a saved file that will not read is written down with its error and skipped."""
    (tmp_path / PAIRS).mkdir()
    (tmp_path / PAIRS / "abc123.pt").write_bytes(b"broken")

    def _broken(path, name, device):
        raise ValueError("not a pair")

    book, guard = _Book(), MissingPairs(tmp_path, restore=_broken, file_name=_file_name)
    assert guard.ready(NAME, book) is False
    assert "ValueError: not a pair" in _findings(tmp_path)[0]["broke"]


def test_cycle_reloads_once_per_name_per_run(tmp_path):
    """Intention: the same name missing twice in one run — one reload try, then a counted skip with no second try."""
    calls = []
    book, guard = _Book(), MissingPairs(tmp_path, restore=lambda *a: calls.append(a), file_name=_file_name)
    assert guard.ready(NAME, book) is False
    assert guard.ready(NAME, book) is False
    assert calls == [] and guard.counts["skipped"] == 2
    assert [f["tried"] for f in _findings(tmp_path)][1].startswith("nothing")


def test_the_cascade_asks_before_it_reads_a_pair():
    """Intention: in ConceptCycle.run the guard is made each run and asked before the first read of a pair."""
    source = (Path(__file__).resolve().parents[1] / "concept_cycle.py").read_text(encoding="utf-8")
    run = source[source.index("    def run(self"):source.index("    def _unexplained(")]
    assert "self.missing = MissingPairs(" in run
    loop = run[run.index("for name in active:"):]
    assert re.search(r"for name in active:\s+if not self\.missing\.ready\(name, self\.concepts\):\s+continue", loop)
    assert loop.index("self.missing.ready(") < loop.index("self.concepts.pairs[name]")


def test_later_repeats_in_a_run_are_counted_not_written(tmp_path):
    """Intention: a name missed many times in one run writes two lines (first try, first repeat), and every miss is counted (BUILD_LOG 1694)."""
    book, guard = _Book(), MissingPairs(tmp_path, restore=_restore, file_name=_file_name)
    for _ in range(6):
        assert guard.ready(NAME, book) is False
    assert guard.counts["skipped"] == 6
    assert guard.repeats == {NAME: 5}
    assert len(_findings(tmp_path)) == 2
