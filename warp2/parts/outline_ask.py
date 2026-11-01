# WARP2/warp2/parts/outline_ask.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/outline_ask.py
#  Used by   : warp2/parts/builder.py (when code does not know the outline).
#  Uses      : warp2/parts/skeleton.py; the worker it is handed (its prompt
#              head, its fleet, its reading of answers).
#  Description:
#    Asks a model for the outline of a file only: its imports, and every
#    class and function with its signature, a one-line docstring and a body
#    of `...`. A short answer, easy to check, and it turns one big ask into
#    many small ones.
#  User intention (Andrew, 2026-09-18):
#    "do every part of a task with smaller or simpler parts."
# ============================================================================
from __future__ import annotations

from warp2.parts.skeleton import Skeleton

TAIL = [
    "write ONLY the outline of this file, not its code:",
    "- the imports it needs, at the top;",
    "- every class and function it needs, each with its full signature;",
    "- under each, one docstring line starting `Intention:` saying what it is for;",
    "- every function body is just `...` — the bodies are asked for one at a time after this.",
    "",
    "answer in one fenced python block, with its path on the first line as a comment:",
]


class OutlineAsk:
    """The model's outline for one file, or an empty one when it gave none usable."""

    def __call__(self, worker, name: str, item: dict, sliced: dict, path: str) -> Skeleton:
        """Intention: one ask; the answer is kept only if it parses and has parts to fill."""
        room = worker.fleet.room_for_prompt(name)
        prompt = "\n".join(worker.head(item, sliced, room) + TAIL + [f"# path: {path}"])
        answer = worker.fleet.ask(name, prompt)
        outline = Skeleton(worker.files(answer or "", expected_path=path).get(path, ""))
        if not outline.parses() or not outline.stubs():
            return Skeleton("")
        return outline
