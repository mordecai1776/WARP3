# WARP3/warp2/corpus/tests/test_the_pack_seconds_are_split.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/test_the_pack_seconds_are_split.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/corpus/convert/webs.py, warp2/corpus/table.py; the
#              helpers of test_the_connection_web_is_kept_in_corpus_form.py.
#  Description:
#    BUILD_LOG 2774. A web block's pack time is split in its cost line:
#    number_seconds (the columns numbered), search_seconds (each column's
#    plain-or-steps choice - the rule search) and head_seconds (the block
#    packed with its head). The three add up to no more than pack_seconds.
#    The rule search is timed by itself, so whether it stays bounded can be
#    read from the record (Muse 3303, Codex 840).
#  User intention (Andrew, 2026-11-14 11:16): "lets make sure the connection
#    web that should be over it is dehydrated like it is and that it will be
#    there and working when we get the new kg into the warp."
# ============================================================================
"""Intention: the pack time of each web block is split into numbering, rule search and head."""
import json

import numpy as np

from warp2.corpus import table
from warp2.corpus.convert import webs
from warp2.corpus.tests.test_the_connection_web_is_kept_in_corpus_form import _fill


def test_each_cost_line_splits_its_pack_seconds(tmp_path, monkeypatch):
    """Intention: every line carries the three parts, each 0 or more, adding to no more than the whole."""
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))
    _fill(tmp_path)
    webs.keep_webs(tmp_path, say=lambda _line: None)
    folder = webs.home_of(tmp_path) / "now"
    lines = [json.loads(line) for line in (folder / webs.BLOCKS).read_text(encoding="utf-8").splitlines()]
    assert lines
    for line in lines:
        parts = [line["number_seconds"], line["search_seconds"], line["head_seconds"]]
        assert all(isinstance(part, float) and part >= 0.0 for part in parts)
        assert sum(parts) <= line["pack_seconds"] + 0.01


def test_the_rule_search_alone_is_counted(monkeypatch):
    """Intention: a slow plain-or-steps choice shows in search_seconds, not in the numbering."""
    real = table._smaller
    ticks = {"at": 0.0}

    def slow_choice(plain, steps):
        """Intention: the choice takes 5 counted seconds."""
        ticks["at"] += 5.0
        return real(plain, steps)

    monkeypatch.setattr(table, "_smaller", slow_choice)
    monkeypatch.setattr(table.time, "perf_counter", lambda: ticks["at"])
    clock = {}
    table.column_of("c", [3, 4, 5, 9], table.Words(), clock)
    assert clock["search_seconds"] == 5.0


def test_no_clock_leaves_the_column_as_it_was():
    """Intention: without a clock the column is kept exactly as before."""
    words = table.Words()
    made, how = table.column_of("c", [3, 4, 5, 9], words)
    again, how_again = table.column_of("c", [3, 4, 5, 9], words, {})
    assert how == how_again and all(np.array_equal(made[key], again[key]) for key in made)
