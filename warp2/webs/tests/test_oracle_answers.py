# WARP3/warp2/webs/tests/test_oracle_answers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_oracle_answers.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/webs/oracle.py, warp2/webs/home.py.
#  Description:
#    The oracle reads every shape a model's answer can come back in: a
#    plain string, a list, "belongs" given as the word "false", or no
#    usable answer at all. None of them may stop the assemble_webs step,
#    and a word like "false" must never be counted as a yes.
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations


class _Fleet:
    """Intention: a stand-in fleet — each model gives one fixed reply."""

    def __init__(self, replies):
        self.replies = replies

    def names(self):
        return list(self.replies)

    def ask(self, model, prompt):
        return self.replies[model]


def _web(state):
    """Intention: one web 'w' with three members in a scratch state folder."""
    from warp2.webs.home import db
    con = db(state)
    with con:
        con.execute("INSERT INTO web VALUES ('w', 'use', 'hub', 3, 0, 0, 0, 0)")
        for s, k in (("a", 1.0), ("b", 0.9), ("c", 0.1)):
            con.execute("INSERT INTO member VALUES ('w', ?, ?)", (s, k))
    con.close()


def test_string_answers_never_raise_and_false_words_are_no(tmp_path):
    """Intention: a string, a list, a JSON string and "false" as a word are all read without raising."""
    from warp2.webs import arbiter, oracle
    state = tmp_path / "state"
    _web(state)
    fleet = _Fleet({
        "plain": "yes it belongs",
        "json_string": '"{\\"belongs\\": true}"',
        "word_no": '{"belongs": "false", "why": "other job"}',
        "word_no2": '{"belongs": "No", "why": "other job"}',
        "garbled": '{"belongs": "maybe"}',
    })
    answer, answered = oracle.by_models(state, fleet, "w", "hub", "c")
    assert answered == 2
    assert answer == arbiter.APART


def test_no_usable_answer_is_no_answer(tmp_path):
    """Intention: when no model gave a readable in-or-out, the oracle says so instead of guessing."""
    from warp2.webs import oracle
    state = tmp_path / "state"
    _web(state)
    assert oracle.by_models(state, _Fleet({"m": "I am not sure"}), "w", "hub", "c") == (None, 0)


def test_belongs_reads_words_and_booleans():
    """Intention: true/false, yes/no and their words map to in or out; anything else is no answer."""
    from warp2.webs.oracle import belongs
    assert belongs(True) is True and belongs(False) is False
    assert belongs("true") is True and belongs(" Yes ") is True
    assert belongs("false") is False and belongs("no") is False
    assert belongs("maybe") is None and belongs(None) is None and belongs({"x": 1}) is None


def test_the_answer_written_last_is_the_one_read():
    """Intention (2026-10-04): a model that changes its mind ends with its answer; that one counts."""
    from warp2.webs.oracle import said_in
    assert said_in(['{"belongs": true}', '{"belongs": "no"}']) is False
    assert said_in(['{"belongs": "no"}', '{"note": 1}']) is False
