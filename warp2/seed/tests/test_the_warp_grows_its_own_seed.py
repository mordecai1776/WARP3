# WARP2/warp2/seed/tests/test_the_warp_grows_its_own_seed.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/tests/test_the_warp_grows_its_own_seed.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/seed/grow.py (TreeFingerprint, SeedGrower),
#              warp2/work/side/seed.py (SeedStep); (stdlib) json, os, types.
#  Description:
#    The warp grows its own seed (BUILD_LOG 1073): the tree is listed without
#    state or scratch; a seed is grown when there is none, grown again only
#    when the tree moved, and the KG is told; the step says it in the thread
#    when it grew one and keeps quiet otherwise.
#  User intention (Andrew, 2026-11-02): "we need to get it building the warp
#    seed."
# ============================================================================
"""Tests that the warp grows its own seed from the tree, and only when the tree moved."""
from __future__ import annotations

import json
import os
from types import SimpleNamespace

from warp2.seed.grow import SeedGrower, TreeFingerprint
from warp2.work.side.seed import SeedStep


def _tree(root):
    """Intention: a small warp tree — code, a root file, and the folders a seed never carries."""
    (root / "warp2" / "seed").mkdir(parents=True)
    (root / "warp2" / "seed" / "bloom.py").write_text("# bloom\n", encoding="utf-8")
    (root / "warp2" / "__pycache__").mkdir()
    (root / "warp2" / "__pycache__" / "bloom.cpython-311.pyc").write_bytes(b"\x00")
    (root / "projects" / "eye").mkdir(parents=True)
    (root / "projects" / "eye" / "eye.py").write_text("# eye\n", encoding="utf-8")
    (root / "projects" / "eye" / "picture.png").write_bytes(b"\x89PNG")
    (root / "state" / "models").mkdir(parents=True)
    (root / "state" / "models" / "eye.pt").write_bytes(b"\x00" * 10)
    (root / "x").mkdir()
    (root / "x" / "scratch.py").write_text("# scratch\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname = 'warp2'\n", encoding="utf-8")
    return root


class _Packer:
    """Intention: a stand-in for bloom.pack_thin_seed — records what it was asked to pack and writes a zip-shaped file."""

    def __init__(self):
        self.calls = []

    def __call__(self, root, out_zip, author="warp2", include_paths=()):
        self.calls.append(tuple(include_paths))
        out_zip.parent.mkdir(parents=True, exist_ok=True)
        out_zip.write_bytes(b"PK" + b"\x00" * 8)
        return {"zip_path": str(out_zip), "file_count": len(include_paths),
                "manifest_sha256": "abc123", "size_bytes": 10}


class _Store:
    """Intention: a stand-in KG that keeps every fact asserted."""

    def __init__(self):
        self.facts = []

    def assert_fact(self, subject, relation, attr, value):
        self.facts.append((subject, relation, attr, value))


def test_the_tree_is_listed_without_state_scratch_or_pictures(tmp_path):
    """Intention: code and root files are in; state, x, __pycache__ and a picture are not; the order is fixed."""
    root = _tree(tmp_path)
    files = TreeFingerprint(root).files()
    assert files == ["pyproject.toml", "warp2/seed/bloom.py", "projects/eye/eye.py"]
    assert TreeFingerprint(root).digest(files) == TreeFingerprint(root).digest()


def test_a_seed_is_grown_once_and_again_only_when_the_tree_moved(tmp_path):
    """Intention: no seed -> grown; same tree -> unchanged; a changed file -> grown again, with the KG told each time."""
    root = _tree(tmp_path)
    state = root / "state"
    packer, store = _Packer(), _Store()
    grower = SeedGrower(root, state, store=store, packer=packer, slicer=lambda eye, out: {"exported": False})
    first = grower.turn()
    assert first["did"] == "grown" and first["files"] == 3
    assert packer.calls == [("pyproject.toml", "warp2/seed/bloom.py", "projects/eye/eye.py")]
    assert json.loads((state / "seed" / "last.json").read_text(encoding="utf-8"))["tree_sha256"] == first["tree_sha256"]
    assert store.facts[-1][0] == "seed:warp_seed" and store.facts[-1][3]["manifest_sha256"] == "abc123"
    again = grower.turn()
    assert again["did"] == "unchanged" and len(packer.calls) == 1
    changed = root / "projects" / "eye" / "eye.py"
    changed.write_text("# eye, changed\n", encoding="utf-8")
    os.utime(changed, ns=(changed.stat().st_atime_ns, changed.stat().st_mtime_ns + 2_000_000_000))
    third = grower.turn()
    assert third["did"] == "grown" and len(packer.calls) == 2 and third["tree_sha256"] != first["tree_sha256"]
    assert len(store.facts) == 2


def test_a_missing_zip_is_grown_again_and_the_light_eye_is_sliced_when_there_is_an_eye(tmp_path):
    """Intention: the record says unchanged but the zip is gone -> grown; the Eye at state/models/eye/eye.pt is sliced."""
    root = _tree(tmp_path)
    state = root / "state"
    (state / "models" / "eye").mkdir(parents=True)
    (state / "models" / "eye" / "eye.pt").write_bytes(b"\x00" * 4)
    sliced = []
    grower = SeedGrower(root, state, packer=_Packer(),
                        slicer=lambda eye, out: sliced.append((eye, out)) or {"exported": True, "path": str(out),
                                                                             "size_bytes": 67})
    first = grower.turn()
    assert first["did"] == "grown" and first["light_eye"] == {"exported": True,
                                                                "path": str(state / "seed" / "light_eye.pt"),
                                                                "size_bytes": 67}
    (state / "seed" / "warp_seed.zip").unlink()
    assert grower.turn()["did"] == "grown" and len(sliced) == 2


def test_the_step_tells_the_thread_only_when_a_seed_was_grown(tmp_path, monkeypatch):
    """Intention: the step runs the grower with the loop's store; a grown seed is said, an unchanged tree is not."""
    import warp2.work.side.seed as step_mod
    told = []
    shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state", loop=SimpleNamespace(store="the-store"),
                             tell=lambda said, **fields: told.append(said))
    made = []

    class _Grower:
        """Intention: a stand-in grower that answers what the test says."""

        answer = {"did": "grown", "files": 3, "size_bytes": 10, "zip": "z", "light_eye": {"exported": False,
                                                                                            "why": "no eye.pt yet"}}

        def __init__(self, root, state, store=None):
            made.append(store)

        def turn(self):
            return dict(_Grower.answer)

    import warp2.seed.grow as grow_mod
    monkeypatch.setattr(grow_mod, "SeedGrower", _Grower)
    step = SeedStep(shared)
    assert step.verb == "grow_warp_seed" and step.body()["did"] == "grown"
    assert made == ["the-store"] and told == ["Seed grown: 3 file(s), 10 bytes at z; Light Eye not exported "
                                              "(no eye.pt yet)"]
    _Grower.answer = {"did": "unchanged", "files": 3}
    assert step.body()["did"] == "unchanged" and len(told) == 1
    assert step_mod.SeedStep.produced == ("state:seed", "store:facts")
