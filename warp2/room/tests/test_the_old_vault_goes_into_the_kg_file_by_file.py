# WARP3/warp2/room/tests/test_the_old_vault_goes_into_the_kg_file_by_file.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_old_vault_goes_into_the_kg_file_by_file.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/old_vault_job.py, warp2/room/odd_jobs.py, warp2/vault/capture.py (a vault in the real
#              form), warp2/corpus/convert/state_text.py (file_back).
#  Description:
#    A vault made in the real form is taken into the KG by the job: every file comes back from the KG as its very
#    bytes, the same bytes twice go in once, a stop is picked up where it left off, and the packs are removed only
#    when every file is in and none was left.
#  User intention (Andrew, 2026-11-26 23:38): "then get to the things that you still need to build". BUILD_LOG 2307.
# ============================================================================
"""The old vault's files come back from the KG exactly; its packs go only when all are in."""
from __future__ import annotations

import pytest

from warp2.corpus.convert.state_text import file_back, text_parts
from warp2.record.kept_file import write_kept
from warp2.room import old_vault_job
from warp2.room.odd_jobs import JOBS
from warp2.room.old_vault_job import OldVault, Place
from warp2.vault.capture import capture


@pytest.fixture()
def made(tmp_path, monkeypatch):
    """Intention: a state, and a vault in the real form holding a small tree; files read out wait under tmp."""
    state, source, vault = tmp_path / "state", tmp_path / "tree", tmp_path / "vault"
    (source / "notes").mkdir(parents=True)
    files = {"readme.md": b"what this tree is\n" * 900,
             "notes/log.jsonl": b"".join(b'{"n": %d, "what": "a line of the log"}\n' % k for k in range(4000)),
             "notes/plan.txt": b"first this, then that\n" * 1500,
             "notes/plan_copy.txt": b"first this, then that\n" * 1500}
    for name, raw in files.items():
        (source / name).write_bytes(raw)
    capture(vault, source, name="tree")
    write_kept(Place(state).named, {"vault": str(vault)})
    monkeypatch.setattr(old_vault_job, "out_folder", lambda: tmp_path / "out")
    return state, vault, files


def test_the_old_vault_is_on_the_list_after_the_transfer():
    names = [job.name for job in JOBS]
    assert names[0] == "transfer" and names.index("the_old_vault") > 0 and names[-1] == "dig_the_mine"


def test_every_file_comes_back_from_the_kg_and_then_the_packs_go(made):
    state, vault, files = made
    job = OldVault()
    assert job.waits(state)
    job.work(state, lambda: False, lambda _line: None)
    at = Place(state).at()
    assert at["in"] + at["same"] == len(files) and at["left"] == 0
    parts = text_parts(state, "old_vault_tree")
    assert sum(parts.holds(f"old_vault_tree/notes/{n}") for n in ("plan.txt", "plan_copy.txt")) == 1   # the same bytes went in once
    for name, raw in files.items():
        if name != "notes/plan_copy.txt" and name != "notes/plan.txt":
            assert file_back(state, f"old_vault_tree/{name}") == raw
    assert not list(vault.glob("packs/*")) and not job.waits(state)                         # all in: the packs are removed
    assert not (vault / "index.sqlite3").exists()                                           # the vault's own record went in too
    assert text_parts(state, "old_vault_records").holds("old_vault_records/index.sqlite3")
    assert not any(p.is_file() for p in old_vault_job.out_folder().rglob("*"))              # nothing left waiting outside


def test_a_stop_is_picked_up_where_it_left_off(made, monkeypatch):
    state, vault, files = made

    class _One(old_vault_job.Handful):
        """Intention: one file a handful, so a stop falls between files."""

        def __init__(self, held, tree, after):
            super().__init__(held, tree, after)
            keep = self.files[:1]
            if keep:
                self.files, self.last = keep, keep[0]["path"]
    monkeypatch.setattr(old_vault_job, "Handful", _One)
    asked = []

    def stop():
        asked.append(1)
        return len(asked) > 3
    OldVault().work(state, stop, lambda _line: None)
    part = Place(state).at()
    assert 0 < part["in"] + part["same"] < len(files) and any((vault / "packs").iterdir())   # stopped part way: packs stay
    OldVault().work(state, lambda: False, lambda _line: None)
    done = Place(state).at()
    assert done["in"] + done["same"] == len(files) and done["left"] == 0


def test_the_packs_stay_when_a_file_was_left(made, monkeypatch):
    state, vault, files = made
    from warp2.corpus.convert import outside
    monkeypatch.setattr(outside, "already_dehydrated", lambda path, root: path.name == "readme.md")   # the door leaves it
    job = OldVault()
    job.work(state, lambda: False, lambda _line: None)
    at = Place(state).at()
    assert at["left"] == 1 and any((vault / "packs").iterdir()) and not job.waits(state)
    assert "readme.md" in Place(state).left_file.read_text(encoding="utf-8")
