# WARP3/warp2/builders/notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/notes.py
#  Used by   : design/tests/test_every_new_part_has_a_note.py (every worker's CHECK_FIXES run),
#              `python -m warp2.builders.notes` (the report; --rebase writes the baseline).
#  Uses      : design/plans/notes_baseline.json (what was missing on 2026-12-04, by file and kind),
#              warp2/record/kept_file.py (the baseline read and written whole); (stdlib) ast, pathlib, sys.
#  Description:
#    WHETHER EVERY PART OF THE CODE SAYS WHY IT IS THERE. Every .py file the tree holds (tests and projects
#    too - all of it goes to GitHub) is read and three things are counted, by file:
#      header      - a field of the file's header that is not there: Pathway, Used by, Uses, Description,
#                    User intention (one for each field missing; all five when the file has no header at all)
#      part        - a class or function with no note: no docstring, no comment on the line above it (above
#                    its decorators when it has them) and no comment as its first line
#      unreadable  - a file Python cannot read at all, so its parts cannot be checked
#    The baseline holds what was missing on the day this was written. A file may never have MORE missing than
#    its baseline, and a file not in the baseline may have none - so nothing new goes out without its notes.
#    A note written into an old file lowers its count; --rebase records that.
#  User intention (Andrew, project rule): "Intention notes of what a part of the code is meant to do and why it
#    is there in reference to the code as a whole will be on every part of the code ... Each file will also have
#    a header". (2026-12-04 22:32): "We need to make sure every part on GitHub has a not for reason and the code
#    is commented."
# ============================================================================
"""Every part of the code says why it is there: what is missing is counted, and nothing new may be missing."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

BASELINE = Path("design/plans/notes_baseline.json")
# Intention: folders that are not the tree's own code and are never sent - old copies, working state, caches.
SKIP_PARTS = {"archive", "state", "__pycache__", ".git", "node_modules", ".venv", "venv", "_to_delete"}
FIELDS = ("Pathway", "Used by", "Uses", "Description", "User intention")


def header_gaps(lines: list) -> list:
    """Intention: the header fields this file does not have - every field when its first line is not a comment."""
    if not lines or not lines[0].lstrip("﻿").startswith("#"):
        return list(FIELDS)
    # Intention: the header is the file's first block of comment lines, however long it is (found 2026-12-04:
    # warp2/work/side/true_image_lessons.py says its user intention on line 124 of its header).
    top = []
    for line in lines:
        if line.strip() and not line.lstrip("﻿").startswith("#"):
            break
        top.append(line.lower())
    head = "\n".join(top)
    return [field for field in FIELDS if field.lower() not in head]


def header_of(path) -> dict:
    """Intention: a file's header as its fields - {"Pathway": ..., "Description": ..., "User intention": ...} - read
    from the first block of comment lines, however long it is. A field the header does not carry is not in the
    answer at all, so nothing invents one. This is how a part of the tree says what it is there for, in the words
    whoever built it wrote (Andrew, 2026-12-17: a part must "follow the intentions of why it is there")."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:  # fault: ok - a file that cannot be read carries no header to give back
        return {}
    top = []
    for line in lines:
        if line.strip() and not line.lstrip("\ufeff").startswith("#"):
            break
        top.append(line.lstrip("\ufeff").lstrip("#").rstrip())
    said: dict = {}
    field = ""
    for line in top:
        head = line.strip()
        # Intention: the rule lines that box a header in are not words anyone wrote about the file.
        if head and set(head) <= {"="}:
            field = ""
            continue
        found = next((one for one in FIELDS if head.lower().startswith(one.lower())), "")
        if found and ":" in head:
            field = found
            said[field] = head.split(":", 1)[1].strip()
        elif field and head:
            said[field] = (said[field] + " " + head).strip()
    return said


def _noted(node, lines: list) -> bool:
    """Intention: whether one class or function carries a note - a docstring, a comment just above it (above its
    decorators when it has them), or a comment as the first line inside it."""
    if ast.get_docstring(node):
        return True
    first = min([node.lineno] + [each.lineno for each in getattr(node, "decorator_list", [])])
    above = lines[first - 2].strip() if first >= 2 else ""
    inside = lines[node.body[0].lineno - 2].strip() if node.body and node.body[0].lineno - 1 > node.lineno else ""
    return above.startswith("#") or inside.startswith("#")


def parts_without_a_note(text: str) -> list:
    """Intention: [(line, name)] of every class and function in the text with no note; raises SyntaxError when
    Python cannot read the text."""
    lines = text.splitlines()
    return sorted((node.lineno, node.name) for node in ast.walk(ast.parse(text))
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not _noted(node, lines))


FOUND_COPIES = "projects/game_builder/found/"


def is_found_copy(path) -> bool:
    """Intention: whether this file is a game copy the warp found and keeps as it was found (fetch_copy.py)."""
    return FOUND_COPIES in Path(path).as_posix() and "/sources/" not in Path(path).as_posix()


def missing_in(path: Path) -> list:
    """Intention: [(kind, line, what)] for one file - its header's missing fields, its parts with no note, or the
    one line saying Python cannot read it."""
    # Intention: a byte-order mark at the start of a file is not part of its code - Python reads past it, so
    # the check does too (found 2026-12-04: two files said to be unreadable for nothing but that mark).
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    found = [("header", 1, field) for field in header_gaps(text.splitlines())]
    try:
        # Intention (BUILD_LOG 2758): a game copy the warp found (projects/game_builder/found/, fetch_copy.py) is
        # another author's code kept as it was found, under its licence - its header says why it is kept and where
        # it came from, but its own classes and functions are not ours to write notes into.
        if not is_found_copy(path):
            found += [("part", line, name) for line, name in parts_without_a_note(text)]
    except (SyntaxError, ValueError) as trouble:
        found.append(("unreadable", int(getattr(trouble, "lineno", 0) or 0), type(trouble).__name__))
    return found


def tree_notes(root: Path) -> dict:
    """Intention: {relative path: [(kind, line, what)]} for every .py file of the tree with something missing."""
    import os
    root, found = Path(root), {}
    for folder, inner, names in os.walk(root):
        # Intention: a skipped folder is not walked into at all - state and archive hold millions of files.
        inner[:] = sorted(name for name in inner if name not in SKIP_PARTS)
        for name in sorted(names):
            if not name.endswith(".py"):
                continue
            path = Path(folder) / name
            got = missing_in(path)
            if got:
                found[path.relative_to(root).as_posix()] = got
    return dict(sorted(found.items()))


def counted(found: dict) -> dict:
    """Intention: {path: {kind: how many}}."""
    out = {}
    for path, rows in found.items():
        for kind, _line, _what in rows:
            out.setdefault(path, {})[kind] = out.setdefault(path, {}).get(kind, 0) + 1
    return out


def new_against(found: dict, baseline: dict) -> list:
    """Intention: everything missing beyond the baseline - (path, kind, now, allowed, what) - most first."""
    out = []
    for path, kinds in counted(found).items():
        for kind, count in kinds.items():
            allowed = int((baseline.get(path) or {}).get(kind, 0))
            if count > allowed:
                out.append((path, kind, count, allowed,
                            [f"{line}: {what}" for k, line, what in found[path] if k == kind]))
    out.sort(key=lambda row: row[3] - row[2])
    return out


def read_baseline(root: Path) -> dict:
    """Intention: the baseline as kept; none kept is an empty one (everything missing is then new)."""
    from warp2.record.kept_file import read_kept
    return dict(read_kept(Path(root) / BASELINE, {}))


def write_baseline(root: Path, found: dict) -> Path:
    """Intention: the counts as they stand, written whole."""
    from warp2.record.kept_file import write_kept
    path = Path(root) / BASELINE
    write_kept(path, counted(found), indent=1, sort_keys=True)
    return path


def report(root: Path) -> str:
    """Intention: what is missing in all, and what is new against the baseline, in plain lines."""
    found = tree_notes(root)
    totals = {}
    for kinds in counted(found).values():
        for kind, count in kinds.items():
            totals[kind] = totals.get(kind, 0) + count
    new = new_against(found, read_baseline(root))
    lines = [f"{len(found)} file(s) with something missing: " + ", ".join(f"{kind} {count}" for kind, count in sorted(totals.items())),
             f"{len(new)} new against the baseline"]
    lines += [f"  {path} {kind}: {now} (baseline {allowed}) - " + "; ".join(what[:6])
              for path, kind, now, allowed, what in new]
    return "\n".join(lines)


def main(argv: list) -> int:
    """Intention: the report for the tree named (or the one this is run in); --rebase writes the baseline first."""
    args = [each for each in argv if not each.startswith("--")]
    root = Path(args[0]) if args else Path.cwd()
    if "--rebase" in argv:
        print(f"baseline written: {write_baseline(root, tree_notes(root))}")
    print(report(root))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
