# WARP3/warp2/webs/practice_sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/practice_sources.py
#  Used by   : warp2/webs/practice.py (PracticeWeb — what the practice web is
#              made of), warp2/webs/tests/test_the_practice_web.py.
#  Uses      : warp2/builders/entries.py (LogEntries — the build log, entry
#              by entry), warp2/builders/marks.py (Undone — which builds a
#              later one undid), warp2/integrity/discipline.py (REQUIRED — the
#              header every file keeps), warp2/webs/proof.py (levels, origins);
#              (stdlib) ast, hashlib, re, pathlib.
#  Description:
#    Where each code part's practices come from — only the record, never
#    made up (design/research/PRACTICE_WEB.md):
#      * AndrewsWords — each test in design/tests/test_andrews_design.py:
#        his words (the docstring) are the practice, the first check is the
#        example, and the files it reads or imports are the parts it is on.
#        Given; never voted out.
#      * BuildRecord — the build log, read by the builders' own reader:
#        a build a later one undid is a "do not repeat" practice on the files
#        it named; a build that held and says its test failed on the old code
#        and passed on the new is a proven practice, its tests the example.
#        Each one's temperature on a file is that file's own record (how many
#        of the builds on it held) times how recent the build is among the
#        practices on that file — no set number.
#      * TreeRules — the header and intention-note rule every file keeps,
#        read from discipline.py so it says what the gate checks.
#      * Neighbours — the files each file says it uses and is used by, read
#        from its own header (BUILD_LOG 1076), so a file's practice web can
#        bring the practices of the files next to it (one step, never two).
#  User intention (Andrew, 2026-11-02): "the best practice for a code part in
#    the warp to be obvious to models. Maybe we should make it a system or
#    web in the kg."
# ============================================================================
from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

# Intention: the parts a practice is on — code a model changes, not notes or logs.
CODE_SUFFIXES = (".py", ".bat")
# Intention: the two header fields that name a file's neighbours, and the header's other fields (where they stop).
NEAR_FIELDS = ("Used by", "Uses")
FIELD = re.compile(r"^#\s+(Pathway|Used by|Uses|Description|User intention)\b")
# Intention: a path a header names — from the tree's root or from the file's own package ("ladder/glimpse.py"),
# braces allowed ("a/{b,c}.py"), ending in a code file.
HEADER_PATH = re.compile(r"(?:WARP3/)?([A-Za-z0-9_][A-Za-z0-9_./-]*?(?:\{[A-Za-z0-9_,./-]+\}[A-Za-z0-9_./-]*?)?\.(?:py|bat))\b")
# Intention: a build that proved itself says its test failed on the old code and passed on the new.
PROVEN_WORDS = re.compile(r"fail\w*\s+(?:on|with|against)\s+(?:the\s+)?old", re.I)
DESIGN_TEST = "design/tests/test_andrews_design.py"


@dataclass
class Practice:
    """One practice: what it says, an example, where it came from, and the parts it is on with their temperatures.

    Intention: `pid` is stable for the same practice, so a turn that finds it
    again is the same row; `on` maps each file to this practice's
    temperature there (0..1).
    """

    pid: str
    kind: str
    says: str
    example: str
    evidence: str
    level: int
    origin: str
    on: dict = field(default_factory=dict)


def code_part(root: Path, rel: str) -> bool:
    """Intention: a file of the tree that is code a model works on."""
    return rel.endswith(CODE_SUFFIXES) and (Path(root) / rel).is_file()


class AndrewsWords:
    """Andrew's design tests, read as practices on the files each one guards."""

    def __init__(self, root: Path) -> None:
        """Intention: the tree; the design test is read from it."""
        self.root = Path(root)
        self.path = self.root / DESIGN_TEST

    def practices(self) -> list:
        """Intention: one practice per design test that has his words and names at least one code file."""
        from warp2.webs import proof
        try:
            text = self.path.read_text(encoding="utf-8")
            tree = ast.parse(text)
        except (OSError, SyntaxError):
            return []
        names = ModulePaths(self.root, tree).names()
        out = []
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test_"):
                continue
            words = (ast.get_docstring(node) or "").strip()
            files = [f for f in GuardedFiles(self.root, names).of(node) if code_part(self.root, f)]
            if not words or not files:
                continue
            out.append(Practice(pid=f"practice:andrew:{node.name}", kind="andrew", says=words,
                                example=FirstCheck(text).of(node), evidence=f"{DESIGN_TEST}::{node.name}",
                                level=proof.STATED, origin=proof.GIVEN, on={f: 1.0 for f in files}))
        return out


class ModulePaths:
    """The design test's own path names (ROOT, EYE) as folders of the tree.

    Intention: ROOT is the tree; any other module-level name made from ROOT
    by `/` is read the same way, so a new name in the test is followed.
    """

    def __init__(self, root: Path, tree) -> None:
        """Intention: the tree and the parsed test."""
        self.root = Path(root)
        self.tree = tree

    def names(self) -> dict:
        """Intention: {name: path from the root, "" for the root itself}."""
        found = {"ROOT": ""}
        for node in self.tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                rel = Slashes(found).of(node.value)
                if rel is not None:
                    found[node.targets[0].id] = rel
        return found


class Slashes:
    """Intention: a `NAME / "a" / "b"` chain read as the path it builds, or None when it is not one."""

    def __init__(self, names: dict) -> None:
        """Intention: the names already known to be folders of the tree."""
        self.names = names

    def of(self, node):
        """Intention: the relative path the chain builds, or None."""
        parts = []
        while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            if not (isinstance(node.right, ast.Constant) and isinstance(node.right.value, str)):
                return None
            parts.append(node.right.value)
            node = node.left
        if not isinstance(node, ast.Name) or node.id not in self.names:
            return None
        base = self.names[node.id]
        return "/".join([p for p in [base] if p] + list(reversed(parts)))


class GuardedFiles:
    """The files one design test reads or imports.

    Intention: a path built from ROOT or EYE is a file it reads; `from
    warp2.x import y` or `from behemoth_eye.x import y` is a file it runs.
    Only files that exist are kept.
    """

    def __init__(self, root: Path, names: dict) -> None:
        """Intention: the tree and the test's path names."""
        self.root = Path(root)
        self.names = names

    def of(self, node) -> list:
        """Intention: every file the test touches, in the order it touches them, each once."""
        found = []
        for inner in ast.walk(node):
            rels = []
            if isinstance(inner, ast.BinOp):
                rels = [Slashes(self.names).of(inner)]
            elif isinstance(inner, ast.ImportFrom) and inner.module:
                rels = [self._imported(inner.module, alias.name) for alias in inner.names]
            for rel in rels:
                if rel and rel not in found and (self.root / rel).is_file():
                    found.append(rel)
        return found

    def _imported(self, module: str, name: str):
        """Intention: `from module import name` as a file — the module `name` when it is one, else the module itself."""
        return self._module(f"{module}.{name}") or self._module(module)

    def _module(self, module: str):
        """Intention: a module name as its file that exists — warp2 at the root, behemoth_eye under projects — or None."""
        parts = module.split(".")
        base = "projects/" if parts[0] == "behemoth_eye" else ("" if parts[0] == "warp2" else None)
        if base is None:
            return None
        stem = base + "/".join(parts)
        for rel in (stem + ".py", stem + "/__init__.py"):
            if (self.root / rel).is_file():
                return rel
        return None


class FirstCheck:
    """Intention: the test's first `assert`, as written — the example of the practice."""

    def __init__(self, text: str) -> None:
        """Intention: the test file's text, for the source of a line."""
        self.text = text

    def of(self, node) -> str:
        """Intention: the first assert's source, or "" when the test has none."""
        for inner in ast.walk(node):
            if isinstance(inner, ast.Assert):
                return (ast.get_source_segment(self.text, inner) or "").strip()
        return ""


class BuildRecord:
    """The build log as practices: undone builds to not repeat, proven builds to follow."""

    def __init__(self, root: Path, state: Path) -> None:
        """Intention: the tree (its log) and the state folder."""
        self.root = Path(root)
        self.state = Path(state)

    def practices(self) -> list:
        """Intention: each undone or proven build that names code files, with its temperature on each."""
        from warp2.builders.entries import LogEntries
        from warp2.builders.marks import Undone
        entries = LogEntries(self.root).all()
        undone = {n: by for n, by in Undone().of(entries).items()}
        by_number = {e.number: e for e in entries}
        record = FileRecord()
        found = []
        for entry in entries:
            files = [f for f in Changed(entry).files(self.root) if code_part(self.root, f)]
            record.add(files, entry.number in undone)
            made = self._one(entry, files, undone, by_number)
            if made is not None:
                found.append(made)
        record.warm(found)
        return found

    def _one(self, entry, files: list, undone: dict, by_number: dict):
        """Intention: the practice one build is, or None when it is neither undone nor proven, or names no code."""
        from warp2.webs import proof
        if not files:
            return None
        if entry.number in undone:
            by = _first_number(undone[entry.number])
            after = by_number.get(by)
            return Practice(pid=f"practice:build:{entry.number}:undone", kind="undone",
                            says=f"Undone by build {by}; do not repeat: {entry.title}",
                            example=f"What replaced it (build {by}): {after.title}" if after else "",
                            evidence=f"docs/BUILD_LOG.md #{entry.number} (undone by #{by})",
                            level=proof.PROVEN, origin=proof.DONE, on={f: 0.0 for f in files})
        if PROVEN_WORDS.search(entry.body):
            named = [f for f in entry.files(self.root) if code_part(self.root, f)]
            tests = [f for f in named if _is_test(f)]
            parts = [f for f in files if not _is_test(f)]
            if not parts:
                return None
            return Practice(pid=f"practice:build:{entry.number}:proven", kind="proven", says=entry.title,
                            example=("Proved by " + ", ".join(tests)) if tests else "",
                            evidence=f"docs/BUILD_LOG.md #{entry.number} ({entry.author})",
                            level=proof.PROVEN, origin=proof.DONE, on={f: 0.0 for f in parts})
        return None


def _is_test(rel: str) -> bool:
    """Intention: a test file — in a tests folder, or named test_*."""
    return "/tests/" in rel or Path(rel).name.startswith("test_")


class Changed:
    """The files a build changed: those it names before its "Test:" part.

    Intention: the "Test:" part says how the build was checked, and nearly
    every one names the tree's own checker (warp2/integrity/discipline.py)
    there; a file named only there was not changed by the build, so it is no
    part of the practice. Tests are still read from the whole entry.
    """

    TEST_PART = re.compile(r"^Test:", re.M)

    def __init__(self, entry) -> None:
        """Intention: one log entry."""
        self.entry = entry

    def files(self, root) -> list:
        """Intention: the files the entry names before its "Test:" part (all of it when it has none)."""
        from warp2.builders.entries import Entry
        body = self.entry.body
        cut = self.TEST_PART.search(body)
        head = body[:cut.start()] if cut else body
        return Entry(self.entry.number, self.entry.title, self.entry.author, self.entry.date, head).files(root)


def _first_number(value) -> int:
    """Intention: the build number in an Undone answer, whatever shape it came in (a number, or text that says it)."""
    if isinstance(value, int):
        return value
    match = re.search(r"\d+", str(value))
    return int(match.group(0)) if match else 0


class FileRecord:
    """Each file's own record in the log, and the temperature that gives each practice on it.

    Intention: a file's rate is (held + 1) / (builds + 2) — the same even
    start the webs' lift uses — so one build is a whisper and many are a
    voice. A practice's temperature on a file is that rate times how recent
    the practice is among the file's practices (the newest is 1).
    """

    def __init__(self) -> None:
        """Intention: counts per file, filled as the log is read oldest first."""
        self.builds: dict = {}
        self.held: dict = {}

    def add(self, files: list, was_undone: bool) -> None:
        """Intention: one build counted on each file it named."""
        for f in files:
            self.builds[f] = self.builds.get(f, 0) + 1
            self.held[f] = self.held.get(f, 0) + (0 if was_undone else 1)

    def rate(self, f: str) -> float:
        """Intention: how often builds on this file held."""
        return (self.held.get(f, 0) + 1.0) / (self.builds.get(f, 0) + 2.0)

    def warm(self, practices: list) -> None:
        """Intention: each practice's temperature on each of its files, oldest practice coolest."""
        order: dict = {}
        for p in practices:
            for f in p.on:
                order.setdefault(f, []).append(p)
        for f, held in order.items():
            for place, p in enumerate(held, 1):
                p.on[f] = round(self.rate(f) * place / len(held), 6)


class TreeRules:
    """The rule every file keeps — its header and an intention note on every part — as one given practice."""

    def practice(self, files: list) -> Practice:
        """Intention: the rule as discipline.py checks it, on the given files (Python files only)."""
        from warp2.integrity.discipline import REQUIRED
        from warp2.webs import proof
        fields = ", ".join(f.split(":")[0].strip() for f in REQUIRED)
        says = ("Every file starts with '# WARP3/<its path>' and its header has " + fields +
                "; every function and class has an intention note (a docstring, or an 'Intention' comment right "
                "above it). Code is complete, in the smallest practical classes, and only what was asked is changed.")
        digest = hashlib.sha256(says.encode("utf-8")).hexdigest()[:10]
        return Practice(pid=f"practice:tree:{digest}", kind="tree", says=says,
                        example="# WARP3/warp2/webs/practice.py", evidence="warp2/integrity/discipline.py REQUIRED",
                        level=proof.STATED, origin=proof.GIVEN,
                        on={f: 1.0 for f in files if f.endswith(".py")})


class Neighbours:
    """The files next to each file: what its header says it uses and what uses it.

    Intention: the header is the tree's own map of itself (every file must
    keep one, discipline.py), so nothing is guessed. Only the top of each
    file is read, and only for files that have practices. The map is made
    both ways: if a says it uses b, b is next to a and a is next to b.
    """

    def __init__(self, root: Path) -> None:
        """Intention: the tree."""
        self.root = Path(root)

    def of(self, files) -> dict:
        """Intention: {file: set of code files next to it}, both ways, for these files and the files they name."""
        near: dict = {}
        for f in files:
            for other in self.named(f):
                if other != f:
                    near.setdefault(f, set()).add(other)
                    near.setdefault(other, set()).add(f)
        return near

    def named(self, rel: str) -> list:
        """Intention: the code files one file's "Used by" and "Uses" fields name, that exist."""
        text = self._header(rel)
        found = []
        for raw in HEADER_PATH.findall(text):
            for path in _spread(raw):
                where = self._where(rel, path)
                if where and where not in found and where != rel:
                    found.append(where)
        return found

    def _where(self, rel: str, path: str):
        """The file a header's path means, or None.

        Intention: a path from the tree's root is taken as it is ("eye/..."
        is the Eye's package); otherwise it is read from the file's own
        folder, then each folder above it, nearest first, because headers
        name files from their own package ("picture_head/head.py" inside
        eye/picture_head/). Only a code file that exists counts.
        """
        path = EYE_PREFIX.sub("projects/behemoth_eye/eye/", path)
        if code_part(self.root, path):
            return path
        folder = Path(rel).parent
        while True:
            candidate = (folder / path).as_posix()
            if code_part(self.root, candidate):
                return candidate
            if folder == Path("."):
                return None
            folder = folder.parent

    def _header(self, rel: str) -> str:
        """Intention: the "Used by" and "Uses" fields of a file's header as one line, braces closed up."""
        try:
            with open(self.root / rel, encoding="utf-8", errors="replace") as handle:
                lines = []
                for line in handle:
                    if not line.startswith("#"):
                        break
                    lines.append(line.rstrip("\n"))
        except OSError:
            return ""
        kept, keeping = [], False
        for line in lines:
            field = FIELD.match(line)
            if field:
                keeping = field.group(1) in NEAR_FIELDS
            if keeping:
                kept.append(line.lstrip("#").strip())
        text = " ".join(kept)
        return re.sub(r"\{[^}]*\}", lambda m: m.group(0).replace(" ", ""), text)


# Intention: the Eye's files are often named from their own package ("eye/errors/makers.py").
EYE_PREFIX = re.compile(r"^eye/")


def _spread(path: str) -> list:
    """Intention: "a/{b,c}.py" as ["a/b.py", "a/c.py"]; a path with no braces as itself."""
    match = re.search(r"\{([^}]*)\}", path)
    if not match:
        return [path]
    head, tail = path[:match.start()], path[match.end():]
    return [head + part.strip() + tail for part in match.group(1).split(",") if part.strip()]
