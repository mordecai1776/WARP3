# WARP3/warp2/share/tests/test_the_share_step_writes_and_reads.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/share/tests/test_the_share_step_writes_and_reads.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/work/side/share.py (ShareStep), warp2/share/home.py
#              (WARP3_SHARE_DIR), warp2/store/store.py.
#  Description:
#    The runner's share turn (BUILD_LOG 1155): with no other machine it writes
#    this machine's public facts to its feed in the share folder the setting
#    names, says so in the thread, and a second turn writes nothing again;
#    being the first machine there, it is its family's personal nexus
#    (BUILD_LOG 1159).
#  User intention (Andrew, 2026-11-03 22:17): "So there needs to a lot of
#    communication."
# ============================================================================
"""Tests that the share turn writes the public side to this machine's feed."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.store.store import Store
from warp2.work.side.share import ShareStep


def test_the_share_turn_writes_the_public_side_once(tmp_path, monkeypatch):
    """Intention: one public fact out, told; the private one stays; the next turn has nothing new."""
    monkeypatch.setenv("WARP3_SHARE_DIR", str(tmp_path / "share"))
    state = tmp_path / "WARP3" / "state"
    store = Store(state, view_path=tmp_path / "view.sqlite3")
    store.assert_fact("concept:cat", "supports", "finding:cats_purr")
    store.assert_fact("asked:comment:1", "has", attr="said", value="his own words")
    told = []
    shared = SimpleNamespace(root=tmp_path / "WARP3", state=state, loop=SimpleNamespace(store=store),
                             tell=lambda line, **kw: told.append(line))
    said = ShareStep(shared).body()
    assert said["wrote"]["written"] == 1 and said["took"] == {}
    assert (tmp_path / "share" / "feeds" / said["machine"] / "head.json").is_file()
    assert any(line.startswith("Share: 1 public fact(s) out") for line in told)
    assert said["standing"]["level"] == 0, "the first machine is its family's personal nexus"
    assert ShareStep(shared).body()["wrote"]["written"] == 0
