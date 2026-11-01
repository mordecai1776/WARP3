from __future__ import annotations

from collections.abc import Callable

import torch
from torch import nn


def estimate_forward_flops(
    model: nn.Module, input_shape: tuple[int, int, int, int], device: torch.device
) -> int:
    hooks: list[torch.utils.hooks.RemovableHandle] = []
    accumulator = {"flops": 0}

    def register(module_type: type[nn.Module], hook: Callable[..., None]) -> None:
        for module in model.modules():
            if isinstance(module, module_type):
                hooks.append(module.register_forward_hook(hook))

    def conv_hook(module: nn.Conv2d, _: tuple[torch.Tensor, ...], output: torch.Tensor) -> None:
        batch_size, out_channels, out_h, out_w = output.shape
        kernel_h, kernel_w = module.kernel_size
        kernel_mul = (module.in_channels // module.groups) * kernel_h * kernel_w
        accumulator["flops"] += int(batch_size * out_channels * out_h * out_w * kernel_mul * 2)

    def linear_hook(module: nn.Linear, inputs: tuple[torch.Tensor, ...], _: torch.Tensor) -> None:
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
