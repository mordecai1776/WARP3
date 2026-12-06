# WARP3/projects/behemoth_eye/eye/held_small/tests/test_every_save_says_its_read_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_every_save_says_its_read_back.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : torch, eye/held_small/door.py (PairDoor.keep_only),
#              eye/held_small/readback.py.
#  Description:
#    Every keep_only save writes one receipt line: the pair's name, the field
#    count, all exact yes/no, how many fields differed and the first. Fails
#    on the old door.py: the success path wrote no receipt at all.
#  User intention (Andrew, 2026-11-10 20:03): "It should not change what it
#    sees just make it all in dehydrated tag forms." Muse-2152's bar.
#    BUILD_LOG 2172.
# ============================================================================
"""Every save says the result of its exact read-back check, in one line."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.door import PairDoor  # noqa: E402
from behemoth_eye.eye.held_small import readback  # noqa: E402


def _pair():
    """Intention: a small saved pair with several fields."""
    return {"name": "s5", "weights": torch.arange(12, dtype=torch.float32).reshape(3, 4), "seen": 12, "rate": 0.25}


def _rows(door):
    """Intention: the receipts kept so far."""
    path = door.small / readback.RECEIPTS
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_save_that_reads_back_the_same_says_so_in_one_line(tmp_path, caplog):
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)
    with caplog.at_level("INFO"):
        door.keep_only(pairs / "one.pt", _pair())
    (row,) = _rows(door)
    assert row["name"] == "one.pt" and row["fields"] == 4 and row["exact"] is True
    assert row["differed"] == 0 and row["first"] == ""
    assert "read back one.pt: 4 fields, all exact yes" in caplog.text
    assert door.kept == 1
    door.close()


def test_a_save_that_differs_names_the_first_field_and_how_many(tmp_path, caplog):
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    door = PairDoor(pairs)
    form = door._form()
    real = form.back_checked   # BUILD_LOG 2739: keep_only reads back through back_checked now

    def changed(handle, placed):
        """Intention: a read-back where two fields came back different."""
        back = real(handle, placed)
        back["weights"] = back["weights"] + 1
        back["rate"] = 0.5
        return back

    form.back_checked = changed
    with caplog.at_level("INFO"):
        door.keep_only(pairs / "two.pt", _pair())
    (row,) = _rows(door)
    assert row["exact"] is False and row["differed"] == 2 and row["first"].startswith("/weights")
    assert "all exact no, 2 differed, first /weights" in caplog.text
    assert (pairs / "two.pt").is_file() and door.read_file == 1  # kept as a whole file instead, as before
    door.close()


def test_a_dict_whose_names_changed_is_one_differing_field():
    check = readback.ReadBack({"a": 1, "b": 2}, {"b": 2, "a": 1})
    assert check.fields == 1 and not check.exact and "order" in check.first


def test_a_save_that_differs_is_raised_in_the_conversation(tmp_path):
    """Muse-2155, BUILD_LOG 2173: an "all exact no" receipt is put before a person in asked/talking.jsonl, with the
    row; a save that reads back the same raises nothing. Fails on the old readback.py: nothing was raised."""
    pairs = tmp_path / "state" / "models" / "eye" / "pairs"
    pairs.mkdir(parents=True)
    door = PairDoor(pairs)
    door.keep_only(pairs / "fine.pt", _pair())
    talking = tmp_path / "state" / "asked" / "talking.jsonl"
    assert not talking.exists()
    form = door._form()
    real = form.back_checked   # BUILD_LOG 2739: keep_only reads back through back_checked now

    def changed(handle, placed):
        """Intention: a read-back where one field came back different."""
        back = real(handle, placed)
        back["rate"] = 0.5
        return back

    form.back_checked = changed
    door.keep_only(pairs / "odd.pt", _pair())
    (turn,) = [json.loads(line) for line in talking.read_text(encoding="utf-8").splitlines()]
    assert turn["who"] == "warp" and turn["system"] is True
    assert "read back odd.pt: 4 fields, all exact no, 1 differed, first /rate" in turn["said"]
    assert json.loads(turn["grounds"].split("receipt ", 1)[1])["name"] == "odd.pt"
    assert (pairs / "odd.pt").is_file()
    door.close()
