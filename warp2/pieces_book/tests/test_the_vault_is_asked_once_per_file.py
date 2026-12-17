# WARP3/warp2/pieces_book/tests/test_the_vault_is_asked_once_per_file.py
# Pathway   : warp2/pieces_book/tests/test_the_vault_is_asked_once_per_file.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/{parts,vault_way,named}.py; numpy.
# Description: A file walked in parts sweeps the vault once for the whole file, not once per part (BUILD_LOG 3030).
# User intention: Andrew (2026-11-20 15:20) "keeping only what is needed out of storage as needed" - a step the
#   whole loop waits on must not read the same storage twenty times for one file.
"""The vault is asked for a file's fields once, before its parts are walked; the parts then sweep nothing."""
import numpy as np

from warp2.pieces_book import parts, vault_way
from warp2.pieces_book.named import VAULT


def test_the_whole_file_is_asked_before_any_part_is_walked(monkeypatch):
    """Intention: with the vault among the named ways, the first ask holds every field of the file, before the
    first walk; without it, the vault is not asked at all. Fails on the old code, which asked only per part."""
    seen = []
    monkeypatch.setattr(vault_way, "look", lambda f: seen.append(("look", np.asarray(f).copy())) or 0)

    def walked(f, ways, named, count):
        """Intention: a walk that only notes when it ran."""
        seen.append(("walk", count))
        return [b"x"], {}, "state"
    monkeypatch.setattr(parts, "walk_parts", walked)
    f = np.arange(1, 300, dtype=np.int64)
    parts.write_parts(f, [], (VAULT,))
    assert seen[0][0] == "look" and np.array_equal(seen[0][1], f)
    assert [s[0] for s in seen].count("look") == 1 and seen[1][0] == "walk"
    seen.clear()
    parts.write_parts(f, [], ())
    assert all(s[0] == "walk" for s in seen)


def test_a_part_asked_after_its_file_sweeps_nothing(monkeypatch):
    """Intention: once the file was asked, a part's own ask finds every field already asked and runs no sweep -
    the measured cost (one disk sweep per ask) is paid once."""
    sweeps = []
    monkeypatch.setattr(vault_way.points, "mark", lambda home: (1, 1))
    monkeypatch.setattr(vault_way.points, "find", lambda home, new: {})
    monkeypatch.setattr(vault_way.points, "everything", lambda home: None)
    monkeypatch.setattr(vault_way, "_nearest", lambda rest: sweeps.append(("near", rest.size)))
    monkeypatch.setattr(vault_way, "_pieces", lambda rest: sweeps.append(("pieces", rest.size)))
    monkeypatch.setattr(vault_way, "_record_yields", lambda new: None)
    monkeypatch.setitem(vault_way._now, "home", "a vault")
    monkeypatch.setitem(vault_way._now, "mark", None)
    monkeypatch.setattr(vault_way, "_asked", set())
    f = np.arange(10 ** 12, 10 ** 12 + 400, dtype=np.int64)
    vault_way.look(f)
    assert [s[0] for s in sweeps] == ["near", "pieces"]
    sweeps.clear()
    for piece in np.array_split(f, 20):
        vault_way.look(piece)
    assert sweeps == []
