# WARP3/projects/game_player/coded_arena.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_player/coded_arena.py
#  Used by   : warp2/work/side/games.py (run as its own process, one turn at
#              a time), warp2/ask/window.py (the game panel), warp2/run.py (`game`).
#  Uses      : projects/game_builder/library.py, projects/game_player/learner.py;
#              stdlib argparse, json, random, time.
#  Description:
#    One turn of play: pick the coded game with the most left to learn for
#    what it costs, and let the learner play it until the turn's time is up.
#    Run as a child process by the loop, so a coded game that hangs or
#    crashes can only take its own process with it.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them." "It should also train on what
#    resources said game takes."
# ============================================================================
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

ANSWER = "WARP2_GAMES="


def worth_playing(said: dict) -> float:
    """How much there is to gain from a turn at this game, for what it costs.

    Intention: RESOURCES DECIDE TOO. Room to learn is how far from always
    winning it is; the cost is its measured seconds per episode. A game the
    player has barely met counts as all room, and an unmeasured cost as one
    second — nothing is left unplayed for want of a number.
    """
    episodes = int(said.get("episodes", 0))
    room = 1.0 - float(said.get("win_rate", 0.0)) if episodes else 1.0
    novelty = 1.0 / (1.0 + episodes)
    cost = float(said.get("resources", {}).get("seconds_per_episode") or 1.0)
    return (room + novelty) / max(cost, 1e-3)


def turn(root, state, seconds: float, slug: str = "", seed: int | None = None) -> dict:
    """Play and learn one coded game for about `seconds`; say how it went and what it cost."""
    sys.path.insert(0, str(Path(root)))
    from projects.game_builder.library import Library
    from projects.game_player.learner import Learner
    shelf = Library(root).shelf()
    playable = {name: row["game"] for name, row in shelf.items() if not row["problems"]}
    refused = {name: row["problems"][:3] for name, row in shelf.items() if row["problems"]}
    if not playable:
        return {"status": "no coded game can be played yet", "refused": refused}
    home = Path(state) / "games"
    rng = random.Random(seed)
    if slug and slug in playable:
        chosen = slug
    else:
        weights = {name: worth_playing(Learner(home, name).says()) for name in playable}
        chosen = rng.choices(list(weights), weights=list(weights.values()))[0]
    learner = Learner(home, chosen)
    began, played, wins = time.perf_counter(), [], 0
    # Intention (BUILD_LOG 1118): every move is looked ahead for, and one game fits the turn (planner.py).
    per_move = learner.move_seconds(seconds)
    while not played or time.perf_counter() - began < seconds:
        got = learner.episode(playable[chosen], seed=rng.randrange(1 << 30), weigh=not played,
                              plan_seconds=per_move)
        played.append(got)
        wins += 1 if got["won"] else 0
    learner.save()
    return {"status": "played", "game": chosen, "episodes": len(played), "won": wins,
            "last_frame": played[-1]["frame"], "learned": learner.says(), "refused": refused}


def main(argv=None) -> int:
    """Intention: the child process's door — one JSON line back, and nothing else on stdout."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--state", required=True)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--game", default="")
    args = parser.parse_args(argv)
    said = turn(args.root, args.state, args.seconds, args.game)
    print(ANSWER + json.dumps(said, ensure_ascii=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
