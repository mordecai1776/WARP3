# WARP3/projects/behemoth_eye/eye/tests/test_two_saves_never_share_a_temporary_file.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_two_saves_never_share_a_temporary_file.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/own_temporary.py (own_temporary), eye/save_pace.py
#              (ChangedFiles), eye/warp_eye.py (_atomic, the move the warp
#              itself uses); threading.
#  Description:
#    Two saves of the same file at the same moment each write a temporary
#    file of their own, so the file left in place is one whole version,
#    never a mix of both (BUILD_LOG 1638: hierarchy.json was left with a
#    stray "}" and train_pairs failed reading it, 2026-11-14 09:38 UTC).
#  User intention (Andrew, 2026-10-16): get everything in working order.
# ============================================================================
from __future__ import annotations

import json
import threading

from projects.behemoth_eye.eye.own_temporary import own_temporary
from projects.behemoth_eye.eye.save_pace import ChangedFiles


class _MadeAsItGoes:
    """Intention: a file made as it goes (like hierarchy.json), that waits mid-write until the other save is too."""

    once = True

    def __init__(self, text: str, meeting: threading.Barrier):
        self.text = text.encode("utf-8")
        self.meeting = meeting

    def pieces(self):
        """Intention: the first half, a wait for the other writer, then the rest."""
        half = len(self.text) // 2
        yield self.text[:half]
        self.meeting.wait(timeout=10)
        yield self.text[half:]


def test_each_thread_has_its_own_temporary_name(tmp_path):
    """Intention: the name ends as before and differs from one thread to the next."""
    target = tmp_path / "hierarchy.json"
    names = []
    worker = threading.Thread(target=lambda: names.append(own_temporary(target)))
    worker.start()
    worker.join()
    names.append(own_temporary(target))
    assert names[0] != names[1]
    assert all(name.name.endswith(".tmp") and name.parent == tmp_path for name in names)
    assert own_temporary(target, ".pieces").name.endswith(".pieces")


def test_two_saves_at_once_leave_one_whole_file(tmp_path):
    """Intention: the old shared "hierarchy.json.pieces" left a torn file; now one whole version stays.

    The move into place is warp_eye._atomic, the one the warp's own saves use (warp_eye.py: write_pieces(...,
    _atomic)). BUILD_LOG 1640: a bare os.replace here was refused on Windows (PermissionError, two moves onto
    one file at once) - a fault of the test's own stand-in, not of the warp; _atomic waits through that refusal.
    """
    from projects.behemoth_eye.eye.warp_eye import _atomic

    target = tmp_path / "hierarchy.json"
    meeting = threading.Barrier(2)
    long_text = json.dumps({"written": 1794648368.180924, "rows": list(range(500))})
    short_text = json.dumps({"written": 1794648368.18092, "rows": list(range(500))})
    errors = []

    def save(text):
        try:
            ChangedFiles().write_pieces(target, _MadeAsItGoes(text, meeting), _atomic)
        except Exception as exc:  # noqa: BLE001 - the failure is what the test reports
            errors.append(exc)

    workers = [threading.Thread(target=save, args=(text,)) for text in (long_text, short_text)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=30)
    assert errors == []
    assert target.read_text(encoding="utf-8") in (long_text, short_text)
    json.loads(target.read_text(encoding="utf-8"))
    assert list(tmp_path.glob("*.pieces")) == []
    assert list(tmp_path.glob("*.tmp")) == []


def test_the_eyes_atomic_write_uses_its_own_temporary_and_cleans_up(tmp_path):
    """Intention: warp_eye._atomic writes under this writer's own name, and a failed write leaves nothing behind."""
    from projects.behemoth_eye.eye.warp_eye import _atomic

    target = tmp_path / "parts.json"
    used = []

    def write(temporary):
        used.append(temporary)
        temporary.write_text("{}", encoding="utf-8")

    _atomic(target, write)
    assert used == [own_temporary(target)]
    assert target.read_text(encoding="utf-8") == "{}"

    def broken(temporary):
        temporary.write_text("{", encoding="utf-8")
        raise RuntimeError("cut off")

    try:
        _atomic(target, broken)
    except RuntimeError:
        pass
    assert target.read_text(encoding="utf-8") == "{}"
    assert list(tmp_path.glob("*.tmp")) == []
