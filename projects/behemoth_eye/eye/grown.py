# WARP3/projects/behemoth_eye/eye/grown.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/grown.py
#  Used by   : warp2/capability/components.py (ComponentBook.saw), warp2/work/side/components.py,
#              warp2/capability/tests/test_a_grown_concept_gets_its_parts_first.py.
#  Uses      : the Eye's concept pairs (eye.concepts.pairs[name].pair.normal / .inverse, .nodes()),
#              projects/behemoth_eye/eye/pair_sizes.py (PairSizes - a pair not read back is sized from its note).
#  Description:
#    Which concept pairs are BIGGER THAN THE AVERAGE pair. A pair whose positive (normal) or negative
#    (inverse) network has more nodes than the average of its kind across the Eye is the Eye's own sign
#    that the concept lacks the prerequisite concepts it should be made of (a dress read from fabric,
#    stitches and buttons stays small). The average is the Eye's, measured each time, never a set number.
#    A concept is flagged again only once it has grown past the size noted when it was last searched, so
#    one growth is answered once.
#    BUILD_LOG 2453: a caller may ask how each pair was sized (from its note, already held, or read back from
#    disk) and how long the read-backs took, so the survey's cost is measured.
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
    def nodes(eye, tally: dict | None = None) -> dict:
        """Intention: {concept: {"normal": nodes, "inverse": nodes}} for every concept pair the Eye holds now.
        With `tally` given (BUILD_LOG 2453, Codex 717), it is filled with how each pair was sized - "noted" (from its
        note, nothing read), "in_memory" (already held), "read_back" (read from disk to be counted) - and the
        seconds the read-backs took, so the survey's cost is measured, not inferred from its duration."""
        import time
        if tally is not None:
            for key in ("noted", "in_memory", "read_back"):
                tally.setdefault(key, 0)
            tally.setdefault("read_back_seconds", 0.0)
        out = {}
        for name, concept in dict(getattr(getattr(eye, "concepts", None), "pairs", {}) or {}).items():
            # Intention (BUILD_LOG 2240): a pair not read back in this process is sized from its note while the
            # pair is unchanged on disk; only a pair with no matching note is read back, counted and noted.
            noted, stamp = Grown._noted(concept)
            if noted is not None:
                out[str(name)] = noted
                if tally is not None:
                    tally["noted"] += 1
                continue
            began = time.monotonic()
            pair = getattr(concept, "pair", None)
            if tally is not None:
                # Intention: a pair with a stamp was on disk and not held, so getting it read it back.
                if stamp is not None:
                    tally["read_back"] += 1
                    tally["read_back_seconds"] = round(tally["read_back_seconds"] + time.monotonic() - began, 3)
                else:
                    tally["in_memory"] += 1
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
                if stamp is not None:
                    stamp[0].note(stamp[1], sizes)
        return out

    @staticmethod
    def _noted(concept):
        """Intention: (sizes, None) from the pair's note when the pair is not read back here and the note matches it;
        else (None, (PairSizes, stamp taken now, before the read)) for a pair still on disk, or (None, None)."""
        try:
            resident = object.__getattribute__(concept, "pair")
            loader = object.__getattribute__(concept, "_pair_loader")
        except AttributeError:  # fault: ok - not a kept concept pair (a stand-in); it is sized from its pair as before
            return None, None
        path = getattr(loader, "path", None)
        if resident is not None or path is None:
            return None, None
        from .pair_sizes import PairSizes
        sizes = PairSizes(path)
        noted = sizes.read()
        if noted is not None:
            return noted, None
        return None, (sizes, sizes.stamp())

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
    def since(cls, eye, noted: dict, parts: dict | None = None, nodes: dict | None = None) -> list:
        """Intention: [(concept, noted, now, side, average)] for every concept whose positive or negative network is
        bigger than the Eye's average of that kind AND bigger than the size noted when it was last searched (one
        node when never noted); the furthest over its average first. `now` is the bigger of its two sides. With the
        Eye's parts given, only a class of a picture part can be in the list; a bare pair or a words class never.
        `nodes` (BUILD_LOG 2240) is Grown.nodes(eye) when the caller has already counted, so the Eye is sized once."""
        nodes = cls.nodes(eye) if nodes is None else nodes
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
