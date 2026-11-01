# WARP2/projects/behemoth_eye/eye/graduation.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/graduation.py
#  Used by   : eye/eye.py (Eye.propose_name), eye/keeping.py; eye/tests.
#  Uses      : nothing.
#  Description:
#    Graduation by agreement. Research results and model answers name a
#    hidden or synthetic pair: each source gives one name (a later answer
#    from the same source replaces its earlier one). The pair graduates to
#    the name more than half of the sources that answered agree on — and
#    "agree" needs at least two of them, since one source alone is an
#    opinion, not agreement. The Eye then names it (eye.py).
#  User intention (the KG, graduation): "Research results and model answers
#    become tags and hypotheses, and when models and sources reach majority
#    agreement, the cluster graduates to a canonical concept pair."
# ============================================================================
"""Naming found pairs by majority agreement of sources."""
from __future__ import annotations


class Graduation:
    """Every source's answer for every candidate."""

    def __init__(self) -> None:
        """Intention: no answers yet."""
        self.votes: dict = {}

    def vote(self, candidate: str, name: str, source: str, definition: str = ""):
        """One source's name for a candidate; the winning (name, definition, sources) once there is a majority, else None.

        Intention: names are compared as written, trimmed and in lower case,
        so "Bear" and "bear " agree. The definition kept is the first given
        by an agreeing source that gave one.
        """
        said = self.votes.setdefault(str(candidate), {})
        said[str(source)] = (str(name).strip(), str(definition))
        counts: dict = {}
        for src, (given, _) in said.items():
            counts.setdefault(given.lower(), []).append(src)
        agreed, sources = max(counts.items(), key=lambda kv: len(kv[1]))
        if len(sources) < 2 or 2 * len(sources) <= len(said):
            return None
        name = next(said[s][0] for s in sources)
        definition = next((said[s][1] for s in sources if said[s][1]), "")
        return name, definition, sorted(sources)

    def done(self, candidate: str) -> None:
        """Intention: a graduated (or retired) candidate's answers let go."""
        self.votes.pop(str(candidate), None)

    def kept(self) -> dict:
        """Intention: as plain data, for saving."""
        return {c: {s: list(v) for s, v in by.items()} for c, by in self.votes.items()}

    def restore(self, kept: dict) -> None:
        """Intention: back exactly as saved."""
        self.votes = {c: {s: tuple(v) for s, v in by.items()} for c, by in (kept or {}).items()}
