# WARP2/projects/behemoth_eye/eye/picture_head/book.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/book.py
#  Used by   : picture_head/head.py.
#  Uses      : eye/concepts.py (ConceptBook, ConceptPair, IS, IS_NOT),
#              eye/errors/picture_reading.py (WIDTH), pairs/pop_pair.py.
#  Description:
#    The picture head's concepts: the Eye's own ConceptBook and ConceptPair —
#    defined by a person or the head, found hidden from data and numbered the
#    same way, named later and keeping all they learned — except that each
#    pair reads the picture itself (picture_reading.PictureWide: the whole
#    picture as numbers, with the room for its metadata), not the adapters'
#    shared space. The head comes before the adapters, and measured, the
#    shared space of a new Eye moves only 0.3% between a bent picture and its
#    true one, so a pair there can not see the lens (240 lessons: chance).
#  User intention (Andrew, 2026-10-27): "it should all use concept pairs for
#    all of these and these should act as the picture head". BUILD_LOG 816.
# ============================================================================
"""The picture head's concept book: the Eye's concept pairs, reading the picture itself."""
from __future__ import annotations

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from ..concepts import IS, IS_NOT, ConceptBook, ConceptPair
from ..errors.picture_reading import WIDTH


class HeadBook(ConceptBook):
    """Intention: the Eye's ConceptBook for the head's concepts; each pair reads a picture's WIDTH numbers."""

    def _made(self, name: str, kind: str) -> ConceptPair:
        """Intention: a new named part of the head, its pair made at once (the head's pairs are few and small)."""
        if name in self.pairs:
            raise ValueError(f"there is already a pair for {name!r}")
        made = ConceptPair(name, kind, PopPair(f"picture head:{kind}:{name}", [IS, IS_NOT], VECTOR, self.device,
                                               width=WIDTH))
        self.pairs[name] = made
        return made

    def kept(self) -> dict:
        """Intention: every concept of the head — what it is, who said so, where it was found — and its pair."""
        return {"pairs": {n: {"kind": c.kind, "definition": c.definition, "defined_by": c.defined_by,
                              "found_in": list(c.found_in), "pair": c.pair.kept()} for n, c in self.pairs.items()},
                "hidden_made": self.hidden_made}

    @classmethod
    def restore(cls, kept: dict | None, device: str = "") -> "HeadBook":
        """Intention: the head's book back as it was kept (nothing kept: an empty book)."""
        book = cls(device)
        for name, c in dict((kept or {}).get("pairs", {})).items():
            book.pairs[name] = ConceptPair(name, c["kind"], PopPair.restore(c["pair"], device), c.get("definition", ""),
                                           c.get("defined_by", ""), list(c.get("found_in", [])))
        book.hidden_made = int((kept or {}).get("hidden_made", 0))
        return book
