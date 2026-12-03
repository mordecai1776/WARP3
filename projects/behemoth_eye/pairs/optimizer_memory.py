# WARP3/projects/behemoth_eye/pairs/optimizer_memory.py
#
# Pathway   : projects/behemoth_eye/pairs/optimizer_memory.py
# Used by   : pairs/rest.py when a network rests.
# Uses      : torch optimizer hooks; stdlib io, zlib.
# Description: Idle optimizer history is kept losslessly packed, and restored for a step or checkpoint.
# User intention: Andrew, 2026-11-19: all stored parts remain remembered.
"""An optimizer's exact history kept compact between training turns."""
from __future__ import annotations

import io
import zlib

import torch


class OptimizerMemory:
    """Intention: preserve every moment, counter and parameter group while its dense working copy rests."""

    def __init__(self, optimizer) -> None:
        """Intention: hooks keep normal step, save and load callers using the same complete history."""
        self.packed = None
        self.restoring = False
        # Intention (BUILD_LOG 2167): the dense size at which packing last did not help, so it is not tried again for nothing.
        self.no_gain_at = None
        optimizer.register_step_pre_hook(self._before_step)
        optimizer.register_state_dict_post_hook(self._for_save)
        optimizer.register_load_state_dict_post_hook(self._after_load)

    def _read(self):
        """Intention: our own exact checkpoint, reconstructed only when requested."""
        return torch.load(io.BytesIO(zlib.decompress(self.packed)), weights_only=False, map_location='cpu')

    def _before_step(self, optimizer, args, kwargs) -> None:
        """Intention: a real optimizer update resumes its moments rather than starting again."""
        if self.packed is not None:
            saved = self._read()
            # Learning-rate changes made while resting belong to this next step.
            saved['param_groups'] = optimizer.state_dict()['param_groups']
            self.restoring = True
            try:
                optimizer.load_state_dict(saved)
            finally:
                self.restoring = False
            self.packed = None

    def _for_save(self, optimizer, state):
        """Intention: checkpoints contain the remembered history even while dense state is absent."""
        if self.packed is None:
            return state
        saved = self._read()
        saved['param_groups'] = state['param_groups']
        return saved

    def _after_load(self, optimizer) -> None:
        """Intention: explicitly loading another checkpoint replaces the old compact history."""
        if not self.restoring:
            self.packed = None

    def keep(self, optimizer) -> int:
        """Intention: pack completely before releasing dense tensors; return actual retained bytes.

        Intention (BUILD_LOG 2167): a small optimizer whose packed form would be
        bigger than its dense state keeps its dense state as it is - still whole,
        and resting never makes memory grow.
        """
        if self.packed is None:
            dense = _dense_bytes(optimizer)
            if dense == self.no_gain_at:
                return dense
            out = io.BytesIO()
            torch.save(optimizer.state_dict(), out)
            packed = zlib.compress(out.getvalue())
            if len(packed) >= dense:
                self.no_gain_at = dense
                return dense
            self.packed = packed
            optimizer.state.clear()
        return len(self.packed)


def _dense_bytes(optimizer) -> int:
    """Intention (BUILD_LOG 2167): memory the optimizer's working state holds now."""
    return sum(int(v.numel()) * int(v.element_size()) for state in optimizer.state.values()
               for v in state.values() if torch.is_tensor(v))


def keep_optimizer(optimizer) -> int:
    """Intention: one compact keeper per optimizer, including those created before this code was loaded."""
    memory = getattr(optimizer, '_remembered_optimizer', None)
    if memory is None:
        memory = OptimizerMemory(optimizer)
        optimizer._remembered_optimizer = memory
    return memory.keep(optimizer)
