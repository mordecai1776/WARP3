# WARP3/projects/behemoth_eye/eye/node_counts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/node_counts.py
#  Used by   : eye/concept_cycle.py (_in_flight_capture_hook: the node counts
#              written with a captured generation).
#  Uses      : nothing outside the standard library (reads the concept pairs
#              it is given).
#  Description:
#    How many nodes each concept pair has on each side, read from the pairs
#    already in memory — a pair not loaded, or one whose mask cannot be read,
#    is said to be unknown rather than loaded to count it. The count is of the
#    pair as it is now, not a claim about how it was born.
#  User intention (Andrew, 2026-10-24, muse-503): everything is kept — a
#    capture says what the pairs were at that moment. (Header added
#    BUILD_LOG 936; the file came from Antigravity 560 without one.)
# ============================================================================
"""Read resident concept node masks without loading deferred neural pairs."""
from __future__ import annotations


def resident_node_counts(concepts) -> dict:
    """Intention: every concept's per-side node count, with a plain status (measured / partial / not_resident) so a
    missing or unreadable pair is named unknown instead of being loaded to count it."""
    rows = {}
    for name, concept in getattr(concepts, "pairs", {}).items():
        row = {"normal_active_nodes": None, "inverse_active_nodes": None,
               "normal_born_nodes": None, "inverse_born_nodes": None,
               "scope": "resident_current_mask", "complete": False}
        try:
            # ConceptPair.pair is a lazy-loading property; peek_pair never loads.
            peek = getattr(concept, "peek_pair", None)
            pair = peek() if callable(peek) else vars(concept).get("pair", concept)
        except Exception as exc:
            row["error"] = f"resident pair lookup: {type(exc).__name__}"
            row["status"] = "unknown"
            rows[str(name)] = row
            continue
        if pair is None:
            row["status"] = "not_resident"
        else:
            errors = {}
            for side in ("normal", "inverse"):
                try:
                    net = getattr(pair, side)
                    model = getattr(net, "model", None)
                    mask = getattr(model, "active_mask", None)
                    if mask is None:
                        errors[side] = "mask_unavailable"
                    else:
                        row[f"{side}_active_nodes"] = int((mask > 0.5).sum().item())
                    # Intention (2026-10-25, BUILD_LOG 586): the side's own
                    # birth receipt (pairs/pop_net.py), kept apart from the
                    # current mask; a missing receipt stays None (unknown).
                    birth = getattr(net, "birth", None)
                    if isinstance(birth, dict) and birth.get("active_nodes") is not None:
                        row[f"{side}_born_nodes"] = int(birth["active_nodes"])
                except Exception as exc:
                    errors[side] = type(exc).__name__
            if errors:
                row["errors"] = errors
            row["complete"] = all(row[f"{side}_active_nodes"] is not None
                                  for side in ("normal", "inverse"))
            row["status"] = "measured" if row["complete"] else "partial"
        rows[str(name)] = row
    return rows
