# WARP3/warp2/work/side/inflate.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/inflate.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/train/synthetic_inflator.py
#              (TrainingWebInflator.auto_inflate_sparse_domains),
#              warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    Where a domain or modality has too few good or bad examples, make a few
#    so each side of the line has something to learn from.
#  User intention (Andrew, 2026-09-16):
#    Balance the training web with examples on both sides.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class InflateStep(Step):
    """Fill thin parts of the training web.

    Intention: it calls `auto_inflate_sparse_domains`, the method built for
    exactly this and never called. The hand-made loop in run.py had its own
    copy of the same walk.
    """

    verb = "inflate_training_web"
    target = "state:training_blocks"
    produced = ("state:training_blocks",)

    def body(self) -> dict:
        """Intention: one scan, and say what was added."""
        from warp2.train.synthetic_inflator import TrainingWebInflator
        got = TrainingWebInflator(ingestor=self.shared.ingestor,
                                  state_dir=self.shared.state).auto_inflate_sparse_domains()
        summary = list(got.get("summary") or [])
        if summary:
            self.shared.tell(f"Training Web Inflation: {', '.join(summary)}", inflation=summary)
        # Intention: a block that could not reach the KG is said, not hidden.
        missed = list(self.shared.ingestor.kg_errors)
        return {"added": summary, "kg_errors": missed[-5:]} if missed else {"added": summary}
