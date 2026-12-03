# WARP3/warp2/tags/worth.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/worth.py
#  Used by   : warp2/store/overgraph.py (whether a phrase or a point is worth having yet);
#              warp2/tags/saving.py (the same arithmetic, asked of a saved form);
#              warp2/tags/tests/test_a_tag_is_kept_when_it_starts_to_use_less_data.py.
#  Uses      : warp2/tags/structure/ways.py (plainly - the bits of writing a thing with nothing known);
#              (stdlib) math.
#  Description:
#    WHEN A TAG STARTS TO USE LESS DATA THAN NOT HAVING IT - which is the only honest answer to "how many times
#    must a thing repeat before it is a tag".
#    Andrew, 2026-12-01: "lets have the min repeat on tags be where it starts to use less data".
#    THE ARITHMETIC, AND IT IS EXACT. Without the tag, every thing that would have carried it writes the words
#    out: n x plainly(name). With the tag, the words are written ONCE in the tag's own definition and each thing
#    writes a NAME instead: plainly(name) + n x naming(how many tags there are). So the tag pays when
#        plainly + n x naming  <  n x plainly      ->      n  >  plainly / (plainly - naming)
#    and it NEVER pays when naming a tag costs as much as saying the thing - which really happens, for a name of
#    two letters in a store with a hundred thousand tags. Then the answer is not a bigger number, it is no.
#    WHAT THIS REPLACES. warp2/store/overgraph.py declared a term for EVERY two- and three-word window of every
#    thing written, on its first sighting. Counted on the live store 2026-12-01: 284,786 phrase facts and 99,613
#    phrase subjects, most of them said once and so costing more than they save - which is what Andrew's sentence
#    is about. There was no minimum repeat at all to replace; there was no minimum.
#    NOTHING IS CHOSEN HERE. The repeat a tag needs comes from its own name's length and from how many tags there
#    are, both of which are facts at the moment of asking. The number changes as the store grows, which is what
#    it should do: in a store with more tags, a name has to be longer or repeat more often to be worth an address.
#  User intention (Andrew, 2026-12-01): "lets have the min repeat on tags be where it starts to use less data".
#    BUILD_LOG 2501.
# ============================================================================
"""When a tag starts to use less data than writing the thing out - the repeat it needs, and whether it ever pays."""
from __future__ import annotations

import math

from warp2.tags.structure.ways import plainly


def naming(how_many: int) -> float:
    """Intention: the bits of naming one tag among the tags there are, with room for the new one.

    It grows as the store grows, which is why the repeat a tag needs is not a number anyone can write down: the
    same phrase is worth an address in a small store and not in a large one.
    """
    return math.log2(max(2.0, float(how_many) + 2.0))


def saying(name: str) -> float:
    """Intention: the bits of writing the thing out with nothing known - what every carrier pays without a tag."""
    return float(plainly(str(name)))


def repeats_needed(name: str, how_many: int) -> int | None:
    """Intention: THE LEAST NUMBER OF CARRIERS AT WHICH THE TAG USES LESS DATA, or nothing when it never does.

    Nothing is the honest answer for a name so short that naming it costs as much as saying it: there is no
    number of repeats that helps, and a bigger number would be a guess dressed as a rule.
    """
    said, named = saying(name), naming(how_many)
    if said <= named:
        return None
    need = said / (said - named)
    # Intention: it pays STRICTLY above `need`, so the least whole number of carriers is one past it; a `need`
    # that lands exactly on a whole number needs the next one, because equal is not less.
    at = math.floor(need) + 1
    return max(2, at)


def pays(name: str, seen: int, how_many: int) -> bool:
    """Intention: whether this tag uses less data now, at this many carriers."""
    need = repeats_needed(name, how_many)
    return need is not None and int(seen) >= need


def saved(name: str, seen: int, how_many: int) -> float:
    """Intention: the bits having the tag saves at this many carriers - negative while it still costs more.

    A step says this rather than "it passed", because the amount is what tells a reader whether the rule is
    doing anything: a web full of tags that each save a tenth of a bit is a web that has learned nothing.
    """
    said, named = saying(name), naming(how_many)
    return float(seen) * said - (said + float(seen) * named)


def says(name: str, how_many: int) -> dict:
    """Intention: what a turn can say about one candidate in its own words."""
    return {"name": str(name), "saying_bits": round(saying(name), 1), "naming_bits": round(naming(how_many), 1),
            "repeats_needed": repeats_needed(name, how_many), "tags": int(how_many)}
