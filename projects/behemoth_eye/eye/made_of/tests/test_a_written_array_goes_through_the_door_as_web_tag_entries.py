# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_written_array_goes_through_the_door_as_web_tag_entries.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : eye/made_of/{web_tags,door_form,kept_book}.py; eye/heads/tag_tokens.py (the web head's own reader -
#              no torch); numpy.
#  Description:
#    A written array's entries are the door's own web-tag entries: the web head's reader takes the list as
#    "dehydrated web tags", a web tag with nothing altered and a plain value as the form with one place altered.
#    The windows hold every entry once, in order, as many windows as a window is long; a lesson's windows are
#    spread over the whole. The book kept in a home and opened again is the same book.
#  User intention (Andrew, 2026-12-03 16:45): "TAKE IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import door_form, kept_book, web_tags  # noqa: E402


def _sound(seed: int) -> np.ndarray:
    """Intention: a wave in big steps that comes back, under fine noise, ending on one loud value met only once."""
    rng = np.random.default_rng(seed)
    steps = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 200) * 256
    return np.concatenate([steps + rng.integers(0, 256, steps.size), [30000]]).astype(np.int16)


def test_the_entries_are_read_by_the_web_head_as_dehydrated_web_tags():
    """Intention: the door's reader takes the list as the tag lane's own web-tag form - nothing new for it to learn
    to read."""
    from projects.behemoth_eye.eye.heads.tag_tokens import tokens_of
    book = web_tags.WebBook()
    # Intention (BUILD_LOG 2983): three loud values met once each, so more than one value is left for no web tag to
    # fill - what shows that two values are two tokens.
    sound = np.concatenate([_sound(0), np.array([29000, 27000, 24000], dtype=np.int16)])
    given = door_form.for_door(book, book.write(sound))
    tokens, form = tokens_of(given)
    assert form == "dehydrated web tags" and len(tokens) == len(given)
    filled = [token for token in tokens if token.name.startswith("<wt:")]
    # BUILD_LOG 2983: a value no web tag fills is its OWN value tag, not the form with one place altered - so it is
    # a token that says which value it is, as every other token says what it is.
    plain = [token for token in tokens if token.name.startswith("<ly:")]
    assert filled and plain and len(filled) + len(plain) == len(tokens)
    assert all(not token.holds for token in filled), "a web tag that fills a stretch has nothing altered"
    assert all(not token.holds for token in plain), "a plain value is said by its own name, with nothing altered"
    assert len({token.name for token in plain}) > 1, "two values are two tokens, not one name for every value"
    assert all(token.weight == 1.0 for token in plain), "a value stands for itself alone"
    assert all(token.weight >= 2 for token in filled), "a web tag weighs the values it fills"   # fault: ok a web tag is two parts at the least


def test_the_windows_hold_every_entry_once_in_order_and_a_lesson_is_spread_over_the_whole():
    """Intention: nothing is dropped by the cutting; the windows are as many as a window is long; a lesson takes
    from the start, the middle and the end."""
    entries = list(range(1000))
    cut = door_form.windows(entries)
    assert [one for window in cut for one in window] == entries
    assert abs(len(cut) - len(cut[0])) <= 2, (len(cut), len(cut[0]))   # fault: ok the whole root, give or take the odd end
    taken = door_form.spread(cut)
    assert taken[0] is cut[0] and taken[-1][0] > entries[len(entries) // 2] and len(taken) < len(cut)
    assert door_form.windows([]) == [] and door_form.spread([]) == []


def test_the_book_kept_beside_the_eye_is_the_same_book_opened_again(tmp_path):
    """Intention: the same piece is the same web tag from one turn to the next."""
    book = kept_book.open_book(tmp_path)
    assert not book.forms
    written = book.write(_sound(1))
    said = kept_book.keep_book(tmp_path, book)
    assert said["web_tags"] > 0 and (tmp_path / kept_book.NAME).is_file()
    again = kept_book.open_book(tmp_path)
    assert again.read(written).tobytes() == _sound(1).tobytes()
    assert door_form.for_door(again, again.write(_sound(1))) == door_form.for_door(book, written)
