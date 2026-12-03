# WARP3/bench/clarity_maps.py
#
# ============================================================================
#  Pathway   : WARP3/bench/clarity_maps.py
#  Used by   : a person or a builder, by hand: `python bench/clarity_maps.py` from the tree's root (on the PC, so
#              the versions it writes are the ones really installed).
#  Uses      : stdlib ast, importlib.metadata, sys, pathlib; warp2/work/side/turns.py (ORDER - the side steps).
#              Writes docs/DEPENDENCIES.md and docs/SIDE_STEPS.md. Reads no state.
#  Description:
#    TWO MORE PAGES MADE FROM THE CODE ITSELF, so a reader does not have to take anyone's word:
#      * what the code needs that is not Python's own or its own - every outside package any file imports, how
#        many files import it, and the version installed on the machine this was run on;
#      * the side steps, in the order the loop holds them - each one's name, whether it is training, and what
#        its own class says it is for.
#    Like the code map (bench/code_map.py), nothing here is written by hand: run it again and it is current.
#  User intention (Andrew, 2026-12-03 01:48): "build everything that can give any clarity to what we are doing".
# ============================================================================
"""Write docs/DEPENDENCIES.md and docs/SIDE_STEPS.md from the tree's own code."""
from __future__ import annotations

import ast
import sys
from importlib import metadata
from pathlib import Path

ROOTS = ("warp2", "projects", "bench", "design")
SKIPPED = {"__pycache__", "state", "archive", "_to_delete", ".git", "data"}


def imported_by(root: Path) -> dict:
    """Intention: {top-level module name: set of files that import it}, for every Python file of the tree."""
    found: dict = {}
    for top in ROOTS:
        for path in sorted((root / top).rglob("*.py")):
            if SKIPPED & set(path.parts):
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    names = [node.module]
                for name in names:
                    found.setdefault(name.split(".")[0], set()).add(path.relative_to(root).as_posix())
    return found


def own_names(root: Path) -> set:
    """Intention: the names that are this tree's own - its top folders and every package or module directly
    under projects/ and its sub-projects (they are put on the path and imported by bare name)."""
    own = set(ROOTS) | {"conftest", "run_tests"}
    for folder in [root / "projects", *[p for p in (root / "projects").iterdir() if p.is_dir()]]:
        for child in folder.iterdir():
            if child.is_dir() or child.suffix == ".py":
                own.add(child.stem)
    return own


def version_of(module: str) -> str:
    """Intention: the installed version of the package that gives this module; "not installed here" when none does."""
    given = metadata.packages_distributions().get(module) or [module]
    for package in given:
        try:
            return f"{package} {metadata.version(package)}"
        except metadata.PackageNotFoundError:
            continue
    return "not installed here"


def dependencies(root: Path) -> str:
    """Intention: the page of outside packages, most used first."""
    found, own = imported_by(root), own_names(root)
    outside = {name: files for name, files in found.items()
               if name not in sys.stdlib_module_names and name not in own and not name.startswith("_")}
    out = ["# What the code needs", "",
           "Every package imported anywhere in the tree that is neither Python's own nor this tree's. Made by "
           f"`bench/clarity_maps.py` on Python {sys.version_info.major}.{sys.version_info.minor}; the versions are "
           "the ones installed on the machine it was run on.", "",
           "| module | installed as | files that import it | one of them |", "|---|---|---:|---|"]
    for name, files in sorted(outside.items(), key=lambda item: (-len(item[1]), item[0])):
        out += [f"| `{name}` | {version_of(name)} | {len(files)} | `{sorted(files)[0]}` |"]
    return "\n".join(out) + "\n"


def side_steps(root: Path) -> str:
    """Intention: the page of side steps, in the loop's own order."""
    sys.path[:0] = [str(root), str(root / "projects")]
    from warp2.work.side import turns
    out = ["# The side steps", "",
           "The loop's upkeep and practice, one turn each, in the order `warp2/work/side/turns.py` holds them. "
           "\"Training\" steps teach a model something; the rest keep something. Each line is what the step's own "
           "class says it is for. Made by `bench/clarity_maps.py`.", "",
           "| # | step | training | file | what its class says |", "|---:|---|---|---|---|"]
    for at, step in enumerate(turns.ORDER, 1):
        said = " ".join((step.__doc__ or "").split()).replace("|", "/").replace("Intention: ", "")
        module = sys.modules[step.__module__].__file__
        where = Path(module).resolve().relative_to(root.resolve()).as_posix()
        out += [f"| {at} | `{step.verb}` | {'yes' if getattr(step, 'learning', False) else ''} | `{where}` | {said} |"]
    training = sum(1 for step in turns.ORDER if getattr(step, "learning", False))
    out.insert(4, f"**{len(turns.ORDER)} steps, {training} of them training.**")
    out.insert(5, "")
    return "\n".join(out) + "\n"


def write(root: Path) -> dict:
    """Intention: both pages written under docs/; what was written."""
    (root / "docs" / "DEPENDENCIES.md").write_text(dependencies(root), encoding="utf-8")
    (root / "docs" / "SIDE_STEPS.md").write_text(side_steps(root), encoding="utf-8")
    return {"written": ["docs/DEPENDENCIES.md", "docs/SIDE_STEPS.md"]}


if __name__ == "__main__":
    print(write(Path(__file__).resolve().parents[1]))
