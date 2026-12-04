# WARP3/warp2/room/tests/test_the_first_upgraded_tensor_is_read_back_by_a_fresh_process.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_first_upgraded_tensor_is_read_back_by_a_fresh_process.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/room/eye_book_readback_job.py, projects/behemoth_eye/eye/held_small/upkeep.py (one_turn),
#              projects/behemoth_eye/eye/held_small/book.py (TensorBook); numpy; (stdlib) json, subprocess, sys.
#  Description:
#    BUILD_LOG 2591. A real book is made smaller by the warp's own turn; the turn names the first tensor it made
#    smaller; that turn owes it a read-back; the odd job reads it back from the book reopened (and a separate
#    Python process does the same) and keeps the tensor's identity, the book's upgrade count and the expected and
#    read hash beside the turn's gain line. The read-back waits while its writer is running.
#  User intention: Codex 768 via Muse 3041 (a contact's bar, accepted by protocol) - a durable readback, tied to
#    the exact unit, by a fresh process after the writer ended.
# ============================================================================
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from projects.behemoth_eye.eye.held_small.book import TensorBook
from projects.behemoth_eye.eye.held_small.upkeep import one_turn
from warp2.room import eye_book_readback_job as job
from warp2.room.eye_book_readback_job import DONE, OWED, EyeBookReadBack, first_unit, owe, read_back

ROOT = Path(__file__).resolve().parents[3]


def _turned(tmp_path):
    """Intention: a book of trained-looking weights, one turn of the warp's own keeping done on it, then closed."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    for seed in range(6):
        values = np.random.default_rng(seed).normal(0.0, 0.01, 4096).astype(np.float32)
        book.hold([bytes(book.place(values)[0])])
    said = one_turn(book)
    book.close()
    return said


def test_the_turn_names_its_first_tensor_made_smaller(tmp_path):
    said = _turned(tmp_path)
    assert said["made_smaller"] > 0
    first = said["made_smaller_first"]
    assert len(first["tag"]) == 32 and first["form"] > 0 and first["bytes"] > 0
    assert first_unit({"made_smaller_first": first})[:2] == ("eye", first["tag"])


def test_an_owed_read_back_is_done_kept_with_its_gain_line_and_owed_no_more(tmp_path):
    said, state = _turned(tmp_path), tmp_path / "state"
    (state / "room").mkdir(parents=True)
    assert owe(state, said, clock=lambda: 5.0)
    owed = json.loads((state / "room" / OWED).read_text(encoding="utf-8"))
    assert owed["gain"]["made_smaller"] == said["made_smaller"] and owed["book"] == "eye"
    reader = EyeBookReadBack(opener=lambda _state, _name: TensorBook(tmp_path / "book", keep_back=False),
                             clock=lambda: 9.0)
    assert reader.waits(state)
    lines = []
    reader.work(state, lambda: False, lines.append)
    kept = json.loads((state / "room" / DONE).read_text(encoding="utf-8").splitlines()[-1])
    back = kept["readback"]
    # Intention: the epochs of the same turn may have upgraded a tensor too; theirs is named first (first_unit).
    assert back["same"] and back["read_hash"] == back["expected_hash"] == first_unit(said)[1] == owed["tag"]
    assert back["form"] > 0 and back["dtype"] and back["shape"] == "4096" and back["held"]
    assert "book_upgrades" in back and kept["gain"]["made_smaller_gain_bytes"] == said["made_smaller_gain_bytes"]
    assert "the same" in lines[-1] and not reader.waits(state)


def test_a_separate_process_reads_the_same_tensor_back(tmp_path):
    tag = _turned(tmp_path)["made_smaller_first"]["tag"]
    code = ("import json,sys; from projects.behemoth_eye.eye.held_small.book import TensorBook; "
            "from warp2.room.eye_book_readback_job import read_back; "
            "b=TensorBook(sys.argv[1], keep_back=False); print(json.dumps(read_back(b, sys.argv[2]))); b.close()")
    ran = subprocess.run([sys.executable, "-c", code, str(tmp_path / "book"), tag], cwd=ROOT,
                         capture_output=True, text=True, timeout=300)
    assert ran.returncode == 0, ran.stderr
    back = json.loads(ran.stdout.strip().splitlines()[-1])
    assert back["same"] and back["read_hash"] == tag


def test_a_tensor_the_book_does_not_hold_is_not_called_the_same(tmp_path):
    _turned(tmp_path)
    book = TensorBook(tmp_path / "book", keep_back=False)
    try:
        assert read_back(book, "00" * 16) == {"tag": "00" * 16, "held": False, "same": False}
    finally:
        book.close()


def test_the_read_back_waits_while_its_writer_runs_and_a_turn_with_no_upgrade_owes_nothing(tmp_path):
    state = tmp_path / "state"
    (state / "room").mkdir(parents=True)
    (state / "lanes").mkdir()
    assert not owe(state, {"upgraded": 0, "made_smaller": 0})
    assert not EyeBookReadBack().waits(state)
    owe(state, {"upgraded_tensors": [{"tag": "ab" * 16, "form": 3, "bytes": 10}], "upgraded": 1})
    (state / "lanes" / "continuous.now.json").write_text(json.dumps({"doing": job.WRITER}), encoding="utf-8")
    assert not EyeBookReadBack().waits(state)
    (state / "lanes" / "continuous.now.json").write_text(json.dumps({"doing": None}), encoding="utf-8")
    (state / "room" / "side_step.now.json").write_text(json.dumps({"verb": job.WRITER}), encoding="utf-8")
    assert not EyeBookReadBack().waits(state)
    (state / "room" / "side_step.now.json").write_text("{}", encoding="utf-8")
    assert EyeBookReadBack().waits(state)
