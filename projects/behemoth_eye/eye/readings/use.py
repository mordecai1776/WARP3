# WARP2/projects/behemoth_eye/eye/readings/use.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/use.py
#  Used by   : eye/picture_head/head_readings.py, readings/tests/
#              test_readings.py.
#  Uses      : eye/activation.py (ActivationLayer, REST — the layer the
#              Eye's concept pairs and action pairs are activated by),
#              pairs/pop_pair.py; torch.
#  Description:
#    Which shared readings each network is given. For each network that
#    uses readings (its "user" name), one activation layer of the Eye's own
#    kind, over the readings' names (and rest, "give none"): it reads the
#    state of the picture and activates the readings to give. It is taught
#    from whether each reading helped that network (measured by the network
#    itself, readings/aid.py): a reading that helped is what that state
#    should activate; when none helped, rest. Untaught, it gives nothing.
#    So each reading is tried now and then (one each lesson, in turn), and
#    only kept on where it helps.
#  User intention (Andrew, 2026-10-28): "anything can use and can be trained
#    to use if helpful through an activation system". BUILD_LOG 882.
# ============================================================================
"""Which readings each network is given: an activation layer per network, taught by what helped it."""
from __future__ import annotations

import torch

from ..activation import REST, ActivationLayer

# Intention: the most times one lesson is taught again while the layer still gives the wrong readings (as the head's
# activation layer is taught, errors/error_activation.py SETTLE_MOST); it stops sooner once right.
SETTLE_MOST = 8


class ReadingsUse:
    """Intention: for each network, the activation layer that chooses its readings, and how often each helped."""

    def __init__(self, device: str = "", kept: dict | None = None) -> None:
        """Intention: back as kept (each layer's pair, the turn of the next reading to try, and the tallies)."""
        from ...pairs.pop_pair import PopPair
        kept = kept or {}
        self.device = str(device)
        self.layers: dict = {}
        self.turns = {str(k): int(v) for k, v in dict(kept.get("turns", {})).items()}
        self.tally = {str(u): {str(r): [int(a), int(b)] for r, (a, b) in dict(t).items()}
                      for u, t in dict(kept.get("tally", {})).items()}
        for user, one in dict(kept.get("layers", {})).items():
            layer = ActivationLayer(f"readings:{user}", int(one["width"]), self.device)
            if one.get("pair") is not None:
                layer.pair = PopPair.restore(one["pair"], self.device)
            self.layers[str(user)] = layer

    def layer(self, user: str, width: int, names) -> ActivationLayer:
        """Intention: the user's layer (made the first time, at the width of the state it reads), every reading joined."""
        user = str(user)
        if user not in self.layers or self.layers[user].width != int(width):
            self.layers[user] = ActivationLayer(f"readings:{user}", int(width), self.device)
        layer = self.layers[user]
        for name in names:
            if layer.pair is None or name not in layer.pair.classes:
                layer.join(name)
        return layer

    def taught(self, user: str) -> bool:
        """Intention: whether the user's layer has had any lesson (until then it gives nothing)."""
        layer = self.layers.get(str(user))
        return layer is not None and layer.pair is not None and int(layer.pair.normal.batches) > 0

    def given(self, user: str, state: torch.Tensor, names) -> list:
        """Intention: the readings the layer gives the user for this state, of those there are."""
        if not self.taught(user):
            return []
        layer = self.layer(user, state.numel(), names)
        return sorted(n for n in layer.activated(state.reshape(1, -1), set()) if n in set(names))

    def to_try(self, user: str, state: torch.Tensor, names) -> list:
        """Intention: what is given, and one more reading in turn, so every reading is measured now and then."""
        names = sorted(names)
        out = set(self.given(user, state, names))
        if names:
            turn = self.turns.get(str(user), 0)
            out.add(names[turn % len(names)])
            self.turns[str(user)] = turn + 1
        return sorted(out)

    def teach(self, user: str, state: torch.Tensor, names, helped: dict) -> dict:
        """Intention: the layer taught that this state should activate each reading that helped — rest when none did,
        so a reading that stopped helping is given less — again while it still gives otherwise (at most SETTLE_MOST)."""
        layer = self.layer(user, state.numel(), names)
        wanted = sorted(n for n, yes in helped.items() if yes) or [REST]
        right = {n for n in wanted if n != REST}
        rounds = 0
        while rounds < SETTLE_MOST:
            layer.learn(state.reshape(1, -1).repeat(len(wanted), 1), wanted)
            rounds += 1
            now = set(layer.activated(state.reshape(1, -1), set())) & set(helped)
            if right <= now and not (now - right):
                break
        one = self.tally.setdefault(str(user), {})
        for name, yes in helped.items():
            got = one.setdefault(name, [0, 0])
            got[0] += int(bool(yes))
            got[1] += 1
        return {"tried": sorted(helped), "helped": sorted(right), "rounds": rounds}

    def kept(self) -> dict:
        """Intention: plain data to keep."""
        return {"turns": dict(self.turns), "tally": {u: {r: list(v) for r, v in t.items()} for u, t in self.tally.items()},
                "layers": {u: {"width": l.width, "pair": l.pair.kept() if l.pair is not None else None}
                           for u, l in self.layers.items()}}
