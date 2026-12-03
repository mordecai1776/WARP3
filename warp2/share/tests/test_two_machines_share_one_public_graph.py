# WARP3/warp2/share/tests/test_two_machines_share_one_public_graph.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/tests/test_two_machines_share_one_public_graph.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/share/ (ShareHome, FeedWriter, FeedReader, ShareSides),
#              warp2/share/trust.py (MachineKey, Peers — each trusts the other first),
#              warp2/store/store.py (two real stores, one per machine).
#  Description:
#    Two machines, one share folder (BUILD_LOG 1155): only public facts leave
#    (a link from a public thing to a private file stays home); a fact taken
#    in is the same fact, with a number for a value too; an ending travels;
#    what came in is never sent back out; reading again takes nothing twice;
#    and each machine's own public facts reach the other, so both end with
#    the same public graph.
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg".
# ============================================================================
"""Tests that two machines writing and reading each other's feeds end with the same public graph."""
from __future__ import annotations

from warp2.share import FeedReader, FeedWriter, ShareHome, ShareSides
from warp2.share.trust import MachineKey, Peers, fingerprint
from warp2.store.store import Store

TIME = 3600.0


def _machine(tmp_path, name):
    """Intention: one machine — its own store and state, the shared folder, its own name."""
    state = tmp_path / name / "state"
    store = Store(state, view_path=tmp_path / name / "view.sqlite3")
    home = ShareHome(tmp_path / name / "WARP3", state, machine=name, share_dir=tmp_path / "share")
    MachineKey(home).publish()
    return store, home


def _trust_each_other(*homes) -> None:
    """Intention: each machine trusts every other by the fingerprint of its key, as Andrew would."""
    for home in homes:
        peers = Peers(home)
        peers.look()
        for other in homes:
            if other is not home:
                assert peers.trust(other.machine, fingerprint(MachineKey(other).public_hex))


def _public_live(store) -> set:
    """Intention: the public facts standing on a machine, as what they say."""
    sides = ShareSides.of(store)
    return {(f["subject"], f["relation"], f.get("object"), f.get("attr"), f.get("value"))
            for f in store.current() if sides.public(f) and f.get("attr") != "side"}


def test_only_the_public_leaves_and_arrives_the_same(tmp_path):
    """Intention: public facts (a number value too) reach the other machine; his file and a link to it do not."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trust_each_other(home_a, home_b)
    a.assert_fact("concept:cat", "has", attr="legs", value=4)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    a.assert_fact("projects/centering_image/gui.py", "has", attr="lines", value="400")
    a.assert_fact("concept:cat", "supports", "projects/centering_image/gui.py")
    wrote = FeedWriter(a, home_a).write(TIME)
    assert wrote["written"] == 2
    got = FeedReader(b, home_b).read(TIME)
    assert got["a"]["stated"] == 2
    assert _public_live(b) == _public_live(a)
    assert not b.current(subject="projects/centering_image/gui.py")
    assert not [f for f in b.current(subject="concept:cat") if f.get("object") == "projects/centering_image/gui.py"]


def test_an_ending_travels_and_nothing_comes_back_or_twice(tmp_path):
    """Intention: a fact ended on one machine ends on the other; what came in is not written back; a second read takes nothing."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trust_each_other(home_a, home_b)
    key = a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    FeedWriter(a, home_a).write(TIME)
    FeedReader(b, home_b).read(TIME)
    assert b.current(subject="concept:cat")
    a.invalidate(key, reason="it was a dog")
    FeedWriter(a, home_a).write(TIME)
    assert FeedReader(b, home_b).read(TIME)["a"]["ended"] == 1
    assert not b.current(subject="concept:cat")
    assert FeedWriter(b, home_b).write(TIME)["written"] == 0, "what came in is never sent back out"
    assert FeedReader(b, home_b).read(TIME)["a"]["chunks"] == 0


def test_both_machines_end_with_the_same_public_graph(tmp_path):
    """Intention: each states its own public facts; after each writes and reads, both hold all of them."""
    a, home_a = _machine(tmp_path, "a")
    b, home_b = _machine(tmp_path, "b")
    _trust_each_other(home_a, home_b)
    a.assert_fact("concept:cat", "supports", "finding:cats_purr")
    b.assert_fact("concept:dog", "supports", "finding:dogs_bark")
    b.assert_fact("asked:comment:1", "has", attr="said", value="a private word")
    for store, home in ((a, home_a), (b, home_b)):
        FeedWriter(store, home).write(TIME)
    for store, home in ((a, home_a), (b, home_b)):
        FeedReader(store, home).read(TIME)
    assert _public_live(a) == _public_live(b)
    assert len(_public_live(a)) == 2
    assert not a.current(subject="asked:comment:1")


def test_the_share_folder_and_the_machine_name():
    """Intention: beside the WARP3 folder unless the setting names one; peers are the other feeds."""
    from pathlib import Path
    home = ShareHome(Path("C:/x/APEX/WARP3"), Path("C:/x/APEX/WARP3/state"), machine="m1")
    assert home.dir == Path("C:/x/APEX/WARP3_SHARE") and home.own_feed().name == "m1"
