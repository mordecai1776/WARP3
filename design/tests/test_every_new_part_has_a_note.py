# WARP3/design/tests/test_every_new_part_has_a_note.py
#
# ============================================================================
#  Pathway   : WARP3/design/tests/test_every_new_part_has_a_note.py
#  Used by   : pytest; CHECK_FIXES.bat (every worker's check).
#  Uses      : warp2/builders/notes.py, design/plans/notes_baseline.json.
#  Description:
#    No file of the tree may have more missing than its baseline - a header field, a class or function with no
#    note, or a file Python cannot read - and a new file may have none. So nothing new goes to GitHub without
#    saying why it is there. The checker itself is tried on small made-up files.
#  User intention (Andrew, 2026-12-04 22:32): "We need to make sure every part on GitHub has a not for reason and
#    the code is commented." BUILD_LOG 2661.
# ============================================================================
"""Nothing new is added without its notes; the checker sees each kind of missing note."""
from __future__ import annotations

from pathlib import Path

from warp2.builders import notes

ROOT = Path(__file__).resolve().parents[2]

WHOLE = '''# WARP3/x/whole.py
#
#  Pathway   : WARP3/x/whole.py
#  Used by   : nothing.
#  Uses      : nothing.
#  Description: a made-up file with every note.
#  User intention (Andrew): a made-up line.
"""A made-up file."""


class Thing:
    """Intention: a made-up class."""

    # Intention: a comment above counts as the note.
    @staticmethod
    def above() -> int:
        return 1

    def inside(self) -> int:
        # Intention: a comment as the first line counts as the note.
        return 2
'''


def test_nothing_new_is_missing_its_notes():
    """Intention: every file is at or under its baseline; what is new is named with its file and lines."""
    new = notes.new_against(notes.tree_notes(ROOT), notes.read_baseline(ROOT))
    said = "\n".join(f"{path} {kind}: {now} (baseline {allowed})\n  " + "\n  ".join(what[:8])
                     for path, kind, now, allowed, what in new)
    assert not new, ("a part was added without a note saying why it is there - write its intention note (and the "
                     "file's header: Pathway, Used by, Uses, Description, User intention):\n" + said)


def test_a_file_with_every_note_has_nothing_missing(tmp_path):
    """Intention: a docstring, a comment above (above the decorator too) and a comment inside each count."""
    path = tmp_path / "whole.py"
    path.write_text(WHOLE, encoding="utf-8")
    assert notes.missing_in(path) == []


def test_the_checker_sees_each_kind(tmp_path):
    """Intention: a bare file is missing all five header fields and its part's note; a broken one is unreadable."""
    bare = tmp_path / "bare.py"
    bare.write_text("def f():\n    return 1\n", encoding="utf-8")
    got = notes.missing_in(bare)
    assert [what for kind, _line, what in got if kind == "header"] == list(notes.FIELDS)
    assert [(kind, what) for kind, _line, what in got if kind == "part"] == [("part", "f")]
    broken = tmp_path / "broken.py"
    broken.write_text("# a comment\ndef f(:\n", encoding="utf-8")
    assert [kind for kind, _line, _what in notes.missing_in(broken)].count("unreadable") == 1


def test_a_new_file_may_have_nothing_missing_and_an_old_one_no_more_than_before():
    """Intention: the rule itself - beyond the baseline is new; at or under it is not."""
    found = {"old.py": [("part", 3, "f"), ("part", 9, "g")], "new.py": [("header", 1, "Uses")]}
    assert notes.new_against(found, {"old.py": {"part": 2}}) == [("new.py", "header", 1, 0, ["1: Uses"])]
    assert [row[:4] for row in notes.new_against(found, {"old.py": {"part": 1}, "new.py": {"header": 1}})] == [
        ("old.py", "part", 2, 1)]
