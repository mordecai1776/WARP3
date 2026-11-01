# WARP2/warp2/train/original_form.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/original_form.py
#  Used by   : warp2/train/runner.py (before and after every training round).
#  Uses      : warp2/models/backup.py (ensure_original_backup, verify_original),
#              warp2/train/finetune.py (LoRATrainer._find_model_path, the one
#              place that says where a base model's weights are).
#  Description:
#    Records a base model's original weights before it is first trained, and
#    checks after every round that they are still the same bytes.
#  User intention (Andrew, 2026-07-17):
#    "They should have a back up of their original form and that needs to
#    work with the hydrated forms but that is it."
#    Andrew, 2026-09-18, chose to wire it in. Training is LoRA only, so the
#    base must never change; this is what proves it did not.
# ============================================================================
from __future__ import annotations

from pathlib import Path


class OriginalForm:
    """The original-form record for one base model.

    Intention: a model with no weights on this machine has nothing to back up,
    and says so, rather than failing the round. The check that matters is the
    one after training, and it can only run when there was a record before.
    """

    def __init__(self, state_dir, model_name: str) -> None:
        """Intention: the same state folder the trainer writes into."""
        self.state_dir = Path(state_dir)
        self.model_name = str(model_name)

    def where(self) -> Path | None:
        """Intention: ask the trainer where the weights are, so there is one answer."""
        from warp2.train.finetune import LoRATrainer
        return LoRATrainer(self.state_dir, self.model_name)._find_model_path()

    def keep(self) -> dict:
        """Record the original form, once. Later calls read the record back."""
        home = self.where()
        if home is None:
            return {"status": "no_weights_here", "model_id": self.model_name}
        from warp2.models.backup import ensure_original_backup
        record = ensure_original_backup(self.state_dir, self.model_name, home)
        return {"status": "kept", "model_id": self.model_name,
                "files": int(record.get("files_count", 0))}

    def check(self) -> dict:
        """Whether the base weights are still the original bytes.

        Intention: "drifted" means a round changed the base itself. That is a
        broken run, not a trained model, so the runner will not promote it.
        """
        home = self.where()
        if home is None:
            return {"status": "no_weights_here", "model_id": self.model_name, "drifted": False}
        from warp2.models.backup import verify_original
        return verify_original(self.state_dir, self.model_name, home)
