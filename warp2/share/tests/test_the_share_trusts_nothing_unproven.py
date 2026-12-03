# WARP3/warp2/share/tests/test_the_share_trusts_nothing_unproven.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/tests/test_the_share_trusts_nothing_unproven.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/share/ (ShareHome, FeedWriter, FeedReader),
#              warp2/share/trust.py (MachineKey, Peers, fingerprint, undo_from),
#              warp2/store/store.py (two real stores, one per machine).
#  Description:
#    Zero trust in the share (BUILD_LOG 1156): a machine nobody trusted is not
#    read; a wrong fingerprint does not trust it; a chunk changed after it was
#    signed is put aside and its machine stopped; a chunk that does not follow
#    the last one (a fork) stops it; a key that changes stops it; a peer can
#    neither make a thing kept private here public nor end a fact this
#    machine said itself; and one machine's facts are undone in one go.
#  User intention (Andrew, 2026-11-03 23:33): "We also need to have it work in a
#    zero trust way."
# ============================================================================
"""Tests that the share takes nothing that has not proven who wrote it and that it is whole."""
from __future__ import annotations

import gzip
import json

from warp2.share import FeedReader, FeedWriter, ShareHome
from warp2.share.trust import STOPPED, MachineKey, Peers, fingerprint, undo_from
from warp2.store.store import Store

TIME = 3600.0


def _machine(tmp_path, name):
    """Intention: one machine — its own store, state and key, the shared folder."""
    state = tmp_path / name / "state"
    store = Store(state, view_path=tmp_path / name / "view.sqlite3")
    home = ShareHome(tmp_path / name / "WARP3", state, machine=name, share_dir=tmp_path / "share")
    MachineKey(home).publish()
    return store, home


def _trusts(home, other) -> None:
    """Intention: this machine trusts the other by its key's fingerprint."""
    peers = Peers(home)
    peers.look()
    assert peers.trust(other.machine, fingerprint(MachineKey(other).public_hex))


def test_an_untrusted_machine_waits_and_a_wrong_fingerprint_does_not_trust_it(tmp_path):
    """Intention: nothing is read from a machine until Andrew trusts it by the right fingerprint."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    reader = FeedReader(b, home_b)
    assert reader.read(TIME) == {}
    assert any("waiting to be trusted" in said for said in reader.news)
    assert not Peers(home_b).trust("a", "0000-0000-0000-0000-0000")
    assert Peers(home_b).waiting()[0][0] == "a"
    _trusts(home_b, home_a)
    assert FeedReader(b, home_b).read(TIME)["a"]["stated"] == 1


def test_a_changed_chunk_is_put_aside_and_its_machine_stopped(tmp_path):
    """Intention: a chunk whose note is not signed by the pinned key is never taken; the machine stops."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trusts(home_b, home_a)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    feed = home_a.own_feed()
    bad = gzip.compress(json.dumps({"fact": "assert", "subject": "concept:cat", "relation": "is",
                                    "object": "concept:dog"}).encode("utf-8") + b"\n")
    (feed / "000000000.jsonl.gz").write_bytes(bad)
    note = json.loads((feed / "000000000.note.json").read_text(encoding="utf-8"))
    note["sha256"] = __import__("hashlib").sha256(bad).hexdigest()
    (feed / "000000000.note.json").write_text(json.dumps(note), encoding="utf-8")
    reader = FeedReader(b, home_b)
    assert reader.read(TIME)["a"]["chunks"] == 0
    assert not b.current(subject="concept:cat")
    assert Peers(home_b).known["a"]["state"] == STOPPED
    assert (home_b.state / "share" / "quarantine" / "a" / "000000000.jsonl.gz").is_file()
    assert any("stopped" in said for said in reader.news)


def test_a_chunk_not_yet_whole_waits(tmp_path):
    """Intention: a chunk whose bytes are not the signed ones yet (half synced) is not taken, and the machine is not stopped."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trusts(home_b, home_a)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    chunk = home_a.own_feed() / "000000000.jsonl.gz"
    whole = chunk.read_bytes()
    chunk.write_bytes(whole[: len(whole) // 2])
    assert FeedReader(b, home_b).read(TIME)["a"]["chunks"] == 0
    assert Peers(home_b).known["a"]["state"] != STOPPED
    chunk.write_bytes(whole)
    assert FeedReader(b, home_b).read(TIME)["a"]["stated"] == 1


def test_a_fork_and_a_changed_key_stop_the_machine(tmp_path):
    """Intention: a chunk that does not follow the last one read, or a new key, stops the machine."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trusts(home_b, home_a)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    FeedReader(b, home_b).read(TIME)
    a.assert_fact("concept:dog", "supports", "finding:dogs_bark")
    marks = home_a.marks()
    marks["written_hash"] = "not-the-last-chunk"
    home_a.keep_marks(marks)
    FeedWriter(a, home_a).write(TIME)
    assert FeedReader(b, home_b).read(TIME)["a"]["chunks"] == 0
    assert "fork" in Peers(home_b).known["a"]["stopped"]
    c, home_c = _machine(tmp_path, "c")
    _trusts(home_b, home_c)
    (home_c.own_feed() / "key.pub").write_text("ab" * 32, encoding="utf-8")
    FeedReader(b, home_b).read(TIME)
    assert Peers(home_b).known["c"]["state"] == STOPPED


def test_a_peer_cannot_make_a_private_thing_public_or_end_my_own_fact(tmp_path):
    """Intention: what a peer may do is least — add public facts; nothing kept private here leaks; my facts stay mine."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trusts(home_b, home_a)
    b.assert_fact("projects/centering_image/gui.py", "has", attr="lines", value="400")
    a.assert_fact("projects/centering_image/gui.py", "has", attr="side", value="public")
    a.assert_fact("concept:cat", "supports", "projects/centering_image/gui.py")
    mine = b.assert_fact("concept:cat", "supports", "finding:cats_purr")
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    got = FeedReader(b, home_b).read(TIME)["a"]
    assert got["refused"] >= 1
    assert not [f for f in b.current(subject="concept:cat") if f.get("object") == "projects/centering_image/gui.py"]
    assert not b.current(subject="projects/centering_image/gui.py", attr="side")
    purrs = [f for f in a.current(subject="concept:cat") if f.get("object") == "finding:cats_purr"]
    a.invalidate(purrs[0]["key"], reason="a says no")
    FeedWriter(a, home_a).write(TIME)
    assert FeedReader(b, home_b).read(TIME)["a"]["kept"] == 1
    assert [f for f in b.current(subject="concept:cat") if f.get("object") == "finding:cats_purr"] and mine


def test_one_machine_is_undone_in_one_go(tmp_path):
    """Intention: every fact that came only from a bad machine is ended, the machine is stopped, nothing is deleted."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trusts(home_b, home_a)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    a.assert_fact("concept:dog", "supports", "finding:dogs_bark")
    FeedWriter(a, home_a).write(TIME)
    FeedReader(b, home_b).read(TIME)
    assert undo_from(b, home_b, "a", -1, "it was wrong") == 2
    assert not b.current(subject="concept:cat") and not b.current(subject="concept:dog")
    assert Peers(home_b).known["a"]["state"] == STOPPED
