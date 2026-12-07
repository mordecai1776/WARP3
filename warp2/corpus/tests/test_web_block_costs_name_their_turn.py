# WARP3/warp2/corpus/tests/test_web_block_costs_name_their_turn.py
# Pathway   : WARP3/warp2/corpus/tests/test_web_block_costs_name_their_turn.py
# Used by   : CHECK_FIXES.bat; pytest.
# Uses      : corpus.convert.webs; connection-web test fixture; json, os.
# Description: Cost rows join exactly to one keep_webs invocation, including
#              successive resumed calls in the same process. No model training.
# User intention: authorized bounded WARP3 observability fixes; preserve work
#                 and distinguish actual progress from timestamps (Codex841).
"""A resumed snapshot's cost rows identify their producing invocation."""
import os

from warp2.corpus.convert import webs
from warp2.corpus.tests.test_each_web_block_says_what_it_cost import _lines
from warp2.corpus.tests.test_the_connection_web_is_kept_in_corpus_form import _fill


def test_resumed_calls_in_one_process_have_distinct_ids_joined_to_cost_rows(tmp_path, monkeypatch):
    """Keep two completed blocks, each in its own turn, without repeating a key."""
    _fill(tmp_path)
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))
    clock = {"at": 0.0}
    monkeypatch.setattr(webs.time, "monotonic", lambda: clock["at"])
    real = webs.atomic_write_bytes

    def write_and_end(path, raw):
        """Finish the actual write before ending the fixture's turn."""
        real(path, raw)
        clock["at"] = 100.0

    monkeypatch.setattr(webs, "atomic_write_bytes", write_and_end)
    turns = []
    for _ in range(2):
        clock["at"] = 0.0
        said = webs.keep_webs(tmp_path, say=lambda _line: None, until=50.0)
        assert said["did"] == "stopped part way"
        turns.append(said["this_turn"])
    assert turns[0]["id"] != turns[1]["id"]
    assert turns[1]["from"] == turns[0]["to"]
    making = webs.under_way(tmp_path)[0]
    lines = _lines(making)
    assert {line["turn_id"] for line in lines} == {turn["id"] for turn in turns}
    for turn in turns:
        own = [line for line in lines if line["turn_id"] == turn["id"]]
        assert len(own) == turn["blocks"] == 1
        assert turn["pid"] == os.getpid()
        assert all(line["pid"] == turn["pid"] for line in own)
        assert own[-1]["to_key"] == turn["to"]["key"]


def test_short_journal_report_keeps_the_identity_and_legacy_reports_need_none():
    """The final receipt exposes the join; old reports without one stay valid."""
    from warp2.corpus.convert.rest import said
    turn = {"id": "test-invocation", "pid": 17, "from": {"table": "x", "key": [1]},
            "to": {"table": "x", "key": [2]}, "blocks": 1}
    report = {"facts": {}, "webs": {"this_turn": turn}, "seconds": 0,
              "walk": {"pass_ended": False, "folders_left": 1},
              "text": {"files": 0, "bytes_were": 0, "bytes_now": 0, "not_looked_at": 0,
                       "not_text": {}, "own_form_smaller": 0},
              "kinds": {"files": 0, "bytes_were": 0, "bytes_now": 0,
                        "own_form_smaller": {"files": 0}, "not_looked_at": 0, "waits_for_time": 0,
                        "still_being_written": 0, "in_other_books": {}}}
    assert said(report)["webs_this_turn"] == turn
    report["webs"] = {}
    assert "webs_this_turn" not in said(report)
