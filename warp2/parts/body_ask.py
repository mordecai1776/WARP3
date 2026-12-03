# WARP3/warp2/parts/body_ask.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/body_ask.py
#  Used by   : warp2/parts/builder.py (each part code cannot write itself).
#  Uses      : warp2/parts/part_check.py; the worker it is handed (its fleet
#              and its fit of text to a model's room).
#  Description:
#    Asks a model for ONE part of a file: one function or method, with the
#    whole outline shown so it knows what the rest will be. The answer is cut
#    down to that one definition and checked alone.
#  User intention (Andrew, 2026-09-18):
#    "do every part of a task with smaller or simpler parts." A small model
#    writes one function far better than a whole file.
# ============================================================================
from __future__ import annotations

from warp2.parts.part_check import PartCheck


class BodyAsk:
    """One part, from one model: the part's text, or "" with the complaint."""

    def __init__(self) -> None:
        """Intention: the check that cuts and judges what came back."""
        self.check = PartCheck()

    def __call__(self, worker, model: str, name: str, part: str, path: str,
                 outline: str, intention: str, refused: str = "") -> tuple:
        """Intention: (the part, "") when it is usable, ("", why) when not."""
        kind = "method" if "." in name else "function"
        lines = [f"write one part of {path}: the {kind} `{name}`", ""]
        if intention:
            lines += ["what the file is for:", intention, ""]
        room = worker.fleet.room_for_prompt(model)
        lines += ["the whole file's outline (the other parts are written separately):",
                  "```python", worker._fits(outline, room, lines), "```", "",
                  "this part now:", "```python", part.rstrip(), "```", ""]
        if refused:
            lines += ["the last try at this part was refused for:", refused, ""]
        lines += [f"write only this {kind}, complete: the same name and signature, its docstring kept, "
                  "a real body — no `...`, no `pass`, no TODO, no placeholders.",
                  "answer with it alone, in one fenced python block."]
        answer = worker.fleet.ask(model, "\n".join(lines))
        written = self.check.taken(name, worker.files(answer or "", expected_path=path).get(path, answer or ""))
        why = self.check.issue(written)
        return (written, "") if not why else ("", why)
