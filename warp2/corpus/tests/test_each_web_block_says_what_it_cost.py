# WARP3/warp2/corpus/tests/test_each_web_block_says_what_it_cost.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/test_each_web_block_says_what_it_cost.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/corpus/convert/webs.py; the helpers of
#              test_the_connection_web_is_kept_in_corpus_form.py.
#  Description:
#    BUILD_LOG 2771. Every block of a connection-web picture writes one line
#    of what it cost (blocks.jsonl): rows, the key it began after and ended
#    on, seconds to read, pack, check and write, the seconds left to the
#    turn's end (none when there is no end) and whether memory or time sized
#    it. A turn cut part way names the key it began from and the key it
#    ended on, and the next turn begins from exactly that key - going on,
#    not doing the same rows again (Codex 838/839, Muse 3299/3302).
#  User intention (Andrew, 2026-11-14 11:16): "lets make sure the connection
#    web that should be over it is dehydrated like it is and that it will be
#    there and working when we get the new kg into the warp."
# ============================================================================
"""Intention: each web block says what it cost, and each turn says where it began and ended."""
import json

from warp2.corpus.convert import webs
from warp2.corpus.tests.test_the_connection_web_is_kept_in_corpus_form import _fill

FIELDS = {"rows", "bytes", "after_key", "to_key", "read_seconds", "pack_seconds", "check_seconds",
          "write_seconds", "left_seconds", "memory_rows", "time_rows", "sized_by", "table", "block"}


def _lines(folder) -> list:
    """Intention: the cost lines of a picture's folder."""
    return [json.loads(line) for line in (folder / webs.BLOCKS).read_text(encoding="utf-8").splitlines()]


def test_a_picture_in_one_go_keeps_one_cost_line_a_block_sized_by_memory(tmp_path, monkeypatch):
    """Intention: no turn end - every block has its line, sized by memory, with no time left recorded."""
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))
    _fill(tmp_path)
    said = webs.keep_webs(tmp_path, say=lambda _line: None)
    lines = _lines(webs.home_of(tmp_path) / "now")
    assert len(lines) == sum(len(entry["blocks"]) for entry in said["tables"].values())
    assert all(FIELDS <= set(line) for line in lines)
    assert all(line["sized_by"] == "memory" and line["left_seconds"] is None and line["time_rows"] is None
               for line in lines)
    assert sum(line["rows"] for line in lines) == said["rows"]
    assert said["this_turn"]["to"] == "whole" and said["this_turn"]["blocks"] == len(lines)


def test_a_cut_turn_names_its_keys_and_the_next_goes_on_from_them(tmp_path, monkeypatch):
    """Intention: each block ends its turn; every turn begins at the key the one before ended on."""
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))
    _fill(tmp_path)
    clock = {"at": 0.0}
    monkeypatch.setattr(webs.time, "monotonic", lambda: clock["at"])
    real = webs.atomic_write_bytes

    def write_and_end_the_turn(path, raw):
        """Intention: each block that lands ends the turn."""
        real(path, raw)
        clock["at"] = 100.0

    monkeypatch.setattr(webs, "atomic_write_bytes", write_and_end_the_turn)
    turns, said = [], {"did": "stopped part way"}
    while said.get("did") == "stopped part way":
        clock["at"] = 0.0
        said = webs.keep_webs(tmp_path, say=lambda _line: None, until=50.0)
        turns.append(said["this_turn"])
        assert len(turns) < 200
    assert len(turns) > 2
    for before, after in zip(turns, turns[1:-1]):
        assert after["from"] == before["to"]
    assert all(turn["left_at_start_seconds"] == 50.0 for turn in turns)
    lines = _lines(webs.home_of(tmp_path) / "now")
    assert all(line["left_seconds"] == 50.0 for line in lines)
    keys = [json.dumps([line["table"], line["after_key"], line["to_key"]]) for line in lines]
    assert len(set(keys)) == len(keys)   # Intention: no block's rows were done twice
