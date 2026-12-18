# WARP3/warp2/room/split_load.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/split_load.py
#  Used by   : warp2/models/backends.py (direct_model: a Hugging Face model
#              loaded to answer).
#  Uses      : warp2/room/mine.py (the room this process was given);
#              warp2/room/by_the_layer.py (the biggest single stored
#              operand, for a model that streams); torch
#              (the card's free memory, only when torch is already used);
#              warp2/record/kept_file.py (the model's config.json); stdlib
#              pathlib.
#  Description:
#    A MODEL LOADED TO FIT WHAT THIS MACHINE HAS, THE AIRLLM WAY. Its size is
#    measured from its weight files and the type it is loaded as; then:
#      - it fits on the card's free memory: all on the card;
#      - it fits on the card and the room together: split between them, layer
#        by layer, as much on the card as it has free;
#      - it does not fit even then: the rest stays on disk and each layer is
#        read in only while it is used (accelerate's disk offload, into
#        state/room/offload/<model>/), so a model bigger than the machine still
#        answers - slowly, but whole.
#    With no card, the room alone decides between all in memory and from disk.
#    Every size is measured when the model is loaded; nothing is set.
#    A MODEL THAT STREAMS IS JUDGED BY ITS BIGGEST LAYER, NOT BY ITS WHOLE SIZE
#    (BUILD_LOG below, 2026-12-17). `taken_bytes` is what the model really asks
#    of the room as it will be loaded: its whole size while it is held whole,
#    and its biggest single stored operand once its layers are read one at a
#    time - so a model larger than the machine no longer asks the keeper to put
#    every other model down for room it will never hold at once.
#  User intention (Andrew, 2026-11-09 17:45): "adapt this to the gui and all of
#    the models with a splitting the way air llm does or something similar."
#    18:37: "if it doesn't have enough, it needs to adjust. If it has more, it
#    needs to adjust to that." (BUILD_LOG 1482.)
#    2026-12-17 20:45: "Then we need to change the house to take bigger models
#    and have it work like deepseek in air llm ways." 20:47: "Build it to be
#    able to take anything and judge by the layer."
# ============================================================================
"""Where a model's layers go: the card, the room, or disk, by what this machine has free now."""
from __future__ import annotations

from pathlib import Path

# Intention: the weight files a Hugging Face model folder holds.
WEIGHT_FILES = ("*.safetensors", "*.bin", "*.pt")

# Intention: bytes per number for the types a model's config can name.
TYPE_BYTES = {"float32": 4, "float": 4, "float16": 2, "half": 2, "bfloat16": 2, "int8": 1}


def weight_bytes(folder) -> int:
    """Intention: the size of the model's weight files on disk, or from their small forms when only those are kept."""
    folder = Path(folder)
    on_disk = sum(f.stat().st_size for pattern in WEIGHT_FILES for f in folder.glob(pattern) if f.is_file())
    if on_disk:
        return on_disk
    from warp2.house.held_small.door import DOORS, safe
    from warp2.record.kept_file import UnreadableKept, read_kept
    for door in DOORS.values():
        kept_dir = door.home / safe(folder.name)
        if not kept_dir.is_dir():
            continue
        total = 0
        for item in kept_dir.glob("*.json"):
            try:
                stamp = (read_kept(item, {}) or {}).get("stamp") or []
                if stamp:
                    total += int(stamp[0])
            except (UnreadableKept, ValueError, TypeError):
                continue
        if total:
            return total
    return 0


def loaded_bytes(folder, load_as: str) -> int:
    """Intention: the model's size in memory - its files, scaled from the type it was saved as to the type it loads as."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        config = read_kept(Path(folder) / "config.json", {})
    except UnreadableKept:  # fault: ok - a config that cannot be read says nothing of the type; the files' size stands
        config = {}
    saved = str((config if isinstance(config, dict) else {}).get("torch_dtype") or "")
    size = weight_bytes(folder)
    if saved in TYPE_BYTES and load_as in TYPE_BYTES:
        size = size * TYPE_BYTES[load_as] // TYPE_BYTES[saved]
    return size


def card_free() -> int:
    """Intention: the first card's free memory now; nought with no card."""
    try:
        import torch
        if not torch.cuda.is_available():
            return 0
        free, _total = torch.cuda.mem_get_info(0)
        return int(free)
    except Exception:  # fault: ok - a card that cannot be read is treated as no card
        return 0


def taken_bytes(folder, load_as: str, room: int | None = None, card: int | None = None) -> int:
    """Intention: what the model really asks of the room AS IT WILL BE LOADED - its whole size while it is held
    whole, its biggest single stored operand once its layers are read one at a time. A biggest operand that cannot
    be read leaves the whole size standing, so an unread size never shrinks a need."""
    from warp2.room.by_the_layer import by_the_layer
    from warp2.room.mine import my_room
    whole = loaded_bytes(folder, load_as)
    room = my_room() if room is None else int(room)
    card = card_free() if card is None else int(card)
    if whole <= card + room:
        return whole
    return by_the_layer(folder, load_as) or whole


def placement(folder, load_as: str, offload_home, room: int | None = None, card: int | None = None) -> dict:
    """{"where", "kwargs"}: where the layers go and what from_pretrained is told, from what is free now. A placement
    that streams also says "by_the_layer" - the biggest single stored operand - so what it asks of the room is the
    layer it holds, not the model it never holds whole."""
    from warp2.room.mine import my_room
    size = loaded_bytes(folder, load_as)
    room = my_room() if room is None else int(room)
    card = card_free() if card is None else int(card)
    if card and size <= card:
        return {"where": "card", "size": size, "kwargs": {"device_map": "auto"}}
    memory = ({0: card} if card else {}) | {"cpu": room}
    if size <= card + room:
        return {"where": "card and memory" if card else "memory", "size": size,
                "kwargs": {"device_map": "auto", "max_memory": memory} if card else {}}
    folder_out = Path(offload_home) / Path(folder).name
    folder_out.mkdir(parents=True, exist_ok=True)
    from warp2.room.by_the_layer import by_the_layer
    return {"where": "split to disk", "size": size, "by_the_layer": by_the_layer(folder, load_as),
            "kwargs": {"device_map": "auto", "max_memory": memory, "offload_folder": str(folder_out),
                       "offload_state_dict": True}}
