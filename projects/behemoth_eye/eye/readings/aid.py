# WARP2/projects/behemoth_eye/eye/readings/aid.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/aid.py
#  Used by   : eye/picture_head/head_readings.py, readings/tests/
#              test_readings.py.
#  Uses      : pairs/pop_pair.py (PopPair, VECTOR), readings/shelf.py;
#              numpy, torch.
#  Description:
#    How a network takes in the readings it is given: a pair of its own
#    (the Eye's pop pair, values) that reads the readings row and says what
#    to add to the network's own numbers. Born answering nought (adds
#    nothing). Taught each lesson what the network's numbers lacked (the
#    true numbers less its own); before that, measured: for each reading
#    given, whether the answer was nearer with it than without it — that is
#    what "helped" means, for the activation layer (readings/use.py). It is
#    used only once taught AID_FROM lessons and while, on average, the
#    network with it is nearer the truth than without it.
#  User intention (Andrew, 2026-10-28): "anything can use and can be trained
#    to use if helpful". BUILD_LOG 882.
# ============================================================================
"""A network's way into the readings it is given: what to add to its own numbers, used only while it helps."""
from __future__ import annotations

import numpy as np
import torch

from .shelf import WIDTH, ReadingSet

# Intention: how many lessons the aid has before it is used at all.
AID_FROM = 32
# Intention: how much nearer (a share) the network must be with the aid, on average, for it to be used.
MARGIN = 0.02
# Intention: how quickly the averages follow new lessons.
FOLLOW = 0.05
# Intention: the lessons it is taught with each time (the newest), and how many rounds.
REPLAY = 64
ROUNDS = 4


class ReadingAid:
    """Intention: for one network's numbers, what the given readings add to them."""

    def __init__(self, user: str, numbers, device: str = "", kept: dict | None = None) -> None:
        """Intention: born answering nought, or back as kept."""
        from ...pairs.fronts import VECTOR
        from ...pairs.pop_pair import PopPair
        kept = kept or {}
        self.user, self.numbers, self.device = str(user), tuple(str(n) for n in numbers), str(device)
        if kept.get("pair") is not None and tuple(kept.get("numbers", ())) == self.numbers:
            self.pair = PopPair.restore(kept["pair"], device)
        else:
            # Intention: a pair answers at least two values; a network of one number has a spare one that stays nought.
            outputs = list(self.numbers) + (["(spare)"] if len(self.numbers) < 2 else [])
            self.pair = PopPair(f"readings aid:{self.user}", outputs, VECTOR, device, width=WIDTH)
            for net in (self.pair.normal, self.pair.inverse):
                with torch.no_grad():
                    net.model.classifier.weight.zero_()
                    net.model.classifier.bias.zero_()
            kept = {}
        self.lessons = int(kept.get("lessons", 0))
        self.off_without = float(kept.get("off_without", 0.0))
        self.off_with = float(kept.get("off_with", 0.0))
        self.recent: list = []

    def adds(self, row: torch.Tensor) -> np.ndarray:
        """Intention: what to add to the network's numbers for one readings row."""
        with torch.no_grad():
            got = self.pair.read_values(row.reshape(1, -1).to(self.pair.normal.device)).float().cpu().numpy()[0]
        return got[:len(self.numbers)]

    def helps(self) -> bool:
        """Intention: used only once taught enough, and while the network is nearer the truth with it."""
        return self.lessons >= AID_FROM and self.off_with < self.off_without * (1.0 - MARGIN)

    def helped(self, everything: ReadingSet, given, lacking) -> dict:
        """Intention: for each reading given, whether the numbers were nearer the truth with it than without it."""
        lacking = np.asarray(lacking, dtype=np.float64)
        given = sorted(given)
        off = lambda names: float(np.abs(lacking - self.adds(everything.row(names))).mean())  # noqa: E731
        with_all = off(given)
        return {name: with_all < off([n for n in given if n != name]) for name in given}

    def teach(self, row: torch.Tensor, lacking) -> dict:
        """Intention: measured first (with it and without it, kept as averages), then taught what the numbers lacked,
        with its recent lessons."""
        lacking = np.asarray(lacking, dtype=np.float64)
        without, with_it = float(np.abs(lacking).mean()), float(np.abs(lacking - self.adds(row)).mean())
        if self.lessons == 0:
            self.off_without, self.off_with = without, with_it
        else:
            self.off_without += FOLLOW * (without - self.off_without)
            self.off_with += FOLLOW * (with_it - self.off_with)
        wanted = np.zeros(len(self.pair.classes))
        wanted[:len(self.numbers)] = np.clip(lacking, -1.0, 1.0)
        self.recent = (self.recent + [(row.reshape(-1).float(), torch.tensor(wanted, dtype=torch.float32))])[-REPLAY:]
        rows, wanted = torch.stack([r[0] for r in self.recent]), torch.stack([r[1] for r in self.recent])
        for _ in range(ROUNDS):
            self.pair.learn_values(rows, wanted)
        self.lessons += 1
        return {"off_without": round(without, 4), "off_with": round(with_it, 4), "used": self.helps()}

    def kept(self) -> dict:
        """Intention: plain data to keep."""
        return {"numbers": list(self.numbers), "pair": self.pair.kept(), "lessons": self.lessons,
                "off_without": self.off_without, "off_with": self.off_with}
