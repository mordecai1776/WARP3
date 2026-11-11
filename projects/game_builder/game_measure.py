# WARP2/projects/game_builder/game_measure.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/game_measure.py
#  Used by   : warp2/work/side/games.py (one made game measured a turn, when
#              its file changed), projects/game_builder/game_choice.py (a
#              variant is kept when it measures as well as what it came from),
#              projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
#  Uses      : projects/game_builder/interface.py (PROBE_MOVES - how long a
#              probe game runs, the length the checks already use),
#              projects/game_builder/game_spec.py (PARTS); stdlib copy,
#              random, re, time.
#  Description:
#    A MADE GAME, MEASURED BY PLAYING IT. Two players play it by turns until
#    the turn's time is used: one moves at random, one looks one move ahead
#    (it tries every move on a copy of the game and takes the one that scores
#    most). What is measured comes from what happened, never from the game's
#    say-so alone (research: the evaluator keeps its own record - design/
#    research/GAMES_CODE_PRACTICE_SURVEY_2026-11-08.md, section 2):
#      runs     - the share of games played to their end, or to the probe
#                 length, without an error;
#      actions  - the share of the found copy's moves (its spec) that the made
#                 game offers;
#      things   - the share of the found copy's things whose words are in the
#                 made game's code;
#      skill    - room for skill: how far the looking-ahead player beats the
#                 random one, (ahead - random) / (|ahead| + |random|), as 0..1;
#      variety  - the share of the frames seen that were new, so play changes.
#    The game's measure is the mean of the parts there are; each part is kept
#    too. "As good as seen" is the found copy's moves and things all there;
#    "better" is the same with more room for skill or more variety.
#  User intention (Andrew, 2026-11-08 20:44): "try to make those games either
#    as good as it is seen or better" (BUILD_LOG 1466; plan piece 5).
# ============================================================================
"""A made game measured by two players playing it, against the spec of its found copy."""
from __future__ import annotations

import copy
import random
import re
import time

from projects.game_builder.interface import PROBE_MOVES


class RandomPlayer:
    """Intention: a move at random from the moves allowed - the floor any game is measured from."""

    def __init__(self, seed: int) -> None:
        """Intention: its own random stream, so a game replays the same."""
        self.rng = random.Random(seed)

    def move(self, game) -> str:
        """Intention: one allowed move at random."""
        return self.rng.choice(game.actions())


class AheadPlayer:
    """Intention: every move tried on a copy of the game; the one that scores most is taken (ties at random)."""

    def __init__(self, seed: int) -> None:
        """Intention: its own random stream for ties."""
        self.rng = random.Random(seed)

    def move(self, game) -> str:
        """Intention: the move whose next step scores most, a win counting above any score."""
        best, chosen = None, []
        for action in game.actions():
            trial = copy.deepcopy(game)
            trial.step(action)
            value = (1 if trial.won() else 0, float(trial.score()))
            if best is None or value > best:
                best, chosen = value, [action]
            elif value == best:
                chosen.append(action)
        return self.rng.choice(chosen)


def play(game_cls, player, seed: int) -> dict:
    """Intention: one game to its end or the probe length: its score, whether it was won, the frames, any error."""
    frames, error = [], ""
    try:
        game = game_cls(seed=seed)
        for _ in range(PROBE_MOVES):
            frames.append(game.observe())
            if game.done():
                break
            game.step(player.move(game))
        return {"score": float(game.score()), "won": bool(game.won()), "frames": frames, "error": "",
                "moves": set(game.actions()) if not game.done() else set()}
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    return {"score": 0.0, "won": False, "frames": frames, "error": error, "moves": set()}


def _covered(wanted: list, have: str) -> float | None:
    """Intention: the share of the wanted items whose words are all in `have`; None when nothing is wanted."""
    if not wanted:
        return None
    hits = 0
    for item in wanted:
        words = re.findall(r"[a-z0-9]+", str(item).lower())
        hits += 1 if words and all(w in have for w in words) else 0
    return hits / len(wanted)


class GameMeasure:
    """One made game, played by both players for a time, against its found copy's spec."""

    def __init__(self, game_cls, source: str, spec: dict, seconds: float) -> None:
        """Intention: the game, its code, the found copy's spec ({} when none), and how long to play."""
        self.game_cls = game_cls
        self.source = source.lower()
        self.spec = spec or {}
        self.seconds = float(seconds)

    def run(self) -> dict:
        """Intention: both players by turns until the time is used (each at least once); every part and the mean."""
        began, seed = time.perf_counter(), 0
        games = {"random": [], "ahead": []}
        seen_moves: set = set()
        while seed < 2 or time.perf_counter() - began < self.seconds:
            for name, player in (("random", RandomPlayer(seed)), ("ahead", AheadPlayer(seed))):
                got = play(self.game_cls, player, seed)
                games[name].append(got)
                seen_moves |= got["moves"]
            seed += 1
        every = games["random"] + games["ahead"]
        frames = [f for g in every for f in g["frames"]]
        try:
            seen_moves |= set(self.game_cls(seed=0).actions())
        except Exception as exc:
            from warp2.record.swallowed import noted
            noted("projects/game_builder/game_measure.py:GameMeasure.run", exc)
        parts = {"runs": sum(1 for g in every if not g["error"]) / len(every),
                 "actions": _covered(self.spec.get("actions") or [], " ".join(sorted(seen_moves)).lower()),
                 "things": _covered(self.spec.get("things") or [], self.source),
                 "skill": self._skill(games), "variety": len(set(frames)) / len(frames) if frames else 0.0}
        there = [v for v in parts.values() if v is not None]
        errors = sorted({g["error"] for g in every if g["error"]})
        return {"measure": round(sum(there) / len(there), 4), "parts": {k: (None if v is None else round(v, 4))
                                                                        for k, v in parts.items()},
                "games": len(every), "errors": errors,
                "won": {k: sum(1 for g in v if g["won"]) for k, v in games.items()},
                "mean_score": {k: round(sum(g["score"] for g in v) / len(v), 4) for k, v in games.items()}}

    @staticmethod
    def _skill(games: dict) -> float:
        """Intention: room for skill - how far the looking-ahead player beats the random one, as 0..1 (0.5 is none)."""
        def value(g: dict) -> float:
            """Intention: a game's worth to its player - a win above any score."""
            return float(g["score"]) + (1.0 if g["won"] else 0.0)
        ahead = sum(value(g) for g in games["ahead"]) / len(games["ahead"])
        rand = sum(value(g) for g in games["random"]) / len(games["random"])
        spread = abs(ahead) + abs(rand)
        if spread <= 0.0:
            return 0.5
        return 0.5 + 0.5 * (ahead - rand) / spread


ANSWER = "WARP2_MEASURE="


def measure_slug(root, state, slug: str, seconds: float) -> dict:
    """Intention: one coded game from the library measured against its found copy's spec; why not, when it cannot be."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(root)))
    from projects.game_builder.game_spec import SpecShelf
    from projects.game_builder.library import Library
    row = Library(root).shelf().get(slug)
    if row is None:
        return {"game": slug, "status": "no such coded game"}
    if row["problems"]:
        return {"game": slug, "status": "does not pass its checks", "problems": row["problems"][:3]}
    source = (Path(root) / "projects" / "game_builder" / "games" / f"{slug}.py").read_text(encoding="utf-8")
    got = GameMeasure(row["game"], source, SpecShelf(state).get(slug), seconds).run()
    return dict(got, game=slug, status="measured")


def main(argv=None) -> int:
    """Intention: the child process's door - one JSON line back, nothing else on stdout."""
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--state", required=True)
    parser.add_argument("--game", required=True)
    parser.add_argument("--seconds", type=float, required=True)
    args = parser.parse_args(argv)
    print(ANSWER + json.dumps(measure_slug(args.root, args.state, args.game, args.seconds)), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
