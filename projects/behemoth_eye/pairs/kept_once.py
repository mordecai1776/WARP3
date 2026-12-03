# WARP3/projects/behemoth_eye/pairs/kept_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/kept_once.py
#  Used by   : pairs/pop_pair.py (a pair's set-aside inputs, when it is
#              brought back), pairs/pop_net.py (a network's held-back
#              examples, when it is brought back), warp2/work/side/eye.py
#              (the counts, in the Eye's watch line each turn);
#              pairs/tests/.
#  Uses      : torch; (stdlib) hashlib, threading, weakref.
#  Description:
#    IN MEMORY AS IN THE BOOK: EACH DISTINCT TENSOR ONCE. The tensor book
#    keeps a tensor once however many kept things point at it. Read back,
#    each kept thing used to get its own copy: measured 2026-11-13 on all
#    2,591 kept pairs and Eye files, 3.00 GB of tensors pointed at for
#    1.27 GB of distinct ones (state/control/commands/out/ms_1045.txt).
#    `KEPT.same(tensor)` hands back the one tensor this process already holds
#    with those values (the same kind, shape and bytes - told by a tag made
#    as the book makes its tags), or keeps this one as that one. Held only as
#    long as something uses it: when the last user lets go, it is gone.
#    ONLY FOR WHAT IS NEVER CHANGED IN PLACE. A tensor handed to two holders
#    is one tensor; changing it for one changes it for both. It is used for
#    examples that are only kept and read - the set-aside inputs and the
#    held-back examples (1,269 MB pointed at, 515 MB distinct). Weights and
#    the optimizer's own numbers are changed as a pair learns and are never
#    handed through here. A tensor on a card, or one that learns, is handed
#    back as it is.
#    Not done yet (measured, same file): the Eye's own held pieces and
#    pictures are kept as arrays (155 + 1,104 MB pointed at, 22 + 532 MB
#    distinct); whether anything changes those in place has not been read.
#  User intention (Andrew, 2026-11-13 10:06): "it should have been part of
#    something greater that allowed the models to be used in a dehydrated
#    form ... build something for that just to have something in place and
#    then we will alter or refine from there." BUILD_LOG 1600c.
# ============================================================================
"""Each distinct example tensor in memory once, for what is only kept and read."""
from __future__ import annotations

import hashlib
import threading
import weakref

import torch


def tag_of(tensor: torch.Tensor) -> bytes:
    """Intention: a tensor's tag - its kind, shape and values, and nothing else (as the tensor book tags)."""
    head = f"{tensor.dtype}|{','.join(map(str, tensor.shape))}|".encode()
    values = tensor.detach().contiguous().reshape(-1).view(torch.uint8).numpy()
    return hashlib.blake2b(head + values.tobytes(), digest_size=16).digest()


class KeptOnce:
    """Intention: the one tensor this process holds for each distinct set of values, while anything uses it."""

    def __init__(self) -> None:
        """Intention: nothing held yet."""
        self.held = weakref.WeakValueDictionary()
        self.one_at_a_time = threading.Lock()
        self.asked = 0
        self.again = 0
        self.bytes_again = 0

    def same(self, tensor):
        """Intention: the tensor already held with these values, or this one kept as that one. Anything that is not
        a plain tensor in ordinary memory that does not learn is handed back as it is."""
        if not torch.is_tensor(tensor) or tensor.device.type != "cpu" or tensor.requires_grad \
                or tensor.layout != torch.strided or isinstance(tensor, torch.nn.Parameter):
            return tensor
        tag = tag_of(tensor)
        with self.one_at_a_time:
            self.asked += 1
            found = self.held.get(tag)
            if found is None:
                self.held[tag] = tensor
                return tensor
            if found is not tensor:
                self.again += 1
                self.bytes_again += int(tensor.numel()) * int(tensor.element_size())
            return found

    def said(self) -> dict:
        """Intention: the counts as plain numbers - asked, handed the one already held, and what that did not hold twice."""
        return {"asked": self.asked, "again": self.again, "megabytes_not_held_twice": round(self.bytes_again / 2**20, 3)}


KEPT = KeptOnce()


def aside(item):
    """Intention: one set-aside reading with its input as the one tensor held for it; anything else as it is."""
    if isinstance(item, dict) and torch.is_tensor(item.get("input")):
        return {**item, "input": KEPT.same(item["input"])}
    return item
