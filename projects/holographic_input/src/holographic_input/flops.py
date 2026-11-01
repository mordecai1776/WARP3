# Path: APEX/Holographic Input/src/holographic_input/flops.py
#
# Used by: trainer.py
# Uses:    (none — stdlib + torch)
#
# Description:
#   Forward FLOP estimation for the holographic input model. Mirrors the sibling
#   project's flops.py exactly — hooks on nn.Conv2d and nn.Linear accumulate MACs
#   during a single dummy forward pass. Holographic encoding FLOP counting is
#   approximate: the HDC operations (index lookup, cyclic shift, element-wise
#   multiply, superposition) are not standard matmuls and are not counted by the
#   Linear/Conv hooks. The reported FLOPs undercount the holographic pipeline cost.
#
# User intention:
#   Gives the trainer a per-sample FLOP estimate for logging and efficiency metrics.
#   The undercount for holographic mode is a known limitation documented here so
#   Andrew can interpret efficiency comparisons with the correct context.

from __future__ import annotations

# NOTE on holographic FLOP counting:
# The HDC operations in HolographicPipeline — codebook lookup (index_select),
# cyclic_shift (torch.roll), bind (element-wise multiply), and superpose (weighted
# sum + L2 norm) — do not contain nn.Conv2d or nn.Linear calls and are therefore
# not captured by the hooks below. The PatchAttention MLP (two nn.Linear layers)
# IS counted. The result is a lower bound on the true FLOP count for holographic
# mode. Baseline mode (ResidualFeatureExtractor) is counted accurately.

from collections.abc import Callable

import torch
from torch import nn


def estimate_forward_flops(
    model: nn.Module, input_shape: tuple[int, int, int, int], device: torch.device
) -> int:
    """Estimate forward-pass FLOPs via hook-based profiling on a dummy input.

    Registers forward hooks on every nn.Conv2d and nn.Linear module in the model,
    runs one forward pass with a zero-valued input of `input_shape`, then removes
    the hooks and returns the accumulated FLOP count.

    The count is 2× the number of multiply-accumulate operations (MACs) for both
    Conv2d and Linear layers — consistent with standard ML FLOP reporting convention.

    IMPORTANT: For holographic mode, this count is a lower bound. The HDC operations
    (codebook lookup, cyclic shift, element-wise bind, weighted superposition, L2
    normalization) are not captured. Only the PatchAttention MLP FLOPs are counted
    from the holographic pipeline. Interpretation: use the holographic FLOP count
    for relative comparisons between holographic configurations, not as an absolute
    measure against baseline mode.

    Args:
        model:       the model to profile.
        input_shape: (batch, C, H, W) — typically (1, 3, 32, 32) for CIFAR.
        device:      device on which to run the dummy forward pass.

    Returns:
        Estimated integer FLOP count (multiply-accumulate × 2).
    """
    hooks: list[torch.utils.hooks.RemovableHandle] = []
    accumulator = {"flops": 0}

    def register(module_type: type[nn.Module], hook: Callable[..., None]) -> None:
        # Attach the given hook to every module of the specified type in the model.
        for module in model.modules():
            if isinstance(module, module_type):
                hooks.append(module.register_forward_hook(hook))

    def conv_hook(module: nn.Conv2d, _: tuple[torch.Tensor, ...], output: torch.Tensor) -> None:
        # FLOPs for a Conv2d: 2 × batch × out_channels × out_h × out_w × kernel_mul
        # where kernel_mul = (in_channels / groups) × kernel_h × kernel_w.
        batch_size, out_channels, out_h, out_w = output.shape
        kernel_h, kernel_w = module.kernel_size  # type: ignore[misc]
        kernel_mul = (module.in_channels // module.groups) * kernel_h * kernel_w
        accumulator["flops"] += int(batch_size * out_channels * out_h * out_w * kernel_mul * 2)

    def linear_hook(module: nn.Linear, inputs: tuple[torch.Tensor, ...], _: torch.Tensor) -> None:
        # FLOPs for a Linear: 2 × batch × in_features × out_features.
        batch_size = inputs[0].shape[0]
        accumulator["flops"] += int(batch_size * module.in_features * module.out_features * 2)

    register(nn.Conv2d, conv_hook)
    register(nn.Linear, linear_hook)

    was_training = model.training
    model.eval()
    with torch.no_grad():
        sample = torch.zeros(input_shape, device=device)
        model(sample)
    if was_training:
        model.train()

    for handle in hooks:
        handle.remove()

    return accumulator["flops"]
