# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_measure_of_the_whole_is_named_by_its_value.py
# Pathway   : projects/behemoth_eye/eye/made_of/tests/test_a_measure_of_the_whole_is_named_by_its_value.py
#
# Used by   : run_tests (PREFLIGHT), CHECK_FIXES.bat
# Uses      : projects/behemoth_eye/eye/made_of/whole_tags.py
#
# Description: holds the law that a measure of the whole array is also given as a tag NAMED BY ITS VALUE, placed in
# the spread that measure has shown across the arrays the book beside the Eye has seen, with as many steps as the
# whole root of how many arrays that is.
#
# User intention: "The tags and web tags are the tokens" - a token whose name is the same on every array tells
# nothing apart (measured 2026-12-16, BUILD_LOG 3016: three of four labels came to rest on the very same four tags).
# So what a measure SAYS has to be in the token's name, the way a value tag carries a value.
import numpy as np

from projects.behemoth_eye.eye.made_of.whole_tags import Measures, of_the_whole


def test_with_no_book_nothing_is_named_by_its_value():
    """Intention: the plain measures still stand alone, so anything that has no book is unchanged."""
    names = [tag["name"] for tag in of_the_whole(np.arange(64, dtype=np.int16))]
    assert names and all(name.count(":") == 1 or name.startswith("<of:band:") for name in names)
    assert not [name for name in names if name.startswith("<of:filled:")]


def test_a_measure_is_named_by_where_its_value_sits(tmp_path):
    """Intention: once the book has seen more than one array - so there is a spread to place a value in - each
    measure comes with a value-named tag too. Before that it comes alone: one array is no spread."""
    book = Measures(tmp_path)
    assert not [tag for tag in of_the_whole(np.zeros(64, dtype=np.int16), book=book) if tag["name"].count(":") > 1
                and not tag["name"].startswith("<of:band:")]
    of_the_whole(np.full(64, 7, dtype=np.int16), book=book)
    out = of_the_whole(np.arange(64, dtype=np.int16), book=book)
    named = [tag["name"] for tag in out if tag["name"].startswith("<of:filled:")]
    assert len(named) == 1
    assert [tag["weight"] for tag in out if tag["name"] == "<of:filled>"] == [
        tag["weight"] for tag in out if tag["name"] == named[0]
    ]


def test_two_arrays_that_are_not_alike_do_not_carry_the_same_value_names(tmp_path):
    """Intention: the whole point - what the token says has to change with the array."""
    book = Measures(tmp_path)
    for seed in range(9):
        of_the_whole(np.arange(seed * 8, seed * 8 + 64, dtype=np.int16), book=book)
    low = {tag["name"] for tag in of_the_whole(np.zeros(64, dtype=np.int16), book=book)}
    high = {tag["name"] for tag in of_the_whole(np.full(64, 900, dtype=np.int16), book=book)}
    assert {name for name in low if name.count(":") > 1} != {name for name in high if name.count(":") > 1}


def test_the_book_is_kept_and_read_back(tmp_path):
    """Intention: the spread outlasts one turn, so the next turn places its arrays against the same spread."""
    book = Measures(tmp_path)
    of_the_whole(np.arange(64, dtype=np.int16), book=book)
    of_the_whole(np.full(64, 400, dtype=np.int16), book=book)
    book.keep()
    again = Measures(tmp_path)
    assert again.rows["<of:filled>"]["seen"] == len(("one", "another"))
    assert again.place("<of:filled>", 0.0) is not None
