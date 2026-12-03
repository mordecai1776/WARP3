# WARP3/warp2/parts/outline_of_a_test.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/outline_of_a_test.py
#  Used by   : warp2/parts/builder.py (the outline of a test, when code knows it).
#  Uses      : stdlib ast, pathlib, re.
#  Description:
#    The outline of a test file, written by code: import the artifact's
#    public names, and one test per name. No model is needed to know WHICH
#    tests a file needs — only to write what each one checks.
#  User intention (Andrew, 2026-09-18):
#    "make everything automations, if not action models, if not those bigger
#    models." The outline of a test is an automation.
# ============================================================================
from __future__ import annotations

import ast
import re
from pathlib import Path


def _snake(name: str) -> str:
    """Intention: `CentreFinder` → `centre_finder`, so a test name reads as words."""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


class OutlineOfATest:
    """One test per public name of the artifact, importing all of them.

    Intention: only when the answer is certain — the artifact is on disk,
    parses, is not inside a package (where the import path is not just its
    name), and has public names. Otherwise "" and the model writes the outline.
    """


    def __init__(self, root) -> None:
        """Intention: `root` is WARP3/, where artifact paths start."""
        self.root = Path(root)

    def __call__(self, kind: str, context: dict) -> str:
        """Intention: the outline, or "" when code does not know it for sure."""
        artifact = str(context.get("artifact_path") or "")
        module = str(context.get("artifact_module") or "")
        if kind != "test" or not artifact or not module or context.get("in_package"):
            return ""
        try:
            tree = ast.parse((self.root / artifact).read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            return ""
        public = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                  and not n.name.startswith("_")]
        if not public:
            return ""
        lines = [f"from {module} import {', '.join(n.name for n in public)}", "", ""]
        for node in public:
            what = "class" if isinstance(node, ast.ClassDef) else "function"
            lines += [f"def test_{_snake(node.name)}():",
                      f'    """Intention: {node.name} does what the {what} says it does."""',
                      "    ...", "", ""]
        return "\n".join(lines).rstrip() + "\n"
