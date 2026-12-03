# WARP3/warp2/tags/tests/test_a_tag_is_kept_when_it_starts_to_use_less_data.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_a_tag_is_kept_when_it_starts_to_use_less_data.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/worth.py; warp2/tags/saving.py.
#  Description:
#    THAT THE REPEAT A TAG NEEDS IS WORKED OUT AND NOT CHOSEN, AND THAT IT CAN SAY NO.
#    Andrew, 2026-12-01: "lets have the min repeat on tags be where it starts to use less data". The answer that
#    matters most here is the one a chosen number can never give: for a name so short that NAMING a tag costs as
#    much as saying the thing, no number of repeats helps, and the honest answer is nothing at all.
#    And that how a tag is saved is read every way and the smallest kept, with every way giving the name back
#    exactly - which is the test the self-improvement line proves a new way with.
#  User intention (Andrew, 2026-12-01): the minimum repeat is where it starts to use less data; and how it is
#    saved is on the self-improvement line. BUILD_LOG 2501.
# ============================================================================
"""That a tag is kept from the repeat where it saves data, and saved in whichever way is smallest."""
from __future__ import annotations

from warp2.tags import saving, worth


def test_an_ordinary_phrase_pays_from_its_second_carrier():
    """Intention: the common case, and it is not a number anyone chose - it falls out of the arithmetic, because
    writing a phrase out costs many times what naming a tag does."""
    assert worth.repeats_needed("the fields form", 100000) == 2
    assert worth.pays("the fields form", 2, 100000) is True
    assert worth.pays("the fields form", 1, 100000) is False


def test_a_name_too_short_to_be_worth_an_address_is_refused_outright():
    """Intention: THE ANSWER A CHOSEN NUMBER CAN NEVER GIVE. Naming one tag among a hundred thousand costs about
    seventeen bits; saying the single letter "a" costs eleven. No number of repeats helps, so the answer is
    nothing - and a bigger minimum would have been a guess dressed as a rule."""
    assert worth.repeats_needed("a", 100000) is None
    assert worth.pays("a", 1000, 100000) is False
    # Intention: and the same name IS worth an address in a small store, which is the point of working it out.
    assert worth.repeats_needed("a", 10) == 2


def test_a_short_name_needs_more_carriers_as_the_store_grows():
    """Intention: the repeat is not a property of the name alone. Two letters among a hundred thousand tags need
    several carriers before the address pays for itself, and the arithmetic says how many."""
    assert worth.repeats_needed("ab", 10) == 2
    assert worth.repeats_needed("ab", 100000) == 8
    assert worth.pays("ab", 7, 100000) is False and worth.pays("ab", 8, 100000) is True


def test_what_a_tag_saves_is_negative_until_it_pays():
    """Intention: a step says the AMOUNT, not "it passed" - a web full of tags each saving a tenth of a bit is a
    web that has learned nothing. At one carrier a tag costs exactly what naming it costs."""
    assert worth.saved("of the", 1, 100000) < 0
    assert worth.saved("of the", 2, 100000) > 0
    assert round(worth.saved("of the", 1, 100000), 1) == -round(worth.naming(100000), 1)


def test_naming_a_tag_grows_with_how_many_there_are():
    """Intention: why the rule has to be worked out at the moment of asking. The same phrase is worth an address
    in a small store and may not be in a large one."""
    assert worth.naming(10) < worth.naming(1000) < worth.naming(1000000)
    assert worth.naming(0) > 0


def test_a_turn_can_say_what_it_decided_and_why():
    """Intention: a rule nobody can read is a rule nobody can check."""
    said = worth.says("the fields form", 100000)
    assert said["repeats_needed"] == 2 and said["tags"] == 100000
    assert said["saying_bits"] > said["naming_bits"]


def a_book():
    """Intention: a book of words already tags, big enough that naming one costs something real."""
    return saving.Book(["zipf", "floating", "corpus", "the", "fields", "form", "way"]
                       + [f"w{at}" for at in range(5000)])


def test_a_phrase_of_known_words_is_saved_as_its_words():
    """Intention: the way that pays on the real store. A phrase whose words are already tags costs three names,
    not nineteen characters - measured here at 0.283 of writing it out."""
    said = saving.smallest("zipf floating corpus", a_book())
    assert said["way"] == "as its words"
    assert said["of_as_it_is"] < 0.4
    assert said["kept"] == "0 1 2"


def test_a_phrase_of_unknown_words_falls_back_to_writing_it_out():
    """Intention: a way that cannot say a name is not used however small it claims to be, and the floor always
    can - so there is always an answer."""
    said = saving.smallest("brand new words here", a_book())
    assert said["way"] == "as it is" and said["of_as_it_is"] == 1.0
    assert said["ways_that_could"] == ["as it is"]


def test_every_way_gives_the_name_back_exactly():
    """Intention: THE TEST THE SELF-IMPROVEMENT LINE PROVES A NEW WAY WITH. A way that cannot give the name back,
    for every name it claims to take, is not a way - and a model may try anything at all as long as nothing is
    lost by it."""
    book = a_book()
    for way in saving.ways():
        for name in ("zipf floating corpus", "the fields form", "the fields", "x", "", "the way"):
            assert saving.reads_back(way, name, book) is True


def test_a_way_that_cannot_give_the_name_back_is_not_used():
    """Intention: smaller and wrong is not smaller. A broken way is read out of the answer, not trusted for
    being cheap - which is what lets the improvement line try things safely."""
    class Broken:
        """Intention: a way that claims every name, claims to be free, and loses it."""

        name = "broken"

        def takes(self, name, book):
            """Intention: everything."""
            return True

        def bits(self, name, book):
            """Intention: nothing at all, which would win if it were trusted."""
            return 0.0

        def keep(self, name, book):
            """Intention: it throws the name away."""
            return ""

        def back(self, kept, book):
            """Intention: and cannot give it back."""
            return "something else"
    book = a_book()
    assert saving.reads_back(Broken(), "the fields form", book) is False
    said = saving.smallest("the fields form", book)
    assert "broken" not in said["ways_that_could"]


def test_the_ways_are_added_in_one_place():
    """Intention: the improvement line changes this file and nothing else, so `ways()` is the whole list and a
    reader can see it at a glance."""
    named = [way.name for way in saving.ways()]
    assert named == ["as it is", "as its words", "after one before"]
