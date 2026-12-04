# WARP3/warp2/work/phases.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/phases.py
#  Used by   : warp2/work/loop.py (Loop.run, the card lane, run continuously).
#  Uses      : warp2/make/{ledger,trust}.py, warp2/util.py; stdlib hashlib, json.
#  Description:
#    The warp's action cycle, one phase a pass, in order:
#      queued work → random research → wiring the KG → general training →
#      self-improvement
#    and again. What a person asked for is looked at on every pass, before
#    any phase. How much of the machine a phase gets is tempered by how well
#    things are going: the work is never passed over; TRAINING IS NEVER PASSED
#    OVER AND TAKES EVERY OTHER TURN (CYCLE, BUILD_LOG 2596 - the Eye's
#    training is what the program is for); research, wiring
#    and self-improvement by their own trust. Trust never reaches 1, so no
#    phase is passed over every time. Each choice is written down, one line
#    a pass, in state/work/phase_choices.jsonl: every phase looked at, its
#    chance of being passed over, the draw, and whether it was (BUILD_LOG
#    2176; Grok-705 via Muse-2158: a pause of training must be told apart
#    from a silent skip).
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
import time
from pathlib import Path

from warp2.make import trust

WORK, RESEARCH, WIRING, TRAINING, IMPROVE = "work", "research", "wiring", "training", "improve"

# Intention: the phases, in Andrew's order; what was asked for comes before all
# of them. Wiring the knowledge graph follows the research that fills it
# (Andrew, 2026-09-24: "we need to add a stage that just works on wiring the kg").
ORDER = (WORK, RESEARCH, WIRING, TRAINING, IMPROVE)

# Intention (BUILD_LOG 2596; Andrew, 2026-12-03 20:39: "The point of the entire program is to train and use the eye
# that model should take priority"): THE ORDER THE PHASES ARE TAKEN IN. Training - the round that opens with the
# Eye's lessons (warp2/work/side/turns.py FOCUS_FIRST) - comes first and again between every other phase, so it
# has every other turn of the machine instead of one in five, and it is never passed over (`_chance`). Seen that
# evening: after a restart the runner spent 30 to 50 minutes on the other phases before the Eye was taught
# anything, and a pass held one training turn.
CYCLE = (TRAINING, WORK, TRAINING, RESEARCH, TRAINING, WIRING, TRAINING, IMPROVE)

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
            return 0.0   # Intention (BUILD_LOG 2596): training the Eye is what the program is for - never passed over.
        return trust.of(self.ledger, PHASE, phase)

    def _draw(self, phase: str) -> float:
        """Intention: a steady draw for this turn, the same for the same phase and place in the cycle."""
        return int(hashlib.sha256(f"{phase}|{self.at}".encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF

    def _skipped(self, phase: str, training_share: float) -> bool:
        """Intention: a steady draw for this turn, below the phase's chance of being passed over."""
        return self._draw(phase) < self._chance(phase, training_share)

    def next(self, training_share: float = 1.0) -> str:
        """Intention: the next phase in order that is not passed over; the work phase always comes round."""
        looked = []
        for _ in range(len(CYCLE)):
            phase = CYCLE[self.at % len(CYCLE)]
            draw, chance = self._draw(phase), self._chance(phase, training_share)
            looked.append({"at": self.at, "phase": phase, "chance_passed_over": round(chance, 4),
                           "draw": round(draw, 4), "passed_over": draw < chance})
            self.at += 1
            if not draw < chance:
                break
        self._save()
        ChoiceRecord(self.place.parent).add(phase, training_share, looked)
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


class ChoiceRecord:
    """Intention: one line a pass saying which phase ran and why the ones before it were passed over."""

    def __init__(self, folder) -> None:
        """Intention: the record lives beside phases.json, in state/work."""
        self.place = Path(folder) / "phase_choices.jsonl"

    def add(self, chosen: str, training_share: float, looked: list) -> bool:
        """Intention: append the choice; a record that cannot be written never stops the pass (said as False)."""
        try:
            share = round(float(training_share), 4)
        except (TypeError, ValueError):  # fault: ok a share that is not a number is written as None (said, not hidden); the choice is already made
            share = None
        row = {"when": round(time.time(), 3), "chosen": chosen, "training_share": share, "looked": looked}
        try:
            self.place.parent.mkdir(parents=True, exist_ok=True)
            with open(self.place, "a", encoding="utf-8") as out:
                out.write(json.dumps(row) + "\n")
            return True
        except OSError:  # fault: ok the record is a witness, not the work; a failed write is said as False and the pass goes on
            return False
