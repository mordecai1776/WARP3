# WARP2/projects/behemoth_eye/eye/picture_head/size_scope.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/size_scope.py
#  Used by   : picture_head/through.py (which passed kinds may fix this
#              picture), picture_head/head.py (the sizes each kind covers),
#              picture_head/tests/test_a_pooled_pass_fixes_only_its_own_sizes.py.
#  Uses      : nothing (plain Python).
#  Description:
#    A kind passed on pooled lessons (the not-real head, BUILD_LOG 1066/1068)
#    has earned its pass at some sizes only (vignetting: 1/8 and 1/2). It
#    fixes a picture only at a size it has earned; at any other size the
#    kind is "not yet passed" there, so it is left as it is. A picture says
#    its size in its record ("size", e.g. "1/8" — how many times smaller
#    than its own frame); a picture that does not say is taken at its own
#    full size, "1/1". A kind with no sizes filed (the real head's kinds,
#    which pass only at the top of the ladder) fixes at every size.
#  User intention: Andrew, 2026-10-28: "shovel it to an alternate version
#    of the head that can handle that with its own concepts, its own
#    errors, and its own functions." Muse-1052 (a pooled pass covers only
#    the sizes where it has its own beats). BUILD_LOG 1070.
# ============================================================================
"""Which passed kinds may fix a picture at the size it is: a pooled pass fixes only at sizes it has earned."""
from __future__ import annotations

# Intention: the size a picture is taken at when its record does not say (its own full size).
OWN_SIZE = "1/1"
# Intention: where in a picture's record its size is said.
SIZE_KEY = "size"


class SizeScope:
    """Intention (Muse-1052; BUILD_LOG 1070): a pooled pass fixes a picture only at the sizes it has its own beats at."""

    def size_of(self, metadata) -> str:
        """Intention: the size the picture's record says (its origin first, then the record itself), else full size."""
        origin = getattr(metadata, "origin", None)
        for extra in (getattr(origin, "extra", None), getattr(metadata, "extra", None)):
            if isinstance(extra, dict) and extra.get(SIZE_KEY):
                return str(extra[SIZE_KEY])
        return OWN_SIZE

    def runs(self, kinds, sizes: dict, size: str) -> list:
        """Intention: the kinds that may fix a picture of this size — a kind with sizes filed only at one of them,
        a kind with none filed at every size; the order the kinds came in is kept."""
        sizes = sizes or {}
        return [k for k in kinds if k not in sizes or str(size) in {str(s) for s in sizes[k]}]
