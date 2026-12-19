# WARP3/warp2/builders/tests/test_a_header_still_says_what_its_file_uses.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/tests/test_a_header_still_says_what_its_file_uses.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/integrity/discipline.py (imported_in, uses_problems_text,
#              header_of_text), warp2/builders/keeping.py.
#  Description:
#    The per-file rules have always checked that a header HAS its fields;
#    nothing checked whether what they say is still true, and a header that no
#    longer matches the code is worse than a missing one because it is read and
#    believed. Only the imports at the top of a file are counted: the warp
#    imports inside functions on purpose, and counting those made two files in
#    three look wrong (26,572 unsaid imports) where the real figure over the
#    tree's own source is 1,987 files of 3,547 and 5,102 unsaid imports.
#    Keeping reads one part at a time, because the worker that answers for a
#    part is the one that works through it.
#  User intention (Andrew, project standard): "Each file will also have a
#    header that will have all files that are using said file and what files
#    it uses." (2026-12-17 21:58): "makes sure the parts of that part it is
#    looking into ... follows the intentions of why it is there."
# ============================================================================
from __future__ import annotations

from warp2.builders.keeping import Keeping
from warp2.integrity.discipline import header_of_text, imported_in, uses_problems_text

A_FILE = '''# WARP3/warp2/thing/one.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/thing/one.py
#  Used by   : nobody yet.
#  Uses      : warp2/room/mine.py (the room); stdlib pathlib.
#  Description: a thing.
#  User intention: keep it plain.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy
from warp2.room.mine import my_room


def later():
    """Intention: something imported only when it is needed."""
    import torch
    return torch
'''


def test_only_the_imports_at_the_top_are_counted():
    """Intention: an import inside a function is on purpose and no header has ever listed those."""
    assert imported_in(A_FILE) == {"__future__", "pathlib", "numpy", "warp2.room.mine"}
    assert "torch" in imported_in(A_FILE, inside=True)


def test_a_header_is_read_as_its_fields_from_text_alone():
    """Intention: the per-file rules need no file on disk."""
    said = header_of_text(A_FILE)
    assert said["Uses"] == "warp2/room/mine.py (the room); stdlib pathlib."
    assert said["User intention"] == "keep it plain."


def test_what_the_header_does_not_say_is_named():
    """Intention: numpy is imported at the top and the header does not say so."""
    found = uses_problems_text(A_FILE, "warp2/thing/one.py")
    assert found == ["warp2/thing/one.py: the header's Uses does not say it imports numpy"]


def test_a_module_named_by_its_path_or_its_last_word_counts_as_said():
    """Intention: "warp2/room/mine.py" names warp2.room.mine, and "stdlib pathlib" names pathlib."""
    found = uses_problems_text(A_FILE, "x.py")
    assert not [one for one in found if "pathlib" in one or "warp2.room.mine" in one]


def test_a_file_that_does_not_parse_is_left_to_the_other_checks():
    """Intention: a syntax error is named by the rules that name syntax errors, not as an unsaid import."""
    assert imported_in("def (:") == set()
    assert uses_problems_text("def (:", "x.py") == []


def test_a_part_is_read_file_by_file(tmp_path):
    """Intention: an owner is handed its own part, not the whole tree."""
    part = tmp_path / "warp2" / "thing"
    part.mkdir(parents=True)
    (part / "one.py").write_text(A_FILE, encoding="utf-8")
    (part / "two.py").write_text("# WARP3/warp2/thing/two.py\n#  Uses      : stdlib pathlib.\n"
                                 "from pathlib import Path\n", encoding="utf-8")
    keeping = Keeping(tmp_path)
    said = keeping.said("warp2/thing")
    assert said == {"area": "warp2/thing", "files": 2, "drifted": 1, "unsaid": 1}
    assert list(keeping.of("warp2/thing")) == ["warp2/thing/one.py"]


def test_copies_under_state_and_archive_are_not_the_trees_source(tmp_path):
    """Intention: reading the kept copies made the drift look four times worse than it is."""
    part = tmp_path / "warp2" / "thing"
    (part / "sub").mkdir(parents=True)
    (part / "one.py").write_text(A_FILE, encoding="utf-8")
    for where in ("state", "archive", "__pycache__"):
        copy = tmp_path / where / "warp2" / "thing"
        copy.mkdir(parents=True)
        (copy / "one.py").write_text(A_FILE, encoding="utf-8")
    assert Keeping(tmp_path).said("warp2/thing")["files"] == 1


def test_a_part_that_is_not_there_reads_as_nothing(tmp_path):
    """Intention: a part the record names and the tree no longer has is empty, not an error."""
    assert Keeping(tmp_path).said("warp2/gone") == {"area": "warp2/gone", "files": 0, "drifted": 0, "unsaid": 0}
