# WARP2/warp2/models/lifecycle/worth.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/lifecycle/worth.py
#  Used by   : warp2/models/lifecycle/tend.py.
#  Uses      : warp2/models/fleet.py (Fleet.standing — each model's measured
#              trials and performance for each kind of work).
#  Description:
#    Whether each model is still learning, worth keeping, or not worth keeping,
#    read from the fleet's own scoreboard. Nothing here is a new opinion: the
#    lines are the ones Fleet.eligible already uses to hold a model back.
#  User intention (Andrew, 2026-09-23): "remove models that are deemed not
#    worthy to keep."
# ============================================================================
from __future__ import annotations

# Intention: THE FLEET'S OWN LINES, NOT NEW ONES. Fleet.eligible holds a model
# back from a kind of work once it has had 5 tries there and scores under 200
# while a peer scores over 300. The same three numbers decide worth here, so
# the two can never disagree about what "failing" means.
TRIED = 5
FAILING = 200
CAPABLE = 300

# Intention: roles that are never retired by a score — the higher-tier helper
# and the fallback exist for when everything else is down.
KEPT_ROLES = ("emergency_fallback", "higher_tier_advisor_and_worker")


class Worth:
    """The verdict on every model in a fleet."""

    def __init__(self, fleet, roster: list) -> None:
        """Intention: keep the fleet and each roster model's role and kinds of work."""
        self.fleet = fleet
        self.roles = {str(e.get("name")): str(e.get("role") or "") for e in roster}
        self.kinds = {str(e.get("name")): list(e.get("kinds") or ()) for e in roster}

    def verdict(self, name: str) -> dict:
        """learning, keep, or unworthy — with the numbers that decided it.

        Intention: UNWORTHY ONLY WHEN IT FAILS AT EVERYTHING IT IS FOR. A model
        good at one kind of work is kept for that kind. It must have been tried
        enough everywhere, be failing everywhere, and in every kind someone
        else must be able to do the work — so a retirement never leaves a kind
        with nobody.
        """
        name = str(name)
        if self.roles.get(name) in KEPT_ROLES:
            return {"model": name, "verdict": "keep", "why": f"role {self.roles[name]} is always kept"}
        kinds = self.kinds.get(name) or []
        if not kinds:
            return {"model": name, "verdict": "keep", "why": "declares no kinds of work"}
        seen = {}
        for kind in kinds:
            rows = {row["model"]: row for row in self.fleet.standing(kind)}
            mine = rows.get(name)
            if mine is None:
                return {"model": name, "verdict": "keep", "why": f"not enlisted for {kind}"}
            if mine["trials"] < TRIED:
                return {"model": name, "verdict": "learning",
                        "why": f"{mine['trials']} of {TRIED} tries at {kind}"}
            if mine["performance"] >= FAILING:
                return {"model": name, "verdict": "keep",
                        "why": f"{kind}: performance {mine['performance']}"}
            peers = [row for other, row in rows.items() if other != name and row["performance"] > CAPABLE]
            if not peers:
                return {"model": name, "verdict": "keep",
                        "why": f"nobody else can do {kind} yet"}
            seen[kind] = {"trials": mine["trials"], "performance": mine["performance"]}
        return {"model": name, "verdict": "unworthy", "scores": seen,
                "why": "failing at every kind it is for, with a capable peer in each"}

    def all(self) -> list:
        """Intention: every enlisted model's verdict, one line each."""
        return [self.verdict(name) for name in self.fleet.names()]
