# WARP3/projects/behemoth_eye/eye/tests/test_a_whole_reply_is_made_in_one_pass.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_whole_reply_is_made_in_one_pass.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye: say, learn_to_say, _say_rows,
#              _say_rows_at, _look_to_say, _speaker, SAY_READS), eye/heads
#              (WEB), eye/activation.py (REST); torch.
#  Description:
#    The Eye's reply is made whole, in one pass, from one look at the prompt.
#    Saying takes one look however long the longest answer is; working out
#    what an answer's places read takes one look, not one a word; no two
#    places read the same, and two prompts at one place do not either; an
#    answer taught is said back whole; and a say pair saved before, which
#    read the words already said, says nothing, is remade at its next lesson
#    with a receipt, and the answers it was watched on are taught again.
#  User intention (Andrew, 2026-11-10 00:24): "It should do the entire
#    response as a pic not one at a time. So something has went very wrong".
#    00:26, asked which reading he meant: "The second" (the whole reply in
#    one pass, as one pattern). (BUILD_LOG 1497.)
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.warp_eye import SAY_READS, WarpEye  # noqa: E402


def _asks(warp, text: str):
    """Intention: a user's words as a piece the Eye can look at."""
    return warp.piece([{"name": "user", "weight": 1.0, "says": text, "holds": []}], WEB)


class Looks:
    """Intention: counts the Eye's looks, so a test can say how many a thing took."""

    def __init__(self, warp) -> None:
        """Intention: stand in front of the Eye's own look and count each one."""
        self.taken, self.see = 0, warp.eye.see
        warp.eye.see = self

    def __call__(self, *given, **named):
        """Intention: one look, counted, then taken as it always is."""
        self.taken += 1
        return self.see(*given, **named)


def _taught(warp, piece, words: list) -> None:
    """Intention: the say pair taught one answer's rows until it picks every place right."""
    entry = {"prompt": warp.eye.heads.readers[WEB].write(piece.data, piece.metadata), "words": words}
    rows = warp._say_rows(entry, piece, entry["prompt"]).float()
    wanted = words + [REST]
    speaker = warp._speaker(words, rows.size(1))
    while not all(max(d, key=d.get) == w for d, w in zip(speaker.read(rows), wanted)):
        speaker.learn(rows, wanted, holdable=[False] * rows.size(0))
    warp.speaking["longest"] = max(int(warp.speaking.get("longest", 0)), len(words))


def test_saying_takes_one_look_however_long_a_reply_can_be():
    torch.manual_seed(0)
    warp = WarpEye(None)
    hi = _asks(warp, "hi there")
    _taught(warp, hi, ["hello", ",", "friend", "!"])
    looks = Looks(warp)
    assert warp.say(hi) == "hello, friend!"
    assert looks.taken == 1
    warp.speaking["longest"] = len(["hello", ",", "friend", "!"]) * len(["hello", ",", "friend", "!"])
    looks.taken = 0
    assert warp.say(hi) == "hello, friend!"
    assert looks.taken == 1, "a longer longest answer must not cost more looks"


def test_an_answers_places_are_worked_out_from_one_look():
    warp = WarpEye(None)
    ask = _asks(warp, "what is on my list today")
    words = "you have three things today : the bank , the shop and a call at two .".split()
    entry = {"prompt": warp.eye.heads.readers[WEB].write(ask.data, ask.metadata), "words": words}
    looks = Looks(warp)
    rows = warp._say_rows(entry, ask, entry["prompt"])
    assert looks.taken == 1
    assert rows.size(0) == len(words) + 1


def test_no_two_places_read_the_same_and_two_prompts_at_one_place_do_not_either():
    warp = WarpEye(None)
    hi, time = _asks(warp, "hi there"), _asks(warp, "what time is it")
    places = len("hello , friend !".split()) + 1
    one = warp._say_rows_at(warp._look_to_say(hi), warp._prompt_part(hi), places)
    two = warp._say_rows_at(warp._look_to_say(time), warp._prompt_part(time), places)
    for a in range(places):
        for b in range(a + 1, places):
            assert not torch.equal(one[a], one[b]), f"places {a} and {b} read the same"
        assert not torch.equal(one[a], two[a]), f"two prompts read the same at place {a}"


def test_a_say_pair_saved_before_says_nothing_and_is_remade_at_its_next_lesson():
    torch.manual_seed(0)
    warp = WarpEye(None)
    hi = _asks(warp, "hi there")
    words = ["hello", ",", "friend", "!"]
    _taught(warp, hi, words)
    assert warp.say(hi) == "hello, friend!"
    # Intention: as an Eye saved before BUILD_LOG 1497 comes back - a say pair, an answer it is watched on, and no
    # word in its record of how it reads.
    old = warp.speaker
    warp.speaking.pop("reads")
    warp.to_say = []
    warp.watched = [{"prompt": warp.eye.heads.readers[WEB].write(hi.data, hi.metadata), "words": words, "lessons": 1,
                     "right": 0}]
    assert not warp.can_say() and warp.say(hi) == ""
    before = len(warp.eye.growth.receipts)
    warp.learn_to_say(_asks(warp, "what time is it"), ["it", "is", "noon", "."])
    assert warp.speaker is not old
    assert warp.speaking["reads"] == SAY_READS and warp.can_say()
    kept = warp.to_say + warp.watched
    assert any(e["words"] == words for e in kept), "the answer it was watched on is taught again, not lost"
    remade = [r for r in warp.eye.growth.receipts[before:] if r["role"] == "say" and "remade" in r["why"]]
    assert remade, "the remaking is written as a receipt"
