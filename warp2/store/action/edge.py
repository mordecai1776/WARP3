# WARP3/warp2/store/action/edge.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/edge.py
#  Used by   : warp2/store/action/graph.py, induction.py, motifs.py,
#              validation.py, memory.py.
#  Uses      : warp2/store/action/terms.py.
#  Description:
#    One procedural transition: (source, relation, target) with the situational
#    metadata a worker needs — when it applies, how to proceed, what has gone
#    wrong here before — and the counters that let the rest of the layer decide
#    anything about it without a knob.
#  User intention (Andrew):
#    Adaptive over hard limits: "instead of hard limits there should be a
#    design to make the need to have said limit not exist." So this edge has no
#    learning rate and no weight ceiling. Its confidence IS its record — the
#    posterior mean of what happened — which is bounded by arithmetic rather
#    than by a clamp, moves in a smooth gradient rather than in steps, and
#    needs nobody to choose alpha.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from warp2.store.action.terms import terms_of_text

# Intention: THE ONLY NUMBER IN THIS FILE, AND IT IS NOT A LIMIT. A transition
# nobody has tried yet is read as an even coin rather than as certainty, and
# one observation moves it a lot while the hundredth moves it a little. That is
# the whole of the reinforcement rule: no rate to tune, no ceiling to hit.
PRIOR = 1.0


@dataclass
class ProceduralEdge:
    """A directed triplet (u, r, v) with condition, guidance and pitfalls.

    Intention: the unit the Procedural Graphs formulation names — a transition
    is permissible after u under r, and what a worker needs to know about it
    travels on the transition rather than in a separate note. WARP's addition
    is the two term counters: what the words of a FAILURE here have in common,
    and what the words of a SUCCESS here have in common. Those two make the
    split decision derivable instead of listed.
    """
    source: str
    relation: str
    target: str
    condition: str = ""
    guidance: str = ""
    pitfalls: list[str] = field(default_factory=list)
    success_count: int = 0
    failure_count: int = 0
    success_terms: dict[str, int] = field(default_factory=dict)
    failure_terms: dict[str, int] = field(default_factory=dict)
    provisional: bool = False

    # -- reading -------------------------------------------------------------

    @property
    def confidence(self) -> float:
        """How far this transition has earned trust, in (0, 1).

        Intention: the posterior mean of a Beta(successes + prior, failures +
        prior). Untried reads 0.5, a run of successes approaches 1 without ever
        reaching it, and a single failure after ninety-nine successes barely
        moves it — which is the behaviour a ramped weight with a ceiling was
        trying to imitate and could not, because it saturated and then forgot.
        """
        good = float(self.success_count) + PRIOR
        total = float(self.success_count) + float(self.failure_count) + 2.0 * PRIOR
        return good / total

    @property
    def weight(self) -> float:
        """The name the rest of the system reads confidence by."""
        return self.confidence

    @property
    def tried(self) -> int:
        """How many outcomes this transition has actually seen."""
        return int(self.success_count) + int(self.failure_count)

    def contrast(self) -> list[tuple[str, float]]:
        """Terms that separate failing runs here from passing ones.

        Intention: THIS IS WHAT REPLACES THE KEYWORD LIST. The old code asked
        whether a pitfall contained "syntax", "import" or "contract" — the same
        shape as the junk-word list that was banned outright in CENTERING_IMAGE,
        and it fails for exactly the same reason: the words that matter are the
        ones nobody has written down yet. Instead: a term earns a split when it
        is common in failures here and rarer in successes here. The size of the
        gap is the ranking, so nothing needs a threshold chosen for it.
        """
        if not self.failure_terms or self.failure_count <= 0:
            return []
        failures = float(self.failure_count)
        successes = float(self.success_count)
        scored: list[tuple[str, float]] = []
        for term, seen in self.failure_terms.items():
            in_failure = float(seen) / failures
            in_success = (float(self.success_terms.get(term, 0)) / successes) if successes else 0.0
            gap = in_failure - in_success
            # Intention: a term present in most failures and less present in
            # successes. Both halves are rates, so the comparison holds whether
            # this edge has run four times or four hundred.
            if in_failure > 0.5 and gap > 0.0:
                scored.append((term, gap))
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored

    # -- writing -------------------------------------------------------------

    def note(self, passed: bool, text: str = "", max_pitfalls: int = 5) -> None:
        """Record one outcome on this transition, with the words it came with.

        Intention: the counters move, the terms of the text join the side that
        happened, and a failure's own words are kept as a readable pitfall so a
        worker is warned in the language the failure actually used. The pitfall
        list is bounded because it is read aloud into a context slice; the term
        counters are not, because they are already the compressed form.
        """
        if passed:
            self.success_count += 1
        else:
            self.failure_count += 1
        for term in terms_of_text(text):
            side = self.success_terms if passed else self.failure_terms
            side[term] = side.get(term, 0) + 1
        if not passed and text and text.strip():
            cleaned = text.strip()
            if cleaned not in self.pitfalls:
                self.pitfalls.append(cleaned)
                while len(self.pitfalls) > max(1, int(max_pitfalls)):
                    self.pitfalls.pop(0)

    # -- carrying ------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Convert this transition to plain data."""
        return {
            "source": self.source,
            "relation": self.relation,
            "target": self.target,
            "condition": self.condition,
            "guidance": self.guidance,
            "pitfalls": list(self.pitfalls),
            "success_count": int(self.success_count),
            "failure_count": int(self.failure_count),
            "success_terms": dict(self.success_terms),
            "failure_terms": dict(self.failure_terms),
            "provisional": bool(self.provisional),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProceduralEdge":
        """Rebuild a transition from plain data."""
        return cls(
            source=str(data.get("source") or ""),
            relation=str(data.get("relation") or "leads_to"),
            target=str(data.get("target") or ""),
            condition=str(data.get("condition") or ""),
            guidance=str(data.get("guidance") or ""),
            pitfalls=list(data.get("pitfalls") or []),
            success_count=int(data.get("success_count", 0)),
            failure_count=int(data.get("failure_count", 0)),
            success_terms={str(k): int(v) for k, v in (data.get("success_terms") or {}).items()},
            failure_terms={str(k): int(v) for k, v in (data.get("failure_terms") or {}).items()},
            provisional=bool(data.get("provisional", False)),
        )
