# WARP2/projects/behemoth_eye/eye/true_input/book.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/true_input/book.py
#  Used by   : eye/sound_head/book.py (the sound head's book), the books of
#              every head to come; eye/picture_head/book.py is the same shape
#              (its HeadBook came first; it moves onto this one next).
#  Uses      : eye/concepts.py (ConceptBook, ConceptPair, IS, IS_NOT),
#              pairs/pop_pair.py (PopPair), pairs/fronts.py (VECTOR).
#  Description:
#    THE GENERAL SHAPE A HEAD FORMS FROM: the Eye's own ConceptBook, whose
#    pairs read a modality's whole piece as numbers (the reading given when
#    the book is made — the picture's PictureWide, the sound's SoundWide).
#    A concept is anything that can be named: defined by a person or the
#    head (`define`), given as a token with no concept yet (`add_synthetic`),
#    or found hidden in the data and numbered, then named later keeping all
#    it learned (`add_hidden`, `name_hidden`) — all of that is the
#    ConceptBook's already. Nothing here is a confined set: a maker (an error
#    made exactly) is one SOURCE of lessons for a concept of its name, not
#    the list of what the head may know; new concepts are added at any time.
#  User intention (Andrew, 2026-10-29): "It should not be some sort of system
#    that is planned out. It should be a formation of systems that come from
#    a general shape. So it should be concept pairs. Now, a concept is
#    anything. It is something that we can put a name to. It isn't
#    necessarily some sort of confined set of things. So, they're still
#    concept pairs. It should be the same as the image that's already made.
#    And it should have the ability to add new things to it."
# ============================================================================
"""The general shape every head forms from: the Eye's concept pairs, reading a modality's whole piece."""
from __future__ import annotations

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from ..concepts import IS, IS_NOT, ConceptBook, ConceptPair


class InputBook(ConceptBook):
    """Intention: a head's concepts — the Eye's ConceptBook — each pair reading the head's own whole-piece numbers."""

    def __init__(self, head: str, width: int, device: str = "") -> None:
        """Intention: which head this is the book of, and how many numbers its reading of a whole piece has."""
        super().__init__(device)
        self.head = str(head)
        self.width = int(width)

    def _made(self, name: str, kind: str) -> ConceptPair:
        """Intention: a new named part of the head, its pair made at once (a head's pairs are few and small), reading
        the head's WIDTH numbers; a name already given is refused."""
        if name in self.pairs:
            raise ValueError(f"there is already a pair for {name!r}")
        made = ConceptPair(name, kind, PopPair(f"{self.head} head:{kind}:{name}", [IS, IS_NOT], VECTOR, self.device,
                                               width=self.width))
        self.pairs[name] = made
        return made

    def add(self, name: str, definition: str = "", by: str = "the head") -> ConceptPair:
        """Intention: a new thing the head may know, by name — the one door for adding, whoever names it; a name
        already there is the same concept (nothing is made twice)."""
        return self.pairs[name] if name in self.pairs else self.define(name, definition, by)

    def kept(self) -> dict:
        """Intention: every concept of the head — what it is, who said so, where it was found — and its pair."""
        return {"head": self.head, "width": self.width,
                "pairs": {n: {"kind": c.kind, "definition": c.definition, "defined_by": c.defined_by,
                              "found_in": list(c.found_in), "pair": c.pair.kept()} for n, c in self.pairs.items()},
                "hidden_made": self.hidden_made}

    @classmethod
    def restore(cls, kept: dict | None, head: str = "", width: int = 0, device: str = "") -> "InputBook":
        """Intention: the head's book back as it was kept (nothing kept: an empty book of this head and width)."""
        kept = dict(kept or {})
        book = cls(str(kept.get("head", head)), int(kept.get("width", width)), device)
        for name, c in dict(kept.get("pairs", {})).items():
            book.pairs[name] = ConceptPair(name, c["kind"], PopPair.restore(c["pair"], device), c.get("definition", ""),
                                           c.get("defined_by", ""), list(c.get("found_in", [])))
        book.hidden_made = int(kept.get("hidden_made", 0))
        return book
