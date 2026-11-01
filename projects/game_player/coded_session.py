# WARP2/projects/game_player/coded_session.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_player/coded_session.py
#  Used by   : warp2/ask/window.py (play a coded game by hand in the game panel).
#  Uses      : projects/game_builder/library.py, projects/game_player/learner.py.
#  Description:
#    A coded game played by a person: the keys become the game's own moves,
#    the board is the game's own text, and "let the player move" asks the
#    learner for its best move. The same surface the panel used before, so
#    the panel needs no second way of drawing.
#  User intention (Andrew, 2026-09-18):
#    "we need to make it actually able to code games" — and see them played.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# Intention: the panel's keys, and what each is called in most games.
KEY_MOVES = {"up": ("up", "north", "w"), "down": ("down", "south", "s"),
             "left": ("left", "west", "a"), "right": ("right", "east", "d"),
             "wait": ("wait", "fire", "space", "stay", "noop", "action")}


@dataclass
class Moved:
    """Intention: what the panel reads after a move."""
    message: str


class CodedSession:
    """One coded game being played in the panel."""

    def __init__(self, game_cls, slug: str, state_dir, seed: int = 0) -> None:
        """Intention: the learner is the one the loop trains, so its best move is real."""
        from projects.game_player.learner import Learner
        self.game_cls, self.game_name, self.mode, self.seed = game_cls, slug, "coded", seed
        self.learner = Learner(Path(state_dir) / "games", slug)
        self.last_message = "your move"
        self.reset()

    @classmethod
    def open(cls, root, state_dir, slug: str):
        """Intention: the session for a coded game that passed its check, or None."""
        from projects.game_builder.library import Library
        game = Library(root).playable().get(slug)
        return cls(game, slug, state_dir) if game is not None else None

    # -- what the panel reads -------------------------------------------------

    @property
    def state(self):
        """Intention: the panel draws `state.render_ascii()`; here that is the game's own frame."""
        return self

    def render_ascii(self) -> str:
        return self.game.observe()

    def render_full_display(self) -> str:
        return self.game.observe()

    @property
    def won(self) -> bool:
        return bool(self.game.won())

    @property
    def terminated(self) -> bool:
        return bool(self.game.done())

    @property
    def score(self) -> float:
        return float(self.game.score())

    def get_legend(self) -> dict:
        """Intention: the moves this game allows right now, as the panel's legend."""
        moves = [] if self.game.done() else self.game.actions()
        return {"title": f"{self.game_name}", "controls": [(m, m) for m in moves],
                "symbols": {}, "summary": "moves: " + ", ".join(moves)}

    # -- moving ---------------------------------------------------------------

    def apply_action(self, key: str) -> Moved:
        """Intention: a panel key as the game's own move; a key the game has no move for says so."""
        if self.game.done():
            self.last_message = "the game is over — reset to play again"
            return Moved(self.last_message)
        moves = self.game.actions()
        wanted = str(key).lower()
        chosen = wanted if wanted in moves else next(
            (m for m in moves if m.lower() in KEY_MOVES.get(wanted, ())), "")
        if not chosen:
            self.last_message = f"no move for {key}; this game allows: {', '.join(moves)}"
            return Moved(self.last_message)
        self.game.step(chosen)
        self.steps += 1
        self.last_message = chosen
        return Moved(chosen)

    def eye_step(self) -> Moved:
        """Intention: the learned player's best move now — no exploring while a person watches."""
        if self.game.done():
            return Moved("the game is over")
        from projects.game_player.learner import frame_key
        move = self.learner.choose(frame_key(self.game.observe()), self.game.actions(), learning=False)
        return self.apply_action(move)

    def reset(self):
        """Intention: the same seed again, so a person can replay what they saw."""
        self.game = self.game_cls(seed=self.seed)
        self.steps = 0
        return self
