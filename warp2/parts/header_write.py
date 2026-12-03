# WARP3/warp2/parts/header_write.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/header_write.py
#  Used by   : warp2/parts/builder.py (the last part of every file it builds).
#  Uses      : stdlib ast, textwrap.
#  Description:
#    The header every file carries — its path, who uses it, what it uses, what
#    it is for and what Andrew intended — written by code from what is known:
#    the path, the imports actually in the file, and the stated intention.
#  User intention (Andrew, project instructions):
#    "Each file will also have a header that will have all files that are
#    using said file and what files it uses... The pathway of the file should
#    be at the top of every file." A part no model needs to write.
# ============================================================================
from __future__ import annotations

import ast
import textwrap

RULE = "# " + "=" * 76


def _uses(code: str) -> str:
    """Intention: every module the file imports, in the order it imports them."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return "nothing it could be read for"
    found = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.module != "__future__":
            found.append(("." * node.level) + node.module)
    return ", ".join(dict.fromkeys(found)) or "nothing outside itself"


def _wrapped(text: str) -> list:
    """Intention: prose as header lines, indented under its label."""
    return ["#    " + line for line in textwrap.wrap(" ".join(str(text).split()), 72)] or ["#    (not stated)"]


def _without_a_header(code: str) -> str:
    """Intention: a header the model wrote is replaced, not stacked under ours."""
    lines = code.splitlines()
    at = 0
    while at < len(lines) and (lines[at].startswith("#") or not lines[at].strip()):
        at += 1
    return "\n".join(lines[at:])


class HeaderWrite:
    """The file with its header on top."""

    def __call__(self, path: str, code: str, kind: str, intention: str, source: str = "") -> str:
        """Intention: every field from something known; nothing guessed."""
        used_by = "pytest." if kind in ("test", "design_test") else "nothing yet — it is new."
        told = f"{intention} (from {source})" if intention and source else intention
        lines = [f"# WARP3/{path}", "#", RULE,
                 f"#  Pathway   : WARP3/{path}",
                 f"#  Used by   : {used_by}",
                 f"#  Uses      : {_uses(code)}.",
                 "#  Description:"] + _wrapped(intention or "written by WARP3 for its work") + [
                 "#  User intention:"] + _wrapped(told or "not stated yet — best known practice was used") + [
                 RULE]
        return "\n".join(lines) + "\n" + _without_a_header(code).lstrip("\n")
