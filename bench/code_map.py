# WARP3/bench/code_map.py
#
# ============================================================================
#  Pathway   : WARP3/bench/code_map.py
#  Used by   : a person or a builder, by hand: `python bench/code_map.py` from the tree's root.
#  Uses      : stdlib ast, re, pathlib. Reads every .py under warp2/ and projects/; writes docs/CODE_MAP.md and
#              docs/code_map/<package>.md. Reads no state and runs none of the code it describes.
#  Description:
#    THE MAP OF THE CODE, MADE FROM THE CODE'S OWN WORDS. Every file in this tree opens with a header that says
#    what it is, who uses it and whose intention it serves. This reads those headers and writes them out as
#    pages a reader can walk: one index of every package (how many files, tests and lines, and what the package
#    says it is), and one page for each package listing every file with what its header says. Nothing here is
#    written by hand, so the map cannot drift from the code: run it again and it is current.
#  User intention (Andrew, 2026-12-02 23:54): "we need to get the source code in a format a computer science
#    engineer can easily read in a format they are used to ... we just need to make it more visible and
#    understandable".
# ============================================================================
"""Write docs/CODE_MAP.md and docs/code_map/*.md from the headers of the tree's own files."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOTS = ("warp2", "projects")
SKIPPED = {"__pycache__", "state", "archive", "_to_delete", ".git", "data"}
KEYS = ("Pathway", "Used by", "Uses", "Description", "User intention", "Seen")


class Header:
    """Intention: one file's header, read into its named parts; a part that is not there is empty."""

    def __init__(self, text: str) -> None:
        """Intention: the comment block at the top of the file, split by its own keys."""
        self.parts: dict = {}
        key = None
        for raw in text.splitlines():
            if not raw.startswith("#"):
                break
            line = raw[1:].rstrip()
            found = re.match(r"\s{1,3}([A-Z][A-Za-z ]+?)\s*(?:\([^)]*\))?\s*:\s?(.*)$", line)
            if found and found.group(1).strip() in KEYS:
                key = found.group(1).strip()
                self.parts.setdefault(key, [])
                if found.group(2).strip():
                    self.parts[key].append(found.group(2).strip())
            elif key is not None and line.strip() and not set(line.strip()) <= {"="}:
                self.parts[key].append(line.strip())

    def said(self, key: str) -> str:
        """Intention: that part as one run of words."""
        return " ".join(self.parts.get(key, []))


def docstring_of(text: str) -> str:
    """Intention: the module's own first docstring line; empty when the file cannot be read as Python."""
    try:
        return (ast.get_docstring(ast.parse(text)) or "").strip().splitlines()[0]
    except (SyntaxError, IndexError, ValueError):
        return ""


def first_sentences(words: str, most_characters: int) -> str:
    """Intention: whole sentences from the front, as many as fit; never a sentence cut in the middle."""
    kept = ""
    for sentence in re.split(r"(?<=[.!?])\s+", words):
        if kept and len(kept) + len(sentence) + 1 > most_characters:
            break
        kept = (kept + " " + sentence).strip()
    return kept


def files_of(folder: Path) -> list:
    """Intention: every Python file under a folder, skipping what is not code of the tree."""
    return sorted(p for p in folder.rglob("*.py") if not SKIPPED & set(p.parts))


def package_of(path: Path, root: Path) -> str:
    """Intention: the package a file is listed under - the first two folders (warp2/store, projects/behemoth_eye)."""
    parts = path.relative_to(root).parts
    return "/".join(parts[:2]) if len(parts) > 2 else parts[0]


def gather(root: Path) -> dict:
    """Intention: {package: [(path, header, docstring, lines)]} for the whole tree."""
    found: dict = {}
    for top in ROOTS:
        for path in files_of(root / top):
            text = path.read_text(encoding="utf-8", errors="replace")
            found.setdefault(package_of(path, root), []).append(
                (path.relative_to(root).as_posix(), Header(text), docstring_of(text), text.count("\n") + 1))
    return found


def is_test(path: str) -> bool:
    """Intention: a test file is one in a tests folder or named test_*."""
    return "/tests/" in path or path.rsplit("/", 1)[-1].startswith("test_")


def page(package: str, rows: list) -> str:
    """Intention: one package's page - what it says it is, then every file with its own description."""
    code = [row for row in rows if not is_test(row[0])]
    tests = [row for row in rows if is_test(row[0])]
    out = [f"# `{package}`", "",
           f"{len(code)} files of code ({sum(r[3] for r in code):,} lines), {len(tests)} test files "
           f"({sum(r[3] for r in tests):,} lines). Made by `bench/code_map.py` from each file's own header.", ""]
    said = next((r[2] for r in rows if r[0].endswith("__init__.py") and r[2]), "")
    if said:
        out += [f"> {said}", ""]
    out += ["## Code", ""]
    for path, header, doc, lines in code:
        out += [f"### `{path}` ({lines:,} lines)", ""]
        described = header.said("Description") or doc
        out += [first_sentences(described, 900) or "_(no description in its header)_", ""]
        for key in ("Used by", "Uses", "User intention"):
            if header.said(key):
                out += [f"- **{key}:** {first_sentences(header.said(key), 500)}"]
        out += [""]
    out += ["## Tests", ""]
    for path, header, doc, lines in tests:
        out += [f"- `{path}` - {first_sentences(header.said('Description') or doc, 240)}"]
    return "\n".join(out) + "\n"


def index(found: dict) -> str:
    """Intention: every package in one table, biggest first inside each root, linking to its page."""
    out = ["# Code map", "",
           "Every package in the tree: how much is in it and what it says it is. Each links to a page listing every "
           "file with the description from that file's own header. Made by `bench/code_map.py`; run it again after "
           "a change and the map is current.", ""]
    total_code = total_tests = total_lines = 0
    for top in ROOTS:
        out += [f"## `{top}/`", "", "| package | code files | lines | test files | what it says it is |",
                "|---|---:|---:|---:|---|"]
        packages = sorted((p for p in found if p.split("/")[0] == top),
                          key=lambda p: -sum(r[3] for r in found[p] if not is_test(r[0])))
        for package in packages:
            rows = found[package]
            code = [r for r in rows if not is_test(r[0])]
            tests = [r for r in rows if is_test(r[0])]
            lines = sum(r[3] for r in code)
            said = next((r[2] for r in rows if r[0].endswith("__init__.py") and r[2]), "")
            if not said and code:
                said = first_sentences(code[0][1].said("Description") or code[0][2], 160)
            name = package.replace("/", "__")
            out += [f"| [`{package}`](code_map/{name}.md) | {len(code)} | {lines:,} | {len(tests)} | "
                    f"{first_sentences(said, 200).replace('|', '/')} |"]
            total_code, total_tests, total_lines = total_code + len(code), total_tests + len(tests), total_lines + lines
        out += [""]
    out.insert(4, f"**In all:** {total_code:,} files of code, {total_lines:,} lines, and {total_tests:,} test files.")
    out.insert(5, "")
    return "\n".join(out) + "\n"


def write(root: Path, say=print) -> dict:
    """Intention: the index and every package's page written under docs/; what was written."""
    found = gather(root)
    home = root / "docs" / "code_map"
    home.mkdir(parents=True, exist_ok=True)
    for package, rows in found.items():
        (home / (package.replace("/", "__") + ".md")).write_text(page(package, rows), encoding="utf-8")
        say(f"{package}: {len(rows)} files")
    (root / "docs" / "CODE_MAP.md").write_text(index(found), encoding="utf-8")
    return {"packages": len(found), "files": sum(len(rows) for rows in found.values())}


if __name__ == "__main__":
    print(write(Path(__file__).resolve().parents[1]))
