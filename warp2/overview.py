# WARP2/warp2/overview.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/overview.py
#  Used by   : warp2/ui/observer.py
#  Uses      : warp2/integrity/runtime_audit.py
#  Description:
#    Self-updating, bounded bird's-eye views of the running Warp.
#  User intention:
#    Not written down in this file yet; noted to ask Andrew (2026-09-18).
# ============================================================================
"""Self-updating, bounded bird's-eye views of the running Warp.

Both human and model views are derived from the same compact snapshot. The
source tree is summarized by package/file counts and the live KG supplies the
runtime/project/queue status; detailed graph inspection remains on demand.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path


# Intention: the source half of the bird's-eye view — files and parts per
# package, and what each module imports and defines — read from the AST so it
# is always the tree as it is now, never a list somebody keeps.
def _source_summary(root: Path) -> dict:
    packages = {}
    modules = []
    files = 0
    symbols = 0
    for path in root.joinpath("warp2").rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        files += 1
        package = path.parent.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
            count = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                        for node in ast.walk(tree))
        except SyntaxError:
            count = 0
            imports = []
            names = []
        else:
            imports = sorted({node.names[0].name for node in ast.walk(tree)
                              if isinstance(node, ast.Import) and node.names})
            imports += sorted({node.module for node in ast.walk(tree)
                               if isinstance(node, ast.ImportFrom) and node.module})
            names = sorted({node.name for node in ast.walk(tree)
                            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))})
        row = packages.setdefault(package, {"files": 0, "symbols": 0})
        row["files"] += 1
        row["symbols"] += count
        symbols += count
        modules.append({"path": path.relative_to(root).as_posix(),
                        "package": package, "symbols": names, "imports": imports})
    return {"files": files, "symbols": symbols, "packages": packages,
            "modules": sorted(modules, key=lambda row: row["path"])}


def build(root: Path, machine) -> dict:
    """Build one bounded overview for both the observer and model workers."""
    ledger = machine.queue.ledger()
    projects = []
    for name in machine.projects.names():
        state = machine.projects.state(name)
        projects.append({"name": name, "areas": state["areas"],
                         "built": state["built"], "state": state["state"]})
    from warp2.integrity.runtime_audit import audit as runtime_audit
    runtime = runtime_audit(root, machine)
    return {"schema": "warp2.system_overview.v1", "root": str(root),
            "source": _source_summary(root),
            "graph": {"facts": None,
                      "snapshot": getattr(machine.store, "snapshot", "")},
            "queue": {"done": ledger.get("done", 0), "open": ledger.get("open", 0),
                      "sunk": ledger.get("sunk", 0), "open_by_kind": ledger.get("open_by_kind", {})},
            "gate": machine.gate.health() if machine.gate else {},
            "runtime_audit": runtime["summary"],
            "runtime_components": runtime["rows"],
            "projects": projects,
            "runtime": {"halted": machine.pathway.stop.raised(),
                        "wired": machine.cascade.registered()}}


def pseudocode(data: dict, detail: int = 0) -> str:
    """Render a bounded model-readable map; detail 1 adds module summaries."""
    lines = ["WARP2 CODE MAP / STANDARD PSEUDOCODE", "",
             "SYSTEM: WARP2", "  source: warp2/", "  rule: source and KG define parts; receipts define proof", ""]
    for package, stats in sorted(data["source"]["packages"].items()):
        lines += [f"PACKAGE {package}",
                  f"  files: {stats['files']} | symbols: {stats['symbols']}"]
        if detail:
            for module in [m for m in data["source"]["modules"] if m["package"] == package]:
                lines.append(f"  MODULE {module['path']}")
                if module["imports"]:
                    lines.append("    uses: " + ", ".join(module["imports"][:20]))
                if module["symbols"]:
                    lines.append("    defines: " + ", ".join(module["symbols"][:30]))
        else:
            lines.append("  drill_down: request module detail for this package")
        lines.append("")
    lines += ["RUNTIME", f"  queue: {data['queue']}", f"  gate: {data['gate']}",
              f"  component_status: {data.get('runtime_audit', {})}",
              "  flow: derive -> context -> work -> shadow/proof -> write -> receipt -> settle"]
    return "\n".join(lines) + "\n"

