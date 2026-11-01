# WARP2/warp2/work/gpu_cache.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/gpu_cache.py
#  Used by   : warp2/work/loop.py (at the start of every pass),
#              warp2/ask/picture_round.py (after every part of a round).
#  Uses      : torch (only when it is already loaded).
#  Description:
#    Gives back to the card the memory the GPU allocator is holding but not
#    using. Nothing that is in use is touched, so every number computed
#    afterwards is the same; only cached, empty blocks are returned.
#  User intention (Andrew, 2026-10-03): make the picture lessons faster "but
#    only if it can be done without cutting quality". Measured on the live
#    runner that day: 5,035 MB of tensors in use but 8,646 MB reserved on an
#    8 GB card — the rest spills into shared system memory, which the runner
#    (17.9 GB committed, 3.5 GB in RAM) was already paging; one painter
#    lesson took about 150 s there against about 25 s on a 2-core CPU.
# ============================================================================
"""Return the GPU allocator's unused cached memory."""
from __future__ import annotations

import sys


def release() -> int:
    """Hand back the allocator's cached but unused blocks; how many MB were reserved and are not now (0 with no GPU)."""
    torch = sys.modules.get("torch")
    if torch is None or not torch.cuda.is_available():
        return 0
    before = torch.cuda.memory_reserved()
    torch.cuda.empty_cache()
    return int((before - torch.cuda.memory_reserved()) // 2**20)
