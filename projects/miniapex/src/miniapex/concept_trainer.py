# Path: APEX/MiniAPEX/src/miniapex/concept_trainer.py
#
# Used by: MiniAPEX/run_concept_train.py
# Uses:    miniapex/model.py (build_holo_apex / build_tori_apex),
#          miniapex/training_pressure.py (ActiveTrainingPressure, ItemPressure),
#          uhe/config.py, torchvision (CIFAR-10), torch
#
# Description:
#   ConceptTrainer — trains individual concept pairs in the APEX loop to
#   SPECIALISE on label subsets. This gives MiniAPEX a genuine APEX-style
#   test: instead of only measuring reconstruction PSNR (which does not
#   require distinct concepts), we can measure whether concept k learns to
#   fire selectively on its assigned class.
#
#   Data path: CIFAR-10 image → flatten to float32 bytes [0,1] → HolographicEncoder
#   or ToriEncoder → ConceptLoop → concept gates. The encoder sees raw binary,
#   exactly as in the full APEX design. Labels give us the specialisation signal
#   that reconstruction alone cannot provide.
#
#   Loss: binary cross-entropy on each concept's gate against a target gate
#   that is 1.0 for inputs from the concept's assigned class and 0.0 otherwise.
#   Only the concept loop and encoder train; action loop and master are frozen
#   during concept specialisation so they do not interfere.
#
#   Records per-item pressure using ActiveTrainingPressure so items each concept
#   struggles with accumulate weight — the seed of active/grok sampling.
#
# User intention (2026-06-05): add a real test of the APEX workflow by giving
#   concept pairs a specialisation target, not just a reconstruction proxy.
#   "Does concept 3 learn cats?" is a concrete, measurable APEX outcome.

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import torch
import torch.nn.functional as F
from torch import Tensor, nn
from torch.utils.data import DataLoader, Dataset

from miniapex.training_pressure import ActiveTrainingPressure


# ---------------------------------------------------------------------------
# Concept assignment
# ---------------------------------------------------------------------------

@dataclass
class ConceptAssignment:
    """
    Maps concept indices to CIFAR-10 class labels.

    Intention: each concept gets a primary class (high gate target = 1.0)
    and may also have secondary classes (partial target = 0.3) so concepts
    can represent overlapping semantic groups. Unassigned concepts have no
    target (None) and are not trained during specialisation.
    """
    # {concept_idx -> (primary_class, [secondary_classes])}
    assignments: dict[int, tuple[int, list[int]]] = field(default_factory=dict)

    @classmethod
    def one_to_one(cls, num_concepts: int, num_classes: int = 10) -> "ConceptAssignment":
        """
        Assign concept k to CIFAR-10 class (k % num_classes).

        Intention: simple default that lets us test whether 10 concepts
        learn the 10 CIFAR-10 classes. Extra concepts cycle back.
        """
        a = cls()
        for k in range(num_concepts):
            a.assignments[k] = (k % num_classes, [])
        return a

    def target_gate(self, concept_idx: int, label: int) -> Optional[float]:
        """
        Return the target gate value for concept k given a class label.

        1.0   — label matches primary class (fire high)
        0.3   — label matches a secondary class (fire medium)
        0.0   — label matches no class (fire low)
        None  — concept has no assignment (skip)
        """
        if concept_idx not in self.assignments:
            return None
        primary, secondary = self.assignments[concept_idx]
        if label == primary:
            return 1.0
        if label in secondary:
            return 0.3
        return 0.0


# ---------------------------------------------------------------------------
# CIFAR-10 dataset as binary byte stream
# ---------------------------------------------------------------------------

CIFAR10_CLASSES = [
    "airplane", "automobile", "bird", "cat", "deer",
    "dog", "frog", "horse", "ship", "truck",
]


class CIFARBinaryDataset(Dataset):
    """
    CIFAR-10 wrapped as (binary_bytes, label) pairs.

    The binary stream is the flattened image tensor in [0,1], matching the
    input format the HolographicEncoder and ToriEncoder expect.

    Intention: let concept training use the same binary-input path as the
    full APEX system — the encoder sees raw bytes, not image tensors.
    """

    def __init__(self, data_root: Path, train: bool = True) -> None:
        self._images, self._labels = self._load_cifar10(data_root, train)

    @staticmethod
    def _load_cifar10(
        data_root: Path, train: bool
    ) -> tuple[list[bytes], list[int]]:
        """Load CIFAR-10 from pickle batches (no torchvision required)."""
        batches_dir = data_root / "cifar-10-batches-py"
        if not batches_dir.exists():
            # Fallback: try torchvision
            return CIFARBinaryDataset._load_via_torchvision(data_root, train)

        batch_files = (
            [batches_dir / f"data_batch_{i}" for i in range(1, 6)]
            if train
            else [batches_dir / "test_batch"]
        )
        images: list[bytes] = []
        labels: list[int] = []
        for bf in batch_files:
            if not bf.exists():
                continue
            with open(bf, "rb") as fh:
                d = pickle.load(fh, encoding="bytes")
            # d[b'data'] shape: (N, 3072) uint8 — already flattened
            arr = d[b"data"]
            lbls = d[b"labels"]
            for i in range(len(lbls)):
                images.append(arr[i])  # numpy array (3072,) uint8
                labels.append(int(lbls[i]))
        return images, labels

    @staticmethod
    def _load_via_torchvision(data_root: Path, train: bool):
        """Fallback to torchvision if raw pickle batches are absent."""
        try:
            from torchvision import datasets
            ds = datasets.CIFAR10(
                root=str(data_root), train=train, download=True
            )
            import numpy as np
            images = [ds.data[i].flatten() for i in range(len(ds))]
            labels = [int(ds.targets[i]) for i in range(len(ds))]
            return images, labels
        except Exception as exc:
            raise RuntimeError(f"Cannot load CIFAR-10: {exc}") from exc

    def __len__(self) -> int:
        return len(self._labels)

    def __getitem__(self, idx: int) -> tuple[Tensor, int]:
        """
        Return (binary_bytes_tensor, class_label).

        Binary bytes: float32 in [0,1], shape (3072,).
        Intention: same format the UHE encoder receives in full APEX training.
        """
        raw = torch.from_numpy(
            self._images[idx].copy() if hasattr(self._images[idx], "copy")
            else self._images[idx]
        ).float() / 255.0
        return raw, self._labels[idx]


# ---------------------------------------------------------------------------
# Specialisation loss
# ---------------------------------------------------------------------------

def concept_specialisation_loss(
    gates: Tensor,
    labels: list[int],
    assignment: ConceptAssignment,
    device: torch.device,
) -> Tensor:
    """
    Compute BCE loss between concept gates and assignment targets.

    gates: (B, K) — sigmoid activation gate for each concept, each item.
    labels: list of B integer class labels.
    assignment: mapping from concept index to target gate value.

    Intention: binary cross-entropy is the right loss here — each concept
    gate is a binary prediction (should this concept fire on this input?).
    Only assigned concept-class pairs contribute to the loss; unassigned
    concepts are excluded so they are free to develop without pressure.
    """
    B, K = gates.shape
    loss = torch.tensor(0.0, device=device, requires_grad=True)
    count = 0
    for k in range(K):
        targets = []
        idxs = []
        for b, lbl in enumerate(labels):
            tgt = assignment.target_gate(k, lbl)
            if tgt is not None:
                targets.append(tgt)
                idxs.append(b)
        if not idxs:
            continue
        gate_k = gates[idxs, k]
        tgt_k = torch.tensor(targets, dtype=torch.float32, device=device)
        loss = loss + F.binary_cross_entropy(gate_k, tgt_k)
        count += 1
    return loss / max(count, 1)


# ---------------------------------------------------------------------------
# Alignment analysis
# ---------------------------------------------------------------------------

@dataclass
class ConceptAlignment:
    """
    Post-training analysis: which concepts fired most on which classes.

    Intention: this is the primary test metric for APEX concept specialisation.
    A good result shows concept k firing predominantly on its assigned class.
    A bad result shows uniform or collapsed firing — meaning the concept loop
    is not learning distinct representations.
    """
    # {concept_idx -> {class_label -> mean_gate_value}}
    mean_gate_by_class: dict[int, dict[int, float]] = field(default_factory=dict)
    # {concept_idx -> (best_class, alignment_score)}
    best_class: dict[int, tuple[int, float]] = field(default_factory=dict)

    def report(self, assignment: ConceptAssignment) -> str:
        lines = ["Concept Alignment Report:", ""]
        for k in sorted(self.mean_gate_by_class.keys()):
            by_class = self.mean_gate_by_class[k]
            best_c, best_score = self.best_class.get(k, (-1, 0.0))
            assigned_c = assignment.assignments.get(k, (None, []))[0]
            correct = "✓" if best_c == assigned_c else "✗"
            lines.append(
                f"  C{k:02d}: best={CIFAR10_CLASSES[best_c]:12s} "
                f"(gate={best_score:.3f}) "
                f"assigned={CIFAR10_CLASSES[assigned_c] if assigned_c is not None else 'none':12s} "
                f"{correct}"
            )
        aligned = sum(
            1 for k, (bc, _) in self.best_class.items()
            if bc == assignment.assignments.get(k, (None, []))[0]
        )
        total = len(self.best_class)
        lines += [
            "",
            f"Alignment accuracy: {aligned}/{total} "
            f"({100*aligned/max(total,1):.1f}%)"
        ]
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Concept trainer
# ---------------------------------------------------------------------------

class ConceptTrainer:
    """
    Train concept pairs in the APEX loop to specialise on label subsets.

    Usage:
        trainer = ConceptTrainer(model, assignment, cifar_root, run_dir)
        trainer.train(epochs=10)
        alignment = trainer.analyse()
        print(alignment.report(assignment))

    Intention: this is the APEX concept training loop (build order item 5).
    It adds a measurable specialisation signal on top of the encoder, proving
    that Holo or Tori representations support distinct concept formation.
    The action loop and master are frozen — only encoder + concept loop train.
    """

    def __init__(
        self,
        model: nn.Module,
        assignment: ConceptAssignment,
        cifar_root: Path,
        run_dir: Path,
        batch_size: int = 64,
        lr: float = 1e-3,
        device: Optional[torch.device] = None,
    ) -> None:
        self._model = model
        self._assignment = assignment
        self._run_dir = run_dir
        self._batch_size = batch_size
        self._lr = lr
        self._device = device or torch.device(
            "cuda" if torch.cuda.is_available() else "cpu"
        )
        # Per-item pressure records
        self._pressure = ActiveTrainingPressure()

        # Datasets
        self._train_ds = CIFARBinaryDataset(cifar_root, train=True)
        self._val_ds   = CIFARBinaryDataset(cifar_root, train=False)

        # Freeze action loop and master; only encoder + concept loop train
        self._freeze_non_concept()
        self._opt = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad], lr=lr
        )

    def _freeze_non_concept(self) -> None:
        """
        Freeze action_loop and anything outside encoder + concept_loop.

        Intention: concept specialisation training should not move the action
        loop or master pair — those are trained in full-pipeline mode. Freezing
        them keeps the specialisation signal clean.
        """
        for name, param in self._model.named_parameters():
            if "action_loop" in name or "mpos" in name or "mneg" in name:
                param.requires_grad_(False)

    def train(self, epochs: int = 10) -> list[dict]:
        """
        Run concept specialisation training for N epochs.

        Returns a list of per-epoch metric dicts logged to run_dir/concept_log.jsonl.
        Intention: per-epoch logging lets us see whether specialisation is
        improving, stalling, or diverging — key diagnostic for APEX tuning.
        """
        self._run_dir.mkdir(parents=True, exist_ok=True)
        self._model.to(self._device)
        log_path = self._run_dir / "concept_log.jsonl"

        train_loader = DataLoader(
            self._train_ds, batch_size=self._batch_size,
            shuffle=True, num_workers=0,
        )
        history: list[dict] = []

        print(
            f"[concept_trainer] device={self._device}  "
            f"concepts={len(self._assignment.assignments)}  "
            f"epochs={epochs}",
            flush=True,
        )

        for epoch in range(1, epochs + 1):
            self._model.train()
            epoch_loss = 0.0
            nb = 0

            for raw, labels in train_loader:
                raw = raw.to(self._device)
                lbl_list = labels.tolist()

                self._opt.zero_grad(set_to_none=True)

                # Forward through encoder + concept loop only
                v = self._model.encoder(raw)
                # DiscoveryFront probe (no grad needed)
                with torch.no_grad():
                    probe = self._model.front.probe(raw, v)
                # Concept loop forward (grads flow)
                prime, c_aux = self._model.concept_loop(v)

                # Gates: extract from concept loop internals
                # We re-run activation pair to get gates explicitly
                ctx = torch.cat([v, prime.reshape(raw.shape[0], -1)], dim=-1)
                gates = self._model.concept_loop.activation(ctx)  # (B, K)

                loss = concept_specialisation_loss(
                    gates, lbl_list, self._assignment, self._device
                )
                loss.backward()
                self._opt.step()

                # Record per-item pressure
                loss_val = float(loss.detach())
                for b, lbl in enumerate(lbl_list):
                    item_id = f"cifar10_{lbl}_{b}"
                    gate_max = float(gates[b].detach().max())
                    self._pressure.update(
                        item_id=item_id,
                        loss=loss_val,
                        accuracy=gate_max,
                        confidence=gate_max,
                    )

                epoch_loss += loss_val
                nb += 1

            row = {
                "epoch": epoch,
                "loss": round(epoch_loss / max(nb, 1), 4),
                "top_pressure_items": sorted(self._pressure.to_list(), key=lambda x: -x.get("weight",0))[:3],
            }
            history.append(row)
            with open(log_path, "a") as fh:
                fh.write(json.dumps(row) + "\n")

            print(
                f"[ep {epoch:3d}/{epochs}] loss={row['loss']:.4f}",
                flush=True,
            )

            # Save checkpoint after each epoch
            torch.save(
                {"epoch": epoch, "model_state": self._model.state_dict()},
                self._run_dir / "concept_latest.pt",
            )

        return history

    def analyse(self) -> ConceptAlignment:
        """
        Run the model on the validation set and measure concept-class alignment.

        Intention: this is the primary APEX test metric. Alignment accuracy
        tells us whether the encoder + concept loop learned distinct concept
        representations. Holo and Tori can be compared on this metric.
        """
        self._model.eval()
        val_loader = DataLoader(
            self._val_ds, batch_size=self._batch_size,
            shuffle=False, num_workers=0,
        )
        # {concept_idx -> {class_label -> [gate_values]}}
        gate_accum: dict[int, dict[int, list[float]]] = {}
        K = None

        with torch.inference_mode():
            for raw, labels in val_loader:
                raw = raw.to(self._device)
                v = self._model.encoder(raw)
                prime, _ = self._model.concept_loop(v)
                ctx = torch.cat([v, prime.reshape(raw.shape[0], -1)], dim=-1)
                gates = self._model.concept_loop.activation(ctx)  # (B, K)
                if K is None:
                    K = gates.shape[1]
                    gate_accum = {k: {} for k in range(K)}

                for b, lbl in enumerate(labels.tolist()):
                    for k in range(K):
                        gate_accum[k].setdefault(lbl, []).append(
                            float(gates[b, k])
                        )

        alignment = ConceptAlignment()
        for k, by_class in gate_accum.items():
            mean_by_class = {
                c: sum(vs) / len(vs) for c, vs in by_class.items()
            }
            alignment.mean_gate_by_class[k] = mean_by_class
            best_c = max(mean_by_class, key=mean_by_class.__getitem__)
            alignment.best_class[k] = (best_c, mean_by_class[best_c])

        return alignment
