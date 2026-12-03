# WARP3/warp2/house/held_small/adapter_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/adapter_on.py
#  Used by   : warp2/house/text_runner.py (a language model's tag adapter),
#              tests/.
#  Uses      : warp2/house/held_small/{door,model_files}.py; peft (only when
#              an adapter is put on).
#  Description:
#    A TAG ADAPTER PUT ON FROM ITS SMALL FORM. peft puts the adapter on in
#    its own way, exactly as before; only the one step where it reads the
#    adapter's weight file is answered from the tensor book instead. None -
#    and peft reads the file as before - when the adapter has no small form
#    that still matches its file (a tag lesson writes the adapter again;
#    its small form is kept again by the next keep run), or when anything
#    here fails, which is said in the log.
#  User intention (Andrew, 2026-11-12 09:09): "We need to get the internal
#    models all of them stored and working from the dehydrated tag form".
#    (BUILD_LOG 1563.)
#    BUILD_LOG 2271: while peft puts the adapter on, each base layer's weight is read off the book once
#    (held_one_at_a_time) - peft asked each about 21 times, 384 of a 392 s coder load.
#    BUILD_LOG 2273: and when the adapter's config says peft needs no base values (a plain LoRA), none is read at
#    all (shapes_only) - the one read per layer was still ~20 of a ~22 s coder load.
#    BUILD_LOG 2449: every way the file is read instead says so in the log, with why.
# ============================================================================
"""A tag adapter put on by peft with its weights answered from the small form; None when its file must be read."""
from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from pathlib import Path

SAID = logging.getLogger(__name__)

# Intention: the name peft gives an adapter's weights.
ADAPTER = "adapter_model"


@contextmanager
def answered_from(weights: dict):
    """Intention: while an adapter is put on, peft's reading of its weight file is answered with these tensors, moved
    to the device it asks for; put back as it was afterwards, whatever happens."""
    import peft.peft_model as where
    before = where.load_peft_weights

    def from_book(model_id, device=None, **asked):
        """Intention: the adapter's tensors, on the device peft asked for."""
        return {name: value.to(device) if device is not None else value for name, value in weights.items()}
    where.load_peft_weights = from_book
    try:
        yield
    finally:
        where.load_peft_weights = before


# Intention (BUILD_LOG 2273): the LoRA starts peft makes without looking at the base weight's values.
PLAIN_STARTS = (True, False, "gaussian")


def values_unused(adapter) -> bool:
    """Intention (BUILD_LOG 2273): True only when the adapter's own config says putting it on needs the base weights'
    shapes but not their values - a LoRA without DoRA, started plainly. Anything else, or a config not read: False."""
    try:
        config = json.loads((Path(adapter) / "adapter_config.json").read_text(encoding="utf-8"))  # fault: ok - peft's own config, not a warp-kept file; unreadable -> False below, base read as before
    except (OSError, ValueError):  # fault: ok - an unread config is taken as needing values; weights are read as before
        return False
    return (isinstance(config, dict) and config.get("peft_type", "LORA") == "LORA" and not config.get("use_dora")
            and config.get("init_lora_weights", True) in PLAIN_STARTS)


def put_adapter_on(model, adapter, **limits):
    """Intention: a disk-streamed base stays meta while its LoRA gets real saved values, then follows the input.

    PEFT otherwise creates the adapter on its base's idle meta device and copies saved values into meta (a no-op).
    Its low_cpu_mem_usage path assigns the values but then moves them back to the base's meta device in PEFT 0.20.
    Only the adapter is materialized here, never the expanded base; both book and file routes use this loader.
    """
    from peft import PeftModel
    if getattr(model, "_floating_buffer", None) is None:
        return PeftModel.from_pretrained(model, str(adapter), **limits)
    from peft import PeftConfig, get_peft_model
    config = PeftConfig.from_pretrained(str(adapter))
    if config.peft_type != "LORA":
        return PeftModel.from_pretrained(model, str(adapter), **limits)
    import torch
    from peft.tuners.tuners_utils import BaseTunerLayer
    from warp2.house.held_small.floating_buffer import _first_tensor_device
    config.inference_mode = True
    made = get_peft_model(model, config)
    layers = [part for part in made.modules() if isinstance(part, BaseTunerLayer)]
    for part in layers:
        for name in (*part.adapter_layer_names, *part.other_param_names):
            group = getattr(part, name, None)
            if not isinstance(group, (torch.nn.ModuleDict, torch.nn.ParameterDict)):
                continue
            for key, value in group.items():
                if isinstance(value, torch.nn.Parameter):
                    if value.is_meta:
                        group[key] = torch.nn.Parameter(torch.empty_like(value, device="cpu"),
                                                        requires_grad=value.requires_grad)
                elif any(p.is_meta for p in value.parameters()):
                    value.to_empty(device="cpu")
    # Intention: copy the saved values into real adapter storage; do not assign and then move it back to meta.
    loading = dict(limits, torch_device="cpu", low_cpu_mem_usage=False)
    loaded = made.load_adapter(str(adapter), adapter_name="default", **loading)
    if loaded.missing_keys:
        raise RuntimeError(f"adapter checkpoint is missing saved parameters: {loaded.missing_keys}")

    def follow_input(part, args, kwargs):
        """Intention: LoRA and the streamed base compute on the same execution device, including a card input."""
        device = _first_tensor_device((args, kwargs), fallback="cpu")
        part._move_adapter_to_device_of_base_layer("default", device=device)

    for part in layers:
        part.register_forward_pre_hook(follow_input, with_kwargs=True)
    return made.eval()


class AdapterOn:
    """Intention: one adapter, from the book."""

    def __init__(self, door) -> None:
        """Intention: the door its small form is read through."""
        self.door = door

    def load(self, model, adapter, **limits):
        """Intention: the model with its adapter on; None when the adapter's file must be read instead. `limits`
        (BUILD_LOG 1572) are the limits the model was placed within, handed on to peft so it places nothing past them."""
        from warp2.house.held_small.model_files import model_files
        files = model_files(adapter, ADAPTER, door=self.door)
        tensors = self.door.whole(adapter, files) if files else None
        if tensors is None:
            # Intention (BUILD_LOG 2449; Codex 713): every time the adapter's file is read instead, the log says so and
            # why - before, these two misses left no line, and which way a failed load had come could not be told.
            self.missed(adapter, "its weight file was not found" if not files else "the book holds no whole copy of it")
            return None
        weights = {name: self.door.tensor(kept) for name, kept in tensors.items()}
        if not self.door.still(adapter, files):   # BUILD_LOG 1568: a weight file written again while this was filled may have had its places given away
            self.missed(adapter, "its weight file was written again while it was read from the book")
            return None
        from warp2.house.held_small.book_linear import held_one_at_a_time, shapes_only
        base_asked = shapes_only if values_unused(adapter) else held_one_at_a_time   # BUILD_LOG 2273
        with answered_from(weights), base_asked(model):
            return put_adapter_on(model, adapter, **limits)

    @staticmethod
    def missed(adapter, why: str) -> None:
        """Intention (BUILD_LOG 2449): one line saying the adapter is not put on from its small form, and why; its file
        is read instead (text_runner.py's PeftModel fallback)."""
        SAID.warning("%s adapter not put on from its small form (%s); its file is read", Path(adapter).name, why)


def adapter_from_book(model, adapter, home, **limits):
    """Intention: for the text runner - the adapter put on from its small form, or None to let peft read its file."""
    if not home:
        return None
    from warp2.house.held_small.door import door_of
    try:
        return AdapterOn(door_of(home)).load(model, adapter, **limits)
    except Exception as err:  # fault: ok - the adapter file is the saved copy; the small form is only missed, and said
        # Intention (BUILD_LOG 2266): the miss is said with its trace, so its cause can be found.
        SAID.warning("%s adapter not put on from its small form (%s: %s); its file is read",
                     Path(adapter).name, type(err).__name__, err, exc_info=True)
        return None
