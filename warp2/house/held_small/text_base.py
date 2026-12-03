# WARP3/warp2/house/held_small/text_base.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/text_base.py
#  Used by   : warp2/house/text_runner.py (the base model of a language
#              model the house loads), tests/.
#  Uses      : warp2/house/held_small/{door,filled,model_files,small_fill}.py; transformers,
#              accelerate, torch (only when a model is loaded).
#  Description:
#    A LANGUAGE MODEL LOADED FROM ITS SMALL FORM. The model is built empty
#    from its config, its layers are given their places (all on the card, or
#    split between the card and memory by the room handed in), and it is
#    filled from the tensor book a tensor at a time. It is then the same
#    model the weight files give: the same kind, the same tied parts, the
#    same way of writing an answer (its generation config). None is handed
#    back - and the weight files are read as before - when the model has no
#    small form that still matches its files, when part of it would have to
#    wait on disk, or when the filling does not come out whole; each of these
#    is said in the log with its reason, and so is a load that worked
#    (BUILD_LOG 2267).
#    BUILD_LOG 1600c: asked for the small form (`TextBase(door, small=True)`),
#    a layer whose weight the book keeps as its distinct rows is put in as a
#    layer RUN from those rows (small_fill.py) - used in its dehydrated form.
#  User intention (Andrew, 2026-11-12 09:09): "We need to get the internal
#    models all of them stored and working from the dehydrated tag form".
#    (BUILD_LOG 1562.)
#    BUILD_LOG 2275: `small_use` also says which loader the base went through
#    (`floating_buffer`: True when layers wait on disk and are streamed in by
#    FloatingLayerBuffer), so the house's line names the real path (Codex 625).
# ============================================================================
"""A language model built empty and filled from its small form; None when its weight files must be read."""
from __future__ import annotations

import logging
from pathlib import Path

SAID = logging.getLogger(__name__)

# Intention: how the placement (warp2/room/split_load.py) names a model that does not fit the card and memory.
TO_DISK = "split to disk"


def loaded_by(device_map: dict, said=None) -> dict:
    """Intention (BUILD_LOG 2275, Codex 625): what one load came to, with the loader path named - `floating_buffer`
    is True when any layer was placed on disk (streamed in by FloatingLayerBuffer), False when the model was filled
    in place; the small-fill counts (`said`), when there are any, ride beside it unchanged."""
    used = dict(said) if isinstance(said, dict) else {}
    used["floating_buffer"] = any(str(where) == "disk" for where in (device_map or {}).values())
    return used


def weight_files(folder, door=None) -> list:
    """Intention: the weight files a language model is loaded from (its index's shards, or its one file)."""
    from warp2.house.held_small.model_files import model_files
    return model_files(folder, door=door)


class TextBase:
    """Intention: one language model's base, from the book."""

    def __init__(self, door, small: bool = False) -> None:
        """Intention: the door its small form is read through; and whether layers the book keeps as distinct rows are
        to be run from those rows, including frozen base layers underneath an adapter."""
        self.door = door
        self.small = bool(small)

    def places(self, model, kind, placed: dict) -> dict:
        """Intention: where each part of the model goes, from the placement already measured."""
        import torch
        asked = placed.get("kwargs") or {}
        if "max_memory" in asked:
            from accelerate import infer_auto_device_map
            return dict(infer_auto_device_map(model, max_memory=asked["max_memory"], dtype=kind,
                                              no_split_module_classes=getattr(model, "_no_split_modules", None)))
        return {"": 0 if asked.get("device_map") == "auto" and torch.cuda.is_available() else "cpu"}

    def load(self, path, load_as: str, placed: dict):
        """Intention: the model, filled and placed (streaming offloaded layers from the book when split to disk);
        None when its weight files must be read instead. Asked for the small form (BUILD_LOG 1600c), layers whose
        weights the book keeps as distinct rows are run from those rows; what that came to is left on the model
        (`small_use`)."""
        files = weight_files(path, door=self.door)
        tensors = self.door.whole(path, files) if files else None
        asked = placed.get("kwargs") or {}
        if not files:
            return self.skipped(path, "no weight files found")
        if tensors is None:
            return self.skipped(path, "no small form that still matches its weight files")
        if placed.get("where") == TO_DISK and "max_memory" not in asked:
            return self.skipped(path, "placed to disk with no memory limits handed in")
        import torch
        from accelerate import dispatch_model, init_empty_weights
        from transformers import AutoConfig, AutoModelForCausalLM, GenerationConfig
        from warp2.house.held_small.filled import Filled
        from warp2.house.held_small.floating_buffer import FloatingLayerBuffer
        kind = getattr(torch, load_as)
        config = AutoConfig.from_pretrained(str(path))
        with init_empty_weights():
            model = AutoModelForCausalLM.from_config(config, torch_dtype=kind)
        model.tie_weights()
        device_map = self.places(model, kind, placed)
        if any(str(where) == "disk" for where in device_map.values()):
            FloatingLayerBuffer(self.door, tensors, kind, device_map).fill_and_attach(model)
            model.small_use = loaded_by(device_map)
            if not self.door.still(path, files):
                return self.skipped(path, "a weight file was written again while it was filled")
        else:
            filled = Filled(self.door)
            taker = None
            if self.small:
                from warp2.house.held_small.small_fill import SmallFill
                taker = SmallFill(self.door, model, kind, device_map)
            filled.fill(model, tensors, kind, device_map, small=taker)
            model.tie_weights()
            filled.whole(model)
            if taker is not None:
                # Intention (BUILD_LOG 2275): the counts, with the loader path named (filled in place, no disk hooks).
                model.small_use = loaded_by(device_map, taker.said())
            if not self.door.still(path, files):   # BUILD_LOG 1568: a weight file written again while this was filled may have had its places given away
                return self.skipped(path, "a weight file was written again while it was filled")
            if len(set(device_map.values())) == 1:
                model = model.to(next(iter(device_map.values())))
            else:
                model = dispatch_model(model, device_map=device_map)
        # Intention (BUILD_LOG 2267): a small-form load is said as plainly as a miss, with the way it was filled.
        SAID.warning("%s loaded from its small form (%s; %d places)", Path(path).name,
                     "streamed from the book, part on disk" if any(str(w) == "disk" for w in device_map.values())
                     else ("layers run from their kept rows" if self.small else "filled whole from the book"),
                     len(set(map(str, device_map.values()))))
        model.config.name_or_path = str(path)
        if model.can_generate() and (Path(path) / "generation_config.json").is_file():
            model.generation_config = GenerationConfig.from_pretrained(str(path))
        return model.eval()


    @staticmethod
    def skipped(path, why: str):
        """Intention (BUILD_LOG 2267): no small-form load goes back to the weight files without saying why - the
        house's log is how anyone sees whether the models run from their dehydrated form (Andrew 2026-11-12)."""
        SAID.warning("%s not loaded from its small form (%s); its weight files are read", Path(path).name, why)
        return None


def base_from_book(path, load_as: str, placed: dict, home, small: bool = True):
    """Intention: for the text runner - the base model from its small form, or None to read its weight files. A
    filling that fails is said and the files are read; the files are the saved copy. `small` (BUILD_LOG 1600c) asks
    for layers kept as distinct rows to be run from them; this is the default for every production caller."""
    if not home:
        return None
    from warp2.house.held_small.door import door_of
    try:
        return TextBase(door_of(home), small=small).load(path, load_as, placed)
    except Exception as err:  # fault: ok - the weight files are the saved copy; the small form is only missed, and said
        # Intention (BUILD_LOG 2266): the miss is said with its trace, so its cause can be found.
        SAID.warning("%s not loaded from its small form (%s: %s); its weight files are read",
                     Path(path).name, type(err).__name__, err, exc_info=True)
        return None
