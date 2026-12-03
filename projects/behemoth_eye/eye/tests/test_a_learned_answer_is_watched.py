# WARP3/projects/behemoth_eye/eye/tests/test_a_learned_answer_is_watched.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_learned_answer_is_watched.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye: learn_to_say,
#              _recheck, watched, save and load).
#  Description:
#    An answer the Eye can say leaves the set it still has to learn and is
#    watched: read again after each lesson, put back in the set when it
#    gets it wrong, and let go once it has stayed right as many lessons as
#    it took to learn. The watch is saved with the Eye. The save/load check
#    learns inside a turn, as the live say pair does (BUILD_LOG 1104).
#  User intention (Andrew, 2026-10-16): "Then lets do b" — the Eye checks
#    again on answers it "learned", since the next lesson can make it forget.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class _Says:
    """Intention: a stand-in say action that picks, for each row, the word a test chose (rows are the answers' own words)."""

    def __init__(self, knows: set) -> None:
        """Intention: `knows` is the answers (as tuples of words) it says right; any other it gets wrong."""
        self.knows = knows

    def read(self, rows):
        """Intention: the right word for an answer it knows, "x" for one it does not."""
        words = tuple(rows)
        return [{w: 1.0} if words[:-1] in self.knows else {"x": 1.0} for w in words]


def _rows(entry, prompt, tags):
    """Intention: an answer's rows are its own words and rest, so the stand-in can tell answers apart."""
    from behemoth_eye.eye.activation import REST
    return list(entry["words"]) + [REST]


def test_a_said_answer_is_watched_and_one_forgotten_comes_back():
    warp = WarpEye(None)
    warp._say_rows = _rows
    one = {"prompt": ["a"], "words": ["hi"], "lessons": 2}
    two = {"prompt": ["b"], "words": ["yo"], "lessons": 1}
    warp.to_say = [one, two]
    warp._recheck(_Says({("hi",), ("yo",)}), [_rows(one, None, None), _rows(two, None, None)], None, None)
    assert warp.to_say == [] and [e["words"] for e in warp.watched] == [["hi"], ["yo"]]
    # Intention: the next lesson made it forget "hi": it goes back into the set; "yo" stayed right as long as it took to learn, so it is let go.
    warp._recheck(_Says({("yo",)}), [], None, None)
    assert [e["words"] for e in warp.to_say] == [["hi"]] and warp.watched == []
    assert warp.to_say[0]["lessons"] == 2


def test_a_watched_answer_stays_watched_until_it_has_been_right_as_long_as_it_took():
    warp = WarpEye(None)
    warp._say_rows = _rows
    warp.watched = [{"prompt": ["a"], "words": ["hi"], "lessons": 3, "right": 0}]
    says = _Says({("hi",)})
    warp._recheck(says, [], None, None)
    warp._recheck(says, [], None, None)
    assert warp.watched and warp.watched[0]["right"] == 2
    warp._recheck(says, [], None, None)
    assert warp.watched == []


def test_the_watch_is_saved_and_loaded(tmp_path):
    warp = WarpEye.for_state(tmp_path)
    hi = warp.piece([{"name": "user", "weight": 1.0, "says": "hi there", "holds": []}], WEB)
    # Intention (Claude, 2026-11-02, BUILD_LOG 1104): the live say pair learns inside a turn (train_chat's clock),
    # and since BUILD_LOG 1102 a lesson inside a turn teaches its rows until they are said. Outside a turn a lesson
    # is one step, and a new pair needs about 134 steps to say this answer, so 60 lessons never got it to the
    # watch. Learning inside a turn, as the warp does, gets it there; what is checked (the watch is saved and
    # loaded) is unchanged.
    with warp.eye.within(600.0):
        for _ in range(60):
            warp.learn_to_say(hi, ["hello", ",", "friend", "!"])
            if warp.watched:
                break
    assert warp.watched and warp.watched[0]["lessons"] >= 1
    warp.save(force=True)
    WarpEye.forget(tmp_path)
    again = WarpEye.for_state(tmp_path)
    assert again.watched == warp.watched
    WarpEye.forget(tmp_path)
