# WARP2/warp2/parts/simple_body.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/simple_body.py
#  Used by   : warp2/parts/builder.py (tried before any model on each part).
#  Uses      : nothing.
#  Description:
#    Parts code can write exactly. Today: an `__init__` whose job is to keep
#    what it was given. Each new kind of part code learns to write goes here.
#  User intention (Andrew, 2026-09-18):
#    "It should use the smallest and simplest forms of what it has."
# ============================================================================
from __future__ import annotations


class SimpleBody:
    """The body of a part when code alone can write it, else "".

    Intention: only a part whose whole job is known from its name and
    parameters. `Class.__init__` keeps each parameter as an attribute of the
    same name — which is also what "use every parameter" asks of it.
    """

    def __call__(self, name: str, stub: str, parameters: list) -> str:
        """Intention: the complete part, or "" to hand it to a model."""
        if not name.endswith(".__init__"):
            return ""
        kept = [p for p in parameters if p != "self"]
        if not kept or not stub.strip():
            return ""
        head = stub.rstrip().splitlines()
        signature = [line for line in head if line.strip() not in ("...", "pass")]
        indent = " " * (len(head[0]) - len(head[0].lstrip()) + 4)
        return "\n".join(signature + [f"{indent}self.{p} = {p}" for p in kept]) + "\n"
