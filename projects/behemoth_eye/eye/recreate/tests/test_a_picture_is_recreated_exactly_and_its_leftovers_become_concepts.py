# WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_exactly_and_its_leftovers_become_concepts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_picture_is_recreated_exactly_and_its_leftovers_become_concepts.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/recreate (Recreation, PatternBook, Curriculum, stages_of), recreate/leftover.py.
#  Description:
#    BUILD_LOG 2280. Checks: any picture comes back exactly from its drawing and kept difference, with an empty
#    book too; "even" holds the even part of a look at once, and flat pictures are learned to be held; a leftover that comes
#    back in more than one picture becomes a concept, and with it the drawing is nearer the picture; the stages run
#    smallest first and end at the picture itself; the curriculum says a line for each pass and ends a stage on a
#    pass that finds nothing new; the book comes back as it was kept and a concept can be named.
#  User intention (Andrew, 2026-11-26 15:31-15:33): "training where it recreates a exact image ... a way to get all
#    of the smaller concepts in the image that we have not labeled yet"; "simpler and simpler images learned on
#    until it has all concepts in the images and then get more complex from there".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.recreate import Curriculum, PatternBook, Recreation, stages_of  # noqa: E402


def _noise(seed: int, side: int = 16) -> np.ndarray:
    """Intention: a picture of chance values - nothing in it comes back anywhere."""
    return np.random.default_rng(seed).integers(0, 256, (3, side, side)).astype(np.uint8)


def _edge(seed: int, side: int = 16) -> np.ndarray:
    """Intention: a picture that is dark on the left and light on the right, at its own two levels of grey."""
    rng = np.random.default_rng(seed)
    low, high = int(rng.integers(10, 90)), int(rng.integers(160, 250))
    picture = np.full((3, side, side), low, dtype=np.uint8)
    picture[:, :, side // 2:] = high
    return picture


def _even_book() -> PatternBook:
    """Intention: a book as a new recreation has it after its first look - "even" alone."""
    recreation = Recreation()
    recreation.draw("one", np.zeros((3, 4, 4), dtype=np.uint8) + 9, learn=False)
    return recreation.book


def test_any_picture_comes_back_exactly_even_with_an_empty_book():
    drawn = Recreation().draw("noise", _noise(1), learn=False)
    assert np.array_equal(drawn.picture(), _noise(1))
    assert drawn.unexplained > 0 and drawn.left() > 0.0


def test_even_holds_the_even_part_and_flat_pictures_are_learned_to_be_held():
    """Intention: a look reads nothing off the picture's edge, so a flat picture's looks are not all even - "even"
    holds the even part at once, and what the edge leaves comes back in every flat picture, so it is learned."""
    flat = np.full((3, 16, 16), 170, dtype=np.uint8)
    before = Recreation().draw("flat", flat, learn=False)
    assert np.array_equal(before.picture(), flat)
    assert set(before.laid_names(_even_book())) == {"even"}
    assert before.left() < 170.0                                   # nearer than an empty canvas
    recreation = Recreation()
    Curriculum(recreation, lambda line: None).run(
        {f"flat {v}": np.full((3, 16, 16), v, dtype=np.uint8) for v in (40, 90, 140, 200, 250)})
    after = recreation.draw("flat", flat, learn=False)
    assert np.array_equal(after.picture(), flat)
    assert after.unexplained < before.unexplained and after.left() < before.left()


def test_a_leftover_that_comes_back_becomes_a_concept_and_the_drawing_gets_nearer():
    recreation = Recreation()
    first = [recreation.draw(f"edge {i}", _edge(i)) for i in range(6)]
    assert len(recreation.book) > 1, "the edge came back in picture after picture and no concept was made of it"
    again = recreation.draw("edge 0", _edge(0), learn=False)
    assert np.array_equal(again.picture(), _edge(0))
    assert again.left() < first[0].left() and again.unexplained < first[0].unexplained
    found = [n for n in recreation.book.names if n != "even"]
    assert all(recreation.book.found[n] for n in found)          # each says where it was found


def test_the_stages_run_smallest_first_and_end_at_the_picture():
    picture = _noise(2, 16)
    stages = stages_of(picture)
    sizes = [s.shape[1] for s in stages]
    assert sizes == sorted(sizes) and sizes[0] == 1 and np.array_equal(stages[-1], picture)


def test_the_curriculum_says_each_pass_and_ends_a_stage_when_nothing_new_is_found():
    said = []
    recreation = Recreation()
    passes = Curriculum(recreation, said.append).run({f"edge {i}": _edge(i) for i in range(4)})
    assert len(said) == len(passes) and all("back exactly" in line for line in said)
    stages = [p["stage"] for p in passes]
    assert stages == sorted(stages) and stages[0] == 0
    last_of = {s: [p for p in passes if p["stage"] == s][-1] for s in set(stages)}
    assert all(not p["made"] for p in last_of.values())


def test_the_book_comes_back_and_a_concept_can_be_named():
    recreation = Recreation()
    for i in range(6):
        recreation.draw(f"edge {i}", _edge(i))
    book = recreation.book
    found = [n for n in book.names if n != "even"][0]
    book.rename(found, "left dark, right light")
    back = PatternBook.restore(book.kept())
    assert back.names == book.names and np.array_equal(back.patterns, book.patterns)
    assert "left dark, right light" in back.found


def test_a_new_concept_is_only_what_no_held_concept_holds():
    """Intention (BUILD_LOG 2281): what the held concepts hold of a found pattern is taken off first; a pattern
    they hold already makes no concept; so the book never holds more concepts than a look has points."""
    book = PatternBook()
    rng = np.random.default_rng(0)
    assert book.given("even", np.ones(8)) == "even"
    first = book.add(rng.normal(size=8), [{"picture": "a"}])
    assert first and abs(float(book.patterns[0] @ book.patterns[1])) < 1e-9     # nothing of "even" left in it
    again = book.add(3.0 * book.patterns[1] + 2.0 * book.patterns[0], [], seen_from=1e-9)
    assert again == "" and len(book) == 2                                        # held already: nothing made
    for _ in range(40):
        book.add(rng.normal(size=8), [], seen_from=1e-9)
    assert len(book) == 8                                                        # a look of 8 points: 8 at most


def test_simple_pictures_are_the_same_from_the_same_seed_and_one_of_each_kind():
    from behemoth_eye.eye.recreate.simple_pictures import KINDS, simple_pictures
    a, b = simple_pictures(10, 16, seed=3), simple_pictures(10, 16, seed=3)
    assert list(a) == list(b) and all(np.array_equal(a[n], b[n]) for n in a)
    assert {n.split()[0] for n in a} == set(KINDS)
    assert all(p.shape == (3, 16, 16) and p.dtype == np.uint8 for p in a.values())


def test_looks_that_go_together_and_come_back_become_a_bigger_concept():
    """Intention (BUILD_LOG 2283): a look and the looks inside it, as laid, are an arrangement; one that comes back
    in picture after picture becomes a bigger concept, and then holds that arrangement; a held one is not made
    twice; the book comes back as kept and a bigger concept can be named."""
    from behemoth_eye.eye.recreate.group_book import GroupBook
    from behemoth_eye.eye.recreate.grouping import Grouping, arrangements
    recreation, grouping = Recreation(), Grouping()
    said = []
    Curriculum(recreation, said.append, grouping).run({f"edge {i}": _edge(i) for i in range(8)})
    assert "bigger concepts" in said[-1]
    drawn = recreation.draw("edge 0", _edge(0), learn=False)
    rows, notes = arrangements(drawn)
    assert rows.shape[0] == len(notes) > 0 and rows.shape[1] % recreation.book.patterns.shape[1] == 0
    assert len(grouping.book) > 0, "the same edge came back in eight pictures and no bigger concept was made"
    held = grouping.learn(drawn, learn=False)
    assert held["held"] > 0 and held["made"] == []
    first = grouping.book.names[0]
    assert grouping.book.add(grouping.book.patterns[0], [], need=0.5) == ""      # held already: not made twice
    grouping.book.rename(first, "dark left of light")
    back = GroupBook.restore(grouping.book.kept())
    assert back.names == grouping.book.names and "dark left of light" in back.found
