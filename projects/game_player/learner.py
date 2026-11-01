# WARP2/projects/game_player/learner.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/learner.py
#  Used by   : projects/game_player/coded_arena.py, projects/game_player/coded_session.py.
#  Uses      : stdlib hashlib, json, math, time, tracemalloc, pathlib.
#  Description:
#    A player that learns a coded game by playing it: what each move was
#    worth in each thing it saw, updated after every move (Q-learning over
#    the game's own text frames), trying what it has tried least while it
#    is unsure. It also keeps what the game costs to play — time, processor
#    time and memory — as part of what it knows about the game.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them." And: "It should also train on
#    what resources said game takes."
# ============================================================================
from __future__ import annotations

import hashlib
import json
import math
import time
import tracemalloc
from pathlib import Path

# Intention: how far the value of what comes next reaches back. Near one, so
# a win many moves away still pulls on the first move.
LOOK_AHEAD = 0.95

# Intention: the fewest moves an episode may take before it is cut, while no
# episode has ever finished. After that the cut is four times the longest
# game that did finish — the game's own length sets it.
STEP_FLOOR = 500


def frame_key(frame: str) -> str:
    """Intention: a frame as a short name, so the table holds names not screens."""
    return hashlib.sha1(frame.encode("utf-8", "replace")).hexdigest()[:16]


def _ease(mean: float, value: float, count: float) -> float:
    """Intention: a running average that trusts early numbers and never freezes."""
    alpha = max(2.0 / (count + 1.0), 0.05)
    return value if count <= 1 else (1 - alpha) * mean + alpha * value


class Learner:
    """What one player has learned about one game, kept between turns."""

    def __init__(self, home, slug: str) -> None:
        """Intention: one file per game under state/games/learned/."""
        self.slug = str(slug)
        self.path = Path(home) / "learned" / f"{self.slug}.json"
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {"q": {}, "episodes": 0, "wins": 0, "win_rate": 0.0, "longest": 0,
                         "resources": {"episodes": 0, "seconds_per_step": 0.0,
                                       "cpu_per_step": 0.0, "peak_kb": 0.0, "seconds_per_episode": 0.0}}

    # -- choosing ------------------------------------------------------------

    def choose(self, key: str, actions: list, learning: bool = True) -> str:
        """The move to make: best so far, lifted for moves tried least while learning.

        Intention: SMOOTH, NOT A COIN. The lift is how unsure the value still
        is (upper confidence bound), so exploring fades by itself as a move is
        tried — there is no exploration rate to set.
        """
        row = self.data["q"].get(key, {})
        tried = sum(cell[1] for cell in row.values()) + 1.0

        def worth(action):
            value, count = row.get(action, (0.0, 0))
            lift = math.sqrt(2.0 * math.log(tried) / (count + 1.0)) if learning else 0.0
            return value + lift

        return max(actions, key=lambda a: (worth(a), -actions.index(a)))

    def _learn(self, key: str, action: str, reward: float, next_key: str, next_actions: list,
               over: bool) -> None:
        """Intention: one move's worth, moved toward what it led to."""
        row = self.data["q"].setdefault(key, {})
        value, count = row.get(action, (0.0, 0))
        ahead = 0.0
        if not over and next_actions:
            later = self.data["q"].get(next_key, {})
            ahead = max((later.get(a, (0.0, 0))[0] for a in next_actions), default=0.0)
        count += 1
        value += (reward + LOOK_AHEAD * ahead - value) / count
        row[action] = [value, count]

    # -- playing -------------------------------------------------------------

    def cap(self) -> int:
        """Intention: the most moves an episode gets — set by the game's own finished lengths."""
        return max(STEP_FLOOR, 4 * int(self.data.get("longest", 0)))

    def episode(self, game_cls, seed: int, learning: bool = True, weigh: bool = False) -> dict:
        """Play one game from a seed; learn from every move; say what it cost.

        Intention: THE COST IS PART OF THE LESSON (Andrew: "train on what
        resources said game takes"). Wall time and processor time are always
        measured; memory only when `weigh` is set, because measuring it slows
        the game down.
        """
        if weigh:
            tracemalloc.start()
        began, cpu = time.perf_counter(), time.process_time()
        game = game_cls(seed=seed)
        frame = game.observe()
        key, last_score, steps = frame_key(frame), float(game.score()), 0
        try:
            while not game.done() and steps < self.cap():
                actions = game.actions()
                if not actions:
                    break
                move = self.choose(key, actions, learning)
                game.step(move)
                steps += 1
                over = game.done()
                score = float(game.score())
                reward = score - last_score + ((1.0 if game.won() else -1.0) if over else 0.0)
                next_frame = game.observe()
                next_key = frame_key(next_frame)
                if learning:
                    self._learn(key, move, reward, next_key, [] if over else game.actions(), over)
                key, last_score = next_key, score
        finally:
            peak = tracemalloc.get_traced_memory()[1] if weigh else 0
            if weigh:
                tracemalloc.stop()
        won, finished = bool(game.won()), bool(game.done())
        spent = {"seconds": time.perf_counter() - began, "cpu": time.process_time() - cpu,
                 "peak_kb": peak / 1024.0 if weigh else None}
        self._record(won, finished, steps, spent)
        return {"won": won, "finished": finished, "steps": steps, "score": last_score,
                "frame": next_frame if steps else frame, **spent}

    def _record(self, won: bool, finished: bool, steps: int, spent: dict) -> None:
        """Intention: how it is going and what it costs, as running figures."""
        data = self.data
        data["episodes"] += 1
        data["wins"] += 1 if won else 0
        data["win_rate"] = _ease(data["win_rate"], 1.0 if won else 0.0, data["episodes"])
        if finished:
            data["longest"] = max(int(data.get("longest", 0)), steps)
        cost = data["resources"]
        cost["episodes"] += 1
        n = cost["episodes"]
        per = max(1, steps)
        cost["seconds_per_episode"] = _ease(cost["seconds_per_episode"], spent["seconds"], n)
        cost["seconds_per_step"] = _ease(cost["seconds_per_step"], spent["seconds"] / per, n)
        cost["cpu_per_step"] = _ease(cost["cpu_per_step"], spent["cpu"] / per, n)
        if spent.get("peak_kb") is not None:
            cost["weighed"] = cost.get("weighed", 0) + 1
            cost["peak_kb"] = _ease(cost["peak_kb"], spent["peak_kb"], cost["weighed"])

    def save(self) -> None:
        """Intention: written whole, then swapped in, so a stop never leaves half a table."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data), encoding="utf-8")
        temp.replace(self.path)

    def says(self) -> dict:
        """Intention: the numbers a person reads."""
        return {"game": self.slug, "episodes": self.data["episodes"], "wins": self.data["wins"],
                "win_rate": round(self.data["win_rate"], 3), "states": len(self.data["q"]),
                "resources": {k: (round(v, 6) if isinstance(v, float) else v)
                              for k, v in self.data["resources"].items()}}
