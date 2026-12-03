# WARP3/warp2/store/tests/test_store.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_store.py
#  Used by   : pytest.
#  Uses      : warp2/store/store.py and, through it, schema, projection, the
#              fact lane and the evidence lane.
#  Description:
#    Holds the store to the four promises the audit demanded of it: a fact is
#    small, nothing is overwritten, the view can be destroyed without loss, and
#    the questions WARP actually asks are the ones it answers well.
#  User intention (Andrew):
#    The wipe test is the one that matters. WARP's worst incident reduced the
#    graph to three nodes and took a recovery from two archives; here the same
#    event is a rebuild, and this file is where that is proven rather than
#    claimed.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.store.schema import SchemaError
from warp2.store.store import Store, store_home


def _store(tmp_path, run="r1"):
    return Store(tmp_path / "state", run=run, stamp={"code": "abc", "clauses": "gate-v1"})


def test_a_fact_is_stated_and_is_true_now(tmp_path):
    s = _store(tmp_path)
    s.assert_fact("warp2/store/store.py", "depends_on", "warp2/store/schema.py", confidence=900)
    facts = s.current(subject="warp2/store/store.py")
    assert len(facts) == 1
    assert facts[0]["relation"] == "depends_on"
    assert facts[0]["confidence"] == 900
    assert facts[0]["valid_to"] is None


def test_the_same_claim_twice_is_one_fact(tmp_path):
    # Intention: WARP held 399,128 tags for ~56,150 nodes, much of it the same
    # thing said again. Identity is the content of the claim, so saying it
    # twice costs nothing and changes nothing.
    s = _store(tmp_path)
    first = s.assert_fact("a", "contains", "b")
    second = s.assert_fact("a", "contains", "b")
    assert first == second
    assert len(s.current(subject="a")) == 1


def test_a_new_status_ends_the_old_one_instead_of_overwriting_it(tmp_path):
    s = _store(tmp_path)
    s.assert_fact("part.py", "has", attr="status", value="NEEDS_BUILD")
    s.assert_fact("part.py", "has", attr="status", value="BUILT")
    current = s.current(subject="part.py", attr="status")
    assert [f["value"] for f in current] == ["BUILT"]
    history = [(f["value"], f["valid_to"] is not None) for f in s.history("part.py")]
    assert history == [("NEEDS_BUILD", True), ("BUILT", False)]
    assert "superseded" in [f["reason"] for f in s.history("part.py")][0]


def test_what_was_believed_at_a_moment_is_still_answerable(tmp_path):
    # Intention: the second time axis, and the reason the store is temporal. A
    # decision made last Tuesday was made on last Tuesday's information.
    s = _store(tmp_path)
    s.assert_fact("part.py", "has", attr="status", value="NEEDS_BUILD",
                  valid_from="2026-08-01T00:00:00+00:00")
    s.assert_fact("part.py", "has", attr="status", value="BUILT",
                  valid_from="2026-08-20T00:00:00+00:00")
    then = s.as_of("2026-08-10T00:00:00+00:00", subject="part.py")
    assert [f["value"] for f in then] == ["NEEDS_BUILD"]


def test_an_invalidated_fact_leaves_the_present_but_not_the_record(tmp_path):
    s = _store(tmp_path)
    key = s.assert_fact("a.py", "depends_on", "b.py")
    s.invalidate(key, reason="b.py was removed in the refactor")
    assert s.current(subject="a.py") == []
    kept = s.history("a.py")
    assert len(kept) == 1 and kept[0]["reason"].startswith("b.py was removed")


def test_the_vocabulary_is_the_gate(tmp_path):
    s = _store(tmp_path)
    with pytest.raises(SchemaError) as refused:
        s.assert_fact("a", "relates_to", "b")
    # Intention: a refusal that does not say what IS allowed teaches nothing.
    assert "vocabulary" in str(refused.value)
    with pytest.raises(SchemaError):
        s.assert_fact("a", "depends_on")           # a relation needs an object
    with pytest.raises(SchemaError):
        s.assert_fact("a", "has", value="x")       # an attribute needs a key
    with pytest.raises(SchemaError):
        s.assert_fact("a", "contains", "b", confidence=True)   # a flag is not a magnitude


def test_a_big_value_lives_in_evidence_and_the_fact_stays_small(tmp_path):
    # Intention: the direct answer to ~1.7 KB per fact. The row says what the
    # value is; the value itself is stored once, by content, elsewhere.
    s = _store(tmp_path)
    body = "def build():\n    return 1\n" * 500
    s.assert_fact("part.py", "has", attr="source", value=body)
    fact = s.current(subject="part.py", attr="source")[0]
    assert len(fact["value"]) <= 256
    assert fact["evidence"]
    assert s.payload(fact) == body


def test_the_multi_hop_question_is_the_one_it_answers_well(tmp_path):
    s = _store(tmp_path)
    s.assert_fact("a.py", "depends_on", "b.py")
    s.assert_fact("b.py", "depends_on", "c.py")
    s.assert_fact("c.py", "depends_on", "d.py")
    s.assert_fact("unrelated.py", "depends_on", "z.py")
    reached = {(f["subject"], f["object"]) for f in s.related("a.py", ("depends_on",), depth=3)}
    assert ("c.py", "d.py") in reached
    assert ("unrelated.py", "z.py") not in reached
    shallow = {f["object"] for f in s.related("a.py", ("depends_on",), depth=1)}
    assert shallow == {"b.py"}


def test_the_reverse_question_is_the_same_walk_backwards(tmp_path):
    # Intention: "what would break if I change this" is the question a builder
    # asks most, and it is the same edges read the other way — not a second
    # index that has to be kept in agreement.
    s = _store(tmp_path)
    s.assert_fact("a.py", "depends_on", "shared.py")
    s.assert_fact("b.py", "depends_on", "shared.py")
    dependents = {f["subject"] for f in s.related("shared.py", ("depends_on",), backward=True)}
    assert dependents == {"a.py", "b.py"}


def test_text_search_finds_what_neither_a_lookup_nor_a_walk_would(tmp_path):
    s = _store(tmp_path)
    s.assert_fact("intention_1", "has", attr="intention",
                  value="everything scored must also be trainable")
    s.assert_fact("intention_2", "has", attr="intention",
                  value="the loom must never sit idle")
    found = [f["subject"] for f in s.search("trainable")]
    assert found == ["intention_1"]


def test_the_kg_is_only_the_record(tmp_path):
    """THE WIPE TEST.

    Intention: WARP's worst incident reduced the graph to three nodes and took
    a recovery from two archives. Here there is nothing to lose but the
    record: (BUILD_LOG 1656c) the store keeps no view - it answers from the
    record held small and the lane as written - so opening it again, with the
    small KG's pages taken away, gives every answer back.
    """
    import shutil
    from warp2.store.small_kg.layout import folder
    s = _store(tmp_path)
    s.assert_fact("a.py", "depends_on", "b.py", confidence=800)
    s.assert_fact("a.py", "has", attr="status", value="NEEDS_BUILD")
    s.assert_fact("a.py", "has", attr="status", value="BUILT")
    key = s.assert_fact("old.py", "contains", "gone.py")
    s.invalidate(key, reason="deleted")
    before = s.history("a.py")
    s.close()
    shutil.rmtree(folder(s.state), ignore_errors=True)

    reopened = _store(tmp_path)
    assert [f["value"] for f in reopened.current(subject="a.py", attr="status")] == ["BUILT"]
    # Four facts made: the status promoted to BUILT ended NEEDS_BUILD, which stays a fact, ended.
    assert reopened.rebuild() == 4
    assert reopened.history("a.py") == before
    assert [f["value"] for f in reopened.current(subject="a.py", attr="status")] == ["BUILT"]
    assert reopened.current(subject="old.py") == []


def test_two_state_folders_never_share_what_they_know(tmp_path):
    """THE DEFECT A FORTY-PASS SOAK FOUND, AND NOTHING ELSE WOULD HAVE.

    Intention: a view kept outside the tree once outlived its state folder and
    answered questions about a lane that no longer existed. (BUILD_LOG 1656c)
    There is no view to outlive anything now: each store reads its own record,
    so a second state folder knows nothing of the first.
    """
    from warp2.store.store import Store
    first = Store(tmp_path / "one", run="a")
    first.assert_fact("from-the-first-lane.py", "has", attr="status", value="BUILT")
    assert first.current(subject="from-the-first-lane.py")
    second = Store(tmp_path / "two", run="b")
    assert second.current(subject="from-the-first-lane.py") == []
    second.assert_fact("from-the-second-lane.py", "has", attr="status", value="BUILT")
    assert second.current(subject="from-the-second-lane.py")


def test_a_store_sees_what_another_wrote(tmp_path):
    # Intention: two stores on one lane (two processes of the warp) - what one writes the other answers with at
    # its next question, as the shared view did; only what was written since its last look is read.
    from warp2.store.store import Store
    reader = Store(tmp_path / "state", run="a")
    writer = Store(tmp_path / "state", run="b")
    writer.assert_fact("a.py", "has", attr="status", value="BUILT")
    assert [f["value"] for f in reader.current(subject="a.py", attr="status")] == ["BUILT"]
    writer.assert_fact("a.py", "has", attr="status", value="TESTED")
    assert [f["value"] for f in reader.current(subject="a.py", attr="status")] == ["TESTED"]


def test_the_lane_is_tamper_evident_like_every_other_lane(tmp_path):
    s = _store(tmp_path)
    s.assert_fact("a", "contains", "b")
    assert s.verify()["ok"] is True


def test_the_store_reports_what_it_costs_per_fact(tmp_path):
    # Intention: the number that ruined the first tree, watched from the first
    # day rather than discovered at 105 GB.
    s = _store(tmp_path)
    for i in range(200):
        s.assert_fact(f"part_{i}.py", "depends_on", "shared.py", confidence=500)
    weight = s.weight()
    assert weight["facts"] == 200
    assert weight["lane_bytes"] > 0
    # The budget is WARP's measured 1.7 KB per fact, and the store must stay
    # well under it — measured at ~753 bytes per fact (view plus lane) at 5,000
    # facts on 2026-08-27. Small stores pay page overhead, so the ceiling here
    # is generous; the ratchet is that it may only come down.
    assert weight["bytes_per_fact_total"] < 1700, weight


def test_two_writers_on_one_lane_do_not_leave_two_live_answers(tmp_path):
    """THE DEFECT BEHIND A COUNTER THAT COUNTED BACKWARDS.

    Intention: the supersede in `assert_fact` can only end what the WRITER'S
    OWN VIEW can see, and two writers on one lane each hold their own. Measured
    on the live record 2026-09-04: 118 subject/attribute pairs had more than
    one live row. It surfaced as `attempts` on one work item reading 8, then 6,
    then 8 again inside a single process — the counter `MAX_ATTEMPTS` sinks on,
    so a unit that should have been set down after three tries was taken ten
    times. `clause:asserts_behaviour` had five live `passed` rows and the
    gate's scoreboard was reading the oldest.

    The read boundary answers with the LAST statement, so the invariant the
    store already promises — a thing has one status at a time — is true of what
    a reader gets even when the record underneath it is not tidy.
    """
    one = Store(tmp_path / "store", run="one")
    two = Store(tmp_path / "store", run="two")
    one.assert_fact("work:x", "has", attr="attempts", value="1")
    two.assert_fact("work:x", "has", attr="attempts", value="2")
    one.assert_fact("work:x", "has", attr="attempts", value="3")

    # A third store over the one true lane sees everything both wrote.
    rebuilt = Store(tmp_path / "store", run="three")
    answers = rebuilt.current(subject="work:x", attr="attempts")
    assert [fact["value"] for fact in answers] == ["3"]
    # Both spellings readers use in this tree agree, which is the point.
    assert answers[0]["value"] == answers[-1]["value"] == "3"


def test_everything_about_a_subject_is_still_everything(tmp_path):
    """Intention: the collapse is for the ATTRIBUTE question only. "What is
    true about this thing" is a different question and every live row there is
    a real row of the record — `retire_empty` walks exactly those to invalidate
    a term's edges, and hiding one would leave it live for ever."""
    store = Store(tmp_path / "store", run="s")
    store.assert_fact("thing", "has", attr="colour", value="red")
    store.assert_fact("thing", "has", attr="size", value="big")
    store.assert_fact("thing", "depends_on", "other")
    assert len(store.current(subject="thing")) == 3


def test_a_superseded_value_is_still_readable_as_history(tmp_path):
    """Intention: dehydrate, never delete. The collapse is a reading, not a
    removal — what was believed earlier stays answerable, which is the whole
    reason this store is temporal."""
    store = Store(tmp_path / "store", run="s")
    store.assert_fact("thing", "has", attr="state", value="open")
    store.assert_fact("thing", "has", attr="state", value="done")
    assert [f["value"] for f in store.current(subject="thing", attr="state")] == ["done"]
    assert "open" in [f["value"] for f in store.history("thing")]


def _lane_entries(tmp_path):
    # Intention: the lane lives under the STORE folder, which `store_home`
    # names — see warp2/store/store.py. Spelling the path again here is how
    # a test comes to assert about a folder nothing writes to.
    from warp2.tags.lane import lane_path
    lane = lane_path(store_home(tmp_path / "state"))
    return len(lane.read_text(encoding="utf-8").strip().splitlines()) if lane.exists() else 0


def test_saying_a_fact_that_is_already_true_writes_nothing(tmp_path):
    """Intention: THE LANE IS A RECORD OF WHAT CHANGED.

    The key covers subject, relation, object, attribute and value, so a live
    fact with this key is this exact statement, already standing — and the
    projection has said since the first day that "the same claim asserted
    twice is one fact" and ignores the row. Only the lane grew.

    MEASURED on Andrew's real lane 2026-09-11: 1,170,587 asserts against
    407,823 distinct facts. **65.2% of everything ever written was a
    restatement of something already exactly true.**
    """
    store = _store(tmp_path)

    for _ in range(5):
        store.assert_fact("thing:a", "has", attr="kind", value="same")
    assert _lane_entries(tmp_path) == 1

    for _ in range(4):
        store.assert_fact("thing:a", "derives", "thing:b")
    assert _lane_entries(tmp_path) == 2

    assert len(store.current(subject="thing:a", attr="kind")) == 1


def test_a_real_change_is_still_written(tmp_path):
    """Intention: the saving must never cost a change. Superseding, ending and
    re-stating something that had stopped being true all still reach the lane.
    """
    store = _store(tmp_path)

    store.assert_fact("thing:a", "has", attr="kind", value="one")
    after_first = _lane_entries(tmp_path)

    store.assert_fact("thing:a", "has", attr="kind", value="two")
    assert _lane_entries(tmp_path) == after_first + 2, "supersede + assert"
    assert [f["value"] for f in store.current(subject="thing:a", attr="kind")] == ["two"]

    key = store.current(subject="thing:a", attr="kind")[0]["key"]
    store.invalidate(key, reason="no longer")
    ended = _lane_entries(tmp_path)
    assert store.current(subject="thing:a", attr="kind") == []

    # It stopped being true, so saying it again IS news.
    store.assert_fact("thing:a", "has", attr="kind", value="two")
    assert _lane_entries(tmp_path) == ended + 1
    assert [f["value"] for f in store.current(subject="thing:a", attr="kind")] == ["two"]


def test_confidence_is_fixed_at_first_statement_and_says_so(tmp_path):
    """Intention: `fact_live` is UNIQUE on (key) WHERE valid_to IS NULL, and
    confidence is not in the key — so a live fact stated again with a
    different number was NEVER taken by the view. It was written to the lane
    anyway, which is a record of something that did not happen. Now nothing
    is written, and the rule is visible instead of silent: to change how
    strongly a thing is believed, end the fact and state it again.
    """
    store = _store(tmp_path)

    store.assert_fact("thing:a", "has", attr="score", value="7", confidence=50)
    after = _lane_entries(tmp_path)

    store.assert_fact("thing:a", "has", attr="score", value="7", confidence=90)
    assert _lane_entries(tmp_path) == after, "a change the view cannot take is not recorded"
    assert store.current(subject="thing:a", attr="score")[0]["confidence"] == 50

    key = store.current(subject="thing:a", attr="score")[0]["key"]
    store.invalidate(key, reason="re-scored")
    store.assert_fact("thing:a", "has", attr="score", value="7", confidence=90)
    assert store.current(subject="thing:a", attr="score")[0]["confidence"] == 90


# -- where the store lives --------------------------------------------------

def test_the_state_folder_and_the_store_folder_name_one_store(tmp_path):
    """ONE DEFINITION OF WHERE THE STORE LIVES.

    Intention: `state / "store"` used to be spelled out at every call site, so
    a caller who passed the state folder got a SECOND, EMPTY record created on
    the spot and no error anywhere. MEASURED on Andrew's tree 2026-09-11: the
    live lane held 1.35M facts under `state/store/facts/` while `state/facts/`
    held 4,855 entries written by hand-run programs, and the correction program
    written the day before would have read the empty one and reported that
    there was nothing to correct.
    """
    state = tmp_path / "state"
    first = Store(state)
    first.assert_fact("thing:a", "has", attr="kind", value="same")
    first.close()

    second = Store(state / "store")
    assert second.current(subject="thing:a", attr="kind")[0]["value"] == "same"
    second.close()

    assert not (state / "facts").exists(), "a second lane was created beside the real one"


def test_asking_where_the_store_lives_twice_gives_the_same_answer(tmp_path):
    """Intention: idempotent ON PURPOSE. Every existing call site already says
    `state / "store"`, so the resolver has to leave those exactly where they
    point — otherwise the cure would nest a store inside a store and move the
    live 597 MB lane out from under the loop."""
    state = tmp_path / "state"
    assert store_home(state) == state / "store"
    assert store_home(store_home(state)) == state / "store"
    assert store_home(state / "store") == state / "store"


def test_the_narrow_door_hands_back_real_tuples(tmp_path):
    """Intention: `rows()` said "plain tuples" and handed out `sqlite3.Row`,
    which unpacks like a tuple and is not one — it will not sort and is never
    equal to a tuple. Every caller that only unpacked was fine, and the first
    one to compare got a TypeError from a line that reads correctly."""
    store = Store(tmp_path / "state")
    store.assert_fact("thing/a.py", "has", attr="kind", value="file")
    store.assert_fact("thing/b.py", "has", attr="kind", value="file")
    store.assert_fact("thing/a.py", "derives", "thing/b.py")

    kinds = store.attributed("kind")
    assert sorted(kinds) == [("thing/a.py", "file"), ("thing/b.py", "file")]
    assert ("thing/a.py", "thing/b.py") in store.pairs("derives")
    store.close()
