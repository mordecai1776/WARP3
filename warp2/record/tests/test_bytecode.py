# WARP2/warp2/record/tests/test_bytecode.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_bytecode.py
#  Used by   : pytest.
#  Uses      : warp2/record/bytecode.py. Stdlib otherwise.
#  Description:
#    The one claim this piece exists to make, proved by actually running a
#    child against a source that disagrees with its cache: a stale cache runs
#    the wrong code, `PYTHONDONTWRITEBYTECODE` does not stop it, a reused cache
#    directory does not stop it, and an empty one does.
#  User intention (Andrew, 2026-09-02):
#    "ok lets fix that" — after a mutation-test run reported a surviving mutant
#    that had never been loaded.
# ============================================================================
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from warp2.record import bytecode

ORIGINAL = 'def answer():\n    return "ORIGINAL"\n'
EDITED = 'def answer():\n    return "EDITEDXX"\n'


def _module(home: Path) -> Path:
    target = home / "m.py"
    target.write_text(ORIGINAL, encoding="utf-8")
    return target


def _ran(home: Path, env: dict) -> str:
    made = dict(os.environ)
    made.pop("PYTHONDONTWRITEBYTECODE", None)
    made.pop("PYTHONPYCACHEPREFIX", None)
    made["PYTHONPATH"] = str(home)
    made.update(env)
    done = subprocess.run([sys.executable, "-c", "import m; print(m.answer())"],
                          cwd=str(home), env=made, capture_output=True, text=True,
                          timeout=60, shell=False)
    return done.stdout.strip()


def _go_stale(target: Path) -> None:
    """Edit the source while leaving the mtime and size a cache would check.

    Intention: this is not a contrived trick — it is what a filesystem with
    coarse or misreported timestamps does on its own, which is why this tree
    has hit it three separate times.
    """
    was = target.stat()
    target.write_text(EDITED, encoding="utf-8")
    os.utime(target, (was.st_atime, was.st_mtime))
    assert target.stat().st_size == was.st_size, "the edit must not change the size"


def test_a_stale_cache_runs_the_wrong_code_and_says_nothing(tmp_path):
    """THE HAZARD ITSELF, DEMONSTRATED RATHER THAN ASSERTED.

    Intention: every other test in this file is only worth reading if this one
    holds. The source on disk says EDITEDXX and the process prints ORIGINAL,
    with no error and no warning anywhere.
    """
    target = _module(tmp_path)
    assert _ran(tmp_path, {}) == "ORIGINAL"
    _go_stale(target)

    assert "EDITEDXX" in target.read_text(encoding="utf-8"), "the disk was edited"
    assert _ran(tmp_path, {}) == "ORIGINAL", "and the old code ran anyway"


def test_not_writing_bytecode_does_not_stop_it_being_read(tmp_path):
    """THE BELIEF THIS PIECE OVERTURNED.

    Intention: two places in this tree set `PYTHONDONTWRITEBYTECODE` and
    treated it as protection — `gate/proof.py`, where proof is decided, and
    `record/writes.py`, which decides whether a candidate may land. It stops
    writes. It has never stopped reads, so it protected neither.
    """
    target = _module(tmp_path)
    _ran(tmp_path, {})
    _go_stale(target)

    assert _ran(tmp_path, {"PYTHONDONTWRITEBYTECODE": "1"}) == "ORIGINAL"


def test_moving_the_cache_is_not_enough_if_it_is_reused(tmp_path):
    """THE REPAIR THAT LOOKS RIGHT AND IS NOT.

    Intention: the obvious fix is to point the cache somewhere outside the
    tree. That works exactly once. Staleness was never about WHERE the cache
    lives — it is about a cache that already holds an answer — so the second
    run through the same directory is wrong again.
    """
    target = _module(tmp_path)
    kept = str(tmp_path / "kept")
    assert _ran(tmp_path, {"PYTHONPYCACHEPREFIX": kept}) == "ORIGINAL"
    _go_stale(target)

    assert _ran(tmp_path, {"PYTHONPYCACHEPREFIX": kept}) == "ORIGINAL", (
        "the same directory a second time is stale like any other")


def test_an_empty_cache_directory_runs_what_is_written(tmp_path):
    """THE THING THAT ACTUALLY HOLDS, and it is what `honest_cache` gives.

    Intention: an empty cache cannot serve an old answer, because it does not
    have one. That is the whole guarantee, and it is the reason the context
    manager makes a fresh directory rather than naming a fixed one.
    """
    target = _module(tmp_path)
    _ran(tmp_path, {})
    _go_stale(target)

    with bytecode.honest_cache({}) as env:
        assert _ran(tmp_path, env) == "EDITEDXX"


def test_the_honest_cache_is_fresh_every_time_and_leaves_nothing(tmp_path):
    """Intention: a scratch directory that survived would become the reused one
    from the test above on its next use, so being thrown away is not tidiness
    — it is the property."""
    seen = []
    for _ in range(3):
        with bytecode.honest_cache({}) as env:
            where = env["PYTHONPYCACHEPREFIX"]
            seen.append(where)
            assert Path(where).is_dir()
            assert not any(Path(where).iterdir()), "it starts empty"
        assert not Path(where).exists(), "and it does not outlive the block"
    assert len(set(seen)) == 3, "a different directory every time"


def test_a_cache_that_disagrees_with_its_source_is_found_on_disk(tmp_path):
    """Intention: the disk-side finding, for the caches that are provably wrong
    rather than merely in a place where they could be. This is what makes the
    doctor able to report the tree before anything has been run from it."""
    target = _module(tmp_path)
    _ran(tmp_path, {})
    assert bytecode.stale(tmp_path) == [], "fresh cache, nothing to say"

    # An ordinary edit, where the mtime moves the way a sane filesystem reports.
    target.write_text(EDITED + "\n# and longer\n", encoding="utf-8")
    os.utime(target, (0, 0))

    found = bytecode.stale(tmp_path)
    assert len(found) == 1
    assert "has changed" in found[0]["why"]
    assert found[0]["source"].endswith("m.py")


def test_the_stale_check_cannot_see_the_case_that_actually_bit_us(tmp_path):
    """THE LIMIT OF THE DISK CHECK, PROVED RATHER THAN ASSUMED.

    Intention: a cache header records the source's mtime and size, so `stale`
    can only catch a cache whose source visibly moved. The failure this tree
    keeps hitting is the one where the filesystem reports a mtime that did NOT
    move — and against that, `stale` is blind by construction.

    This is the whole reason `standing` reports on WHERE the cache is rather
    than on whether it has been caught lying. A check that returns nothing here
    must not be read as "the tree is fine".
    """
    target = _module(tmp_path)
    _ran(tmp_path, {})
    _go_stale(target)

    assert _ran(tmp_path, {}) == "ORIGINAL", "the wrong code genuinely runs"
    assert bytecode.stale(tmp_path) == [], "and the disk check cannot see it"

    # Which is exactly why the reading a person acts on is the placement one.
    standing = bytecode.standing(tmp_path, prefix="nothing_matches_this", deep=True)
    assert standing["stale"] == 0, "the scan is blind to it"
    assert standing["folders"] == 1
    assert "place a stale cache can live" in standing["why"]


def test_a_cache_whose_source_is_gone_is_also_a_finding(tmp_path):
    """Intention: an orphan cache is the other way this goes wrong — a module
    that was deleted can still be imported from its leftover bytecode, which
    makes a removed file look present."""
    target = _module(tmp_path)
    _ran(tmp_path, {})
    target.unlink()

    found = bytecode.stale(tmp_path)
    assert len(found) == 1 and "is gone" in found[0]["why"]


def test_caches_inside_the_tree_are_reported_even_when_none_is_stale(tmp_path):
    """Intention: the report a person can act on. A filesystem that misreports
    mtimes will make a stale cache look fresh, so "no stale caches" is not
    reassurance — the finding is that the cache is somewhere it CAN lie."""
    _module(tmp_path)
    _ran(tmp_path, {})

    assert bytecode.stale(tmp_path) == []
    where = bytecode.beside(tmp_path)
    assert len(where) == 1 and where[0].endswith("__pycache__")

    standing = bytecode.standing(tmp_path, prefix="nothing_matches_this", deep=True)
    assert standing["folders"] == 1 and standing["stale"] == 0
    assert "still a place a stale cache can live" in standing["why"]

    # Intention: the disk scan is SECONDS on a real tree and is the weaker of
    # the two signals, so the default does not pay for it. `stale` is None —
    # "not measured" — rather than 0, because reporting a zero nobody looked
    # for is how a check quietly becomes reassurance it never gave.
    shallow = bytecode.standing(tmp_path, prefix="nothing_matches_this")
    assert shallow["stale"] is None
    assert shallow["folders"] == 1 and shallow["counted_them_all"] is True


def test_a_clean_tree_says_what_runs_is_what_is_written(tmp_path):
    """Intention: the healthy reading has to be unmistakable, because a doctor
    that hedges on a clean tree teaches people to ignore it."""
    _module(tmp_path)
    standing = bytecode.standing(tmp_path, prefix="nothing_matches_this", deep=True)

    assert standing == {"folders": 0, "counted_them_all": True, "stale": 0,
                        "running_from_cache": 0,
                        "where": [], "modules": [], "trustworthy": True,
                        "why": "no bytecode cache is inside the tree; "
                               "what runs is what is written"}


def test_this_process_can_say_whether_it_was_itself_served_from_a_cache():
    """Intention: the only question here that is about the RUNNING process
    rather than about files. A module loaded from a cache inside the tree is
    the hazard in its live form — not a file somewhere, but the code executing
    right now — and this is what makes it reportable at all."""
    home = Path(bytecode.__file__).resolve().parents[2]
    found = bytecode.loaded_from_cache_in(home, prefix="warp2")

    for row in found:
        assert row["module"].startswith("warp2")
        assert str(home) in row["cache"]

    # Nothing outside the tree is ever claimed, whatever is loaded.
    import tempfile
    assert bytecode.loaded_from_cache_in(Path(tempfile.gettempdir()),
                                         prefix="warp2") == []


def test_a_cache_moved_out_by_the_prefix_is_not_reported_as_the_hazard(tmp_path):
    """THE FALSE ALARM THAT WOULD HAVE FIRED HARDEST ONCE THE FIX WAS IN.

    Intention: with PYTHONPYCACHEPREFIX set, the cache path is the prefix with
    the source's entire path appended — so it literally contains the tree's own
    path, and a naive "is this cache under the tree" test calls the REPAIRED
    case broken. Found by this test on the first run of the file it belongs to.
    """
    source = tmp_path / "pretend.py"
    source.write_text("x = 1\n", encoding="utf-8")

    class Loaded:
        __file__ = str(source)
        # What a prefixed cache actually looks like: outside, but carrying the
        # source's whole path inside it.
        __cached__ = str(tmp_path / "elsewhere" / str(source).lstrip("/"))

    was = sys.modules.get("warp2_pretend_module")
    sys.modules["warp2_pretend_module"] = Loaded
    try:
        found = bytecode.loaded_from_cache_in(tmp_path, prefix="warp2_pretend")
        assert found == [], "a prefixed cache is the fix, not the hazard"

        # And the real shape still is reported.
        Loaded.__cached__ = str(tmp_path / "__pycache__" / "pretend.pyc")
        assert len(bytecode.loaded_from_cache_in(tmp_path,
                                                 prefix="warp2_pretend")) == 1
    finally:
        if was is None:
            sys.modules.pop("warp2_pretend_module", None)
        else:
            sys.modules["warp2_pretend_module"] = was


def test_the_walk_stops_once_it_has_enough_to_say_and_admits_it(tmp_path):
    """THE BOUND, AND WHY IT IS HONEST RATHER THAN A SHORTCUT.

    Intention: measured on the live tree — the full walk took 3.0s and the full
    staleness scan 7.5s, and `doctor` calls this before it prints anything. The
    number a person acts on is "there are caches in the tree"; the exact count
    past a couple of dozen changes nothing they would do. So the walk stops —
    and SAYS it stopped, because a bounded count reported as a total is a lie
    about the tree.
    """
    for n in range(bytecode.SCAN_LIMIT + 6):
        made = tmp_path / f"part{n}" / "__pycache__"
        made.mkdir(parents=True)
        (made / "x.pyc").write_bytes(b"")

    assert len(bytecode.beside(tmp_path)) == bytecode.SCAN_LIMIT + 6, "unbounded counts all"
    assert len(bytecode.beside(tmp_path, limit=5)) == 5

    standing = bytecode.standing(tmp_path, prefix="nothing_matches_this")
    assert standing["folders"] == bytecode.SCAN_LIMIT
    assert standing["counted_them_all"] is False
    assert "at least" in standing["why"], "it must not pass a bound off as a total"
