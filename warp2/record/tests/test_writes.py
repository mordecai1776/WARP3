# WARP2/warp2/record/tests/test_writes.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_writes.py
#  Used by   : pytest.
#  Uses      : warp2/record/writes.py.
#  Description:
#    The write gateway held to its rules: intent before bytes, the previous
#    version preserved, the change confirmed by looking, where a kind of work
#    may write actually enforced, and a change that would stop the system
#    refused outright.
#  User intention (Andrew, 2026-08-17):
#    "if a hard fail goes through it blocks the whole system... we need to make
#    sure it does not crash itself and work out from there in layers."
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.record import writes as writes_mod
from warp2.record.writes import Writes


def _gate(tmp_path, permits=None, protect="warp2"):
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    (root / "warp2").mkdir(parents=True)
    return root, Writes(root, tmp_path / "state", permits=permits, protect=protect)


def test_a_write_lands_and_the_record_says_what_it_was(tmp_path):
    root, gateway = _gate(tmp_path)
    result = gateway.write("projects/thing.py", "def hold(n):\n    return n + 1\n",
                           kind="build", note="first")
    assert result["outcome"] == writes_mod.WRITTEN
    assert (root / "projects" / "thing.py").read_text(encoding="utf-8").startswith("def hold")
    versions = gateway.versions("projects/thing.py")
    assert len(versions) == 1 and versions[0]["after"] == result["sha256"]


def test_the_previous_bytes_are_kept_before_anything_moves(tmp_path):
    """Intention: the version about to be replaced exists somewhere that is not
    the file being replaced. That is the whole of "recoverable"."""
    root, gateway = _gate(tmp_path)
    gateway.write("projects/thing.py", "first\n", kind="build")
    second = gateway.write("projects/thing.py", "second\n", kind="build")
    assert gateway.evidence.get(second["before"]) == b"first\n"
    put_back = gateway.restore("projects/thing.py", second["before"], kind="build")
    assert put_back["outcome"] == writes_mod.WRITTEN
    assert (root / "projects" / "thing.py").read_text(encoding="utf-8") == "first\n"
    # Forward-only: putting it back is a third change, not an erasure.
    assert len(gateway.versions("projects/thing.py")) == 3


def test_writing_the_same_bytes_again_is_not_a_change(tmp_path):
    # Intention: an unchanged file is its own answer. Recording it as a write
    # would put a version in the history that never existed as a difference.
    root, gateway = _gate(tmp_path)
    gateway.write("projects/thing.py", "same\n", kind="build")
    again = gateway.write("projects/thing.py", "same\n", kind="build")
    assert again["outcome"] == writes_mod.UNCHANGED
    assert len(gateway.versions("projects/thing.py")) == 1


def test_where_a_kind_may_write_is_actually_enforced(tmp_path):
    """THE RESTRICTION WAS WRITTEN DOWN AND NEVER ENFORCED.

    Intention: every contract in WARP declared where its action could write —
    `build` into projects, a test into its tests folder — and nothing anywhere
    consulted a single one of them. Andrew asked for actions "restricted to a
    smaller set"; this is the place the restriction becomes real.
    """
    def permits(kind, relative):
        if kind == "build" and not relative.startswith("projects/"):
            return "build may write only projects/** — not " + relative
        return ""

    root, gateway = _gate(tmp_path, permits=permits)
    inside = gateway.write("projects/thing.py", "ok\n", kind="build")
    assert inside["outcome"] == writes_mod.WRITTEN
    outside = gateway.write("warp2/sneak.py", "ok\n", kind="build")
    assert outside["outcome"] == writes_mod.REFUSED
    assert "may write only" in outside["said"]
    assert not (root / "warp2" / "sneak.py").exists()


def test_a_path_that_leaves_the_tree_is_refused(tmp_path):
    root, gateway = _gate(tmp_path)
    result = gateway.write("../escape.py", "no\n", kind="build")
    assert result["outcome"] == writes_mod.REFUSED
    assert "not inside the tree" in result["said"]


def test_the_system_may_not_write_a_change_that_stops_it(tmp_path):
    """THE INNERMOST LAYER.

    Intention: everything else here is recoverable, because the previous bytes
    are kept and any state can be regressed to — but the regression needs a
    system that still runs to do it. A syntax error in the tree's own source
    does not fail a test; it stops the thing that would have caught it. Three
    such changes ended live WARP runs.
    """
    root, gateway = _gate(tmp_path)
    (root / "warp2" / "__init__.py").write_text("", encoding="utf-8")
    (root / "warp2" / "part.py").write_text("VALUE = 1\n", encoding="utf-8")
    broken = gateway.write("warp2/part.py", "def hold(:\n", kind="build")
    assert broken["outcome"] == writes_mod.REFUSED
    assert "would stop the system" in broken["said"]
    # AND THE RUNNING TREE IS UNTOUCHED, not even for the moment it takes to ask.
    assert (root / "warp2" / "part.py").read_text(encoding="utf-8") == "VALUE = 1\n"


def test_the_work_is_allowed_to_be_wrong(tmp_path):
    """Intention: the distinction that keeps the survival gate from refusing
    the thing the system exists to do. Only the tree's own source is gated;
    artifacts under projects are the WORK, and work is allowed to be wrong."""
    root, gateway = _gate(tmp_path)
    result = gateway.write("projects/broken.py", "def hold(:\n", kind="build")
    assert result["outcome"] == writes_mod.WRITTEN


def test_a_change_that_would_not_import_is_refused_too(tmp_path):
    # Intention: parsing is not surviving. A module that parses and raises on
    # import stops the system just as completely, and one stage later.
    root, gateway = _gate(tmp_path)
    (root / "warp2" / "__init__.py").write_text("", encoding="utf-8")
    (root / "warp2" / "part.py").write_text("VALUE = 1\n", encoding="utf-8")
    result = gateway.write("warp2/part.py", "raise RuntimeError('boom')\n", kind="build")
    assert result["outcome"] == writes_mod.REFUSED
    assert result["said"].startswith("this would stop the system (import)")
    assert (root / "warp2" / "part.py").read_text(encoding="utf-8") == "VALUE = 1\n"


def test_removing_a_file_keeps_its_bytes(tmp_path):
    # Intention: nothing is lost by a removal, so "put it back" is a thing
    # anyone can do afterwards without having kept a copy.
    root, gateway = _gate(tmp_path)
    gateway.write("projects/thing.py", "keep me\n", kind="build")
    gone = gateway.remove("projects/thing.py", kind="build")
    assert gone["outcome"] == writes_mod.REMOVED
    assert not (root / "projects" / "thing.py").exists()
    assert gateway.evidence.get(gone["sha256"]) == b"keep me\n"
    gateway.restore("projects/thing.py", gone["sha256"], kind="build")
    assert (root / "projects" / "thing.py").read_text(encoding="utf-8") == "keep me\n"


def test_a_change_begun_and_never_confirmed_is_findable(tmp_path):
    """Intention: the same question the receipts lane answers for actions,
    asked about files. A write with an intent and no receipt is a file that may
    or may not have moved, and the only safe reading is "unknown"."""
    root, gateway = _gate(tmp_path)
    gateway._record("intend", "abandoned", "write", "projects/half.py",
                    "build", "", "", "deadbeef")
    unfinished = gateway.unfinished()
    assert [entry["path"] for entry in unfinished] == ["projects/half.py"]
    gateway.write("projects/thing.py", "fine\n", kind="build")
    assert len(gateway.unfinished()) == 1


def test_a_write_that_is_far_too_big_is_refused(tmp_path):
    """TOO BIG AND TOO SMALL ARE THE SAME DEFECT SEEN FROM TWO SIDES.

    Intention: WARP's worst incident was a save that reduced its graph to three
    nodes; a single write of four megabytes is the same mistake pointing the
    other way — a model that returned its whole context, or a loop that
    concatenated a file to itself. Neither is something a real artifact needs.
    """
    root, gateway = _gate(tmp_path)
    result = gateway.write("projects/huge.py", "x" * (int(writes_mod.MOST_BYTES) + 1),
                           kind="build")
    assert result["outcome"] == writes_mod.REFUSED
    assert "over the" in result["said"]
    assert not (root / "projects" / "huge.py").exists()


def test_a_write_that_would_empty_a_file_is_refused(tmp_path):
    # Intention: truncating to nothing is almost never what was meant, and it
    # is exactly what a failed generation looks like.
    root, gateway = _gate(tmp_path)
    gateway.write("projects/thing.py", "def hold(n):\n    return n + 1\n", kind="build")
    result = gateway.write("projects/thing.py", "", kind="build")
    assert result["outcome"] == writes_mod.REFUSED
    assert "would empty" in result["said"]
    assert (root / "projects" / "thing.py").read_text(encoding="utf-8").startswith("def")
    # A NEW file that is empty is a different thing and is allowed — an empty
    # __init__.py is a real artifact.
    assert gateway.write("projects/__init__.py", "", kind="build")["outcome"] == \
        writes_mod.WRITTEN


def test_the_candidate_is_imported_against_an_empty_bytecode_cache(tmp_path,
                                                                   monkeypatch):
    """THE CHECK THAT DECIDES WHETHER A WRITE MAY LAND MUST SEE THE NEW BYTES.

    Intention: this swaps the candidate in, imports it in a throwaway
    interpreter, and swaps it back. The env used to carry only
    `PYTHONDONTWRITEBYTECODE`, which was measured on 2026-09-02 to stop writes
    and NOT reads — so a cached .pyc for that module meant the OLD code was
    imported and reported as surviving, and the check passed on bytes nobody
    wrote. Reverting the line survived every other test in this package, which
    is why this one is here.
    """
    import subprocess as real_subprocess
    from warp2.record import writes as writes_module

    seen = {}

    # Intention (2026-10-16): **extra takes the Windows-only flags quiet() adds
    # (creationflags), which failed this stand-in on Windows only.
    def _capture(command, cwd=None, env=None, capture_output=None, text=None,
                 timeout=None, shell=False, **extra):
        where = (env or {}).get("PYTHONPYCACHEPREFIX")
        seen["cache"] = where
        seen["empty"] = bool(where) and Path(where).is_dir() and not any(
            Path(where).iterdir())
        return real_subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(writes_module.subprocess, "run", _capture)

    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    target = root / "projects" / "m.py"
    target.write_text("x = 1\n", encoding="utf-8")

    made = Writes(root, tmp_path / "state")
    made._imports(target, b"x = 2\n", "projects.m")

    assert seen["cache"], "a cache directory must be named at all"
    inside = Path(seen["cache"]).resolve()
    assert root.resolve() not in [inside, *inside.parents], (
        "and it must not be inside the tree the candidate was swapped into")
    assert seen["empty"], (
        "an empty cache is the only thing that cannot serve the OLD module in "
        "place of the candidate being judged")
