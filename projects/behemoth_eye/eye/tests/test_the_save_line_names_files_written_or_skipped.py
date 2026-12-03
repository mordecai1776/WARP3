# WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_names_files_written_or_skipped.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_names_files_written_or_skipped.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2530).
#  Uses      : eye/save_pace.py (ChangedFiles), eye/save_phases.py (SavePhaseLog),
#              eye/piece_json.py (PieceJson), eye/warp_eye.py (source read only); stdlib json, pathlib.
#  Description:
#    Each save's line in save_phases.jsonl names every file the save was
#    asked to write: written whole, or skipped because the bytes were the
#    same, with its bytes and seconds; and the web key's decision. On the old
#    code ChangedFiles has no take_outcomes and add() takes no files/web, so
#    these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 737 via Muse 2927: tell unchanged skips from
#    unavoidable full rewrites before any format change is proposed.
# ============================================================================
import json
from pathlib import Path

from behemoth_eye.eye.piece_json import PieceJson
from behemoth_eye.eye.save_pace import ChangedFiles
from behemoth_eye.eye.save_phases import SavePhaseLog


def _atomic(path, write):
    """Intention: the plainest writer - straight to the path."""
    write(Path(path))


def test_a_file_is_noted_written_then_skipped(tmp_path):
    """Intention: the first write is noted written with its bytes; the same bytes again are noted skipped."""
    changed = ChangedFiles()
    target = tmp_path / "web.json"
    assert changed.write_pieces(target, PieceJson({"a": 1}), _atomic) is True
    first = changed.take_outcomes()
    assert first["web.json"]["written"] is True
    assert first["web.json"]["bytes"] == target.stat().st_size
    assert first["web.json"]["seconds"] >= 0
    assert changed.take_outcomes() == {}
    assert changed.write_pieces(target, PieceJson({"a": 1}), _atomic) is False
    assert changed.take_outcomes()["web.json"]["written"] is False


def test_plain_bytes_are_noted_too(tmp_path):
    """Intention: write() (bytes given whole) notes its file the same way: written, then skipped."""
    changed = ChangedFiles()
    changed.write(tmp_path / "x.bin", b"abc", _atomic)
    assert changed.take_outcomes()["x.bin"]["written"] is True
    changed.write(tmp_path / "x.bin", b"abc", _atomic)
    noted = changed.take_outcomes()["x.bin"]
    assert noted["written"] is False and noted["bytes"] == 3


def test_the_line_holds_files_and_the_web_decision(tmp_path):
    """Intention: files and the web's key decision go on the same save line as the part seconds."""
    files = {"hierarchy.json": {"written": True, "bytes": 10, "seconds": 1.5}}
    assert SavePhaseLog(tmp_path).add({"eye_pt": 1.0}, files=files,
                                      web={"action": "kept", "reason": "same key"}) == ""
    line = json.loads((tmp_path / "save_phases.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert line["files"] == files
    assert line["web"] == {"action": "kept", "reason": "same key"}


def test_the_eye_save_passes_both():
    """Intention: WarpEye._write_all hands its files and the web decision to the log."""
    text = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    assert "files=self.changed.take_outcomes()" in text
    assert 'web={"action": action, "reason": reason}' in text
