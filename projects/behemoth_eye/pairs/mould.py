# WARP3/projects/behemoth_eye/pairs/mould.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/mould.py
#  Used by   : pairs/pop_net.py (PopNet.restore),
#              pairs/tests/test_a_saved_network_comes_back_without_being_built_from_nothing.py.
#  Uses      : torch; (stdlib) copy, json.
#  Description:
#    A SAVED NETWORK IS NOT BUILT FROM NOTHING TO BE WRITTEN OVER. Bringing a
#    network back used to build a whole fresh one - every layer filled with
#    its starting random weights - and then write the saved weights over all
#    of them. Measured 2026-11-09: 6.3 ms to bring back a concept network, of
#    which 4.8 ms was building; a copy of one already built takes 0.8 ms.
#    The mould keeps the last network built for each kind of input. A saved
#    network of the same settings whose saved tensors fill EVERY tensor of
#    the mould, at the same shape, is cast from a copy of it; the saved
#    weights then go in as before, so what comes back is the same, number for
#    number. Anything else - other settings, a saved file missing a tensor or
#    holding one of another shape - is built from nothing as before, and
#    becomes the mould. The network itself is not changed.
#  User intention (Andrew, 2026-11-09 23:15): "fix the popup network to[o]" -
#    on the measured waste when a saved pair is loaded. (BUILD_LOG 1498.)
#    2026-11-11 20:24, on skipping the unused random fill: "lets go with you
#    recommendation". BUILD_LOG 1546: the seed is left out of what two
#    networks must share, so the mould is used at all.
# ============================================================================
"""The last network built for each kind of input, copied for a saved network that fills all of it."""
from __future__ import annotations

import json
from copy import deepcopy


def signature(kept: dict) -> str:
    """Intention: what a network is built from - its kind, classes, width and settings - as one comparable line."""
    config = kept.get("config")
    if isinstance(config, dict):
        # Intention (BUILD_LOG 1546): the seed only chooses the starting random weights, and a cast network has every
        # one of its tensors written over by the saved ones - so two networks that differ only by seed share a mould.
        # With the seed counted, every network had its own signature (its seed comes from its name) and none was
        # ever cast: measured 2026-11-12, 40 of 40 built from nothing.
        config = {key: value for key, value in config.items() if key != "seed"}
    return json.dumps([kept.get("kind"), int(kept.get("classes", 0)), int(kept.get("width", 0)), config],
                      sort_keys=True, default=str)


def tensors_of(model) -> dict:
    """Intention: every tensor a built network holds - what learns and what is only kept - by name."""
    return {**dict(model.named_parameters()), **dict(model.named_buffers())}


class Mould:
    """One built network for each kind of input, and whether a saved network can be cast from it."""

    def __init__(self) -> None:
        """Intention: nothing built yet; `cast_count` and `built_count` say how often each way was taken."""
        self.kept: dict = {}
        self.cast_count = 0
        self.built_count = 0

    def cast(self, kept: dict):
        """Intention: a copy of the mould for this saved network, or None when it must be built from nothing -
        other settings than the mould's, or a saved tensor missing or of another shape."""
        held = self.kept.get(str(kept.get("kind")))
        saved = (kept.get("growth") or {}).get("state_dict") or {}
        if held is None or held[0] != signature(kept):
            return None
        for name, tensor in tensors_of(held[1]).items():
            if name not in saved or tuple(saved[name].shape) != tuple(tensor.shape):
                return None
        self.cast_count += 1
        return deepcopy(held[1])

    def keep(self, kept: dict, model) -> None:
        """Intention: this network, just built from nothing, is the mould for its kind now (a copy, off the card)."""
        self.built_count += 1
        self.kept[str(kept.get("kind"))] = (signature(kept), deepcopy(model).cpu())


MOULD = Mould()
