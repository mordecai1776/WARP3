# WARP3/projects/behemoth_eye/eye/edge_set_digest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/edge_set_digest.py
#  Used by   : eye/concept_web_parts.py (WebParts.edges: fed each drawn edge
#              once per made web); eye/concept_web_key.py (KeptWeb keeps it
#              with the key and names it on the save's receipt);
#              eye/tests/test_the_made_line_says_whether_the_edge_set_moved.py;
#              eye/concept_web_arrays.py (add_parts, BUILD_LOG 2863).
#  Uses      : stdlib hashlib.
#  Description:
#    THE MADE WEB'S EDGE SET, AS ONE SHORT DIGEST. Grok 745/747 via Muse
#    2293/2298-2299 (BUILD_LOG 2228): "an input moved" (inputs_moved) does
#    not tell whether the made web moved - a reading can change without any
#    edge crossing its weight bar. So each made concept web also carries the
#    digest of its edge set: which edges are drawn (source, target, side)
#    and whether each stands. The edges' values are NOT in it on purpose:
#    values move on most saves; the set is what tells whether the web's
#    shape moved. The digest is the count and the sum (mod 2**64) of each
#    edge's 8-byte blake2b, so it does not depend on the order the edges
#    come in. Measured 2026-11-24: ~0.6 s per million edges (the web has
#    9.2 million), paid only on a save that makes the web.
#  User intention (Andrew, 2026-10-24): keep everything; receipts are added
#    to, never cut.
# ============================================================================
"""The digest of a made web's edge set: which edges are drawn and which stand."""

import hashlib

_MASK = (1 << 64) - 1


class EdgeSet:
    """One web's edges taken in one at a time; the same set gives the same digest in any order."""

    def __init__(self) -> None:
        """Intention: no edge taken yet."""
        self.count, self.total = 0, 0

    def add(self, edge: dict) -> None:
        """Intention: one drawn edge - where from, where to, which side, and whether it stands; its value is left out."""
        self.add_parts(edge.get('source'), edge.get('target'), edge.get('side'), edge.get('stands'))

    def add_parts(self, source, target, side, stands) -> None:
        """Intention (BUILD_LOG 2863): the same edge given by its four parts, with no dict made for it (the arrays
        form of concept_web.json, eye/concept_web_arrays.py); the same digest as add."""
        said = f"{source}\x1f{target}\x1f{side}\x1f{1 if stands else 0}"
        part = hashlib.blake2b(said.encode("utf-8"), digest_size=8).digest()
        self.total = (self.total + int.from_bytes(part, "big")) & _MASK
        self.count += 1

    def digest(self) -> str:
        """Intention: the set as one short line - how many edges, then the sum - for the made line of the receipt."""
        return f"{self.count}:{self.total:016x}"
