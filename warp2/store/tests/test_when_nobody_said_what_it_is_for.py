# WARP3/warp2/store/tests/test_when_nobody_said_what_it_is_for.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_when_nobody_said_what_it_is_for.py
#  Used by   : pytest.
#  Uses      : warp2/store/unstated.py, warp2/store/questions.py,
#              warp2/research/need.py, warp2/store/projects.py.
#  Description:
#    The three things that must happen when nobody has said what a thing is
#    for: a note to ask, research raised to go and look, and an answer now from
#    the best this tree already knows — carried with its source, and never in
#    the user's voice.
#  User intention (Andrew, 2026-09-07):
#    "When user intention is not known it needs to make a note to ask and use
#    the best known practice for the situation." And: "it should also do
#    research online for the best known practice at that point."
# ============================================================================
from __future__ import annotations

from warp2.research.need import Needs
from warp2.store.projects import Projects
from warp2.store.questions import TO_ASK, USER_QUESTION, Questions
from warp2.store.store import Store
from warp2.store.unstated import INHERITED, PRACTICE, STATED, UNKNOWN, Unstated


def _machine(tmp_path):
    store = Store(tmp_path / "state" / "store", run="u",
                  view_path=tmp_path / "view.sqlite3")
    questions = Questions(store)
    return store, questions, Unstated(store, questions, Needs(store))


def test_what_a_person_said_is_used_and_nothing_is_asked(tmp_path):
    """Intention: the whole mechanism must be invisible when the thing it exists
    for has not happened. A stated intention is used, is marked as stated, and
    raises no note and no research."""
    store, questions, unstated = _machine(tmp_path)
    store.assert_fact("a/thing.py", "has", attr="user_intention",
                      value="hold the number at one")
    known = unstated.working_intention("a/thing.py", kind="build")
    assert known == {"text": "hold the number at one", "source": STATED,
                     "from": "a/thing.py", "asked": "", "researching": ""}
    assert questions.open_questions() == []


def test_silence_makes_a_note_to_ask_that_holds_nothing(tmp_path):
    """A NOTE, NOT A HOLD, AND THE DIFFERENCE IS THE WHOLE INSTRUCTION.

    Intention: `Questions.ask` normally stops every altering action aimed at the
    thing until Andrew answers, which is right when HE raised the doubt. This
    doubt is the machine's, and blocking on it would turn "use the best known
    practice meanwhile" into "do nothing until asked".
    """
    store, questions, unstated = _machine(tmp_path)
    known = unstated.working_intention("a/thing.py", kind="build")
    assert known["asked"]
    held = questions.open_questions("a/thing.py")
    assert len(held) == 1
    assert held[0]["kind"] == TO_ASK
    assert held[0]["kind"] != USER_QUESTION
    assert unstated.waiting() == held


def test_the_work_is_told_the_best_practice_this_tree_already_holds(tmp_path):
    """THE HOLE THIS WAS BUILT FOR.

    Intention: with nothing stated, the loop set no `proves_intention`, so the
    gate's `realizes_the_intention` clause SPOKE NOTHING to the work and then
    PASSED it — its coverage reads (0, 0), no opinion. A file could be built
    for no stated reason and accepted. The contract's purpose is not a guess:
    it is the line every unit of that kind is already judged against.
    """
    store, questions, unstated = _machine(tmp_path)
    known = unstated.working_intention("a/thing.py", kind="build")
    assert known["source"] == PRACTICE
    assert known["text"] == "write the artifact an intention calls for"
    assert known["from"] == "contract:build"


def test_a_persons_words_about_the_project_beat_this_trees_words_about_the_kind(tmp_path):
    """Intention: an area of a project inherits what the project is for, and
    that is still a person's sentence — better than the tree's own statement
    about a kind of work, and marked as inherited so it is never mistaken for
    something said about this exact file."""
    store, questions, unstated = _machine(tmp_path)
    store.assert_fact("project:thing", "has", attr="user_intention",
                      value="test centering training through image generation")
    known = unstated.working_intention("a/thing.py", kind="build",
                                       project="project:thing")
    assert known["source"] == INHERITED
    assert known["text"] == "test centering training through image generation"
    assert known["from"] == "project:thing"


def test_research_is_raised_about_the_thing_itself(tmp_path):
    """Intention: Andrew asked for research online at that point, and the need
    is about the unstated thing — which is what a person reading the list would
    expect it to be about. The project it belongs to is named inside the
    question, as context, not as the subject."""
    store, questions, unstated = _machine(tmp_path)
    store.assert_fact("project:thing", "has", attr="user_intention",
                      value="test centering training through image generation")
    known = unstated.working_intention("projects/thing/shrink.py", kind="build",
                                       project="project:thing")
    assert known["researching"]
    raised = Needs(store).open_needs()
    assert len(raised) == 1
    assert raised[0]["about"] == "projects/thing/shrink.py"
    assert "best known practice" in raised[0]["question"]
    assert "shrink" in raised[0]["question"]
    assert "thing" in raised[0]["question"]


def test_research_is_raised_even_when_nothing_at_all_is_stated(tmp_path):
    """ANDREW, 2026-09-07: "THE NEED FOR RESEARCH SHOULD COME FROM LITERALLY
    EVERYTHING."

    Intention: this used to raise nothing here, because `raise_need` refused a
    need about anything with no stated intention. That rule stopped the machine
    looking things up at the exact moment it knew least, which is when looking
    up is worth most. The need is raised, and it records that NOTHING WAS
    STATED as what seeded it — so research grown out of a silence stays visible
    as that rather than looking like research grown out of somebody's words.
    """
    store, questions, unstated = _machine(tmp_path)
    known = unstated.working_intention("a/thing.py", kind="build")
    assert known["researching"]
    raised = Needs(store).open_needs()
    assert len(raised) == 1
    assert raised[0]["about"] == "a/thing.py"
    assert raised[0]["seeded_by"] == "nobody has said what this is for"
    assert known["asked"] and known["source"] == PRACTICE


def test_a_kind_this_tree_says_nothing_about_says_so(tmp_path):
    """Intention: UNKNOWN is an honest answer and it is different from a
    stand-in. A caller must be able to tell "we guessed sensibly" from "we have
    nothing", and neither is ever written as the user's word."""
    store, questions, unstated = _machine(tmp_path)
    known = unstated.working_intention("a/thing.py", kind="not_a_kind_of_work")
    assert known["source"] == UNKNOWN and known["text"] == ""
    assert known["asked"]


def test_the_stand_in_is_never_written_as_the_users_intention(tmp_path):
    """THE ONE THING THIS MUST NOT DO.

    Intention: 198,047 model-written intentions in WARP's graph are why this
    tree exists. A stand-in that gets stored as `user_intention` would be that
    again, one file at a time. It is returned to the caller with its source and
    written nowhere.
    """
    store, questions, unstated = _machine(tmp_path)
    unstated.working_intention("a/thing.py", kind="build")
    assert store.current(subject="a/thing.py", attr="user_intention") == []


def test_asking_twice_about_the_same_thing_is_one_note(tmp_path):
    """Intention: this is reached on every pass that builds a unit's context. A
    note that multiplied would bury the list it exists to be."""
    store, questions, unstated = _machine(tmp_path)
    first = unstated.working_intention("a/thing.py", kind="build")
    again = unstated.working_intention("a/thing.py", kind="build")
    assert first["asked"] == again["asked"]
    assert len(unstated.waiting()) == 1
