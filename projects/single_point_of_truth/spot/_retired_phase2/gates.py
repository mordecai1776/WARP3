# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gates.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/gates.py
#  Used by   : battery.py, gui.py, tests.
#  Uses      : (none — pure logic).
#  Description:
#    THE OBVIOUS STOPS: each concept gets a VALIDATE / NULLIFY / PENDING gate
#    with its evidence number — memorization, batch-escape, triangulation (vs
#    its own random-init baseline), needs-combination, semantic-recovery — so
#    the cross-test yields several clear points of failure by construction.
#  User intention (Andrew 2026-07-20):
#    "Obvious stops that will validate or nullify our concepts at that level."
# ============================================================================
from __future__ import annotations


def _v(status, evidence, note):
    return {"status": status, "evidence": evidence, "note": note}


def evaluate_gates(*, trained_report, baseline_report, acc_vs_k, semantic,
                   t_memorize_any, batch_escaped_zero) -> dict:
    gates = {}
    chance = trained_report.get("chance") or 0.0
    acc = trained_report.get("triangulation_accuracy") or 0.0
    base = baseline_report.get("triangulation_accuracy") or 0.0

    gates["memorization"] = (
        _v("VALIDATED", True, "a detector broke past 0: mem separated from void")
        if t_memorize_any else
        _v("PENDING", False, "still reading ~0 — no detector has left the void"))

    if batch_escaped_zero is None:
        gates["batch_escape"] = _v("PENDING", None, "need >1 batch size to compare")
    else:
        gates["batch_escape"] = (
            _v("VALIDATED", True, "larger batch left the zero-attractor")
            if batch_escaped_zero else
            _v("NULLIFIED", False, "output sat at zero across all batch sizes"))

    lift = round(acc - base, 4)
    if acc <= chance + 1e-9 and base <= chance + 1e-9:
        gates["triangulation"] = _v("PENDING", {"acc": acc, "baseline": base,
                                    "chance": chance}, "both at chance — no signal")
    elif lift >= 0.10:
        gates["triangulation"] = _v("VALIDATED", {"lift_over_baseline": lift},
                                    "trained ensemble beats its random-init baseline")
    elif lift <= 0.0 and acc > chance:
        gates["triangulation"] = _v("NULLIFIED", {"lift_over_baseline": lift},
            "accuracy is random-features, not training — no lift over baseline")
    else:
        gates["triangulation"] = _v("PENDING", {"lift_over_baseline": lift},
                                    "some lift, not decisive")

    if acc_vs_k:
        ks = sorted(int(k) for k in acc_vs_k)
        one, most = acc_vs_k[ks[0]], acc_vs_k[ks[-1]]
        if most <= chance + 0.05:
            # nothing has learned yet — no ensemble signal to judge. NULLIFYING
            # here (as a flat-at-chance curve would) is a FALSE verdict; the
            # concept is only testable once the ensemble beats chance.
            gates["needs_combination"] = _v("PENDING", {"one": one, "max": most},
                "no signal yet — every model still at chance")
        elif most - one >= 0.10 and ks[-1] > 1:
            gates["needs_combination"] = _v("VALIDATED", {"one": one, "max": most},
                "detection improves with more models — combination matters")
        elif one >= most:
            gates["needs_combination"] = _v("NULLIFIED", {"one": one, "max": most},
                "with real signal present, more models did not help — one is as good")
        else:
            gates["needs_combination"] = _v("PENDING", {"one": one, "max": most},
                                            "curve still forming")
    else:
        gates["needs_combination"] = _v("PENDING", None, "no detector-count curve yet")

    rho = semantic.get("correlation")
    if rho is None:
        gates["semantic_recovery"] = _v("PENDING", None, "not enough labels yet")
    elif rho >= 0.5:
        gates["semantic_recovery"] = _v("VALIDATED", {"spearman": rho},
            "signature distances track the taxonomy — meaning recovered")
    elif rho <= 0.1:
        gates["semantic_recovery"] = _v("NULLIFIED", {"spearman": rho},
            "signature geometry unrelated to meaning")
    else:
        gates["semantic_recovery"] = _v("PENDING", {"spearman": rho},
                                        "weak/partial correlation")
    return gates
