# WARP3/warp2/record/child_card.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/child_card.py
#  Used by   : warp2/record/supervisor.py (_child, inside every isolated child).
#  Uses      : warp2/control/inside.py (answer_memory); stdlib os, pathlib,
#              threading.
#  Description:
#    A child's memory card. The runner already answers
#    state/control/memory.card.request with memory.card.json, but a step that
#    runs in a child process (train_eye, learn_true_image, ...) holds its own
#    memory, and nothing could look inside it. Now every isolated child
#    watches for state/control/memory.child.request; the first child to see it
#    takes it and writes memory.child.json (what it holds, by shape and owner,
#    with its pid) and memory.child.stacks.txt.
#    BUILD_LOG 2731: memory.child.<pid>.request reaches only that live child and writes matching PID-named
#    JSON/stacks files; the generic lane remains available. Existing children need a naturally fresh load.
#  User intention (Andrew, 2026-10-02): "Then do so" — find what fills the
#    warp's memory, then cut it. Muse-1028 (2026-11-01): the probe-shape test
#    for entry 1052 is open on the child side until a child card exists.
# ============================================================================
"""A child process's memory, written down on request."""
from __future__ import annotations

import os
import threading
from pathlib import Path

from warp2.record.swallowed import noted

# Intention: the lane name in memory.<lane>.request / memory.<lane>.json.
LANE = "child"

# Intention: how often a child looks for the request — one stat, so cheap.
LOOK_SECONDS = 5.0


def control_from_dump(dump_path: str) -> Path | None:
    """Intention: the state/control folder for a child, from the dump file the
    supervisor hands it (state/diagnostics/late_<verb>_<t>.txt); None when there is no dump."""
    if not dump_path:
        return None
    return Path(dump_path).parent.parent / "control"


class ChildCard:
    """Answer a memory.child.request from inside a running child.

    Intention: a daemon thread that only looks for one file. It never stops
    the work; a failed census is noted and the child carries on.
    """

    def __init__(self, control: Path, every: float = LOOK_SECONDS) -> None:
        """Intention: where to look for the request, and how often."""
        self.control = Path(control)
        self.every = float(every)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def look(self) -> bool:
        """Intention: answer the request now if there is one; whether this child answered it."""
        # Intention (BUILD_LOG 2731): simultaneous children must not race for a probe intended for one PID.
        # The explicit lane takes priority; no request is created here, and generic requests keep their meaning.
        lane = f"{LANE}.{os.getpid()}"
        if not (self.control / f"memory.{lane}.request").exists():
            lane = LANE
        if not (self.control / f"memory.{lane}.request").exists():
            return False
        try:
            from warp2.control.inside import answer_memory
            return bool(answer_memory(self.control.parent, lane))
        except Exception as exc:
            noted("warp2/record/child_card.py:ChildCard.look", exc)
            return False

    def _watch(self) -> None:
        """Intention: the background loop: look every `every` seconds until stopped."""
        while not self._stop.wait(self.every):
            self.look()

    def start(self) -> "ChildCard":
        """Intention: look once now, then keep looking on a daemon thread."""
        self.look()
        self._thread = threading.Thread(target=self._watch, name="child-memory-card", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        """Intention: stop looking."""
        self._stop.set()
