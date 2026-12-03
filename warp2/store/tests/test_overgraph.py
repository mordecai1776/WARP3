# WARP3/warp2/store/tests/test_overgraph.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_overgraph.py
#  Used by   : pytest.
#  Uses      : warp2/store/overgraph.py, warp2/store/store.py.
#  Description:
#    Holds the semantic layer to what it is for: the words a person would use
#    find the thing, the layer is made of ordinary facts, it refines itself by
#    logic, and a model may propose but never decide.
#  User intention (Andrew, 2026-08-27):
#    "A data overview… tagged like all other parts… used for a search system
#    where the terms of the overgraph could be used to search for specific
#    data." Refinement: "done with the logical overview of the overgraph, and a
#    soft pass is derived from the tagging of the data by the models."
# ============================================================================
from __future__ import annotations

from warp2.store import overgraph as og
from warp2.store.overgraph import (
    TERM_KINDS, Overgraph, phrases_of, point_id, tokenize)
from warp2.store.store import Store


def _layer(tmp_path, attach=False):
    store = Store(tmp_path / "state", run="og", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    if attach:
        store.distiller = layer
    return store, layer


def test_a_word_written_any_way_finds_the_same_thing():
    # Intention: camelCase, snake_case and a path all fall apart the same way,
    # so a person or a model finds the thing with any spelling.
    for spelling in ("DashboardComposer", "dashboard_composer", "dashboard/composer"):
        assert "dashboard" in tokenize(spelling)
        assert "composer" in tokenize(spelling)


def test_an_acronym_survives_the_camel_split():
    """THE LORA LESSON, AS A TEST.

    Intention: splitting on lowercase-to-uppercase is right for camelCase and
    wrong for an acronym as people write it. Measured on the real headers,
    "LoRA" became "lo" and "ra", and a search for "lora adapter" returned
    nothing while the file about it sat right there. Both forms are indexed.
    """
    words = tokenize("LoRA adapter")
    assert "lora" in words and "adapter" in words


def test_every_token_is_lowercase():
    # Intention: a stop word that arrives capitalised is not a stop word, and
    # `The` would ride into the layer as a term.
    assert all(w == w.lower() for w in tokenize("The LoRA DashboardComposer"))


def test_phrases_are_taken_across_the_whole_text_not_just_the_start(monkeypatch):
    # Intention: the bound has to fall somewhere, and taking the first N meant
    # a long intention contributed only its opening clause.
    monkeypatch.setattr(og, "MAX_PHRASES", 4)
    text = ("the kill switch must hard kill the process and never be a "
            "cooperative flag for a runaway lora adapter")
    words = {w for phrase in phrases_of(text) for w in phrase}
    assert "kill" in words
    assert "lora" in words or "adapter" in words


def test_the_layer_is_made_of_ordinary_facts(tmp_path):
    # Intention: Andrew's "tagged like all other parts" — nothing special-cased,
    # so validity, provenance and search apply to the overview as well.
    store, layer = _layer(tmp_path)
    # Intention (BUILD_LOG 2501): a phrase is declared when it starts to use less data, which is at its SECOND
    # carrier - so the same wording is covered twice here. What this test is about is unchanged: whatever the
    # layer declares, it declares as ordinary facts.
    layer.cover("kg/store.py", "The single writer with the shrink guard")
    layer.cover("kg/other.py", "The single writer with the shrink guard")
    kinds = {f["subject"]: f["value"] for f in store.current(relation="has", attr="kind")}
    assert kinds[point_id("shrink")] == "point"
    assert any(k.startswith("phrase:") and v == "phrase" for k, v in kinds.items())
    # One relation carries the whole structure: point derives phrase derives thing.
    assert store.current(subject=point_id("shrink"), relation="derives")


def test_a_term_is_not_distilled_into_more_terms(tmp_path):
    # Intention: a layer that describes itself grows without end.
    store, layer = _layer(tmp_path)
    assert layer.cover(point_id("writer"), "writer") == {"phrases": 0, "points": 0, "waiting": 0}


def test_the_words_a_person_would_use_find_the_thing(tmp_path):
    store, layer = _layer(tmp_path)
    layer.cover("harness/dashboard.py", "The dashboard composer builds a per-model board")
    layer.cover("kg/client.py", "The one graph door; every save goes through the single writer")
    layer.cover("kg/store.py", "The single writer with the shrink guard")
    assert [h["subject"] for h in layer.search("dashboard")] == ["harness/dashboard.py"]
    assert {h["subject"] for h in layer.search("single writer")} == {"kg/client.py", "kg/store.py"}


def test_a_rare_word_outranks_a_common_one(tmp_path):
    # Intention: rarity is the ranking. Counting matches without weighting them
    # is how a search returns the biggest thing every time.
    store, layer = _layer(tmp_path)
    for i in range(6):
        layer.cover(f"common_{i}.py", "the model runs work")
    layer.cover("rare.py", "the model runs a shrink guard")
    ranked = layer.search("model shrink")
    assert ranked[0]["subject"] == "rare.py"


def test_a_word_that_is_not_there_returns_nothing(tmp_path):
    store, layer = _layer(tmp_path)
    layer.cover("a.py", "the single writer")
    assert layer.search("aardvark") == []


def test_what_describes_a_thing_reads_both_ways(tmp_path):
    store, layer = _layer(tmp_path)
    # Intention (BUILD_LOG 2501): the phrase is declared at its second carrier. The point is declared at the
    # first, edged straight to the thing, which is what keeps a thing mentioned once findable by its words.
    layer.cover("a.py", "shrink guard")
    assert layer.things_of(point_id("shrink")) == ["a.py"]
    layer.cover("b.py", "shrink guard")
    assert "phrase:shrink-guard" in layer.terms_of("a.py")
    assert layer.things_of(point_id("shrink")) == ["a.py", "b.py"]


def test_a_work_ticket_about_a_thing_is_not_a_term_that_describes_it(tmp_path):
    """Intention: queue tickets derive from their target for context, but only
    declared point/phrase/category terms belong to the semantic layer. Offering
    describe work must not satisfy its own verification before the hand runs."""
    store, layer = _layer(tmp_path)
    store.assert_fact("work:describe:a.py", "derives", "a.py")
    assert layer.terms_of("a.py") == []
    # Intention (BUILD_LOG 2501): two carriers, because a phrase is declared when it starts to use less data.
    layer.cover("a.py", "shrink guard")
    layer.cover("b.py", "shrink guard")
    assert "phrase:shrink-guard" in layer.terms_of("a.py")


def test_coverage_names_what_the_layer_does_not_describe(tmp_path):
    store, layer = _layer(tmp_path)
    layer.cover("described.py", "the single writer")
    report = layer.coverage(["described.py", "silent.py"])
    assert report["described"] == 1 and report["share"] == 0.5
    assert report["gaps"] == ["silent.py"]


def test_the_overview_drops_a_term_that_describes_everything(tmp_path):
    # Intention: a term covering a third of the store describes nothing. The
    # ceiling is a share, so it adapts as the store grows.
    store, layer = _layer(tmp_path)
    for i in range(10):
        layer.cover(f"f{i}.py", "the warp action runs")
    layer.cover("special.py", "the warp action runs a shrink guard")
    terms = {t["term"] for t in layer.overview(max_share=0.5)}
    assert point_id("warp") not in terms
    assert point_id("shrink") in terms


def test_a_term_that_covers_nothing_retires_with_a_reason(tmp_path):
    # Intention: the first refinement of the hard track, and the cheapest.
    store, layer = _layer(tmp_path)
    layer.cover("gone.py", "shrink guard")
    for fact in store.current(relation="derives", obj="gone.py"):
        store.invalidate(fact["key"], reason="the thing was removed")
    assert layer.retire_empty() > 0
    assert store.current(subject=point_id("shrink")) == []
    reasons = {f["reason"] for f in store.history(point_id("shrink")) if f["reason"]}
    assert "term covers nothing" in reasons


def test_two_terms_that_cover_the_same_things_become_one(tmp_path):
    # Intention: pure logic, no model, no opinion — and the folded term is
    # pointed AT the keeper rather than deleted, so the other wording still
    # arrives at the thing.
    store, layer = _layer(tmp_path)
    layer.cover("only.py", "shrink guard")
    merged = layer.merge_identical()
    assert merged, "identical extents should merge"
    kept = merged[0]["kept"]
    assert len(kept) <= len(merged[0]["folded"])


def test_a_model_may_propose_but_the_data_confirms(tmp_path):
    """ANDREW'S RULE, AS A TEST.

    Intention: the soft pass comes from the models' tagging and may only
    propose. A word describing one thing is a label; a word describing several
    is a term. This is the line WARP crossed when 198,047 model-written
    `user_intention` tags were filed as the user's words.
    """
    store, layer = _layer(tmp_path)
    layer.propose("a.py", ["throughput"], confidence=700)
    assert layer.confirm_candidates() == []
    assert layer.search("throughput") == []

    layer.propose("b.py", ["throughput"], confidence=700)
    promoted = layer.confirm_candidates()
    assert [p["term"] for p in promoted] == [point_id("throughput")]
    assert {h["subject"] for h in layer.search("throughput")} == {"a.py", "b.py"}


def test_the_store_distils_on_write_and_not_by_a_sweep(tmp_path):
    # Intention: on write, never as a pass over everything — the pass is what
    # produced WARP's 377,115 identical links.
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("part.py", "has", attr="intention", value="hold the shrink guard")
    assert {h["subject"] for h in layer.search("shrink guard")} == {"part.py"}


def test_the_layers_own_bookkeeping_is_never_distilled(tmp_path):
    # Intention: without this the distiller feeds on its own output, and a
    # candidate the model proposed would become a term before the hard track
    # ever confirmed it.
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("part.py", "has", attr="candidate:throughput", value="throughput")
    store.assert_fact("part.py", "has", attr="content_digest", value="deadbeef")
    assert layer.search("throughput") == []
    assert layer.search("deadbeef") == []


def test_a_term_is_declared_once_however_often_the_word_recurs(tmp_path):
    # Intention: the projection deduplicates a repeated claim but the LANE does
    # not, so a common word would append entries forever — the per-fact cost
    # rule broken by the very layer meant to make things cheaper to find.
    store, layer = _layer(tmp_path)
    # Intention (BUILD_LOG 2501): the phrase is declared on the SECOND carrier now, so the count is taken from
    # the second onwards - by then every term is declared and a further carrier adds only its edges. What this
    # test is about is unchanged, and it is the thing that matters: a term's kind and text are said ONCE, so a
    # common wording cannot append to the lane for ever.
    layer.cover("a.py", "shrink guard")
    layer.cover("b.py", "shrink guard")
    after_two = store.lane.weight()["next_seq"]
    layer.cover("c.py", "shrink guard")
    added = store.lane.weight()["next_seq"] - after_two
    # One derives-edge per phrase and per point for the new thing - and no
    # second declaration of kind/text for words already known.
    assert added <= 4, f"{added} entries for a repeated wording"


def test_a_category_value_becomes_one_shared_address(tmp_path):
    """THE OVERGRAPH IS THE TAG NETWORK.

    Intention: Andrew, 2026-08-27. A status is not distilled into words and
    left there — it is one address that everything carrying it hangs off, in
    the same network as the distilled words, so "everything BUILT" and
    "everything about shrink guards" are the same question asked of the same
    structure.
    """
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("a.py", "has", attr="status", value="BUILT")
    store.assert_fact("b.py", "has", attr="status", value="BUILT")
    store.assert_fact("c.py", "has", attr="status", value="TRIED_FAILED")
    tag = og.tag_id("status", "BUILT")
    assert layer.things_of(tag) == ["a.py", "b.py"]
    assert store.current(subject=tag, attr="kind")[0]["value"] == "category"


def test_a_category_is_found_by_its_words_without_knowing_the_field(tmp_path):
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("a.py", "has", attr="status", value="BUILT")
    assert [h["subject"] for h in layer.search("built")] == ["a.py"]


def test_prose_is_distilled_and_a_category_is_not(tmp_path):
    # Intention: the line is length and shape, not a list of field names, so a
    # new kind of value needs no code to be handled.
    assert og.is_category("BUILT") is True
    assert og.is_category("qwen2.5-coder-7b") is False   # carries a sentence mark
    assert og.is_category("the kill switch must hard-kill the process, never a flag") is False


def test_the_network_reads_as_neighbours_that_share_things(tmp_path):
    # Intention: this is what makes it a network rather than a list — and it is
    # derived at the moment somebody asks, not stored as 377,115 edges.
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("a.py", "has", attr="status", value="BUILT")
    store.assert_fact("a.py", "has", attr="intention", value="hold the shrink guard")
    store.assert_fact("b.py", "has", attr="status", value="BUILT")
    store.assert_fact("b.py", "has", attr="intention", value="hold the shrink guard too")

    near = {n["term"]: n for n in layer.neighbours(og.tag_id("status", "BUILT"))}
    # A category tag and a distilled word are neighbours of each other, which is
    # the whole point of one address space.
    assert point_id("shrink") in near
    assert near[point_id("shrink")]["overlap"] == 1.0


def test_what_describes_a_thing_answers_with_words_not_only_addresses(tmp_path):
    store, layer = _layer(tmp_path, attach=True)
    store.assert_fact("a.py", "has", attr="status", value="BUILT")
    terms = layer.terms_of("a.py")
    assert og.tag_id("status", "BUILT") in terms
    assert point_id("built") in terms


def test_a_term_the_tokenizer_would_not_make_today_is_retired(tmp_path):
    """47% OF THE LIVE NETWORK WAS CLOCK DIGITS, 2026-08-31.

    Intention: `tokenize` used to make a term out of any run of digits, so
    `phrase:02-874231` — the microsecond a project was opened — was a real
    address that two unrelated things could be said to "share". A real context
    slice was filled with facts whose stated reason for being there was exactly
    that. Fixing the tokenizer only stops the bleeding; this is how the changed
    rule reaches what the old rule already wrote, and it asks by re-tokenizing
    the term's own words so there is no second copy of the rule to drift.
    """
    store = Store(tmp_path / "state", run="terms", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    # A term with letters and one without, both covering something real, so
    # `retire_empty` cannot reach either of them.
    layer.cover("pkg/thing.py", "the shrink guard holds")
    store.assert_fact("point:794915", "derives", "pkg/thing.py")
    store.assert_fact("point:794915", "has", attr="kind", value="point")
    store.assert_fact("point:794915", "has", attr="text", value="794915")
    assert layer.things_of("point:794915")

    assert layer.retire_unspeakable() > 0
    assert layer.things_of("point:794915") == []
    # And the real one is untouched.
    assert any(store.current(subject=term) for term in layer.terms_of("pkg/thing.py"))
    # Idempotent: a second sweep has nothing left to retire.
    assert layer.retire_unspeakable() == 0


def test_a_word_with_a_number_in_it_is_still_a_word(tmp_path):
    """Intention: `qwen2`, `7b` and `3b` are how a person actually looks for a
    model. The line is a token of PURE digits, not a token containing one —
    getting that wrong would delete the model roster's own vocabulary."""
    from warp2.store.overgraph import tokenize
    assert tokenize("qwen2.5-coder-7b") == [t for t in tokenize("qwen2.5-coder-7b")]
    assert "qwen2" in tokenize("qwen2 coder")
    assert "7b" in tokenize("a 7b model")
    assert tokenize("2026 08 31") == []
    assert tokenize("600000") == []


def test_the_retirement_is_taken_in_bites(tmp_path):
    """Intention: one append to the live fact lane was measured at 51 ms, and
    the first sweep had 12,191 edges — 10.4 minutes inside one action with a
    201 s budget. The scan still completes; only the writing is rationed, so
    "is it finished" stays answerable and the refinement stays inside its own
    measured cost instead of redefining it."""
    store = Store(tmp_path / "state", run="terms", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    for index in range(12):
        term = f"point:{800000 + index}"
        store.assert_fact(term, "derives", "pkg/thing.py")
        store.assert_fact(term, "has", attr="kind", value="point")
    first = layer.retire_unspeakable(limit=5)
    assert 0 < first <= 6, first
    # What it did not reach is still there, and the next pass takes the rest.
    total = first
    while True:
        more = layer.retire_unspeakable(limit=5)
        if not more:
            break
        total += more
    assert total >= 24
    assert layer.retire_unspeakable() == 0


def test_a_clock_and_a_hash_do_not_become_searchable_words(tmp_path):
    """MEASURED ON A REAL RUN, AND IT REACHED THE MODELS.

    Intention: a project's `opened` time, "2026-09-06T12:03:00+00:00", became
    the term `phrase:06t12-t12`, and the model that did the work was then
    SCORED on how well it did at that term. Run snapshot digests would do the
    same. The old guard was a list of attribute names, which cannot keep up —
    `made_digest` and `snapshot` are both new and neither was on it. Judging the
    value's shape needs no list.
    """
    store = Store(tmp_path / "state", run="o", view_path=tmp_path / "view.sqlite3")
    over = Overgraph(store)
    assert not over.should_cover("opened", "2026-09-06T12:03:00+00:00")
    assert not over.should_cover("started", "2026-09-06")
    assert not over.should_cover("snapshot", "a" * 64)
    assert not over.should_cover("made_digest", "3ace8e9038ff1b2c4d5e6f70")
    # And the things a person actually searches for still get covered.
    assert over.should_cover("user_intention", "hold the number at one")
    assert over.should_cover("name", "qwen3:4b")
    assert over.should_cover("status", "BUILT")


def test_a_derivation_is_stated_once_however_often_it_is_seen(tmp_path):
    """THE LOG IN THE FACT LANE, ONE LAYER DOWN.

    Intention: measured on the live run of 2026-09-07 — 64,693 `derives`
    entries in one hour, 33,543 of them distinct, one pair written 200 times,
    29 MB of a 50 MB lane segment. `derives` is a relation, not an attribute,
    so nothing supersedes it: every restatement appends for ever. This file's
    own docstring says on-write derivation exists precisely so that no sweep
    can produce "WARP's 377,115 identical links", and it was producing
    identical links anyway.
    """
    from warp2.store.overgraph import Overgraph
    from warp2.store.store import Store

    store = Store(tmp_path)
    graph = Overgraph(store)
    for _ in range(20):
        graph.cover("thing:one", "hold the number at one")

    edges = store.current(relation="derives")
    pairs = {(fact["subject"], fact["object"]) for fact in edges}
    assert len(edges) == len(pairs), "one entry per pair, not one per sighting"
    assert pairs, "and it did derive something"


def test_a_category_edge_is_stated_once_too(tmp_path):
    from warp2.store.overgraph import Overgraph
    from warp2.store.store import Store

    store = Store(tmp_path)
    graph = Overgraph(store)
    for number in range(30):
        graph.carry(f"thing:{number}", "kind", "point")

    edges = store.current(relation="derives")
    pairs = {(fact["subject"], fact["object"]) for fact in edges}
    assert len(edges) == len(pairs)
    # The tag itself is reached from its words once, not once per subject.
    from_words = [fact for fact in edges if fact["subject"].startswith("point:")]
    assert len(from_words) == len({fact["subject"] for fact in from_words})


def test_a_second_overgraph_does_not_restate_what_the_first_wrote(tmp_path):
    """The memo is in memory; the record is the thing that must not grow.

    Intention: a run ends and another begins, and the second one must not
    append the first one's edges again. The in-memory set cannot know, so the
    first sighting of a pair asks the record.
    """
    from warp2.store.overgraph import Overgraph
    from warp2.store.store import Store

    store = Store(tmp_path)
    Overgraph(store).cover("thing:one", "hold the number at one")
    was = len(store.current(relation="derives"))
    Overgraph(store).cover("thing:one", "hold the number at one")
    assert len(store.current(relation="derives")) == was


# -- what the refinement costs ------------------------------------------------

def test_the_extent_map_says_what_things_of_says(tmp_path):
    """Intention: THE ONE PROPERTY THE SPEED-UP RESTS ON. `extents()` answers
    for every term at once what `things_of` answers one at a time, and if the
    two ever disagreed the refinement would retire or merge the wrong thing —
    silently, because nothing else reads both."""
    store = Store(tmp_path / "state")
    layer = Overgraph(store)
    store.distiller = layer
    for subject, text in (
        ("pkg/a.py", "the shrink guard holds the written bytes"),
        ("pkg/b.py", "the shrink guard holds the written bytes"),
        ("pkg/c.py", "a dashboard composer for the connection spanning selector"),
    ):
        store.assert_fact(subject, "has", attr="note", value=text)
    store.assert_fact("work:describe:pkg/a.py", "derives", "pkg/a.py")

    covered = layer.extents()
    terms = [f["subject"] for f in store.current(relation="has", attr="kind")
             if f["value"] in TERM_KINDS]
    assert terms, "no terms were distilled, so this proves nothing"
    for term in terms:
        assert sorted(covered.get(term, ())) == layer.things_of(term), term
    store.close()


def test_the_refinement_reads_the_network_once_not_once_per_term(tmp_path):
    """Intention: MEASURED ON THE LIVE STORE, 2026-09-10 — 44,271 terms, and
    `things_of` at 0.34 ms each meant the two sweeps cost 30 SECONDS on every
    closed unit and 53% of the whole run's time. The reading was never bounded;
    only the writing was. This holds the shape that fixed it: whatever the
    refinement asks the store, it does not ask once per term."""
    from warp2.work.loop import _refine
    store = Store(tmp_path / "state")
    layer = Overgraph(store)
    store.distiller = layer
    for index in range(40):
        # Intention: DIFFERENT WORDS EACH TIME. Forty things described the same
        # way distil to fourteen shared terms, which is the layer working — and
        # far too few to tell a per-term sweep from a single pass.
        store.assert_fact(f"pkg/thing{index}.py", "has", attr="note",
                          value=f"shrinkguard{index} holds bytecount{index} "
                                f"for spanner{index} and composer{index}")

    terms = [f["subject"] for f in store.current(relation="has", attr="kind")
             if f["value"] in TERM_KINDS]
    assert len(terms) > 40, f"only {len(terms)} terms — not enough to tell the shapes apart"

    asked = {"times": 0}
    real = layer.things_of

    def counted(term, depth=2):
        asked["times"] += 1
        return real(term, depth)

    layer.things_of = counted
    _refine(layer)
    assert asked["times"] == 0, (
        f"the refinement asked things_of {asked['times']} times for {len(terms)} terms")
    store.close()


# -- the two sweeps that were still walking the whole store -----------------

def test_the_overview_gives_the_same_picture_from_a_shared_map(tmp_path):
    """Intention: `overview` ran the recursive `things_of` once per point term —
    the exact cost that made `refine_terms` 53% of the 2026-09-10 run, left
    behind in the one function the cockpit calls. Reading the map instead must
    not change the picture, so the two answers are compared directly."""
    store = Store(tmp_path / "state", run="ov", view_path=tmp_path / "v.sqlite3")
    graph = Overgraph(store)
    for i in range(12):
        term = f"point:w{i}"
        store.assert_fact(term, "has", attr="kind", value="point")
        store.assert_fact(term, "derives", f"thing/f{i % 4}.py")
    # a term reaching things through a phrase, so the second hop is exercised
    store.assert_fact("point:deep", "has", attr="kind", value="point")
    store.assert_fact("point:deep", "derives", "phrase:by-the-way")
    store.assert_fact("phrase:by-the-way", "derives", "thing/f9.py")

    computed = graph.overview(limit=50)
    handed = graph.overview(limit=50, extents=graph.extents(),
                            kinds=store.attributed("kind"))
    assert computed == handed
    assert {row["term"] for row in computed} >= {"point:deep"}
    store.close()


def test_confirming_candidates_reads_only_the_candidates(tmp_path):
    """Intention: this asked for EVERY live attribute fact in the store and
    threw away the ones that were not candidates. The narrow read has to find
    exactly the same words — so the store here is mostly ordinary attributes,
    which is what a real one is."""
    store = Store(tmp_path / "state", run="cc", view_path=tmp_path / "v.sqlite3")
    graph = Overgraph(store)
    for i in range(20):
        thing = f"thing/f{i}.py"
        store.assert_fact(thing, "has", attr="kind", value="file")
        store.assert_fact(thing, "has", attr="user_intention", value=f"do {i}")
        store.assert_fact(thing, "has", attr="content_digest", value=f"d{i}")

    graph.propose("thing/f0.py", ["wobbulator"])
    graph.propose("thing/f1.py", ["wobbulator"])
    graph.propose("thing/f2.py", ["solitary"])

    promoted = graph.confirm_candidates(minimum=2)
    assert [row["confirmed_by"] for row in promoted] == [2]
    assert "wobbulator" in promoted[0]["term"]
    store.close()


def test_the_narrow_door_returns_only_that_family_of_attributes(tmp_path):
    """Intention: the prefix IS the query. A candidate's word lives in the
    attribute NAME because an attribute holds one live value per subject, so
    `attributed()` cannot be asked for it and this door exists instead."""
    store = Store(tmp_path / "state", run="nd", view_path=tmp_path / "v.sqlite3")
    store.assert_fact("thing/a.py", "has", attr="candidate:alpha", value="alpha")
    store.assert_fact("thing/a.py", "has", attr="kind", value="file")
    store.assert_fact("thing/b.py", "has", attr="candidate:beta", value="beta")
    store.assert_fact("thing/b.py", "has", attr="user_intention", value="something")

    found = sorted(store.attributed_like("candidate:"))
    assert found == [("thing/a.py", "candidate:alpha"), ("thing/b.py", "candidate:beta")]
    store.close()
