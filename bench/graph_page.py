# WARP3/bench/graph_page.py
#
# ============================================================================
#  Pathway   : WARP3/bench/graph_page.py
#  Used by   : a person or a builder, by hand: `python bench/graph_page.py` from the tree's root, on the machine
#              that holds the store. design/tests/test_the_clarity_pages_are_made_from_the_code.py.
#  Uses      : warp2/store/store.py (Store, store_home), warp2/store/projects.py (Projects). Reads the store;
#              writes docs/FROM_THE_GRAPH.md and nothing else.
#  Description:
#    DOCUMENTATION READ OUT OF THE KNOWLEDGE GRAPH. Every project the graph holds, what the owner said it is for,
#    and every area of it with its own stated intention, where its artifact goes, and whether that is on disk
#    and whether the intention is met. These are the facts the gate checks work against, so the page is the
#    system's own account of what it was asked to do - not a description written afterwards.
#    Narrow questions only (one per project, one per area): the whole record is never read.
#  User intention (Andrew, 2026-12-02): "we should probably also add as much documentation from the kg as we can".
#    (2026-12-03 01:48): "build everything that can give any clarity to what we are doing".
# ============================================================================
"""Write docs/FROM_THE_GRAPH.md: the projects, areas and intentions the knowledge graph holds."""
from __future__ import annotations

import sys
from pathlib import Path


def _cell(text) -> str:
    """Intention: a value fit for one table cell - on one line, and no bar to break the table."""
    return " ".join(str(text or "").split()).replace("|", "/")


def _mark(yes: bool) -> str:
    """Intention: yes said as a word, no left empty, so a column of them reads at a glance."""
    return "yes" if yes else ""


def project_part(projects, name: str) -> list:
    """Intention: one project's part of the page - its intention, then one row for each area."""
    state = projects.state(name)
    areas = projects.areas(name)
    met = sum(bool(row["realised"]) for row in areas)
    out = [f"## {name}", "",
           f"**Asked for:** {_cell(state['intention']) or '(nothing stated)'}", "",
           f"{len(areas)} areas, {state['built']} with their artifact on disk, {met} with their intention met.", ""]
    if areas:
        out += ["| area | what was asked | artifact | on disk | met |", "|---|---|---|---|---|"]
    for row in areas:
        out += [f"| {_cell(row['name'])} | {_cell(row['intention'])} | `{_cell(row['artifact'])}` | "
                f"{_mark(row['built'])} | {_mark(row['realised'])} |"]
    return out + [""]


def page(store, root: Path) -> str:
    """Intention: the whole page, projects in name order."""
    from warp2.store.projects import Projects
    projects = Projects(store, root)
    names = projects.names()
    out = ["# What the knowledge graph says it was asked to do", "",
           "Read out of the store by `bench/graph_page.py`. Each project and area is a set of facts in the graph; "
           "\"what was asked\" is the owner's stated intention, which the gate checks every artifact against. "
           "\"On disk\" is whether the artifact exists; \"met\" is whether the record shows who built it or what "
           "proves it.", "", f"**{len(names)} projects.**", ""]
    for name in names:
        out += project_part(projects, name)
    return "\n".join(out) + "\n"


def write(root: Path) -> dict:
    """Intention: the page written under docs/ from this tree's own store; what was written."""
    sys.path[:0] = [str(root), str(root / "projects")]
    from warp2.store.store import Store, store_home
    store = Store(store_home(root / "state"))
    text = page(store, root)
    (root / "docs" / "FROM_THE_GRAPH.md").write_text(text, encoding="utf-8")
    return {"written": "docs/FROM_THE_GRAPH.md", "lines": text.count("\n")}


if __name__ == "__main__":
    print(write(Path(__file__).resolve().parents[1]))
