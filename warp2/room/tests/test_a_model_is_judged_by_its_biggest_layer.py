# WARP3/warp2/room/tests/test_a_model_is_judged_by_its_biggest_layer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_model_is_judged_by_its_biggest_layer.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/by_the_layer.py, warp2/room/split_load.py,
#              warp2/house/held_small/door.py (DOORS, for a kept small form).
#  Description:
#    A model that streams its layers only ever holds ONE of them, so the room
#    it asks for is its biggest single stored operand - read from a kept small
#    form's book, or from a safetensors header, without loading a thing. A
#    model that still fits whole asks for all of itself, as before; an operand
#    that cannot be read leaves the whole size standing, so an unread number
#    can never shrink a need.
#  User intention (Andrew, 2026-12-17 20:47): "Build it to be able to take
#    anything and judge by the layer."
# ============================================================================
from __future__ import annotations

import json
import struct

from warp2.room.by_the_layer import (biggest_from_the_small_form, biggest_from_the_weight_files, biggest_in_a_book,
                                     biggest_operand, by_the_layer)
from warp2.room.split_load import taken_bytes

MB = 2 ** 20


def _safetensors(path, sizes) -> None:
    """Intention: a safetensors file with a real header and nothing but zeros behind it."""
    header, at = {}, 0
    for name, size in sizes.items():
        header[name] = {"dtype": "F16", "shape": [size // 2], "data_offsets": [at, at + size]}
        at += size
    raw = json.dumps(header).encode("utf-8")
    with open(path, "wb") as writing:
        writing.write(struct.pack("<Q", len(raw)))
        writing.write(raw)
        writing.write(b"\0" * at)


def _book(path, sizes) -> None:
    """Intention: a kept weight file's book, shaped as WeightsForm writes it."""
    tensors = {name: {"place": ["abc", "page-00.bin", 0, size, "<f2", "", 0, ""], "kind": "float16"}
               for name, size in sizes.items()}
    from warp2.record.kept_file import write_kept
    write_kept(path, {"stamp": [sum(sizes.values()), 1], "tensors": tensors})


def test_a_safetensors_header_gives_the_biggest_tensor_without_loading_it(tmp_path):
    """Intention: the biggest operand is read from the header's offsets alone."""
    _safetensors(tmp_path / "model-00001-of-00002.safetensors", {"a": 4 * MB, "b": 16 * MB})
    _safetensors(tmp_path / "model-00002-of-00002.safetensors", {"c": 8 * MB})
    assert biggest_from_the_weight_files(tmp_path) == 16 * MB
    assert biggest_operand(tmp_path) == 16 * MB


def test_a_kept_small_form_gives_the_biggest_tensor(tmp_path, monkeypatch):
    """Intention: a model already kept small is judged from its book, not from files it may no longer have."""
    from warp2.house.held_small import door as door_mod
    home = tmp_path / "small"
    (home / "a_model").mkdir(parents=True)
    _book(home / "a_model" / "model.safetensors.json", {"x": 3 * MB, "y": 11 * MB})
    monkeypatch.setattr(door_mod, "DOORS", {}, raising=False)
    door_mod.door_of(home)
    assert biggest_from_the_small_form(tmp_path / "a_model") == 11 * MB


def test_a_book_that_cannot_be_read_names_no_tensor(tmp_path):
    """Intention: an unreadable book says nought, never a guess."""
    bad = tmp_path / "broken.json"
    bad.write_text("{not json", encoding="utf-8")
    assert biggest_in_a_book(bad) == 0
    assert biggest_in_a_book(tmp_path / "missing.json") == 0


def test_the_biggest_operand_is_scaled_to_the_type_it_loads_as(tmp_path):
    """Intention: a half-size operand loaded as full size asks for twice as much, the same scaling a whole size gets."""
    _safetensors(tmp_path / "model.safetensors", {"a": 10 * MB})
    from warp2.record.kept_file import write_kept
    write_kept(tmp_path / "config.json", {"torch_dtype": "float16"})
    assert by_the_layer(tmp_path, "float16") == 10 * MB
    assert by_the_layer(tmp_path, "float32") == 20 * MB


def test_a_model_that_fits_whole_still_asks_for_all_of_itself(tmp_path):
    """Intention: judging by the layer changes nothing while the model is held whole."""
    _safetensors(tmp_path / "model.safetensors", {"a": 4 * MB, "b": 16 * MB})
    whole = (tmp_path / "model.safetensors").stat().st_size
    assert taken_bytes(tmp_path, "float16", room=whole, card=0) == whole


def test_a_model_too_big_for_the_machine_asks_only_for_its_biggest_layer(tmp_path):
    """Intention: the whole size no longer asks the keeper for room the model never holds at once."""
    _safetensors(tmp_path / "model.safetensors", {"a": 4 * MB, "b": 16 * MB})
    assert taken_bytes(tmp_path, "float16", room=MB, card=0) == 16 * MB


def test_an_unread_biggest_layer_leaves_the_whole_size_standing(tmp_path):
    """Intention: nought is never read as "it fits" - a size nobody could read must not shrink a need."""
    (tmp_path / "model.bin").write_bytes(b"\0" * (20 * MB))
    assert biggest_operand(tmp_path) == 0
    assert taken_bytes(tmp_path, "float16", room=MB, card=0) == 20 * MB
