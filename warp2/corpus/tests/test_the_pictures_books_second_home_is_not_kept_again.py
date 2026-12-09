# WARP3/warp2/corpus/tests/test_the_pictures_books_second_home_is_not_kept_again.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/test_the_pictures_books_second_home_is_not_kept_again.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/corpus/convert/state_text.py (corpora_of_their_own); warp2/store/not_dehydrated.py
#              (DEHYDRATED_HOMES).
#  Description:
#    The pictures' book's second home (media_small/book_kept_back/book) is a corpus of its own - its pages are
#    already the kept-small form - so the walk that keeps the state small passes it by, as it passes the book's
#    first home; and every media home the KG's sweep knows to be kept small is one the walk passes by too.
#  User intention (Andrew, 2026-12-07 22:17): "make sure is dosnt keep doing the same work over and over again";
#    2026-12-09 10:28 "Do the things still waiting".
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.corpus.convert.state_text import corpora_of_their_own
from warp2.store.not_dehydrated import DEHYDRATED_HOMES


def test_the_second_home_is_passed_by():
    """Intention: book_kept_back/book is among the corpora of their own."""
    state = Path("state")
    assert state / "store" / "media_small" / "book_kept_back" / "book" in corpora_of_their_own(state)


def test_every_media_home_the_sweep_knows_small_is_passed_by():
    """Intention: each media home DEHYDRATED_HOMES names is a corpus of its own here too."""
    state = Path("state")
    own = corpora_of_their_own(state)
    for home in DEHYDRATED_HOMES:
        if home[0] == "media_small":
            assert state / "store" / Path(*home) in own
