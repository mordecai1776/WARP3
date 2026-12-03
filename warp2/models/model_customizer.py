# WARP3/warp2/models/model_customizer.py
#
# =======================================================================
#  Pathway   : WARP3/warp2/models/model_customizer.py
#  Used by   : warp2/train/learned_weight.py (get_fingerprint: the model's own
#              flaws and pass rate, and the judged blocks it reads).
#  Uses      : warp2/models/analysis.py, warp2/train/training_blocks.py.
#  Description:
#    One model's own record for the trained weigher: its flaws, pass rates,
#    and the build blocks the gate judged.
#  User intention (Andrew, 2026-09-18):
#    Feed the training blocks and each model's flaws into the trained weigher;
#    the training text stays verified code only.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.models.analysis import ModelAnalyzer, ModelFingerprint
from warp2.train.training_blocks import TrainingBlockIngestor


class ModelCustomizer:
    """A model's own record — its flaws and pass rates — and the judged blocks.

    Intention: since 2026-09-18 this feeds the trained weigher
    (warp2/train/learned_weight.py). The part that wrote tailored training
    TEXT from blocks was archived: Andrew chose verified code only as the
    training text, with the weight set by a trained model.
    """

    def __init__(
        self,
        state_dir: Path | str,
        analyzer: ModelAnalyzer | None = None,
        ingestor: TrainingBlockIngestor | None = None,
        store=None,
    ) -> None:
        """Intention: keep the state folder, and the analyzer and block ingestor, making them if not given."""
        self.state_dir = Path(state_dir)
        self.analyzer = analyzer or ModelAnalyzer(store)
        store = store or getattr(self.analyzer, "store", None)
        self.ingestor = ingestor or TrainingBlockIngestor(self.state_dir, store=store)

    def get_fingerprint(self, model: str) -> ModelFingerprint:
        """Retrieve the empirical competence fingerprint for the model."""
        return self.analyzer.fingerprint(model)
