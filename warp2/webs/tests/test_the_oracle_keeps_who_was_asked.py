# WARP3/warp2/webs/tests/test_the_oracle_keeps_who_was_asked.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_the_oracle_keeps_who_was_asked.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/webs/oracle.py, warp2/webs/home.py.
#  Description:
#    The oracle keeps, for each model it asked, the model's name, how long
#    the ask took, and what came of it (yes, no, said nothing, no readable
#    answer, or the error) - never the question or the reply text. So a slow
#    turn (707 s with "2 models") can be read from the record, not guessed.
#  User intention (Andrew): every part proven before it goes live.
#    Asked by Codex 604 (via Muse 2366): keep attempted-model identity,
#    duration, error and parse status, without private prompt/output text.
# ============================================================================
from __future__ import annotations

SECRET = "PRIVATE-REPLY-TEXT"


class _Fleet:
    """Intention: a stand-in fleet - each model gives one fixed reply, or raises."""

    def __init__(self, replies):
        self.replies = replies

    def names(self):
        """Intention: the models, in the order they are asked."""
        return list(self.replies)

    def ask(self, model, prompt):
        """Intention: the fixed reply, or the fixed error raised."""
        reply = self.replies[model]
        if isinstance(reply, Exception):
            raise reply
        return reply


def _web(state):
    """Intention: one web 'w' with three members in a scratch state folder."""
    from warp2.webs.home import db
    con = db(state)
    with con:
        con.execute("INSERT INTO web VALUES ('w', 'use', 'hub', 3, 0, 0, 0, 0)")
        for s, k in (("a", 1.0), ("b", 0.9), ("c", 0.1)):
            con.execute("INSERT INTO member VALUES ('w', ?, ?)", (s, k))
    con.close()


def _fleet():
    """Intention: one model of each outcome."""
    return _Fleet({
        "says_yes": '{"belongs": true, "why": "%s"}' % SECRET,
        "says_no": '{"belongs": "no"}',
        "garbled": '{"belongs": "maybe", "why": "%s"}' % SECRET,
        "silent": "",
        "broken": TimeoutError("timed out after 300 s"),
    })


def test_each_model_asked_is_kept_with_its_time_and_outcome(tmp_path):
    """Intention: every model asked is listed in order, with seconds and what came of it."""
    from warp2.webs import oracle
    state = tmp_path / "state"
    _web(state)
    tried = []
    answer, answered = oracle.by_models(state, _fleet(), "w", "hub", "c", tried=tried)
    assert answered == 2
    assert [t["model"] for t in tried] == ["says_yes", "says_no", "garbled", "silent", "broken"]
    assert [t["got"] for t in tried] == ["yes", "no", "no readable answer", "said nothing", "error"]
    assert all(isinstance(t["seconds"], float) and t["seconds"] >= 0.0 for t in tried)
    assert tried[-1]["error"].startswith("TimeoutError: timed out")
    assert all(t["error"] == "" for t in tried[:-1])


def test_no_question_or_reply_text_is_kept(tmp_path):
    """Intention: what a model said, and what it was asked, stay out of the record."""
    from warp2.webs import oracle
    state = tmp_path / "state"
    _web(state)
    tried = []
    oracle.by_models(state, _fleet(), "w", "hub", "c", tried=tried)
    text = repr(tried)
    assert SECRET not in text and "belongs" not in text and "hub" not in text


def test_the_turn_hands_on_who_was_asked(tmp_path, monkeypatch):
    """Intention: a turn that asked the models carries the list on its result, even when no one answered."""
    from warp2.webs import oracle
    state = tmp_path / "state"
    _web(state)
    # Intention: web 'w' is the one picked and the record cannot tell, so the models are asked.
    monkeypatch.setattr(oracle, "least_sure", lambda con: ("w", "hub", "c"))
    monkeypatch.setattr(oracle, "by_record", lambda *a, **k: None)
    said = oracle.turn(state, _Fleet({"silent": ""}))
    assert said["did"] == "nothing"
    assert [t["model"] for t in said["tried"]] == ["silent"]
