# WARP3/projects/game_builder/interface.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/interface.py
#  Used by   : projects/game_builder/commission.py (the shape a game is asked
#              for in), projects/game_builder/library.py (the shape a game
#              must have to be played).
#  Uses      : stdlib ast, random, sys.
#  Description:
#    The one shape every coded game has, stated once: the words a model is
#    given when it is asked to write a game, and the check a written game
#    must pass before any player may play it.
#  User intention (Andrew, 2026-09-18):
#    "we need to make it actually able to code games." "The game maker
#    program should code up games it finds a copy of or a description of and
#    the player should learn to play them."
# ============================================================================
from __future__ import annotations

import ast
import random
import sys

# Intention: what the model is told. Every line is something `check_game`
# checks, so the words and the check cannot disagree.
INTERFACE = """Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads."""

METHODS = ("actions", "step", "observe", "done", "won", "score")

# Intention: things a game must never do, because the player runs it many
# thousands of times with nobody watching.
FORBIDDEN_CALLS = frozenset({"input", "print", "open", "exec", "eval", "__import__", "breakpoint"})
FORBIDDEN_MODULES = frozenset({"socket", "subprocess", "threading", "multiprocessing", "asyncio",
                               "urllib", "http", "requests", "shutil", "ctypes"})

# Intention: how many random moves the check makes. It is a probe, not a
# game length — enough to reach the ordinary paths of a small game.
PROBE_MOVES = 400


def source_problems(source: str) -> list:
    """What is wrong with a game's code before it is ever run.

    Intention: read, not run — a game that imports the network or asks for
    input is refused without being given the chance to do it.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"does not parse: {exc.msg} at line {exc.lineno}"]
    problems = []
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    if "Game" not in classes:
        problems.append("defines no class Game")
    else:
        have = {n.name for n in classes["Game"].body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        missing = [m for m in METHODS if m not in have]
        if missing:
            problems.append("class Game is missing: " + ", ".join(missing))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
            problems.append(f"calls {node.func.id}()")
        if isinstance(node, ast.Import):
            tops = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            tops = [] if node.level else [(node.module or "").split(".")[0]]
        else:
            tops = []
        for top in tops:
            if top in FORBIDDEN_MODULES:
                problems.append(f"imports {top}")
            elif top and top != "__future__" and top not in getattr(sys, "stdlib_module_names", ()):
                problems.append(f"imports {top}, which is not in the standard library")
    if any(isinstance(n, ast.Attribute) and n.attr == "sleep" for n in ast.walk(tree)):
        problems.append("sleeps")
    return sorted(set(problems))


def _playout(game_cls, seed: int, moves: int) -> tuple:
    """Intention: one random game from a seed — the frames seen and any problem met."""
    game = game_cls(seed=seed)
    chooser = random.Random(seed)
    frames = []
    for _ in range(moves):
        seen = game.observe()
        if not isinstance(seen, str) or not seen:
            return frames, "observe() did not give non-empty text"
        frames.append(seen)
        over = game.done()
        if not isinstance(over, bool):
            return frames, "done() did not give True or False"
        won = game.won()
        if not isinstance(won, bool):
            return frames, "won() did not give True or False"
        if won and not over:
            return frames, "won() was True before the game was over"
        if not isinstance(game.score(), (int, float)):
            return frames, "score() did not give a number"
        if over:
            return frames, ""
        choices = game.actions()
        if not isinstance(choices, list) or not choices or not all(isinstance(c, str) for c in choices):
            return frames, "actions() gave no list of moves while the game was not over"
        game.step(chooser.choice(choices))
    return frames, ""


def check_game(game_cls, seeds=(0, 1)) -> list:
    """Every way a written game fails the interface; empty when it can be played.

    Intention: RUN, WITH ITS OWN MOVES. Random play from two seeds, and the
    same seed played twice must give the same frames — a game that cannot be
    replayed cannot be learned. Any exception is a problem, named.
    """
    problems = []
    for seed in seeds:
        try:
            first, why = _playout(game_cls, seed, PROBE_MOVES)
            if why:
                problems.append(f"seed {seed}: {why}")
                continue
            again, _ = _playout(game_cls, seed, PROBE_MOVES)
            if again != first:
                problems.append(f"seed {seed}: the same seed and moves gave a different game")
        except Exception as exc:
            problems.append(f"seed {seed}: {type(exc).__name__}: {exc}")
    return problems
