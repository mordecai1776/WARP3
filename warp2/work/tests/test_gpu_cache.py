# WARP2/warp2/work/tests/test_gpu_cache.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_gpu_cache.py
#  Used by   : pytest.
#  Uses      : warp2/work/gpu_cache.py; torch.
#  Description:
#    Giving back the GPU cache changes nothing that is in use: with no GPU it
#    does nothing, and with one, tensors in use keep their values.
#  User intention (Andrew, 2026-10-03): faster "but only if it can be done
#    without cutting quality".
# ============================================================================
from __future__ import annotations

import torch

from warp2.work.gpu_cache import release


def test_release_keeps_what_is_in_use():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    kept = torch.arange(1000, dtype=torch.float32, device=device)
    dropped = torch.ones(1 << 20, device=device)
    del dropped
    freed = release()
    assert freed >= 0
    assert torch.equal(kept.cpu(), torch.arange(1000, dtype=torch.float32))
