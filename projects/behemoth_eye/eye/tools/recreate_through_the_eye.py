# WARP3/projects/behemoth_eye/eye/tools/recreate_through_the_eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tools/recreate_through_the_eye.py
#  Used by   : by hand: python recreate_through_the_eye.py [picture folder] [minutes] [stages].
#  Uses      : eye/recreate/through_the_eye.py (EyeRecreation), eye (Eye); numpy, PIL.
#  Description:
#    The recreating curriculum run THROUGH AN EYE on a folder of pictures (a new Eye, so the live one is not
#    touched): simplest first, one line said for each pass - how far the drawing made from the master's answer is
#    from the picture, the hidden concepts the Eye made, what fired, what the master's order placed.
#  User intention (Andrew, 2026-11-26 16:09): the trainer must use the Eye in its correct set up.
# ============================================================================
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parents[3]))   # projects, for the behemoth_eye package (BUILD_LOG 2288)
sys.path.insert(0, str(HERE.parents[4]))   # WARP3, for warp2 when started from anywhere (BUILD_LOG 2288)

# Intention: this tool's Eye is a new one for looking at, not the warp's. What an Eye captures as it looks is filed
# in the warp's own state and written into its KG unless another folder is named (concept_cycle.py) - found
# 2026-11-26: a tool's Eye sat waiting on the running warp's store. So a folder of its own is named, first.
import os  # noqa: E402
import tempfile  # noqa: E402
os.environ.setdefault("WARP3_RAW_CAPTURE_DIR", tempfile.mkdtemp(prefix="eye_tool_capture_"))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.recreate.through_the_eye import EyeRecreation  # noqa: E402


def main(folder: str, minutes: float, stages: int) -> None:
    """Intention: the curriculum through a new Eye, said as it goes."""
    from PIL import Image
    say = lambda line: print(time.strftime("%H:%M:%S"), line, flush=True)  # noqa: E731
    pictures = {p.stem: np.asarray(Image.open(p).convert("RGB")).transpose(2, 0, 1).copy()
                for p in sorted(Path(folder).glob("*.png"))}
    eye = Eye(slots=8, device="cpu")
    say(f"{len(pictures)} pictures from {folder}; a new Eye")
    passes = EyeRecreation(eye, say=say).run(pictures, time.time() + 60.0 * minutes if minutes else 0.0, stages)
    kinds = {}
    for pair in eye.concepts.pairs.values():
        kinds[pair.kind] = kinds.get(pair.kind, 0) + 1
    store = eye.activation_nodes
    say(f"done: {len(passes)} passes; concept pairs by kind {kinds}; activation nodes {len(store)}; "
        f"the master's order taught {eye.master_order.next.seen if eye.master_order.next is not None else 0} places; "
        f"action side networks {dict((n, a.kind) for n, a in eye.actions.pairs.items())}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(HERE.parents[3] / "single_point_of_truth" / "photos"),
         float(sys.argv[2]) if len(sys.argv) > 2 else 0.0, int(sys.argv[3]) if len(sys.argv) > 3 else 0)
