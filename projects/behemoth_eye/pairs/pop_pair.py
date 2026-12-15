# WARP3/projects/behemoth_eye/pairs/pop_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/pop_pair.py
#  Used by   : eye/concepts.py, eye/actions.py, eye/space_pair.py, eye/painter.py,
#              eye/activation.py (the Eye's pairs).
#  Uses      : pairs/pop_net.py, pairs/targets.py, pairs/fronts.py,
#              pairs/kept_once.py (one tensor in memory for each distinct example),
#              pairs/inverse_share.py (how much the reversed negative counts); torch.
#  Description:
#    Two separate pop networks for one task. The normal one is taught what a
#    thing is. The inverse one is taught what it is not. There is no gate
#    between them. The pair's OUTPUT is the normal network plus the inverse
#    network REVERSED, the reversed part counting by a share that is tested
#    and set on every batch as the pair trains (inverse_share.py): the better
#    the reversed negative has done, the more it counts. The inverse
#    network's raw reading is also set aside for later self-training.
#    BUILD_LOG 1600c: a pair brought back from what was kept holds its
#    set-aside inputs as the ONE tensor the process has for each (kept_once.py)
#    - they are only ever kept, and most are the same piece set aside by
#    many pairs.
#  User intention (Andrew, 2026-09-19):
#    "There should be no gate between them they are two separate networks to
#    give a better resolution by having a network trained normally and one
#    it inverse."
#    "The output of the negative is either ignored and used later for training
#    or is reversed with it weighted less for the output in the case of
#    images. The point of the negative side is a later mechanism for self
#    training."
#    Later the same day: "have the negative output the inverse of those nodes
#    weighted to how well the entire set up had done previously" and "have
#    the negative weights self adjusted and weighted on the fly as it goes
#    with the multiple output during training."
# ============================================================================
"""A pair: one pop network trained normally, one trained on the inverse."""
from __future__ import annotations

from collections import deque

import torch

from . import kept_once, targets
from .inverse_share import InverseShare, combine
from .fronts import IMAGE, VECTOR_WIDTH
from .pop_net import PopNet

# Intention: how many of the inverse network's readings are kept for the
# later self-training mechanism. The newest are kept; each is the input and
# what the inverse network said about it.
SET_ASIDE = 256

# Intention: one example in this many is held back from BOTH networks, so each
# is checked on examples neither learned from. Counted, not random.
HOLD_EVERY = 5


class PopPair:
    """Two pop networks for one task, and the class names they answer in."""

    def __init__(self, name: str, classes: list, kind: str = IMAGE, device: str = "",
                 width: int = VECTOR_WIDTH, settings: dict | None = None) -> None:
        """Intention: both networks start from their own name's seed, so they are not copies.

        `settings` (pairs/best_settings.py): settings the lab has proven, set on both networks' configs at birth.

        `width` is how many numbers each vector input has (see PopNet).
        """
        self.name, self.kind = str(name), str(kind)
        self.classes = [str(c) for c in classes]
        if len(set(self.classes)) != len(self.classes) or len(self.classes) < 2:
            raise ValueError("a pair needs at least two different classes")
        self.normal = PopNet(f"{self.name}:normal", len(self.classes), self.kind, device, width=width, settings=settings)
        self.inverse = PopNet(f"{self.name}:inverse", len(self.classes), self.kind, device, width=width, settings=settings)
        self.seen = 0
        self.set_aside: deque = deque(maxlen=SET_ASIDE)
        self.share = InverseShare()
        # Intention (2026-10-01): a frozen pair answers but does not learn —
        # set by Eye.freeze_small, so only the master and the action pairs
        # learn while the connection layer is being learned from.
        self.frozen = False

    @property
    def whole_set(self) -> bool:
        """Intention (BUILD_LOG 1094): whether this pair is taught its whole set in every step (both networks say the same)."""
        return bool(self.normal.whole_set)

    @whole_set.setter
    def whole_set(self, value: bool) -> None:
        """Intention: set by whoever teaches the pair its whole set each step (the say action); both networks then end an epoch when their ability probe has been filled (PopNet._epoch_due)."""
        self.normal.whole_set = bool(value)
        self.inverse.whole_set = bool(value)

    def index(self, label: str) -> int:
        """Intention: a class name to its place; an unknown name is an error, never a guess."""
        return self.classes.index(str(label))

    def hold_rows(self, inputs: torch.Tensor, labels: list) -> None:
        """Intention (2026-11-07): THESE rows are the pair's held-back set now - the same rows every step, never taught -
        so both networks are judged on rows they never learned (the tested project's validation split). What was held
        before is let go: the set is what the caller says it is."""
        where = torch.tensor([self.index(label) for label in labels])
        spread = targets.normal(where, len(self.classes)).float()
        for net in (self.normal, self.inverse):
            net.held_x.clear()
            net.held_t.clear()
        self.normal.hold(inputs, spread)
        self.inverse.hold(inputs, targets.inverse_of(spread))

    def learn(self, inputs: torch.Tensor, labels: list, weights=None, holdable=None,
              rate: float = 1.0) -> dict:
        """Teach both networks the same examples: one what they are, one what they are not.

        Intention: labels are class names; `weights` is how much each counts;
        `holdable` says which may be held back (see `learn_soft`); `rate` is
        how many trains the step stands for (see PopNet.learn).
        """
        if getattr(self, "frozen", False):
            return {"frozen": True}
        where = torch.tensor([self.index(label) for label in labels])
        return self.learn_soft(inputs, targets.normal(where, len(self.classes)), weights, holdable, rate)

    def learn_soft(self, inputs: torch.Tensor, spread: torch.Tensor, weights=None,
                   holdable=None, rate: float = 1.0) -> dict:
        """The same, for targets that are already a spread over the classes.

        Intention: every fifth holdable example is held back from both, by
        count, so each network is checked on examples neither learned from.
        An example a PERSON gave — a picture they confirmed or turned down —
        is passed as not holdable: their word is always learned, never set
        aside to check against.
        """
        if getattr(self, "frozen", False):
            return {"frozen": True}
        spread = spread.float()
        weights = None if weights is None else torch.as_tensor(weights, dtype=torch.float32)
        order = torch.arange(self.seen, self.seen + spread.size(0))
        self.seen += int(spread.size(0))
        held = (order % HOLD_EVERY) == (HOLD_EVERY - 1)
        if holdable is not None:
            held &= torch.as_tensor(holdable, dtype=torch.bool)
        taught = ~held
        flipped = targets.inverse_of(spread)
        if held.any():
            self.normal.hold(inputs[held], spread[held])
            self.inverse.hold(inputs[held], flipped[held])
        said = {}
        if taught.any():
            # Intention: THE AMOUNTS ARE TESTED BEFORE THE PAIR LEARNS THE
            # BATCH, so each is scored on examples neither network has seen.
            said["share"] = self.share.test(self.normal.logits(inputs[taught]),
                                            self.inverse.logits(inputs[taught]), spread[taught])
            some = None if weights is None else weights[taught]
            said["normal"] = self.normal.learn(inputs[taught], spread[taught], some, rate)
            said["inverse"] = self.inverse.learn(inputs[taught], flipped[taught], some, rate)
        return said

    def learn_values(self, inputs: torch.Tensor, values: torch.Tensor, rate: float = 1.0,
                     weights: torch.Tensor | None = None, keep: int = 0, value_shape=None,
                     pixel_weights: torch.Tensor | None = None) -> dict:
        """Teach both networks values in -1..1: the normal one the values, the inverse one their negation.

        Intention: the inverse network is taught the inverse, as always; its
        output reversed then agrees with the normal one, so the pair's answer
        (`read_values`) is both of them together. `weights` and `keep` go to
        both networks (pairs/pop_net.py learn_values); each row's loss comes
        back from the normal network as "each".
        """
        if getattr(self, "frozen", False):
            return {"frozen": True}
        values = values.float().clamp(-1.0, 1.0)
        self.seen += int(values.size(0))
        spatial = {"value_shape": value_shape} if value_shape is not None else {}
        # Intention (BUILD_LOG 666): each value's weight goes to both networks, when given.
        if pixel_weights is not None:
            spatial["pixel_weights"] = pixel_weights
        normal = self.normal.learn_values(inputs.float(), values, rate, weights=weights, keep=keep, **spatial)
        inverse = self.inverse.learn_values(inputs.float(), -values, rate, weights=weights, keep=keep, **spatial)
        each = normal.pop("each", None)
        inverse.pop("each", None)
        said = {"normal": normal, "inverse": inverse}
        if each is not None:
            said["each"] = each
        return said

    def read_values(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: the pair's values, -1..1 — the normal network plus the inverse reversed at the earned share."""
        normal = torch.tanh(self.normal.logits(inputs.float()))
        inverse = torch.tanh(self.inverse.logits(inputs.float()))
        share = float(self.share.share)
        return (normal - share * inverse) / (1.0 + share)

    def read(self, inputs: torch.Tensor, aside: bool = True) -> list:
        """The pair's output, by class name, for each input.

        Intention: the normal network, plus the inverse network reversed at
        the share its record has earned. The inverse network's own reading is
        also set aside with the input for later self-training — unless
        `aside` is False: a read made only to measure the pair (2026-10-04,
        review: the same rows read again every fitted step filled every
        pair's 256 with repeats). Each input is kept as its own copy: a row of
        the batch kept the whole batch alive (measured: one 512-number row
        held 10 KB).
        """
        normal = self.normal.logits(inputs)
        inverse = self.inverse.logits(inputs)
        if aside:
            # Intention (build log 630): the set-aside keeps only the newest
            # SET_ASIDE readings, so only those rows are copied. A cascade
            # cycle reads a million looks at once; copying every row only for
            # the deque to drop all but the last 256 cost a million clones a
            # pair. What is kept is exactly what was kept before.
            said_all = torch.softmax(inverse, dim=1)
            tail = max(0, int(inputs.shape[0]) - SET_ASIDE)
            for x, said in zip(inputs[tail:].detach().cpu(), said_all[tail:]):
                self.set_aside.append({"input": x.clone(), "inverse": [float(v) for v in said]})
        out = torch.softmax(combine(normal, inverse, self.share.share), dim=1)
        return [dict(zip(self.classes, map(float, row))) for row in out]

    def check(self) -> dict:
        """Intention: how each network does on the examples held back from it."""
        return {"normal": self.normal.check(), "inverse": self.inverse.check()}

    def widen(self, classes: list) -> None:
        """Intention: new classes go on the end; the old ones keep their places and weights."""
        added = [str(c) for c in classes if str(c) not in self.classes]
        if not added:
            return
        self.classes.extend(added)
        self.normal.widen(len(self.classes))
        self.inverse.widen(len(self.classes))

    def kept(self) -> dict:
        """Intention: both networks and the class names, so the pair comes back as it is."""
        return {"name": self.name, "kind": self.kind, "classes": list(self.classes),
                "seen": self.seen, "normal": self.normal.kept(), "inverse": self.inverse.kept(),
                "set_aside": list(self.set_aside), "share": self.share.kept()}

    def held(self) -> dict:
        """Intention (BUILD_LOG 2969): both networks' tensors as held now, never copied - what letting the pair go
        can give back - for sizing; kept() stays what is written."""
        return {"normal": self.normal.held(), "inverse": self.inverse.held()}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "PopPair":
        """Intention: built without its networks, then both put back from what was kept."""
        pair = cls.__new__(cls)
        pair.name, pair.kind = str(kept["name"]), str(kept["kind"])
        pair.classes = list(kept["classes"])
        pair.seen = int(kept.get("seen", 0))
        pair.normal = PopNet.restore(kept["normal"], device)
        pair.inverse = PopNet.restore(kept["inverse"], device)
        # Intention (Andrew 2026-11-13 10:06, BUILD_LOG 1600c): IN MEMORY AS IN THE BOOK - each distinct example once.
        # Every pair that read a piece set its own copy of it aside; measured on all 2,591 kept things, the set-aside
        # inputs point at 1,178 MB of tensors of which 493 MB are distinct. A set-aside input is only kept, never
        # changed, so every pair is handed the one tensor this process already holds for it (kept_once.py).
        pair.set_aside = deque((kept_once.aside(item) for item in kept.get("set_aside", [])), maxlen=SET_ASIDE)
        pair.share = InverseShare.restore(kept.get("share"))
        return pair
