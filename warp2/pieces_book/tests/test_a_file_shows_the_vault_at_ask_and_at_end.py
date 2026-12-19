# WARP3/warp2/pieces_book/tests/test_a_file_shows_the_vault_at_ask_and_at_end.py
# Pathway   : warp2/pieces_book/tests/test_a_file_shows_the_vault_at_ask_and_at_end.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{parts,vault_way,named,timing}.py; numpy.
# Description: Each file's receipt shows the ways found when it was asked, beside the vault's points then and after
#   its walk (BUILD_LOG 3055, Muse 3963), so "moved to the next file, not lost" can be checked.
# User intention: Andrew (2026-11-09) requires measured compute - a claim on a receipt is measured, not trusted.
"""A file's vault face: points at ask, points at end, how many were added, and the ways found at ask."""
import numpy as np

from warp2.pieces_book import parts, vault_way
from warp2.pieces_book.named import VAULT
from warp2.pieces_book.timing import TimedTurn


def _vault_that_grows(monkeypatch):
    """Intention: a vault that holds 10 more points at every look, as the live vault grows during a walk."""
    grown = {"n": 1000}

    def mark(home):
        """Intention: ten more points at each look."""
        grown["n"] += 10
        return ([1], grown["n"])
    monkeypatch.setattr(vault_way.points, "mark", mark)
    monkeypatch.setattr(vault_way.points, "find", lambda home, new: {int(v): ("p", 0) for v in new[:3]})
    monkeypatch.setattr(vault_way.points, "everything", lambda home: None)
    monkeypatch.setattr(vault_way, "_made_again", lambda got: got)
    monkeypatch.setattr(vault_way, "_nearest", lambda rest: None)
    monkeypatch.setattr(vault_way, "_pieces", lambda rest: None)
    monkeypatch.setattr(vault_way, "_record_yields", lambda new: None)
    monkeypatch.setitem(vault_way._now, "home", "a vault")
    monkeypatch.setitem(vault_way._now, "mark", None)
    monkeypatch.setattr(vault_way, "_asked", set())
    monkeypatch.setattr(vault_way, "_found", {})
    monkeypatch.setattr("warp2.pieces_book.named.forget_same", lambda: None)


def test_the_receipt_shows_the_vault_at_ask_and_at_end(monkeypatch, tmp_path):
    """Intention: the turn's receipt carries one vault_file stage with the points at ask (1010), at end (more), the
    growth between, and the 3 ways found at ask. Fails on the old code, which kept no such stage."""
    _vault_that_grows(monkeypatch)

    def walked(f, ways, named, count):
        """Intention: each part asks the vault, as the real walk does (the vault grows at each ask)."""
        for piece in np.array_split(f, 4):
            vault_way.look(piece)
        return [b"x"], {}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    monkeypatch.setattr(parts, "counts_to_try", lambda fields: [4])
    f = np.arange(10 ** 12, 10 ** 12 + 40, dtype=np.int64)
    with TimedTurn(tmp_path) as turn:
        parts.write_parts(f, [], (VAULT,))
    faces = [e["detail"] for e in turn.events if e["stage"] == "vault_file"]
    assert len(faces) == 1
    face = faces[0]
    assert face["points_at_ask"] == 1010
    assert face["points_at_end"] > face["points_at_ask"]
    assert face["added_during_walk"] == face["points_at_end"] - face["points_at_ask"]
    assert face["ways_found_at_ask"] == 3
    assert face["fields"] == 40
    assert "not the vault getting worse" in face["note"]
    assert face["added_found_later"].startswith("not counted")


def test_no_vault_named_no_face(tmp_path, monkeypatch):
    """Intention: a file kept without the vault gets no vault face, and asks nothing."""
    monkeypatch.setattr(parts, "walk_parts", lambda f, ways, named, count: ([b"x"], {}, "state"))
    monkeypatch.setattr(parts, "counts_to_try", lambda fields: [1])
    with TimedTurn(tmp_path) as turn:
        parts.write_parts(np.arange(5, dtype=np.int64), [], ())
    assert not [e for e in turn.events if e["stage"] == "vault_file"]
