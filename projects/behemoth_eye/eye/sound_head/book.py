# WARP3/projects/behemoth_eye/eye/sound_head/book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/sound_head/book.py
#  Used by   : the sound head (its lessons and side step, coming); sound_head/tests.
#  Uses      : eye/true_input/book.py (InputBook), sound_head/reading.py
#              (WIDTH — a whole sound as numbers), sound_head/makers.py
#              (TRAVEL — exact lessons for the concepts named after them).
#  Description:
#    The sound head's concepts — the general shape (true_input/book.py) with
#    the sound's own reading. It starts with nothing confined: the kinds a
#    maker can make exactly are added as concepts as their lessons begin
#    (`with_makers`), and anything else is added by name at any time
#    (`add`), or found hidden in sounds and named later.
#  User intention (Andrew, 2026-10-29): "a concept is anything. It is
#    something that we can put a name to ... It should be the same as the
#    image that's already made. And it should have the ability to add new
#    things to it."
# ============================================================================
"""The sound head's concept book."""
from __future__ import annotations

from ..true_input.book import InputBook
from .makers import TRAVEL
from .reading import WIDTH

HEAD = "sound"


class SoundBook(InputBook):
    """Intention: the Eye's concept pairs reading a whole sound."""

    def __init__(self, device: str = "") -> None:
        """Intention: the sound head's book, its pairs reading SoundWide's numbers."""
        super().__init__(HEAD, WIDTH, device)

    def with_makers(self) -> "SoundBook":
        """Intention: a concept for each kind a maker can make exactly, in the order sound travels — one source of
        lessons, not the limit of what the head may know."""
        for maker in TRAVEL.makers():
            self.add(maker.name, f"what {maker.name} does to a true sound (made exactly: sound_head/makers.py)", "the makers")
        return self

    @classmethod
    def restore(cls, kept: dict | None, device: str = "") -> "SoundBook":
        """Intention: the sound head's book back as it was kept."""
        book = cls(device)
        from_kept = InputBook.restore(kept, HEAD, WIDTH, device)
        book.pairs, book.hidden_made = from_kept.pairs, from_kept.hidden_made
        return book
