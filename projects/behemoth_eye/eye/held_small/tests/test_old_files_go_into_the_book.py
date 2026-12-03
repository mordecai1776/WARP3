# WARP3/projects/behemoth_eye/eye/held_small/tests/test_old_files_go_into_the_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_old_files_go_into_the_book.py
#  Used by   : pytest.
#  Uses      : eye/held_small/only_small.py (OnlySmall), door.py (read_beside,
#              read_home, SMALL), same.py (parts); torch.
#  Description:
#    Proves the Eye's old .pt files go into its book and nothing is lost:
#      - every pair file and every file of the Eye's own is taken away, and
#        each reads back from the book the same as its file held;
#      - a file that cannot be read is said and left where it is;
#      - the retired pairs folder is not touched.
#  User intention (Andrew, 2026-11-21 19:10): "then do so" - the Eye from its
#    dehydrated book alone.
# ============================================================================
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.held_small.door import SMALL, read_beside, read_home  # noqa: E402
from behemoth_eye.eye.held_small.only_small import OnlySmall  # noqa: E402
from behemoth_eye.eye.held_small.same import parts  # noqa: E402


def _home() -> Path:
    """Intention: an Eye folder with two pair files, one file of its own, one retired pair and one broken file."""
    home = Path(tempfile.mkdtemp()) / "eye"
    (home / "pairs").mkdir(parents=True)
    (home / "pairs_retired").mkdir()
    for name in ("a", "b"):
        torch.save({"w": torch.randn(4, 3), "name": name, "seen": 3}, home / "pairs" / f"{name}.pt")
    torch.save({"rows": [torch.arange(5)], "note": "kept"}, home / "replay.pt")
    torch.save({"w": torch.ones(2)}, home / "pairs_retired" / "c.1.pt")
    (home / "pairs" / "broken.pt").write_bytes(b"not a torch file")
    return home


def test_every_old_file_goes_into_the_book_and_reads_back_the_same():
    home = _home()
    held = {p: torch.load(p, weights_only=False) for p in [home / "pairs" / "a.pt", home / "pairs" / "b.pt",
                                                           home / "replay.pt"]}
    done = OnlySmall(home, say=lambda *a, **k: None).move()
    assert done["moved"] == 3 and not done["kept_as_files"]
    for path, saved in held.items():
        assert not path.exists()
        back = read_home(path) if path.parent == home else read_beside(path)
        assert back is not None and parts(saved, back) == "", path.name
    assert (home / SMALL / "only_small.json").is_file()
    print("\n  [OK] every old file went into the book and read back the same")


def test_a_broken_file_is_said_and_left_and_the_retired_are_not_touched():
    home = _home()
    done = OnlySmall(home, say=lambda *a, **k: None).move()
    assert [u["file"] for u in done["unread"]] == [str(Path("pairs") / "broken.pt")]
    assert (home / "pairs" / "broken.pt").is_file()
    assert (home / "pairs_retired" / "c.1.pt").is_file()
    print("\n  [OK] a broken file was said and left, and the retired pairs were not touched")
