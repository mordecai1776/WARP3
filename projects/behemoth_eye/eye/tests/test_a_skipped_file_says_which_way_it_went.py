# WARP3/projects/behemoth_eye/eye/tests/test_a_skipped_file_says_which_way_it_went.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_skipped_file_says_which_way_it_went.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2532).
#  Uses      : eye/save_pace.py (ChangedFiles), eye/piece_json.py (PieceJson); stdlib pathlib.
#  Description:
#    Each file noted on a save line says which way it went - "temporary"
#    (made beside its place in one pass; a skip still wrote its bytes once),
#    "pieces" or "bytes" - and whether the file on disk was read to
#    fingerprint it. On the old code the note has no "way" or
#    "disk_checked", so these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 739 via Muse 2934: tell construction, digest and
#    temporary-file work apart before choosing an optimization.
# ============================================================================
from pathlib import Path

from behemoth_eye.eye.piece_json import PieceJson
from behemoth_eye.eye.save_pace import ChangedFiles


def _atomic(path, write):
    """Intention: the plainest writer - straight to the path."""
    write(Path(path))


class _Once:
    """Intention: a file made as it goes (once=True), like the Eye's big maps."""
    once = True

    def __init__(self, data: bytes) -> None:
        """Intention: the bytes it will give."""
        self.data = data

    def pieces(self):
        """Intention: the bytes in two pieces."""
        yield self.data[:2]
        yield self.data[2:]


def test_a_made_as_it_goes_skip_says_temporary(tmp_path):
    """Intention: a skip on the temporary-file path says so, and leaves no temporary file behind."""
    changed = ChangedFiles()
    target = tmp_path / "maps.json"
    assert changed.write_pieces(target, _Once(b"abcdef"), _atomic) is True
    first = changed.take_outcomes()["maps.json"]
    assert first["way"] == "temporary" and first["disk_checked"] is True
    assert changed.write_pieces(target, _Once(b"abcdef"), _atomic) is False
    again = changed.take_outcomes()["maps.json"]
    assert again["way"] == "temporary" and again["written"] is False and again["disk_checked"] is False
    assert sorted(p.name for p in tmp_path.iterdir()) == ["maps.json"]


def test_pieces_and_bytes_say_their_way(tmp_path):
    """Intention: a pieced file says "pieces", a whole one "bytes"."""
    changed = ChangedFiles()
    changed.write_pieces(tmp_path / "w.json", PieceJson({"a": 1}), _atomic)
    changed.write(tmp_path / "x.bin", b"abc", _atomic)
    noted = changed.take_outcomes()
    assert noted["w.json"]["way"] == "pieces"
    assert noted["x.bin"]["way"] == "bytes"


def test_the_first_skip_reads_the_disk_later_ones_do_not(tmp_path):
    """Intention: a fresh writer fingerprints the file on disk once (disk_checked), then trusts its digest."""
    (tmp_path / "x.bin").write_bytes(b"abc")
    changed = ChangedFiles()
    assert changed.write(tmp_path / "x.bin", b"abc", _atomic) is False
    assert changed.take_outcomes()["x.bin"]["disk_checked"] is True
    assert changed.write(tmp_path / "x.bin", b"abc", _atomic) is False
    assert changed.take_outcomes()["x.bin"]["disk_checked"] is False
