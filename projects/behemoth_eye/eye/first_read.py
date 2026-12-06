# WARP3/projects/behemoth_eye/eye/first_read.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/first_read.py
#  Used by   : eye/eye.py (Eye.readings, Eye.first_state),
#              eye/tests/test_a_held_pieces_first_read_is_kept_small.py.
#  Uses      : eye/concept_cycle.py (sides_of, first_looks, lines_of, Side), eye/sides_read_once.py (first_once).
#  Description:
#    WHAT A MEASURE READS OF A PIECE, KEPT SMALL. A growth trial scores every held piece before and after each
#    change (growth/measure.py -> Eye.readings). A reading needs only three things of a piece that never change
#    while the piece is the same: the data side's size and shape, its first looks (the whole of each channel),
#    and the rows those looks see (lines_of). It built the piece's whole sides for them - value ladder and levels
#    of the data AND the metadata. Since BUILD_LOG 2712 the kept sides really fill their room (half the free
#    memory), so every held piece past the room was built again on every score. Measured 2026-12-06 04:47-05:20
#    UTC: learn_the_dehydrated_form took 1,779 s for ONE lesson (Dec 4-5: ~19 s), 13 of 15 stack samples in
#    growth trial -> score -> readings -> sides_once -> _sides_built.
#    Now the first read (a Side with no ladder, the looks, the rows) is made once per piece inside an open
#    SidesOnce and kept in the same room, ahead of whole sides (it is a few KB, they are MB to GB). The numbers
#    are the same: the adapters read the same rows (np.stack copies them, nothing is changed in place).
#    What the trial changes (adapters, pairs, the activation layer) is still read fresh on every score: every
#    held piece is still scored after every change (Muse 3225: the pick reads all concepts, so all are scored).
#    BUILD_LOG 2723.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable". (2026-11-09) "All work on the warp should use a set amount of compute and be built to do so."
# ============================================================================
"""A piece's first read - its data side's size, first looks and their rows - made once and kept small."""
from __future__ import annotations

from dataclasses import replace


class FirstRead:
    """Intention: what Eye.readings needs of one piece that does not depend on the Eye: no ladder, no levels."""

    def __init__(self, data, looks: list, lines: list) -> None:
        """Intention: `data` is the data Side without its ladder and levels; `looks` its first looks; `lines` the
        rows they see, in the same order."""
        self.data = data
        self.looks = looks
        self.lines = lines

    @classmethod
    def of(cls, taken) -> "FirstRead":
        """Intention: this piece's first read - from the innermost open SidesOnce (made once), else made now; handed
        out with its own list of looks, so a caller changes nothing kept."""
        from .sides_read_once import first_once
        kept = first_once(taken, cls.made)
        return cls(kept.data, list(kept.looks), kept.lines)

    @classmethod
    def made(cls, taken) -> "FirstRead":
        """Intention: built from the piece's sides, exactly as Eye.readings built them before."""
        from .concept_cycle import first_looks, lines_of, sides_of
        sides = sides_of(taken)
        data = sides["data"]
        looks = [look for look in first_looks(sides) if look.side == "data"]
        lines = lines_of(data, looks) if looks else []
        return cls(replace(data, ladder=None, levels=None), looks, lines)

    def sides(self) -> dict:
        """Intention: a fresh sides dict holding only the light data side - all token_layer reads (shape, size)."""
        return {"data": self.data}

    def adapted(self, concept_cycle):
        """Intention: the looks in the shared space, exactly as ConceptCycle.read_looks gives them for one side's
        looks (one batch, cloned contiguous)."""
        import torch
        read = concept_cycle.adapters.read(self.data.modality, self.data.kind, self.data.shape, self.lines)
        return read.clone(memory_format=torch.contiguous_format)
