# WARP3/warp2/work/side/gate_candles.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/gate_candles.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/gate/candles.py (GateCandles, plainly), warp2/gate/owed.py
#              (Owed — the rules each project file does not meet yet),
#              warp2/work/side/step.py, warp2/work/side/shared.py (tell).
#  Description:
#    Weighs the gate against its standard candles — proven-good code and the
#    fixed models' answers — once for each version of the gate's code, and
#    tells Andrew what it found. Every other turn it has nothing to do.
#  User intention (Andrew, 2026-09-23): the gate must sit at "the sweet spot
#    where it kicks out the bad and lets in the good", measured against "the
#    models that do not change ... like a standard candle", so the system
#    does not "train to one extreme or another".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class GateCandlesStep(Step):
    """One measurement of the gate per gate version; nothing between."""

    verb = "weigh_the_gate"
    target = "gate:candles"
    produced = ("state:gate",)

    def body(self) -> dict:
        """Intention: the gate is governed, so a finding is TOLD to Andrew, never acted on here."""
        from warp2.gate.candles import GateCandles, plainly
        candles = GateCandles(self.shared.root, self.shared.state)
        report = candles.measure_once()
        if not report.pop("fresh", False):
            return {"did": "nothing", "why": "this gate was already weighed", "gate": report.get("gate")}
        # Intention: A NEW GATE IS NEW RULES, AND A NEW RULE IS NEW DEBT for
        # every file made before it (Andrew, 2026-09-23: grandfathered, with
        # "a system to update things like that"). The sweep states each debt
        # once; warp2/work/sources.py makes each one an update.
        owed = {}
        store = getattr(self.shared.loop, "store", None)
        if store is not None:
            from warp2.gate.owed import Owed
            owed = Owed(self.shared.root, store).sweep()
        self.shared.tell(plainly(report) + (f" Files owing a rule: {owed['owed']} "
                                            f"({owed['stated']} new, {owed['ended']} paid)." if owed else ""))
        return {"did": "weighed", "owed": owed, "gate": report["gate"], "good": report["good"],
                "good_refused": report["good_refused"], "crowd": report["crowd"],
                "through_door": report.get("crowd_through_door"), "swing": report["swing"],
                "too_tight": report["too_tight"]}
