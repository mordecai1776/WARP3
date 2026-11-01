# WARP2/warp2/work/phases.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/phases.py
#  Used by   : warp2/work/loop.py (Loop.run, the card lane, run continuously).
#  Uses      : warp2/make/{ledger,trust}.py, warp2/util.py; stdlib hashlib, json.
#  Description:
#    The warp's action cycle, one phase a pass, in order:
#      queued work → random research → wiring the KG → general training →
#      self-improvement
#    and again. What a person asked for is looked at on every pass, before
#    any phase. How much of the machine a phase gets is tempered by how well
#    things are going: the work is never passed over; training is passed over
#    as the work gets right (one less training's share); research, wiring
#    and self-improvement by their own trust. Trust never reaches 1, so no
#    phase is passed over every time.
#  User intention (Andrew, 2026-09-24): "The action cycle should be check chat
#    needed things do them, check what work is in que (done by the system that
#    decides what is next) do task like described, then do random research
#    with it handled like in action task, then do general training of
#    projects and datasets it can find and anything else, then check for any
#    ways to self improve and make a project for them which should look like
#    a action task, then repeat."
# ============================================================================
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from warp2.make import trust

WORK, RESEARCH, WIRING, TRAINING, IMPROVE = "work", "research", "wiring", "training", "improve"

# Intention: the phases, in Andrew's order; what was asked for comes before all
# of them. Wiring the knowledge graph follows the research that fills it
# (Andrew, 2026-09-24: "we need to add a stage that just works on wiring the kg").
ORDER = (WORK, RESEARCH, WIRING, TRAINING, IMPROVE)

# Intention: the ledger kind a phase's record is kept under.
PHASE = "phase"


class Phases:
    """Which phase this pass is, and how each has been going."""

    def __init__(self, state_dir) -> None:
        """Intention: where the cycle is, kept so a restart carries on in order."""
        from warp2.make.ledger import make_ledger
        self.place = Path(state_dir) / "work" / "phases.json"
        self.ledger = make_ledger(state_dir)
        try:
            self.at = int(json.loads(self.place.read_text(encoding="utf-8"))["at"])
        except (OSError, ValueError, KeyError, TypeError):
            self.at = 0

    def _chance(self, phase: str, training_share: float) -> float:
        """How likely this phase is to be passed over this turn.

        Intention: THE WORK IS NEVER PASSED OVER. Training is passed over as
        the machine gets its work right — the chance is one less training's
        share, which is one less what the door accepts (warp2/train/
        competence.py: "a lot at first and then go down as it makes less
        mistakes"). Research, wiring and self-improvement are passed over by
        their own trust: a phase that keeps ending well needs fewer turns.
        """
        if phase == WORK:
            return 0.0
        if phase == TRAINING:
            return max(0.0, min(1.0, 1.0 - float(training_share)))
        return trust.of(self.ledger, PHASE, phase)

    def _skipped(self, phase: str, training_share: float) -> bool:
        """Intention: a steady draw for this turn, below the phase's chance of being passed over."""
        draw = int(hashlib.sha256(f"{phase}|{self.at}".encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
        return draw < self._chance(phase, training_share)

    def next(self, training_share: float = 1.0) -> str:
        """Intention: the next phase in order that is not passed over; the work phase always comes round."""
        for _ in range(len(ORDER)):
            phase = ORDER[self.at % len(ORDER)]
            self.at += 1
            if not self._skipped(phase, training_share):
                break
        self._save()
        return phase

    def went(self, phase: str, moved: bool) -> None:
        """Intention: how a phase's turn went — moved something, or not."""
        self.ledger.add(PHASE, phase, "*", 1.0 if moved else 0.0)
        self.ledger.save()

    def _save(self) -> None:
        """Intention: the place in the cycle, written whole."""
        from warp2.util import atomic_write_bytes
        self.place.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.place, json.dumps({"at": self.at}).encode("utf-8"))
