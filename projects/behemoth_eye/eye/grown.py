# WARP2/projects/behemoth_eye/eye/grown.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/grown.py
#  Used by   : warp2/capability/components.py (ComponentBook.saw), warp2/work/side/components.py,
#              warp2/capability/tests/test_a_grown_concept_gets_its_parts_first.py.
#  Uses      : the Eye's concept pairs (eye.concepts.pairs[name].pair.normal / .inverse, .nodes()).
#  Description:
#    Which concept pairs are BIGGER THAN THE AVERAGE pair. A pair whose positive (normal) or negative
#    (inverse) network has more nodes than the average of its kind across the Eye is the Eye's own sign
#    that the concept lacks the prerequisite concepts it should be made of (a dress read from fabric,
#    stitches and buttons stays small). The average is the Eye's, measured each time, never a set number.
#    A concept is flagged again only once it has grown past the size noted when it was last searched, so
#    one growth is answered once.
#  User intention (Andrew, 2026-11-05 18:57): "let's make the growth signal a bigger than average signal.
#    So where a concept pair has its positive or negative part bigger than the average part, let's have it
#    look for it then"; 17:37: "when a concept pair is growing, that means it doesn't have the prerequisite
#    concepts that can constitute that concept."
# ============================================================================
"""Concept pairs bigger than the average pair."""
from __future__ import annotations


class Grown:
    """Intention: each concept's two networks' sizes against the Eye's average; the ones over it."""

    @staticmethod
    def nodes(eye) -> dict:
        """Intention: {concept: {"normal": nodes, "inverse": nodes}} for every concept pair the Eye holds now."""
        out = {}
        for name, concept in dict(getattr(getattr(eye, "concepts", None), "pairs", {}) or {}).items():
            pair = getattr(concept, "pair", None)
            sizes = {}
            for side in ("normal", "inverse"):
                count = getattr(getattr(pair, side, None), "nodes", None)
                if callable(count):
                    try:
                        sizes[side] = int(count())
                    except Exception:  # noqa: BLE001 — a network that cannot say its size is left out
                        continue
            if sizes:
                out[str(name)] = sizes
        return out

    @staticmethod
    def average(nodes: dict) -> dict:
        """Intention: the Eye's average size, one for the positive networks and one for the negative."""
        out = {}
        for side in ("normal", "inverse"):
            sizes = [s[side] for s in nodes.values() if side in s]
            out[side] = (sum(sizes) / len(sizes)) if sizes else 0.0
        return out

    @staticmethod
    def picture_classes(parts: dict) -> set:
        """Intention: every concept name ("part: class") of a part that reads pictures - the only ones a parts search is
        for (2026-11-07; Andrew: "Why the hell did it even allow anything but pictures to go in?")."""
        out = set()
        for part, page in dict(parts or {}).items():
            if isinstance(page, dict) and str(page.get("kind", "")) in ("image", "picture"):
                out.update(f"{part}: {c}" for c in page.get("classes", []) or [])
        return out

    @classmethod
    def since(cls, eye, noted: dict, parts: dict | None = None) -> list:
        """Intention: [(concept, noted, now, side, average)] for every concept whose positive or negative network is
        bigger than the Eye's average of that kind AND bigger than the size noted when it was last searched (one
        node when never noted); the furthest over its average first. `now` is the bigger of its two sides. With the
        Eye's parts given, only a class of a picture part can be in the list; a bare pair or a words class never."""
        nodes = cls.nodes(eye)
        average = cls.average(nodes)
        allowed = cls.picture_classes(parts) if parts is not None else None
        grown = []
        for name, sizes in nodes.items():
            if allowed is not None and name not in allowed:
                continue
            over = [(sizes[side] - average[side], side) for side in sizes if sizes[side] > average[side]]
            if not over:
                continue
            biggest = max(sizes.values())
            before = int(noted.get(name, 1))
            if biggest <= before:
                continue
            gap, side = max(over)
            grown.append((name, before, biggest, side, round(average[side], 2)))
        grown.sort(key=lambda row: -(row[2] - row[4]))
        return grown
