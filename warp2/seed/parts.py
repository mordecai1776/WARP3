# WARP2/warp2/seed/parts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/parts.py
#  Used by   : warp2/seed/card.py (the parts a seed carries), warp2/seed/ways.py
#              (which parts a "build something different" start takes),
#              warp2/seed/tests/test_three_ways_to_start_from_a_seed.py.
#  Uses      : stdlib ast, pathlib.
#  Description:
#    A SEED IS A CORE AND ITS PARTS. The core is everything that is not under
#    projects/ (warp2/, design/, docs/, the root files). Each folder under
#    projects/ is a part. What a part needs is read from its code, not
#    written down by hand: every `import projects.<part>` / `from
#    projects.<part> ...` in a file makes the file's own part need that part,
#    and so does a bare import of a package or module only that part has (in
#    the part or its src/ folder, which the test run puts on the path).
#    The core's needs come along always, because the core cannot run without
#    them. Choosing parts takes the core, the chosen parts, and everything
#    they need, all the way down (`Parts.closed`).
#  User intention (Andrew, 2026-11-09 01:40): "We need an adaptive system that
#    can accommodate a person just wanting to start their own, a person
#    wanting to build off of something else, or a person wanting to build
#    something different. Think about the basic principles. Clean, adaptive,
#    smooth, modular." (BUILD_LOG 1467.)
# ============================================================================
"""The core and the parts of a seed, and what each part needs, read from its imports."""
from __future__ import annotations

import ast

# Intention: the name the core goes by among the parts.
CORE = "core"

# Intention: where the parts live in the tree.
PARTS_FOLDER = "projects"


def part_of(rel: str) -> str:
    """Intention: the part a file belongs to - "projects/<part>/..." is that part; anything else is the core."""
    bits = str(rel).replace("\\", "/").split("/")
    return bits[1] if len(bits) > 2 and bits[0] == PARTS_FOLDER else CORE


def imported_parts(source: str, names: dict | None = None) -> set:
    """Every part this code imports, read from its syntax tree; none when it does not parse.

    Intention: `projects.<part>` is that part; a bare name a part provides (its own top-level package or module,
    or one in its src/ folder - run_tests.py puts those on the path) is that part too, when only one part has it.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    found = set()
    for node in ast.walk(tree):
        took = []
        if isinstance(node, ast.Import):
            took = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            took = [node.module]
        for name in took:
            bits = name.split(".")
            if len(bits) > 1 and bits[0] == PARTS_FOLDER:
                found.add(bits[1])
            elif names and bits[0] in names:
                found.add(names[bits[0]])
    return found


def top_names(files) -> dict:
    """Intention: {a bare top-level name: the one part that provides it} - its packages and modules, and those in its src/."""
    import sys
    seen: dict = {}
    for rel in files:
        bits = str(rel).replace("\\", "/").split("/")
        if len(bits) < 3 or bits[0] != PARTS_FOLDER:
            continue
        inner = bits[3:] if bits[2] == "src" and len(bits) > 3 else bits[2:]
        if not inner or inner[0] in ("tests", "test", "conftest.py", "setup.py", "__init__.py"):
            continue
        name = inner[0][:-3] if len(inner) == 1 and inner[0].endswith(".py") else (inner[0] if len(inner) > 1 else "")
        if name and name.isidentifier() and name not in sys.stdlib_module_names and name != PARTS_FOLDER:
            seen.setdefault(name, set()).add(bits[1])
    return {name: next(iter(parts)) for name, parts in seen.items() if len(parts) == 1}


class Parts:
    """The parts of a set of files, and what each needs."""

    def __init__(self, files: dict) -> None:
        """Intention: {path from the root: its text (or bytes)} - the files as a seed holds them."""
        self.files = files

    def names(self) -> list:
        """Intention: every part, the core first, then the others by name."""
        return [CORE] + sorted({part_of(rel) for rel in self.files} - {CORE})

    def needs(self) -> dict:
        """Intention: {part: the other parts its Python imports}."""
        out = {name: set() for name in self.names()}
        names = {n: p for n, p in top_names(self.files).items() if n not in ("warp2",)}
        for rel, text in self.files.items():
            if not str(rel).endswith(".py"):
                continue
            source = text.decode("utf-8", errors="replace") if isinstance(text, bytes) else str(text)
            mine = part_of(rel)
            out[mine] |= {p for p in imported_parts(source, names) if p != mine and p in out}
        return out

    def closed(self, chosen) -> list:
        """Intention: the core, the chosen parts, and everything any of them needs, all the way down."""
        needs = self.needs()
        unknown = sorted(set(chosen) - set(needs))
        if unknown:
            raise ValueError("no such part: " + ", ".join(unknown))
        taken, waiting = set(), [CORE] + list(chosen)
        while waiting:
            part = waiting.pop()
            if part not in taken:
                taken.add(part)
                waiting += sorted(needs.get(part, ()))
        return [p for p in self.names() if p in taken]

    def files_of(self, parts) -> list:
        """Intention: the files that belong to these parts, in name order."""
        keep = set(parts)
        return sorted(rel for rel in self.files if part_of(rel) in keep)
