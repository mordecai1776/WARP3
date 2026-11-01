# Path: APEX/UHE/src/uhe/data/generators/base.py
#
# Used by: data/generators/image.py, data/dataset.py
# Uses:    data/modalities.py
#
# Description:
#   Abstract base class for UHE training sample generators.
#   All generators produce BinaryFrame objects that are fed to the encoder.
#
# User intention:
#   ADAPTIVE: new modalities are added by subclassing SampleGenerator and
#     registering in the dataset. No changes to the training loop or model.

from __future__ import annotations

from abc import ABC, abstractmethod

from uhe.data.modalities import BinaryFrame


class SampleGenerator(ABC):
    """Abstract base for all UHE training sample generators.

    Each generator is responsible for one category of training data within
    a modality. Multiple generators are combined by the dataset to produce
    the full training distribution.

    Subclasses must implement `generate()` which produces one BinaryFrame
    per call. The generator is stateless between calls — no internal state
    is accumulated. Randomness is controlled by the caller's RNG.
    """

    @abstractmethod
    def generate(self, rng: "torch.Generator | None" = None) -> BinaryFrame:  # noqa: F821
        """Generate one training sample as a BinaryFrame.

        Args:
            rng: Optional torch.Generator for reproducible sampling.
                 If None, the default global RNG is used.

        Returns:
            A fully populated BinaryFrame ready for the encoder.
        """
        ...

    @property
    @abstractmethod
    def modality(self) -> str:
        """The modality name produced by this generator."""
        ...
