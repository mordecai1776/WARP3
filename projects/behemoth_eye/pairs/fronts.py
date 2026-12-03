# WARP3/projects/behemoth_eye/pairs/fronts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/fronts.py
#  Used by   : pairs/pop_net.py; the Eye (warp_eye.py, space_pair.py, and
#              every pair that reads named numbers).
#  Uses      : torch; (stdlib) hashlib.
#  Description:
#    How a task's input reaches a pop network. Pictures go through the pop
#    network's own tested picture front. Anything else — numbers with names —
#    is turned into a fixed-length vector and goes through a small vector
#    front whose output has the same width the pop network expects.
#  User intention (Andrew, 2026-09-19):
#    One kind of network for every task. A task that is not a picture still
#    gets the pop network; only the front that feeds it differs.
# ============================================================================
"""Fronts: what turns a task's input into the pop network's features."""
from __future__ import annotations

import hashlib

import torch
from torch import nn

# Intention: the kinds of input a task can have.
IMAGE, VECTOR = "image", "vector"

# Intention: how many places named numbers are hashed into. Fixed, so a new
# name never changes the network's shape; a name always lands in one place.
VECTOR_WIDTH = 256

# Intention: the picture size the pop network was tested at.
IMAGE_SIDE = 32


def named_vector(features: dict, width: int = VECTOR_WIDTH, device: str | torch.device = "") -> torch.Tensor:
    """A fixed-length vector from named numbers.

    Intention: the same name always goes to the same place with the same
    sign (from blake2b, no randomness), so the vector means the same thing on
    every machine and after every restart.
    """
    dev = torch.device(device) if device else None
    out = torch.zeros(int(width), device=dev)
    for name, value in (features or {}).items():
        digest = hashlib.blake2b(str(name).encode("utf-8"), digest_size=8).digest()
        place = int.from_bytes(digest[:4], "little") % int(width)
        sign = 1.0 if digest[4] & 1 else -1.0
        out[place] += sign * float(value)
    return out


def image_tensor(path, side: int = IMAGE_SIDE) -> torch.Tensor:
    """A picture file as a 3 x side x side tensor in 0..1.

    Intention: every picture is brought to the size the pop network was
    tested at, keeping all of it (no crop), so what it learns is the picture.
    """
    import numpy as np
    from PIL import Image
    with _open_picture(path) as picture:
        rgb = picture.convert("RGB").resize((int(side), int(side)), Image.BILINEAR)
        data = np.asarray(rgb, dtype="float32") / 255.0
    return torch.from_numpy(data).permute(2, 0, 1).contiguous()


class ThroughFront(nn.Module):
    """The input as it is, flattened — no weights, nothing fixed between the input and the nodes.

    Intention (Andrew, Intent 10: no bare nn.Linear in front of a
    sub-network; 2026-10-25: "it should not have any of those set blocks";
    BUILD_LOG 654): the pop network's own nodes read the input directly, so a
    one-node network is one node's weights. Replaces VectorFront (two fixed
    256->224->224 layers in every network, about 115,000 weights each).
    """

    def __init__(self, in_width: int) -> None:
        """Intention: `output_dim` is what the pop network reads to size itself — the input's own width."""
        super().__init__()
        self.output_dim = int(in_width)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: flatten, nothing else."""
        return torch.flatten(inputs, 1)


class VectorFront(nn.Module):
    """Two layers from a named-number vector to the pop network's feature width.

    Intention: the pop network reads `features(inputs)` and then grows its
    graph from those features. This front is the only part that differs for
    a task that is not a picture.
    """

    def __init__(self, in_width: int, out_width: int) -> None:
        """Intention: `output_dim` is what the pop network reads to size itself."""
        super().__init__()
        self.output_dim = int(out_width)
        self.body = nn.Sequential(
            nn.Linear(int(in_width), int(out_width)), nn.ReLU(),
            nn.Linear(int(out_width), int(out_width)), nn.ReLU())

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: flatten, then the two layers."""
        return self.body(torch.flatten(inputs, 1))


def flat_features(thing, prefix: str = "", out: dict | None = None, depth: int = 0) -> dict:
    """Named numbers from any record: numbers as themselves, words as present.

    Intention: a training block, a decision's features or a reference row is
    a nest of dicts, lists, words and numbers. Each number keeps its name;
    each word becomes "name=word" at 1.0; nesting becomes a dotted name. That
    is all `named_vector` needs, and nothing about the record is guessed.
    """
    out = {} if out is None else out
    if depth > 6:
        return out
    if isinstance(thing, bool):
        out[prefix or "value"] = 1.0 if thing else 0.0
    elif isinstance(thing, (int, float)):
        out[prefix or "value"] = float(thing)
    elif isinstance(thing, str):
        out[f"{prefix}={thing[:80]}"] = 1.0
    elif isinstance(thing, dict):
        for key, value in thing.items():
            flat_features(value, f"{prefix}.{key}" if prefix else str(key), out, depth + 1)
    elif isinstance(thing, (list, tuple)):
        for value in list(thing)[:32]:
            flat_features(value, prefix, out, depth + 1)
    return out


def _open_picture(source):
    """Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1592c): a picture is
    opened from its small form first when the warp is beside this code (warp2/tags/media/pictures.py); the project on
    its own, with no warp beside it, opens the file as before. Looked up at each call, so the order things are loaded
    in cannot leave this reading files for good."""
    try:
        from warp2.tags.media.pictures import open_picture
    except ImportError:  # fault: ok - the project alone, with no warp beside it, opens the file itself
        from PIL import Image
        return Image.open(source)
    return open_picture(source)
