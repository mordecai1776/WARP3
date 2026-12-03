# WARP3/warp2/research/tests/test_looking_things_up.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_looking_things_up.py
#  Used by   : pytest.
#  Uses      : warp2/research/{need,look}.py, warp2/store/store.py.
#  Description:
#    Research held to four things: a need may only come from a stated
#    intention, a question must be one, every source is checked, and a finding
#    can never stand as high as a proof.
#  User intention (Andrew):
#    Need-gated and capped below certainty. Outside evidence informs; it never
#    proves.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.evidence import Evidence
from warp2.research.look import Look
from warp2.research.need import Needs, NotAQuestion, phrase
from warp2.store.store import Store

# The real question WARP asked, cut down. It was recorded as VERIFIED against
# an excerpt about larval zebrafish behaviour.
THE_REAL_ONE = ('What current external evidence should inform intention '
                '`alternate`: {"alt_research": "OUTSIDE-SOURCE ALT RESEARCH '
                'unavailable this run; for its stated purpose')

GOOD = {"url": "https://arxiv.org/abs/2511.09803",
        "text": "Retrieval as a decision. " * 40}


def _world(tmp_path, fetch=None):
    store = Store(tmp_path / "state", run="res", view_path=tmp_path / "view.sqlite3")
    evidence = Evidence(tmp_path / "evidence")
    return store, Needs(store), Look(store, evidence=evidence, fetch=fetch)


def test_the_question_warp_actually_asked_is_refused():
    """ONE RULE WOULD HAVE STOPPED ALL 469 RECORDS.

    Intention: WARP asked an error message quoted into itself, and recorded the
    answer as verified against literature about zebrafish. A pipeline that
    turns a malformed string into a literature search will find literature —
    there is always literature. A question that is not a sentence is not a
    question, and checking costs a length check.
    """
    with pytest.raises(NotAQuestion):
        phrase(THE_REAL_ONE)
    with pytest.raises(NotAQuestion):
        phrase("")
    with pytest.raises(NotAQuestion):
        phrase("what about it")
    with pytest.raises(NotAQuestion):
        phrase("word " * 60)
    # And a real one passes.
    assert phrase("  does retrieving   always beat retrieving sometimes ") == \
        "does retrieving always beat retrieving sometimes"


def test_a_need_may_come_from_anything_and_says_what_it_came_from(tmp_path):
    """THE LAW CHANGED 2026-09-07 AND THE REASON FOR IT DID NOT.

    Intention: this refused a need about anything with no stated intention,
    because WARP wrote 198,047 machine-invented intention tags against 220 real
    ones and research asked its questions from them. Andrew: "the need for
    research should come from literally everything." The danger was never that
    a thing got researched — it was that a model's sentence got treated as his
    and became the seed of everything downstream. Refusing to research an
    unstated thing never prevented that; it only stopped the machine looking
    things up at the moment it knew least. So the protection MOVED: a need
    records what seeded it, and research grown from an invention stays visible
    as that.
    """
    store, needs, look = _world(tmp_path)
    raised = needs.raise_need("pkg/thing.py", "how should the shrink guard behave")
    assert raised["need"].startswith("need:")
    assert raised["seeded_by"] == "nothing was stated about it"

    store.assert_fact("pkg/other.py", "has", attr="user_intention",
                      value="hold the number at one")
    from_words = needs.raise_need("pkg/other.py", "how should the shrink guard behave")
    assert from_words["seeded_by"] == "a stated intention"

    named = needs.raise_need("pkg/third.py", "how should the shrink guard behave",
                             seed="a model said so")
    assert named["seeded_by"] == "a model said so"
    assert {item["about"] for item in needs.open_needs()} == {
        "pkg/thing.py", "pkg/other.py", "pkg/third.py"}
    assert {item["seeded_by"] for item in needs.open_needs()} == {
        "nothing was stated about it", "a stated intention", "a model said so"}


def test_a_thing_that_is_not_a_question_is_still_refused(tmp_path):
    """Intention: widening WHAT may be asked about must not widen WHAT COUNTS
    AS A QUESTION. A fragment, a paste and a blob of JSON are all still not
    questions, whatever they are asked about."""
    store, needs, look = _world(tmp_path)
    with pytest.raises(NotAQuestion):
        needs.raise_need("pkg/thing.py", "why")
    with pytest.raises(NotAQuestion):
        needs.raise_need("pkg/thing.py", '{"not": "a question"}')


def test_a_source_that_did_not_resolve_is_not_a_source(tmp_path):
    """MEASURED IN THE FIELD, AND IT IS WORSE WITH A SEARCH TOOL.

    Intention: 3 to 13% of the URLs models cite are fabricated with no
    historical record, and agents WITH a search tool hallucinate more than
    models without one — 10.7% against 4.8%. The mitigation is mechanical and
    it took every model tested below 1%.
    """
    store, needs, look = _world(tmp_path)
    assert look.check({"url": "not-an-address", "text": "x" * 900})["state"] == "dead"
    assert look.check({"url": "https://a.example/b", "text": ""})["state"] == "dead"
    # It resolved, which is not the same as it having said something.
    thin = look.check({"url": "https://a.example/b", "text": "Please enable cookies."})
    assert thin["state"] == "thin"
    live = look.check(GOOD)
    assert live["state"] == "live" and live["digest"]


def test_the_bytes_that_were_read_are_kept(tmp_path):
    # Intention: so the claim can be checked again without trusting anybody's
    # memory of the page — the same rule as a hash-bound verification receipt.
    store, needs, look = _world(tmp_path, fetch=lambda q: [GOOD])
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    need = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    done = look.about(need["need"])
    assert done["found"] is True
    digest = store.current(subject=GOOD["url"], attr="content_digest")[0]["value"]
    assert look.evidence.get(digest).decode("utf-8") == GOOD["text"]


def test_a_finding_can_never_stand_as_high_as_a_proof(tmp_path):
    """ANDREW'S RULE, AS A NUMBER RATHER THAN AS A HABIT.

    Intention: outside evidence informs; it never proves. A verification
    receipt is the only thing in this system that reaches the top, and research
    must not be able to stand beside it.
    """
    store, needs, look = _world(tmp_path, fetch=lambda q: [GOOD])
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    need = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    look.about(need["need"])
    found = look.findings("pkg/thing.py")
    assert len(found) == 1
    # Intention (BUILD_LOG 2510): this used to be the setting that said 700 for everything. A finding is written
    # "not known" on purpose - a search alone stands behind it - so it carries the bottom step of the ladder across
    # the range, (1 + 0) / (1 + 5) x 1000 = 167, and it rises only when enough judges agree on the same bytes.
    assert found[0]["confidence"] == 167
    assert found[0]["confidence"] < 1000
    assert found[0]["sources"] == [GOOD["url"]]


def test_finding_nothing_is_an_answer_and_the_need_is_set_down(tmp_path):
    """Intention: 92.3% of WARP's records came back insufficient and that was
    the pipeline being honest — what was missing is that nothing read the
    number. A need that keeps coming back empty is a question that cannot be
    answered this way."""
    from warp2.research import need as need_mod
    store, needs, look = _world(tmp_path, fetch=lambda q: [])
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    raised = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    states = [look.about(raised["need"])["state"]
              for _ in range(int(need_mod.MOST_ATTEMPTS))]
    assert states[-1] == "set_down"
    assert states[:-1] == ["open"] * (int(need_mod.MOST_ATTEMPTS) - 1)
    standing = needs.standing()
    assert standing["set_down"] == 1 and standing["answered"] == 0
    assert standing["share_answered"] == 0.0


def test_a_look_that_breaks_counts_as_an_attempt_not_as_a_silence(tmp_path):
    def explodes(question):
        raise RuntimeError("the network is not there")

    store, needs, look = _world(tmp_path, fetch=explodes)
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    raised = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    done = look.about(raised["need"])
    assert done["found"] is False
    assert "RuntimeError" in done["said"]
    assert needs.open_needs()[0]["attempts"] == 1


def test_with_nothing_to_look_with_it_says_so(tmp_path):
    # Intention: the fetcher is injected, and a machine with no network is the
    # ordinary case for this tree rather than a failure of it.
    store, needs, look = _world(tmp_path)
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    raised = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    done = look.about(raised["need"])
    assert done["found"] is False
    assert "nothing here can go and look" in done["said"]


def test_too_many_sources_are_not_all_kept(tmp_path):
    """Intention: WARP fetched 1,164 sources across 469 records and 452 of them
    went to a registry of social-science trial pre-registrations. More sources
    is not more evidence."""
    from warp2.research import look as look_mod
    many = [{"url": f"https://a.example/{i}", "text": "words " * 200} for i in range(20)]
    store, needs, look = _world(tmp_path, fetch=lambda q: many)
    store.assert_fact("pkg/thing.py", "has", attr="user_intention", value="hold at one")
    raised = needs.raise_need("pkg/thing.py", "does retrieving always beat sometimes")
    done = look.about(raised["need"])
    assert len(done["kept"]) == int(look_mod.MOST_SOURCES)


# -- what may become a concept ------------------------------------------------

def test_an_answer_about_something_else_does_not_become_a_concept():
    """Intention: MEASURED ON THE LIVE STORE, 2026-09-10. Thirty-two concepts
    were minted in a single day and among them were `the_arsenal_football_club`,
    `guardian_blood_balance`, `the_world_tag_team_championship`, `nicholas` —
    "the youngest champion at 10 years old" — and `foetus_papyraceus`. The
    parser was working perfectly. Those are what the fetcher came back with, and
    nothing anywhere asked whether the answer had to do with the question."""
    from warp2.research.look import asked_about, is_about_the_question
    asked = asked_about("what is the best known practice for describe of "
                        "tagnet.py TagNet.register and what should it be for")
    off_topic = [
        ("The Arsenal Football Club", "The Arsenal Football Club is a professional football club based in Islington"),
        ("Guardian Blood Balance", "Guardian Blood Balance is a dietary supplement that comprises all-natural ingredients"),
        ("Nicholas", "Nicholas is the youngest champion at 10 years old, also making him the first"),
        ("Foetus papyraceus", "Foetus papyraceus is a rare complication of twin pregnancy where one twin dies"),
        ("The demand for justice", "The demand for justice is the most fundamental right of the citizens who"),
        ("But this", "But this is the truth, and in order to correct it, it is necessary first to know it"),
        ("This measurement", "This measurement allows observation of the thermo-elastic effect in the specimen"),
        ("They", "They allow a user to bid on spare compute capacity in Amazon's data centres"),
    ]
    for term, definition in off_topic:
        assert not is_about_the_question(term, definition, asked), term
    assert is_about_the_question(
        "TagNet", "TagNet is the tag network configuration registry", asked)


def test_knowledge_that_is_new_still_gets_through():
    """Intention: the gate must drop what is ELSEWHERE without dropping what is
    NEW. Research exists to find things the graph does not hold yet, so a
    concept nobody has heard of is kept when it is what was asked about."""
    from warp2.research.look import asked_about, is_about_the_question
    asked = asked_about("what are the key principles and algorithms of federated learning")
    assert is_about_the_question(
        "Federated Learning",
        "Federated Learning (FL) allows edge devices to collaboratively learn a shared model.",
        asked)
    assert not is_about_the_question(
        "The Arsenal Football Club",
        "The Arsenal Football Club is a professional football club.", asked)


def test_with_nothing_asked_there_is_nothing_to_ground_against():
    """Intention: the gate is derived from the question, so with no question it
    has nothing to say and the older behaviour stands rather than everything
    being refused."""
    from warp2.research.look import extract_knowledge_elements
    found = extract_knowledge_elements(
        "Widgets are a kind of thing. Sprockets refer to another thing.", topic="")
    assert [c["id"] for c in found["concepts"]] == ["concept:widgets", "concept:sprockets"]


def test_the_page_is_still_read_even_when_no_concept_survives():
    """Intention: the gate stops a SUBJECT being minted from off-topic prose. It
    does not throw the reading away — the summary is what the need was after."""
    from warp2.research.look import extract_knowledge_elements
    found = extract_knowledge_elements(
        "Widgets are a kind of thing used in assembly. "
        "The Arsenal Football Club is a professional club based in Islington.",
        topic="what is the usual way to do the build of widgets")
    assert [c["id"] for c in found["concepts"]] == ["concept:widgets"]
    assert found["summary"], "the reading was thrown away with the concepts"


def test_a_bare_english_word_is_not_what_the_question_is_about():
    """Intention: THE ROOT OF THE WHOLE JUNK PROBLEM, measured on the live store
    2026-09-10. Every one of these was the web answering an English word rather
    than the thing WARP asked about:

        balance.py    -> "Guardian Blood Balance is a dietary supplement"
        spot          -> "Foetus papyraceus is a rare complication of twin pregnancy"
        TagNet.weight -> "Nicholas is the youngest champion at 10 years old"
        device.py     -> "Federated Learning allows edge devices to..."

    Two halves fix it and both are held here: the thing is named by its folder
    as well as its leaf, and the answer must meet more than one word of the
    question — because a page selling Guardian Blood Balance does contain the
    word "balance"."""
    from warp2.research.look import asked_about, is_about_the_question
    from warp2.research.wonder import name_of

    assert name_of("projects/single_point_of_truth/spot/balance.py") == "spot balance.py"
    assert name_of("warp2/store/tagnet.py::TagNet.weight") == "store tagnet.py::TagNet.weight"
    assert name_of("syntax") == "syntax", "a thing with no folder is still itself"

    asked = asked_about("what is the usual way to do the describe of spot balance.py")
    assert asked == {"spot", "balance"}, asked
    assert not is_about_the_question(
        "Guardian Blood Balance",
        "Guardian Blood Balance is a dietary supplement that comprises all-natural ingredients",
        asked)
    assert is_about_the_question(
        "Balance",
        "Balance in the single point of truth spot is the ratio of positive to negative",
        asked)


def test_a_one_word_question_is_met_by_that_one_word():
    """Intention: the rule reads "at least two of the question's words" because
    most questions have several. A question that only has one cannot be asked
    for two, so it asks for the one it has rather than refusing everything."""
    from warp2.research.look import asked_about, is_about_the_question
    asked = asked_about("what is the usual way to do the build of widgets")
    assert len(asked) == 1, asked
    assert is_about_the_question("Widgets", "Widgets are a kind of thing used in assembly", asked)
    assert not is_about_the_question("Sprockets", "Sprockets are another thing entirely", asked)
