# WARP3/warp2/builders/tests/test_no_kept_bytecode_is_older_than_its_source.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/tests/
#              test_no_kept_bytecode_is_older_than_its_source.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : (stdlib) pathlib.
#  Description:
#    NO KEPT BYTECODE IN THE TREE IS OLDER THAN THE CODE IT WAS MADE FROM.
#    Python may read a .pyc from __pycache__ instead of the .py beside it, and
#    on this tree (OneDrive) the stats a .pyc is checked against are not to be
#    relied on - a .pyc older than its source has been read in place of the
#    source here before. What that looks like: a fix is written, its test
#    passes, and the live machine goes on running the old code.
#    MEASURED, 2026-11-29: `warp2/room/odd_jobs.py` had bytecode from 11-27
#    beside it, and the odd job that digs the vault's mine died on its first
#    line of progress 45 times out of 48 starts - the fix for that very line
#    (BUILD_LOG 2321) had been in the source, and tested, for two days. Eleven
#    other files were up to 145 hours behind their source, among them the
#    tag lane, the record's journal and the dehydrated lane's book.
#    Caches pytest writes (names with "-pytest-") are left out: those are
#    keyed by what the file holds, not by when it was written.
#  User intention (Andrew; project rules): "Clean as in no data in programs
#    will be left to interfere with new data". BUILD_LOG 2425.
# ============================================================================
"""No bytecode kept in the tree is older than the source it was made from."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOOKED_AT = ("warp2", "projects", "bench", "design")
LEEWAY = 1.0   # fault: ok a second, so a file written in the same moment as its source is not called old


def _behind() -> list:
    """Intention: every kept .pyc older than the .py beside it, worst first - (how far behind, the source)."""
    behind = []
    for folder in LOOKED_AT:
        for kept in (ROOT / folder).rglob("__pycache__/*.pyc"):
            if "archive" in kept.parts or "-pytest-" in kept.name:
                continue
            source = kept.parent.parent / f"{kept.name.split('.cpython-')[0]}.py"
            if not source.is_file():
                continue
            gap = source.stat().st_mtime - kept.stat().st_mtime
            if gap > LEEWAY:
                behind.append((gap, source.relative_to(ROOT)))
    return sorted(behind, reverse=True)


def test_no_kept_bytecode_is_older_than_its_source():
    behind = _behind()
    said = "; ".join(f"{name} ({gap / 3600:.1f} h behind)" for gap, name in behind[:8])
    assert not behind, (f"{len(behind)} file(s) have bytecode older than themselves in __pycache__, which this "
                        f"tree has read in place of the source before: {said}. Move them into "
                        f"archive/<date>_stale_pyc/ (they cannot be deleted from here) and the next run compiles "
                        f"from the source.")
