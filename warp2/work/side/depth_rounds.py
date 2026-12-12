# WARP3/warp2/work/side/depth_rounds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/depth_rounds.py
#  Used by   : warp2/work/side/depth_lessons.py (DepthLessonsStep.body, one line after each phase);
#              warp2/work/side/tests/test_a_depth_turn_files_each_phase_as_it_goes.py.
#  Uses      : warp2/control/inside.py (_process_memory: private and peak private MB);
#              projects/behemoth_eye/eye/relations/spilled.py (SpilledTables.sizes - read without bringing back);
#              stdlib json, os, time, pathlib.
#  Description:
#    What a depth turn holds, written down phase by phase AS IT GOES: after the Eye is loaded, after each frame's
#    lesson, after each save. One JSON line per phase in state/visual_learning/depth_rounds.jsonl, appended and
#    flushed at once, so a child that dies (exit 3221225477) still leaves the last phase it reached on disk. Each
#    line carries: this process's pid (the journal's child_pid for the same turn carries the exit code), the
#    turn's round (frames taught in all when it began), the phase, the node count N of each relation book, every
#    relation table's shape and bytes and whether it is in memory, the bytes of this step's own frame, and the
#    process's private and peak private MB. Reading a size never brings a spilled table back or marks it touched.
#    What cannot be carried is named in the line ("not_carried"), so the gap stays visible.
#  User intention (Andrew, 2026-11-26 21:36): memory "adaptive moment to moment"; (2026-12-02) "smooth" - nothing
#    waits in one big piece. Codex 873 / Muse 3576 (2026-12-11, not Andrew's word): pair each round's node/table
#    dimensions, picture bytes, phase and process peak, so fixed tables, passing copies and kept pictures can be
#    told apart from a natural run, without replaying training. BUILD_LOG 2883.
# ============================================================================
"""Each phase of a depth turn written down as it goes: nodes, tables, frame bytes, memory and peak."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

# Intention: the file's name, beside the depth frames' own progress.
ROUNDS = "depth_rounds.jsonl"
# Intention: what this line cannot carry, said in every line so no reader takes the gap for a zero.
NOT_CARRIED = {"pictures_kept_by_the_eye": "the Eye keeps no list of the pictures it holds; frame_bytes is this "
                                            "step's own frame only",
               "exit_code": "a dying child cannot write it; the journal line with child_pid == pid carries it"}


def _memory() -> dict:
    """Intention: this process's private and peak private MB, or what the platform can say (never raises)."""
    try:
        from warp2.control.inside import _process_memory
        return dict(_process_memory())
    except Exception as exc:  # noqa: BLE001 - a reading that fails is said in the line, never stops the turn
        return {"failed": repr(exc)}


class BookSizes:
    """Intention: one relation book's node count and table sizes, read without touching what is spilled."""

    @staticmethod
    def of(book) -> dict:
        """Intention: N (names in its learned-from sums) and every table of its three sums and its order."""
        if book is None:
            return {"nodes": None, "tables": []}
        tables = []
        for part in ("train", "held", "own"):
            gram = getattr(book, part, None)
            pairwise = getattr(gram, "pairwise", None)
            if pairwise is not None and hasattr(pairwise, "sizes"):
                tables += [{"part": part, **size} for size in pairwise.sizes()]
        order = getattr(book, "order", None)
        for name in ("before", "both"):
            table = getattr(order, name, None)
            if hasattr(table, "element_size"):
                tables.append({"part": "order", "name": name, "shape": list(table.shape), "dtype": str(table.dtype),
                               "in_memory": True, "bytes": int(table.element_size() * table.nelement())})
        worked = 0
        if hasattr(book, "worked_out_bytes"):
            try:
                worked = int(book.worked_out_bytes())
            except Exception:  # fault: ok - a book whose worked-out size cannot be read is said as None, never stops the turn
                worked = None
        nodes = len(getattr(getattr(book, "train", None), "names", []) or [])
        return {"nodes": nodes, "tables": tables, "tables_bytes": sum(t["bytes"] for t in tables),
                "worked_out_bytes": worked}


def frame_bytes(*things) -> int:
    """Intention: the bytes of the pictures this step holds now (arrays, tensors or bytes); 0 for anything else."""
    total = 0
    for thing in things:
        if hasattr(thing, "nbytes"):
            total += int(thing.nbytes)
        elif hasattr(thing, "element_size") and hasattr(thing, "nelement"):
            total += int(thing.element_size() * thing.nelement())
        elif isinstance(thing, (bytes, bytearray)):
            total += len(thing)
    return total


class DepthRoundFiling:
    """Intention: the depth turn's lines, one per phase, appended to one file and flushed at once."""

    def __init__(self, state, round_no: int) -> None:
        """Intention: where the lines go and which round this turn is (frames taught in all when it began)."""
        self.path = Path(state) / "visual_learning" / ROUNDS
        self.round = int(round_no)
        self.pid = os.getpid()

    def line(self, phase: str, warp, held: int = 0) -> dict:
        """Intention: one phase's line - nodes and tables of both relation books, frame bytes, memory and peak."""
        eye = getattr(warp, "eye", None)
        concept = BookSizes.of(getattr(eye, "concept_relations", None))
        action = BookSizes.of(getattr(eye, "action_relations", None))
        memory = _memory()
        return {"when": time.time(), "pid": self.pid, "round": self.round, "phase": str(phase),
                "concept_nodes": concept["nodes"], "action_nodes": action["nodes"],
                "tables_bytes": concept.get("tables_bytes", 0) + action.get("tables_bytes", 0),
                "worked_out_bytes": {"concept": concept.get("worked_out_bytes"), "action": action.get("worked_out_bytes")},
                "tables": {"concept": concept["tables"], "action": action["tables"]},
                "frame_bytes": int(held), "private_mb": memory.get("private_mb"),
                "peak_private_mb": memory.get("peak_private_mb"),
                **({"memory_said": memory} if "private_mb" not in memory else {}),
                "not_carried": NOT_CARRIED}

    def phase(self, phase: str, warp, held: int = 0) -> None:
        """Intention: the line written and flushed now; a failure to write is noted and the turn goes on."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(json.dumps(self.line(phase, warp, held)) + "\n")
                out.flush()
                os.fsync(out.fileno())
        except Exception as exc:  # noqa: BLE001 - measuring never stops a lesson; said through the record
            from warp2.record.swallowed import noted
            noted("warp2/work/side/depth_rounds.py:phase", exc)
