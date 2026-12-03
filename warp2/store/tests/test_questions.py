# WARP3/warp2/store/tests/test_questions.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_questions.py
#  Used by   : pytest.
#  Uses      : warp2/store/questions.py.
#  Description:
#    Holds held to three things: a hold is on the thing, lifting it keeps what
#    was said, and withdrawing is not the same as answering.
#  User intention (Andrew):
#    A refusal is a user-set hard limit — the only kind of hard limit allowed.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.store.questions import ANSWERED, OPEN, REQUIRED_NEED, WITHDRAWN, Questions
from warp2.store.store import Store


def _asking(tmp_path):
    store = Store(tmp_path / "state", run="q", view_path=tmp_path / "view.sqlite3")
    return store, Questions(store)


def test_a_hold_is_a_fact_about_the_thing(tmp_path):
    """Intention: so "what is blocked and why" is a question the store answers,
    and a hold that was lifted stays readable rather than disappearing."""
    store, asking = _asking(tmp_path)
    made = asking.ask("pkg/thing.py", "should this   hold at one\n or zero")
    assert made["text"] == "should this hold at one or zero"
    assert store.current(subject=made["question"], attr="state")[0]["value"] == OPEN
    assert store.current(subject=made["question"],
                         relation="derives")[0]["object"] == "pkg/thing.py"
    assert [row["about"] for row in asking.open_questions()] == ["pkg/thing.py"]
    assert asking.open_questions("pkg/other.py") == []


def test_the_answer_is_kept_on_the_question(tmp_path):
    """Intention: a decision made a month ago is readable next to the thing it
    was about. A hold that vanishes when it is lifted takes its reason away."""
    store, asking = _asking(tmp_path)
    made = asking.ask("pkg/thing.py", "one or zero")
    asking.answer(made["question"], "one, because the guard floors it")
    assert asking.open_questions() == []
    kept = store.current(subject=made["question"], attr="answer")[0]["value"]
    assert kept == "one, because the guard floors it"
    assert store.current(subject=made["question"], attr="state")[0]["value"] == ANSWERED
    # And the question itself is still there to be read.
    assert store.current(subject=made["question"], attr="question")[0]["value"] == "one or zero"


def test_withdrawing_is_not_answering(tmp_path):
    # Intention: nothing was decided, and the difference matters when somebody
    # reads it back later.
    store, asking = _asking(tmp_path)
    made = asking.ask("pkg/thing.py", "one or zero")
    asking.withdraw(made["question"], "asked by mistake")
    assert asking.open_questions() == []
    assert asking.standing() == {"asked": 1, "open": 0, "answered": 0, "withdrawn": 1}
    assert store.current(subject=made["question"],
                         attr="withdrawn_because")[0]["value"] == "asked by mistake"


def test_a_question_with_no_words_holds_nothing(tmp_path):
    store, asking = _asking(tmp_path)
    with pytest.raises(ValueError):
        asking.ask("pkg/thing.py", "   ")
    made = asking.ask("pkg/thing.py", "one or zero")
    with pytest.raises(ValueError):
        asking.answer(made["question"], "")
    with pytest.raises(KeyError):
        asking.answer("question:nothing-like-this", "yes")


def test_the_two_kinds_read_the_same_to_a_guard_and_differently_to_a_person(tmp_path):
    """Intention: one is a question only Andrew can answer, the other is
    research the system itself must finish. Both hold; they say different
    things about who lifts them."""
    store, asking = _asking(tmp_path)
    asking.ask("a.py", "which way")
    asking.ask("b.py", "what does the field say", kind=REQUIRED_NEED)
    kinds = {row["about"]: row["kind"] for row in asking.open_questions()}
    assert kinds == {"a.py": "user_question", "b.py": REQUIRED_NEED}
    assert asking.standing()["open"] == 2
