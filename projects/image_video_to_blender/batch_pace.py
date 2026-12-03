# WARP3/projects/image_video_to_blender/batch_pace.py
#
# ============================================================================
#  Pathway   : WARP3/projects/image_video_to_blender/batch_pace.py
#  Used by   : random_training.py (RandomTraining.turn — how many scenes a
#              turn makes, and how long Blender may take for them).
#  Uses      : stdlib json, math, pathlib.
#  Description:
#    The pace of the random Blender training, learned from its own log. The
#    batch grows smoothly when turns go well (at most double the last one)
#    and halves after a turn that ran out of time. Blender's wait is learned
#    the way TCP learns its retransmission timer (RFC 6298): a smoothed time
#    per scene plus four times its spread, doubled for each time-out in a
#    row, and falling back once a turn finishes again.
#  User intention (Andrew): "instead of hard limits there should be a design
#    to make the need to have said limit not exist"; model and tool limits
#    "adaptive — when everything fails, try again with more time".
#    Found 2026-10-09: a turn sized by all the time since the last turn asked
#    Blender for thousands of scenes and held the warp for about 10 hours.
# ============================================================================
"""How many scenes, and how long Blender may take for them — learned, not set."""
from __future__ import annotations

import json
from pathlib import Path

# Intention: the first batch when nothing is measured yet — small, so the
# first turn finds out the cost cheaply. Not a cap: later turns grow from it.
FIRST_BATCH = 4

# Intention: RFC 6298's smoothing weights for the mean (alpha) and the spread
# (beta), and how many spreads above the mean the wait sits (K).
ALPHA, BETA, K = 0.125, 0.25, 4.0


class BatchPace:
    """One project's batch size and Blender wait, read from its log."""

    def __init__(self, log: Path, project: str) -> None:
        """Intention: the log each turn writes one row to, and whose rows these are."""
        self.log = Path(log)
        self.project = str(project)

    def rows(self) -> list:
        """Intention: this project's turns, oldest first; a torn line is skipped, not fatal."""
        if not self.log.is_file():
            return []
        found = []
        for line in self.log.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and row.get("project") == self.project:
                found.append(row)
        return found

    def size(self, seconds: float) -> int:
        """How many scenes this turn makes.

        Intention: SMOOTH, NOT A JUMP. What one scene cost last time divides
        the time there is, but the batch never more than doubles the last one
        that finished, and after a turn that ran out of time it is half of
        what that turn asked for. So a long gap between turns can no longer
        ask Blender for thousands of scenes at once.
        """
        rows = self.rows()
        if not rows:
            return FIRST_BATCH
        last = rows[-1]
        asked = max(1, int(last.get("of") or FIRST_BATCH))
        if last.get("timed_out"):
            return max(1, asked // 2)
        each = float(last.get("seconds_each") or 0.0)
        fits = int(float(seconds) / each) if each > 0.0 else FIRST_BATCH
        return max(1, min(fits, 2 * max(1, int(last.get("rendered") or 1))))

    def per_scene(self) -> tuple:
        """The smoothed Blender time per scene and its spread, from every finished turn (RFC 6298).

        Intention: render time only — what the Eye spends learning afterwards
        is not Blender's time and must not stretch Blender's wait.
        """
        mean = spread = None
        for row in self.rows():
            sample = row.get("render_each")
            if not isinstance(sample, (int, float)) or sample <= 0:
                continue
            if mean is None:
                mean, spread = float(sample), float(sample) / 2.0
            else:
                spread = (1 - BETA) * spread + BETA * abs(mean - float(sample))
                mean = (1 - ALPHA) * mean + ALPHA * float(sample)
        return mean, spread

    def timeouts_in_a_row(self) -> int:
        """Intention: how many of the latest turns ran out of time, back to the last that finished."""
        count = 0
        for row in reversed(self.rows()):
            if not row.get("timed_out"):
                break
            count += 1
        return count

    def wait(self, scenes: int, unmeasured: float) -> float:
        """How long Blender may take for this many scenes.

        Intention: mean plus four spreads per scene, doubled for each time-out
        in a row; with nothing measured yet, the caller's learned wait. Never
        a fixed number: it grows when Blender keeps running out of time and
        falls back once a turn finishes.
        """
        mean, spread = self.per_scene()
        base = float(unmeasured) if mean is None else int(scenes) * (mean + K * spread)
        return base * (2.0 ** self.timeouts_in_a_row())
