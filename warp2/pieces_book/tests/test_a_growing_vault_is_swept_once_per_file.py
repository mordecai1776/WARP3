# WARP3/warp2/pieces_book/tests/test_a_growing_vault_is_swept_once_per_file.py
# Pathway   : warp2/pieces_book/tests/test_a_growing_vault_is_swept_once_per_file.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{parts,vault_way,named}.py; numpy.
# Description: A vault that grows while a file's parts are walked is still swept once for the file (BUILD_LOG 3052).
# User intention: Andrew (2026-11-20 15:20) "keeping only what is needed out of storage as needed" - a step the
#   whole loop waits on must not read the same storage again for every part because the vault grew meanwhile.
"""While one file's parts are walked, the vault's growth does not make each part sweep it again."""
import numpy as np

from warp2.pieces_book import parts, vault_way
from warp2.pieces_book.named import VAULT


def _vault_that_grows(monkeypatch, sweeps):
    """Intention: a vault whose mark changes at every ask, as the live vault's newest block is rewritten; the
    sweeps it is asked for are noted, nothing is read."""
    grown = {"n": 0}

    def mark(home):
        """Intention: a new mark at every ask - the vault grew."""
        grown["n"] += 1
        return ([1], grown["n"])
    monkeypatch.setattr(vault_way.points, "mark", mark)
    monkeypatch.setattr(vault_way.points, "find", lambda home, new: {})
    monkeypatch.setattr(vault_way.points, "everything", lambda home: None)
    monkeypatch.setattr(vault_way, "_nearest", lambda rest: sweeps.append(("near", rest.size)))
    monkeypatch.setattr(vault_way, "_pieces", lambda rest: sweeps.append(("pieces", rest.size)))
    monkeypatch.setattr(vault_way, "_record_yields", lambda new: None)
    monkeypatch.setitem(vault_way._now, "home", "a vault")
    monkeypatch.setitem(vault_way._now, "mark", None)
    monkeypatch.setattr(vault_way, "_asked", set())
    monkeypatch.setattr("warp2.pieces_book.named.forget_same", lambda: None)


def test_parts_walked_while_the_vault_grows_sweep_nothing(monkeypatch):
    """Intention: the file is asked once; its 20 parts, walked while the vault grows at every ask, sweep nothing.
    Fails on the old code, where each growth cleared every asked number and each part swept again."""
    sweeps = []
    _vault_that_grows(monkeypatch, sweeps)

    def walked(f, ways, named, count):
        """Intention: each part asks the vault for its own fields, as the real walk does."""
        for piece in np.array_split(f, 20):
            vault_way.look(piece)
        return [b"x"], {}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    monkeypatch.setattr(parts, "counts_to_try", lambda fields: [20])
    f = np.arange(10 ** 12, 10 ** 12 + 400, dtype=np.int64)
    parts.write_parts(f, [], (VAULT,))
    assert [s[0] for s in sweeps] == ["near", "pieces"]


def test_the_next_file_after_the_hold_sees_the_growth(monkeypatch):
    """Intention: once the hold ends, an ask sees the vault grew and asks its numbers again (BUILD_LOG 2234)."""
    sweeps = []
    _vault_that_grows(monkeypatch, sweeps)
    f = np.arange(10 ** 12, 10 ** 12 + 400, dtype=np.int64)
    vault_way.look(f)
    with vault_way.HeldMark():
        vault_way.look(f)
    assert len(sweeps) == 2
    vault_way.look(f)
    assert len(sweeps) == 4
