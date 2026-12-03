# WARP3/warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/kg_notes.py; warp2/work/side/kg_insight.py; warp2/store/{notes,layers}.py;
#              warp2/store/store.py (a real store on a temp folder).
#  Description:
#    THAT THE TWO TURNS BUILD THE WEB AND THAT THE SECOND ONE STOPS BY ITSELF. The stopping is the part worth
#    testing hardest: Andrew asked for the layers to continue "until nothing more can be inferred", and a step
#    that cannot tell when it is done would either stop too early or go round for ever writing notes that only
#    repeat the layer below.
#    The models are stood in for - what a model SAYS is its own work and not this file's - but the store is
#    real, because where the notes land and what layer they come out at is the thing being checked.
#  User intention (Andrew, 2026-12-01): a note on each piece of data, then a layer over the notes, until nothing
#    more can be inferred. BUILD_LOG 2500.
# ============================================================================
"""That the notes turn writes the first layer, and the insight turn builds the next and knows when to stop."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.store import layers, notes
from warp2.store.store import Store
from warp2.work.side.kg_insight import KgInsightStep
from warp2.work.side.kg_notes import KgNotesStep, read_four


def a_store(tmp_path):
    """Intention: a real store - which layer a note lands at is the question."""
    return Store(tmp_path / "state", run="web", view_path=tmp_path / "view.sqlite3")


def a_shared(store):
    """Intention: the little a step reads off the loop, and nothing else."""
    return SimpleNamespace(root=".", state=".", loop=SimpleNamespace(store=store), tell=lambda line: None)


class Notes(KgNotesStep):
    """Intention: the notes step with a stand-in model and a fixed size, so the test is about where the notes go."""

    def __init__(self, shared, said, most=9) -> None:
        """Intention: what the model will say, and how many sources a turn takes."""
        super().__init__(shared)
        self.said, self.how_many = said, most

    def asker(self):
        """Intention: the stand-in model - one answer for every source."""
        return lambda prompt: self.said

    def _most(self) -> int:
        """Intention: the size the test chose, not the room this machine happens to have."""
        return self.how_many


class Insight(KgInsightStep):
    """Intention: the insight step with a stand-in model, so the test is about the layer it builds."""

    def __init__(self, shared, said, most=9) -> None:
        """Intention: what the model will say, and how many notes are read together."""
        super().__init__(shared)
        self.said, self.how_many = said, most

    def asker(self):
        """Intention: the stand-in model."""
        return lambda prompt: self.said

    def _most(self) -> int:
        """Intention: the size the test chose."""
        return self.how_many


FOUR = ("SAYS: what is in there\nPROVES: this much\nDOES NOT PROVE: any more than that\n"
        "INFERS: the next thing is worth a look")


def test_the_notes_turn_writes_the_first_layer(tmp_path):
    """Intention: every source with no note gets one, and it comes out at layer 1 with nobody setting it."""
    store = a_store(tmp_path)
    try:
        for at in range(3):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        said = Notes(a_shared(store), FOUR).body()
        assert said["asked"] == 3 and said["wrote"] == 3 and said["whole"] == 3
        held = layers.layers_of(layers.stands_on(store))
        for at in range(3):
            assert held[f"need:{at}"] == 0
        every = [row["subject"] for row in store.current(relation=notes.ABOUT)]
        assert len(every) == 3 and all(held[one] == 1 for one in every)
    finally:
        store.close()


def test_a_source_already_noted_is_not_noted_again(tmp_path):
    """Intention: a turn does its work on what is left, or the first few sources would be written about for
    ever and the layer would never finish."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("need:one", "has", attr="kind", value="need")
        shared = a_shared(store)
        assert Notes(shared, FOUR).body()["wrote"] == 1
        again = Notes(shared, FOUR).body()
        assert again["asked"] == 0 and again["wrote"] == 0
    finally:
        store.close()


def test_a_model_that_says_nothing_in_the_shape_writes_no_note(tmp_path):
    """Intention: a note with nothing about what is in the data would be read later as a real reading. Better
    no note at all, and the step's own score says it is not doing the work."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("need:one", "has", attr="kind", value="need")
        said = Notes(a_shared(store), "I would rather not").body()
        assert said["asked"] == 1 and said["wrote"] == 0 and said["whole"] == 0
        assert Notes(a_shared(store), "x").progress(said) == 0.0
    finally:
        store.close()


def test_how_well_the_notes_turn_is_doing_is_the_share_that_came_back_whole(tmp_path):
    """Intention: it is a learning step, so a model that cannot write the four parts stops being asked without
    anyone turning it off. Nothing asked for is None, so one quiet turn does not read as a step that stopped."""
    store = a_store(tmp_path)
    try:
        step = Notes(a_shared(store), FOUR)
        assert step.progress({"asked": 4, "whole": 2}) == 0.5
        assert step.progress({"asked": 0, "whole": 0}) is None
        assert step.progress(None) is None
    finally:
        store.close()


def test_the_insight_turn_builds_the_layer_above(tmp_path):
    """Intention: a note over the notes, standing on all of them, so layers.py puts it one further up on its
    own - which is the whole mechanism by which the web gets deeper."""
    store = a_store(tmp_path)
    try:
        for at in range(3):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        shared = a_shared(store)
        Notes(shared, FOUR).body()
        said = Insight(shared, FOUR).body()
        assert said["wrote"] == 1 and said["over"] == 3
        assert said["deepest_before"] == 1 and said["deepest_after"] == 2
        assert len(notes.about(store, said["note"])) == 3
        assert layers.layers_of(layers.stands_on(store))[said["note"]] == 2
    finally:
        store.close()


def test_the_insight_turn_stops_when_nothing_follows(tmp_path):
    """Intention: ANDREW'S "UNTIL NOTHING MORE CAN BE INFERRED". The asking lets a model say so in as many words,
    and a turn told so writes nothing and reports no deeper - which is what makes the step's share fall away."""
    store = a_store(tmp_path)
    try:
        for at in range(2):
            store.assert_fact(f"need:{at}", "has", attr="kind", value="need")
        shared = a_shared(store)
        Notes(shared, FOUR).body()
        said = Insight(shared, "NOTHING FOLLOWS").body()
        assert said["wrote"] == 0 and said["nothing_followed"] is True
        assert said["deepest_before"] == said["deepest_after"] == 1
        assert Insight(shared, "x").progress(said) == 0.0
    finally:
        store.close()


def test_a_layer_of_one_note_is_not_read_together(tmp_path):
    """Intention: one note read alone can say nothing it does not already say, so a turn with one note at the
    top does not ask at all rather than writing a copy of it one layer up."""
    store = a_store(tmp_path)
    try:
        store.assert_fact("need:one", "has", attr="kind", value="need")
        shared = a_shared(store)
        Notes(shared, FOUR).body()
        said = Insight(shared, FOUR).body()
        assert said["asked"] == 0 and "nothing to be read together" in said["why"]
    finally:
        store.close()


def test_how_much_deeper_the_web_got_is_the_insight_turn_s_score(tmp_path):
    """Intention: the measure IS the stopping rule, so it is worth pinning on its own."""
    step = KgInsightStep.progress
    assert step(None, {"deepest_before": 1, "deepest_after": 2}) == 1.0
    assert step(None, {"deepest_before": 2, "deepest_after": 2}) == 0.0
    assert step(None, {"deepest_before": 3, "deepest_after": 2}) == 0.0
    assert step(None, {"asked": 0}) is None


def test_the_four_parts_are_read_out_of_whatever_a_model_wrote():
    """Intention: a model writes prose around its lines, or in lower case, or leaves a part empty. All of that
    has to come back as four parts, and "DOES NOT PROVE" must not be read as "PROVES"."""
    assert read_four(FOUR)["does_not_prove"] == "any more than that"
    assert read_four("here you are\nSAYS: a\nDOES NOT PROVE: b")["proves"] == ""
    assert read_four("says: lower\nproves: also")["says"] == "lower"
    assert read_four("nothing in the shape") == {"says": "", "proves": "", "does_not_prove": "", "infers": ""}

def test_a_note_is_written_as_one_models_word_and_never_above_it():
    """Intention (BUILD_LOG 2526): both steps reached for two names the grounding ladder never had and fell through
    to 40, on a ladder that ends at 5 - so fifteen notes on the live store stood above Andrew's own word. The
    level is the ladder's own name for one model's word, and it is on the ladder."""
    from warp2.tags import grounding
    from warp2.work.side.kg_insight import KgInsightStep
    from warp2.work.side.kg_notes import KgNotesStep
    for step in (KgNotesStep, KgInsightStep):
        level = step.level(step.__new__(step))
        assert level == grounding.ONE_MODEL and grounding.NOT_KNOWN <= level <= grounding.STATED


def test_the_askings_own_words_given_back_are_not_a_note():
    """Intention (BUILD_LOG 2528): all fifteen notes on the live store were the asking's own line copied back. A
    copy is no answer; an answer written after a copy is still read; and a real answer is untouched."""
    from warp2.work.side.kg_notes import ASKING, read_four
    echo = "SAYS: the shortest full accurate description of what is in there."
    assert read_four(echo)["says"] == ""
    assert read_four(ASKING % "a piece")["says"] == ""
    answer = ("SAYS: the second pass took 36.6 minutes.\nPROVES: the pass finishes.\n"
              "DOES NOT PROVE: that it is fast.\nINFERS: a third pass would be shorter.")
    for said in (answer, echo + "\n" + answer):
        got = read_four(said)
        assert got["says"] == "the second pass took 36.6 minutes." and got["proves"] == "the pass finishes."
        assert got["does_not_prove"] == "that it is fast." and got["infers"] == "a third pass would be shorter."
