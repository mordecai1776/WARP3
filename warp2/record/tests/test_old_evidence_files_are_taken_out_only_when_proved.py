# WARP3/warp2/record/tests/test_old_evidence_files_are_taken_out_only_when_proved.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_old_evidence_files_are_taken_out_only_when_proved.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/evidence_take_out.py (take_out, has_work, proved, KEPT), warp2/record/evidence.py,
#              warp2/record/evidence_behind.py, warp2/corpus/convert/state_text.py (keep_state_text - the dehydrate
#              step's keeping), warp2/room/odd_jobs.py (TakeOutEvidence, JOBS), warp2/record/kept_file.py.
#  Description:
#    An old zlib evidence file is removed only when the corpus gives its payload back, with the file's digest, the
#    same as the file itself opens to. A file the corpus does not hold stays. After the take-out every payload is
#    still read by the evidence door. The work stops when told, carries on next time, stands aside after a whole
#    sweep, and has work again when the corpus has grown.
#  User intention (Andrew, 2026-11-28 18:58): "1yes" - the old zlib evidence files taken out once the corpus
#    holds them and has given each one back exactly. BUILD_LOG 2391.
# ============================================================================
"""Old evidence files leave only when the corpus has proved it holds them; nothing is lost."""
from __future__ import annotations

import random
import zlib

from warp2.corpus.convert.state_text import keep_state_text
from warp2.record import evidence_behind
from warp2.record.evidence import Evidence
from warp2.record.evidence_take_out import KEPT, has_work, take_out
from warp2.record.kept_file import read_kept
from warp2.room.odd_jobs import JOBS, TakeOutEvidence
from warp2.util import sha256_hex


def _payloads(start: int, count: int) -> list:
    """Intention: payloads that share most of their words, as the warp's own do."""
    rng = random.Random(7)
    shared = " ".join("w%04d" % rng.randrange(3000) for _ in range(4000))
    return [("payload %d\n%s\n" % (n, shared)).encode("utf-8") for n in range(start, start + count)]


def _old_files(state, payloads) -> list:
    """Intention: each payload as an old zlib file in the state's evidence folder; their digests."""
    store, digests = Evidence(state / "evidence"), []
    for raw in payloads:
        digest = sha256_hex(raw)
        old = store._old_path(digest)
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_bytes(zlib.compress(raw, 6))
        digests.append(digest)
    return digests


def test_held_files_are_taken_out_and_every_payload_is_still_read(tmp_path):
    state = tmp_path / "state"
    held = _payloads(0, 8)
    held_digests = _old_files(state, held)
    keep_state_text(state, say=lambda *_a, **_k: None)                         # the dehydrate step holds these
    late = _payloads(100, 2)
    late_digests = _old_files(state, late)                                     # written after: not held yet
    assert has_work(state)
    said = take_out(state)
    assert said == [{"home": "evidence", "taken": 8, "bytes": said[0]["bytes"], "not_held": 2, "ended": True}]
    store = Evidence(state / "evidence")
    assert not any(store._old_path(d).exists() for d in held_digests)          # taken out
    assert all(store._old_path(d).exists() for d in late_digests)              # not held: left where they are
    assert [store.get(d) for d in held_digests + late_digests] == held + late  # nothing lost
    assert not has_work(state)                                                 # a whole sweep: it stands aside
    keep_state_text(state, say=lambda *_a, **_k: None)                         # the corpus grows: the late two are held
    assert has_work(state)
    assert take_out(state)[0]["taken"] == 2 and [store.get(d) for d in late_digests] == late


def test_a_file_the_corpus_gives_back_wrong_is_never_taken_out(tmp_path, monkeypatch):
    state = tmp_path / "state"
    digests = _old_files(state, _payloads(0, 8))
    keep_state_text(state, say=lambda *_a, **_k: None)
    real = evidence_behind.Behind.payload
    monkeypatch.setattr(evidence_behind.Behind, "payload",
                        lambda self, digest: b"not the payload" if digest == digests[0] else real(self, digest))
    said = take_out(state)[0]
    assert said["taken"] == 7 and said["not_held"] == 1
    assert Evidence(state / "evidence")._old_path(digests[0]).exists()


def test_it_stops_when_told_and_carries_on_next_time(tmp_path):
    state = tmp_path / "state"
    digests = _old_files(state, _payloads(0, 8))
    keep_state_text(state, say=lambda *_a, **_k: None)
    asked = iter([False, False, False] + [True] * 100)                         # told to stop after a little
    first = take_out(state, stop=lambda: next(asked))
    assert first and not first[0]["ended"] and first[0]["taken"] < 8
    assert read_kept(state.joinpath(*KEPT), dict)["evidence"]["pending"] and has_work(state)
    second = take_out(state)[0]
    assert second["ended"] and second["taken"] == 8                            # the sweep's total, carried on
    store = Evidence(state / "evidence")
    assert not any(store._old_path(d).exists() for d in digests)


def test_the_take_out_is_an_odd_job_after_the_side_steps_and_before_the_old_vault(tmp_path):
    names = [job.name for job in JOBS]
    assert names.index("take_out_old_evidence") == names.index("the_old_vault") - 1
    state = tmp_path / "state"
    state.mkdir()
    job, said = TakeOutEvidence(), []
    assert not job.waits(state)                                                # no evidence folder: no work
    _old_files(state, _payloads(0, 8))
    keep_state_text(state, say=lambda *_a, **_k: None)
    assert job.waits(state)
    job.work(state, lambda: False, said.append)
    assert "8 old files taken out" in said[0] and not job.waits(state)
