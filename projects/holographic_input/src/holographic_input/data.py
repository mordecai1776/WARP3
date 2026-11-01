# Path: APEX/Holographic Input/src/holographic_input/data.py
#
# Used by: trainer.py, cli.py
# Uses:    (none — delegates entirely to adaptive_layers.data)
#
# Description:
#   Data loading for the holographic input project. Delegates entirely to the
#   adaptive-layers-attention data module — the holographic pipeline receives the
#   same standard float [0,1] image tensors as the baseline. The byte conversion
#   that feeds the HDC encoder happens inside HolographicPipeline.forward(), not
#   here. Both modes share identical data loading and augmentation pipelines.
#
# User intention:
#   Keeps data loading identical between holographic and baseline experiments so
#   that data loading is never a confound. Andrew can drop in any dataset that the
#   sibling project supports (CIFAR-10/100, MNIST, FashionMNIST, SVHN, TinyImageNet)
#   without any extra work.

from __future__ import annotations

# Re-export everything from the sibling project's data module so that the rest
# of holographic_input imports from this module (not directly from adaptive_layers).
# This keeps the dependency surface clean and allows future customisation here
# without changing all call sites.
from adaptive_layers.data import (
    DATASETS,
    DatasetSpec,
    DatasetStatus,
    TinyImageNet,
    build_co_dataloaders,
    build_dataloaders,
    build_transforms,
    check_dataset_availability,
    download_dataset,
    get_dataset_spec,
    list_dataset_statuses,
    require_dataset_available,
)

__all__ = [
    "DATASETS",
    "DatasetSpec",
    "DatasetStatus",
    "TinyImageNet",
    "build_co_dataloaders",
    "build_dataloaders",
    "build_transforms",
    "check_dataset_availability",
    "download_dataset",
    "get_dataset_spec",
    "list_dataset_statuses",
    "require_dataset_available",
]
