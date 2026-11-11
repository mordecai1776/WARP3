# WARP2/projects/game_builder/game_spec.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/game_spec.py
#  Used by   : warp2/work/side/games.py (one copy read a turn),
#              projects/game_builder/commission.py (the spec goes into the
#              build work), projects/game_builder/game_measure.py and
#              game_choice.py (what a made game is measured and varied by),
#              projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
#  Uses      : warp2/record/kept_file.py; stdlib json, re, pathlib.
#  Description:
#    A FOUND GAME, READ INTO WHAT IT IS. A copy of a game (found/<game>.py) is
#    read into a short spec: its things, its actions, its rules, how it is won,
#    how it is lost, and what scores. Two readings, joined: the code itself
#    (the keys it reads become actions; its classes become things; its lines
#    about hits, eating, lives, score, winning and game over become rules) and,
#    when a model is there to ask, the model's reading of the same code as
#    JSON. What the model adds is joined to what the code shows; a model
#    answer that is not JSON is said, and the code's own reading stands. The
#    spec is kept in state/games/specs/<game>.json; it is what the game is
#    coded from, measured against, and changed by.
#  User intention (Andrew, 2026-11-08 20:44): "try to make those games either
#    as good as it is seen or better" (BUILD_LOG 1466; plan piece 4).
# ============================================================================
"""A found game read into its things, actions, rules, win, loss and scoring."""
from __future__ import annotations

import json
import re
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

# Intention: the parts of a spec, in the order they are said.
PARTS = ("things", "actions", "rules", "win", "lose", "score_events")

# Intention: the key names a game reads (pygame K_..., curses KEY_..., tkinter keysyms) and the move each means.
KEY_MOVES = {"left": "left", "right": "right", "up": "up", "down": "down", "space": "fire", "return": "select",
             "enter": "select", "escape": "quit", "a": "left", "d": "right", "w": "up", "s": "down"}

# Intention: words that mark a line of code as a rule of the game, and as a win, a loss or a score.
RULE_WORDS = ("collide", "collision", "hit", "eat", "ate", "touch", "overlap", "lives", "life", "dead", "die",
              "score", "point", "level", "spawn", "fall", "gravity", "bounce", "wall", "food", "enemy", "bullet")
WIN_WORDS = ("win", "won", "victory", "clear", "complete")
LOSE_WORDS = ("game_over", "gameover", "game over", "lose", "lost", "dead", "lives <= 0", "lives == 0", "crash")
SCORE_WORDS = ("score +=", "score=score+", "points +=", "score += ", "score = score +")


def _words(name: str) -> str:
    """Intention: a code name as plain words - "PacMan" -> "pac man", "power_pellet" -> "power pellet"."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(name)).replace("_", " ")
    return re.sub(r"\s+", " ", spaced).strip().lower()


class CodeReading:
    """What the code of a found game shows, read without running it."""

    @staticmethod
    def actions(source: str) -> list:
        """Intention: the moves the game reads keys for, in the order first met."""
        found = re.findall(r"\b(?:K_|KEY_)([A-Za-z]+)\b|keysym\s*==\s*['\"]([A-Za-z]+)['\"]", source)
        out = []
        for a, b in found:
            move = KEY_MOVES.get((a or b).lower())
            if move and move not in out:
                out.append(move)
        return out

    @staticmethod
    def things(source: str) -> list:
        """Intention: the game's classes as plain words, its own kinds of thing."""
        out = []
        for name in re.findall(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)", source, flags=re.M):
            words = _words(name)
            if words not in out and words not in ("game", "main", "app", "window"):
                out.append(words)
        return out

    @staticmethod
    def lines_with(source: str, words: tuple) -> list:
        """Intention: each distinct line of code holding one of the words, stripped, once."""
        out = []
        for line in source.splitlines():
            code = line.split("#", 1)[0].strip()
            low, tight = code.lower(), code.lower().replace(" ", "")
            if code and any(w in low or w.replace(" ", "") in tight for w in words) and code not in out:
                out.append(code)
        return out

    @staticmethod
    def read(source: str) -> dict:
        """Intention: the whole spec as the code shows it."""
        return {"things": CodeReading.things(source), "actions": CodeReading.actions(source),
                "rules": CodeReading.lines_with(source, RULE_WORDS),
                "win": CodeReading.lines_with(source, WIN_WORDS), "lose": CodeReading.lines_with(source, LOSE_WORDS),
                "score_events": CodeReading.lines_with(source, SCORE_WORDS)}


class ModelReading:
    """A model's reading of the same code, as JSON."""

    def __init__(self, ask) -> None:
        """Intention: `ask(prompt) -> text` - one model, asked once."""
        self.ask = ask

    def prompt(self, name: str, source: str) -> str:
        """Intention: what the model is asked - the parts of a spec, in words, from this code."""
        return (f"Here is the code of the game {name}. Read what the game is, and answer ONLY with one JSON object "
                f"with these keys, each a list of short plain sentences: {', '.join(PARTS)}. "
                "things: the kinds of thing in the game; actions: the moves a player makes; rules: how things "
                "move and meet; win: how the game is won; lose: how it is lost; score_events: what scores.\n\n"
                + source)

    def read(self, name: str, source: str) -> tuple:
        """Intention: (the spec the model gave, or {}; what happened) - an answer that is not JSON is said, not used."""
        said = str(self.ask(self.prompt(name, source)) or "")
        match = re.search(r"\{.*\}", said, flags=re.S)
        if not match:
            return {}, "the model's answer had no JSON in it"
        try:
            got = json.loads(match.group(0))
        except ValueError as exc:
            return {}, f"the model's answer was not JSON: {exc}"
        if not isinstance(got, dict):
            return {}, "the model's answer was not a JSON object"
        return {k: [str(v) for v in got[k]] if isinstance(got.get(k), list) else [str(got[k])]
                for k in PARTS if k in got and got[k]}, "read by the model too"


def joined(first: dict, second: dict) -> dict:
    """Intention: each part as the first reading has it, with what the second adds after it, once each."""
    out = {}
    for part in PARTS:
        items = list(first.get(part) or [])
        for item in second.get(part) or []:
            if item not in items:
                items.append(item)
        out[part] = items
    return out


class SpecShelf:
    """state/games/specs/<game>.json: each game's spec, kept whole."""

    def __init__(self, state) -> None:
        """Intention: the specs live with the warp's games."""
        self.home = Path(state) / "games" / "specs"

    def get(self, slug: str) -> dict:
        """Intention: a game's spec; {} when it has none yet."""
        return read_kept(self.home / f"{slug}.json", {})

    def put(self, slug: str, spec: dict) -> dict:
        """Intention: a spec written whole."""
        write_kept(self.home / f"{slug}.json", spec, indent=1)
        return spec

    def all(self) -> dict:
        """Intention: {slug: spec} for every game with one."""
        if not self.home.is_dir():
            return {}
        return {p.stem: self.get(p.stem) for p in sorted(self.home.glob("*.json"))}


def read_spec(name: str, source: str, ask=None) -> dict:
    """Intention: the code's reading, joined with the model's when one is asked; how it was read is said in it."""
    spec = CodeReading.read(source)
    how = "read from the code"
    if ask is not None:
        try:
            more, how_model = ModelReading(ask).read(name, source)
        except Exception as exc:
            more, how_model = {}, f"the model could not be asked: {type(exc).__name__}: {exc}"
        spec = joined(spec, more)
        how = f"{how}; {how_model}"
    return dict(spec, name=str(name), read=how)


def spec_text(spec: dict) -> str:
    """Intention: a spec as the lines a builder reads - one part a line, its items joined."""
    if not spec:
        return ""
    lines = [f"What the found copy of {spec.get('name', 'the game')} does (keep all of it):"]
    for part in PARTS:
        items = spec.get(part) or []
        if items:
            lines.append(f"- {part.replace('_', ' ')}: " + "; ".join(items))
    return "\n".join(lines)
