# WARP2/projects/behemoth_eye/eye/true_input/tests/test_the_frame_is_one_maker_for_every_modality.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/true_input/tests/test_the_frame_is_one_maker_for_every_modality.py
#  Used by   : pytest (warp2/run_tests.py).
#  Uses      : eye/true_input/makers.py, eye/true_input/book.py, eye/errors/makers.py, eye/sound_head/book.py.
#  Description: the picture makers and the sound makers are the one frame Maker; a Travel knows its order; a head's
#    book is the Eye's concept book reading that head's numbers, open to any name, with hidden concepts named later,
#    kept and restored whole (BUILD_LOG 941).
#  User intention (Andrew, 2026-10-29): "a formation of systems that come from a general shape. So it should be
#    concept pairs. Now, a concept is anything ... it should have the ability to add new things to it."
# ============================================================================
"""One shape, every modality."""
import numpy as np
import torch

from projects.behemoth_eye.eye.true_input.makers import Maker, Stage, Travel, seeded, strongest_first
from projects.behemoth_eye.eye.true_input.book import InputBook
from projects.behemoth_eye.eye.errors import makers as picture_makers
from projects.behemoth_eye.eye.sound_head import makers as sound_makers
from projects.behemoth_eye.eye.sound_head.book import SoundBook
from projects.behemoth_eye.eye.sound_head.reading import WIDTH, SoundWide


def test_picture_and_sound_makers_are_the_one_frame_maker():
    assert all(isinstance(m, Maker) for m in picture_makers.MAKERS)
    assert all(isinstance(m, Maker) for m in sound_makers.MAKERS)
    bend = picture_makers.BY_NAME["lens bending"]
    assert bend.moves(0.1, 64, 96) == bend.moves_px(0.1, 64, 96), "the frame's question is the picture's answer"
    assert seeded("x", 0.5).integers(0, 10 ** 9) == seeded("x", 0.5).integers(0, 10 ** 9), "seeded is the same"
    assert picture_makers._seeded("x", 0.5).integers(0, 10 ** 9) == seeded("x", 0.5).integers(0, 10 ** 9)


def test_a_travel_knows_its_order_and_its_stages():
    class A(Maker):
        name, strengths = "a", (1.0,)

    class B(Maker):
        name, strengths = "b", (2.0,)
    travel = Travel((Stage("first", (A(),)), Stage("second", (B(),))))
    assert [m.name for m in travel.makers()] == ["a", "b"]
    assert travel.stage_of("b") == "second" and travel.stage_of("none") == ""
    assert strongest_first((0.1, -0.3, 0.2)) == (-0.3, 0.2, 0.1)


def test_a_heads_book_is_open_to_any_name_and_reads_its_own_numbers():
    book = InputBook("thing", 7)
    assert book.pairs == {}, "nothing confined at the start"
    pair = book.add("anything a person names", "said by a person", "Andrew")
    assert pair is book.add("anything a person names"), "the same name is the same concept"
    hidden = book.add_hidden(found_in=["piece 1", "piece 2"])
    named = book.name_hidden(hidden.name, "what it turned out to be", "found in the data", "Andrew")
    assert named.kind == "hidden" and named.pair is hidden.pair, "named later, keeping all it learned"
    row = torch.zeros(1, 7)
    assert pair.strength(row).shape == (1,), "the pair reads the head's seven numbers"
    back = InputBook.restore(book.kept())
    assert set(back.pairs) == {"anything a person names", "what it turned out to be"} and back.width == 7


def test_the_sound_book_is_the_same_shape_with_the_makers_as_one_source():
    sound = np.stack([np.sin(np.linspace(0, 200, 8000)), np.cos(np.linspace(0, 200, 8000))]) * 0.5
    book = SoundBook().with_makers()
    assert "echo" in book.pairs and book.pairs["echo"].defined_by == "the makers"
    more = book.add("a voice", "a person speaking", "Andrew")
    numbers = SoundWide().of(sound).reshape(1, -1)
    assert numbers.shape[1] == WIDTH == book.width
    assert more.strength(numbers).shape == (1,)
    back = SoundBook.restore(book.kept())
    assert "a voice" in back.pairs and len(back.pairs) == len(book.pairs)
