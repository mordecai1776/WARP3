# WARP3/warp2/store/tests/test_the_cookbook.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_cookbook.py
#  Used by   : pytest.
#  Uses      : warp2/store/cookbook.py, warp2/store/context.py,
#              warp2/store/store.py.
#  Description:
#    Holds the cookbook to the half WARP did not build: a recipe is a
#    promotion of something already proven, it arrives unasked, and both
#    whether it was correct and whether it helped are counted.
#  User intention (Andrew, 2026-07-17):
#    "A series of code snippets that the models know work and can be used
#    whenever it is coding just like a human coder would use." WARP's held 15
#    proven recipes and recorded 0 uses in five weeks.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.store.cookbook import Cookbook, DRIFTED, NotProven, SERVING
from warp2.store.context import Context
from warp2.store.store import Store
from warp2.util import sha256_hex

BODY = b"def hold(n):\n    return max(1, n)\n"


def _proved(store, artifact: str, raw: bytes = BODY) -> None:
    """The facts the gate writes when a test passes — nothing more."""
    store.assert_fact(artifact, "has", attr="verified_by", value="tests/test_hold.py")
    store.assert_fact(artifact, "has", attr="verified_bytes",
                      value=f"{sha256_hex(raw)}:{sha256_hex(b'the test')}")


def _book(tmp_path, root=None):
    store = Store(tmp_path / "state")
    return store, Cookbook(store, root=root)


def test_nothing_unproven_can_become_a_recipe(tmp_path):
    """Intention: proof is not an argument that can be passed in. WARP's
    cookbook could be TOLD a thing was proven; here it is a fact in the record
    or the promotion is refused."""
    store, book = _book(tmp_path)
    with pytest.raises(NotProven) as refused:
        book.promote("pkg/thing.py", body=BODY)
    assert "nothing has verified" in str(refused.value)
    assert book.recipes() == []


def test_a_promotion_is_bound_to_the_bytes_that_passed(tmp_path):
    """Intention: hash-bound, the same law as all other work. Bytes that are
    not the ones the receipt is about are refused with both digests named."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    with pytest.raises(NotProven) as refused:
        book.promote("pkg/thing.py", body=b"def hold(n):\n    return n\n")
    assert "has changed since it passed" in str(refused.value)


def test_the_same_bytes_are_one_recipe_however_often_promoted(tmp_path):
    """Intention: WARP wrote 640 ledger rows for 15 recipes — 225 of them one
    file, re-preserved. The same body is one recipe, content-addressed."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    first = book.promote("pkg/thing.py", body=BODY, summary="floor at one")
    again = book.promote("pkg/thing.py", body=BODY)
    assert first["recipe"] == again["recipe"]
    assert first["new"] is True and again["new"] is False
    assert len(book.recipes()) == 1
    assert book.body(first["recipe"]) == BODY


def test_a_recipe_too_big_to_be_an_idiom_is_refused(tmp_path):
    """Intention: a recipe is a snippet a coder reaches for, not a module. Past
    the bound it is a file somebody should read, and offering it would spend a
    worker's whole window on one answer."""
    store, book = _book(tmp_path)
    huge = b"# x\n" * 4000
    _proved(store, "pkg/huge.py", huge)
    with pytest.raises(NotProven) as refused:
        book.promote("pkg/huge.py", body=huge)
    assert "a recipe is an idiom" in str(refused.value)


def test_a_recipe_arrives_in_the_slice_without_being_asked_for(tmp_path):
    """Intention: THE HALF WARP DID NOT BUILD. Not a verb a model has to know
    to call — the proven code comes with the context because the work is about
    something it covers."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    made = book.promote("pkg/thing.py", body=BODY, summary="floor at one")
    store.assert_fact("pkg/thing.py", "has", attr="kind", value="file")

    sliced = Context(store, cookbook=book).slice("pkg/thing.py")
    assert [one["recipe"] for one in sliced["recipes"]] == [made["recipe"]]
    assert "proven code for" in Context(store, cookbook=book).render(sliced)


def test_being_offered_is_counted_so_a_silent_zero_is_impossible(tmp_path):
    """Intention: WARP's 15 recipes read 0 uses and nothing said so, because
    nothing counted the other side. Offered is counted whether or not it is
    used, so `offered 3, used 0` is a reading somebody can see."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    made = book.promote("pkg/thing.py", body=BODY)
    for _ in range(3):
        book.offer({"pkg/thing.py"})
    report = book.report()
    assert report["offered"] == 3 and report["used"] == 0
    assert report["unused"] is True
    assert "dead weight" not in report["says"]      # the alarm is a flag, not prose
    assert book.take_up(made["recipe"]) == 0


def test_correct_and_useful_are_two_different_scoreboards(tmp_path):
    """Intention: WARP measured whether a recipe was correct and never whether
    it helped. A use that led nowhere counts as a use and not as a service."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    made = book.promote("pkg/thing.py", body=BODY)
    book.offer({"pkg/thing.py"})
    book.offer({"pkg/thing.py"})
    book.used(made["recipe"], worked=True)
    book.used(made["recipe"], worked=False)
    assert book.report()["unused"] is False
    assert book.report()["used"] == 2 and book.report()["served"] == 1
    assert book.take_up(made["recipe"]) == 500      # one of two offers helped


def test_a_recipe_whose_source_drifted_stops_being_offered(tmp_path):
    """Intention: A PROOF THAT HAS STOPPED BEING TRUE MUST STOP BEING OFFERED.
    A snippet advertised as how a file does something, when the file no longer
    does, is worse than no snippet."""
    store, book = _book(tmp_path)
    _proved(store, "pkg/thing.py")
    made = book.promote("pkg/thing.py", body=BODY)
    assert book.state(made["recipe"]) == SERVING

    # The file is re-verified at different bytes: the proof moved on.
    _proved(store, "pkg/thing.py", b"def hold(n):\n    return n\n")
    assert book.state(made["recipe"]) == DRIFTED
    assert book.offer({"pkg/thing.py"}) == []
    assert book.report()["drifted"] == [made["recipe"]]


def test_the_report_says_the_thing_warps_never_said(tmp_path):
    """Intention: a store of proven code nothing reaches for is dead weight,
    and it should be named as such rather than counted as a feature."""
    store, book = _book(tmp_path)
    assert book.report()["says"] == "no recipes yet"
    assert book.report()["unused"] is False        # no recipes is not the alarm
    _proved(store, "pkg/thing.py")
    book.promote("pkg/thing.py", body=BODY)
    book.offer({"pkg/thing.py"})
    assert book.report()["says"] == "1 recipes, offered 1 times, used 0, and 0 of those helped"
