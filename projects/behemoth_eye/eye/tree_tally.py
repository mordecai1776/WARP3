# WARP3/projects/behemoth_eye/eye/tree_tally.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_tally.py
#  Used by   : eye/eye.py (Eye.tree_tally - counted after every look that is not quiet), eye/keeping.py (kept
#              with the Eye), eye/tree_shape.py (written beside the Eye in trees.json);
#              eye/tests/test_what_the_trees_did_is_counted_and_written.py.
#  Uses      : nothing but builtins.
#  Description:
#    WHAT THE TREES DID, COUNTED. Running counts over every look the Eye has made since the trees decided who
#    fires: how many looks and cycles; how many concepts the trees asked, how many ran and fired; how many quiet
#    reads exploring made, how many fired, how many links it proved and dropped, and the seconds it took beside
#    the seconds the cascade's own pairs took; and how many bigger concepts were made from what fired together.
#    Kept with the Eye and written beside it at every save, so the live Eye can be read without opening it.
#  User intention (Andrew, 2026-12-13 19:44, to the list of what was not yet done - the counts from the live Eye
#    first): "continue". (2026-10-16): "you should be telling me what's going on, not asking".
# ============================================================================
"""Running counts of what the trees, exploring and the making of bigger concepts did."""
from __future__ import annotations

COUNTED = ("looks", "cycles", "asked", "ran", "fired", "quiet_reads", "quiet_fired", "links_proven",
           "links_dropped", "joined_made")
TIMED = ("pair_seconds", "explore_seconds")


class TreeTally:
    """The counts, added to after each look."""

    def __init__(self) -> None:
        """Intention: nothing counted yet."""
        self.counts = {name: 0 for name in COUNTED}
        self.counts.update({name: 0.0 for name in TIMED})

    def look(self, run) -> None:
        """Intention: one cascade's cycles, what was asked, ran and fired, and what exploring did in it."""
        cycles = list(run.cycles) + list(getattr(run, "rerun_cycles", ()))
        self.counts["looks"] += 1
        self.counts["cycles"] += len(cycles)
        self.counts["asked"] += sum(int(c.get("asked", 0)) for c in cycles)
        self.counts["ran"] += sum(len(c.get("activated", ())) for c in cycles)
        self.counts["fired"] += sum(len(c.get("fired", ())) for c in cycles)
        for one in getattr(run, "explored", ()):
            self.counts["quiet_reads"] += int(one.get("read", 0))
            self.counts["quiet_fired"] += len(one.get("fired", ()))
            self.counts["links_proven"] += len(one.get("proven", ()))
            self.counts["links_dropped"] += int(one.get("dropped", 0))
            self.counts["explore_seconds"] += float(one.get("seconds", 0.0))
        self.counts["pair_seconds"] += float(getattr(run, "pair_seconds", 0.0))

    def joined(self, made: int) -> None:
        """Intention: bigger concepts made from what fired together in one look."""
        self.counts["joined_made"] += int(made)

    def kept(self) -> dict:
        """Intention: the counts as plain data."""
        return dict(self.counts)

    @classmethod
    def restore(cls, kept: dict | None) -> "TreeTally":
        """Intention: the counts back as kept; an Eye kept before this starts from nought."""
        tally = cls()
        for name, value in dict(kept or {}).items():
            if name in tally.counts:
                tally.counts[name] = float(value) if name in TIMED else int(value)
        return tally
