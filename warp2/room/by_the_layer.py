# WARP3/warp2/room/by_the_layer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/by_the_layer.py
#  Used by   : warp2/room/split_load.py (what a model takes as it will be
#              loaded); warp2/house/text_runner.py (its need, by way of
#              split_load.taken_bytes).
#  Uses      : warp2/house/held_small/door.py (DOORS, safe - where a model's
#              small form is kept); warp2/record/kept_file.py (reading a kept
#              book); stdlib json, pathlib, struct.
#  Description:
#    A MODEL JUDGED BY ITS BIGGEST LAYER, NOT BY ITS WHOLE SIZE. When a model
#    runs layer by layer - each layer's weight read only while it computes and
#    let go after (warp2/house/held_small/book_linear.py, and accelerate's disk
#    offload in split_load) - the room it truly asks for is its BIGGEST SINGLE
#    STORED OPERAND, not every layer at once. That number is read without
#    loading anything:
#      - from the small form: each kept weight file's book names every tensor's
#        place, and the fourth part of a place is that tensor's bytes;
#      - from the weight files: a safetensors file begins with the length of
#        its header, then the header names each tensor's two offsets, and the
#        space between them is that tensor's bytes.
#    Nothing readable means nought, and the caller keeps its whole-size
#    judgement - a size that cannot be read must not shrink a need.
#  User intention (Andrew, 2026-12-17 20:45): "Then we need to change the house
#    to take bigger models and have it work like deepseek in air llm ways."
#    20:47: "Build it to be able to take anything and judge by the layer."
# ============================================================================
"""The biggest single stored operand of a model - what a layer-by-layer load really asks of the room."""
from __future__ import annotations

import json
import struct
from pathlib import Path

# Intention: the weight files a header can be read from, in the order they are looked for.
HEADED = ("*.safetensors",)

# Intention: how many bytes at the front of a safetensors file hold the header's own length.
HEADER_LENGTH_BYTES = 8  # fault: ok - the safetensors format's own count, not a choice of ours

# Intention: where a tensor's bytes sit in a kept place (see WeightsForm) - the place's fourth part.
PLACE_BYTES = 3  # fault: ok - the kept place's own shape, not a choice of ours


def biggest_in_a_book(kept) -> int:
    """Intention: the biggest tensor named by one kept weight file's book; nought when none can be read."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        said = read_kept(Path(kept), {}) or {}
    except (UnreadableKept, ValueError, TypeError):  # fault: ok - an unreadable book names no tensor
        return 0
    if not isinstance(said, dict):
        return 0
    tensors = said.get("tensors")
    if not isinstance(tensors, dict):
        return 0
    biggest = 0
    for named in tensors.values():
        if not isinstance(named, dict):
            continue
        place = named.get("place")
        if isinstance(place, (list, tuple)) and len(place) > PLACE_BYTES:
            try:
                biggest = max(biggest, int(place[PLACE_BYTES]))
            except (ValueError, TypeError):  # fault: ok - a place that does not say its bytes says nothing
                continue
    return biggest


def biggest_from_the_small_form(folder) -> int:
    """Intention: the biggest tensor of a model as its small form holds it; nought when no small form is kept."""
    from warp2.house.held_small.door import DOORS, safe
    folder = Path(folder)
    biggest = 0
    for door in DOORS.values():
        kept_dir = door.home / safe(folder.name)
        if not kept_dir.is_dir():
            continue
        for item in kept_dir.glob("*.json"):
            biggest = max(biggest, biggest_in_a_book(item))
    return biggest


def biggest_in_a_file(file) -> int:
    """Intention: the biggest tensor inside one safetensors file, read from its header alone; nought when the
    header cannot be read. Nothing is loaded - only the first bytes of the file."""
    try:
        with open(file, "rb") as reading:
            front = reading.read(HEADER_LENGTH_BYTES)
            if len(front) < HEADER_LENGTH_BYTES:
                return 0
            length = struct.unpack("<Q", front)[0]
            header = json.loads(reading.read(int(length)).decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError, struct.error):  # fault: ok - an unread header names no tensor
        return 0
    if not isinstance(header, dict):
        return 0
    biggest = 0
    for name, named in header.items():
        if name == "__metadata__" or not isinstance(named, dict):
            continue
        offsets = named.get("data_offsets")
        if isinstance(offsets, (list, tuple)) and len(offsets) == 2:
            try:
                biggest = max(biggest, int(offsets[1]) - int(offsets[0]))
            except (ValueError, TypeError):  # fault: ok - offsets that are not numbers say nothing
                continue
    return biggest


def biggest_from_the_weight_files(folder) -> int:
    """Intention: the biggest tensor across a model folder's weight files, headers only; nought when none are read."""
    folder = Path(folder)
    biggest = 0
    for pattern in HEADED:
        for file in folder.glob(pattern):
            if file.is_file():
                biggest = max(biggest, biggest_in_a_file(file))
    return biggest


def biggest_operand(folder) -> int:
    """Intention: the biggest single stored operand of a model, from whichever of its two forms can say so;
    nought when neither can - and nought must never be read as "it fits"."""
    folder = Path(folder)
    return biggest_from_the_small_form(folder) or biggest_from_the_weight_files(folder)


def by_the_layer(folder, load_as: str) -> int:
    """Intention: the biggest operand as the type it loads as, the same scaling a whole size is given
    (split_load.loaded_bytes); nought when the operand cannot be read."""
    from warp2.record.kept_file import UnreadableKept, read_kept
    from warp2.room.split_load import TYPE_BYTES
    biggest = biggest_operand(folder)
    if not biggest:
        return 0
    try:
        config = read_kept(Path(folder) / "config.json", {})
    except UnreadableKept:  # fault: ok - a config that cannot be read says nothing of the type
        config = {}
    saved = str((config if isinstance(config, dict) else {}).get("torch_dtype") or "")
    if saved in TYPE_BYTES and load_as in TYPE_BYTES:
        biggest = biggest * TYPE_BYTES[load_as] // TYPE_BYTES[saved]
    return biggest
