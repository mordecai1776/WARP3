# WARP3/projects/game_builder/library.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/library.py
#  Used by   : projects/game_player/coded_arena.py (which games can be
#              played), projects/game_player/coded_session.py, warp2/ask/window.py.
#  Uses      : projects/game_builder/interface.py, stdlib importlib.
#  Description:
#    The games the warp has coded: every file in projects/game_builder/games/
#    that reads clean and passes the interface check. A game that fails is
#    listed with why, and is never handed to a player.
#  User intention (Andrew, 2026-09-18):
#    "the player should learn to play them" — them being the games the game
#    maker coded, and only games that can really be played.
# ============================================================================
from __future__ import annotations

import importlib.util
from pathlib import Path

from projects.game_builder.interface import check_game, source_problems

GAMES = Path("projects") / "game_builder" / "games"


class Library:
    """Coded games, loaded and checked once per version of each file."""

    def __init__(self, root) -> None:
        """Intention: `root` is WARP3/; the games folder is found from it."""
        self.home = Path(root) / GAMES
        self._seen: dict = {}

    def shelf(self) -> dict:
        """Every coded game: {slug: {"game": class or None, "problems": [...]}}.

        Intention: checked again only when the file changed — a game is run
        hundreds of times by the check, and a file that did not change gives
        the same answer.
        """
        out = {}
        if not self.home.is_dir():
            return out
        for path in sorted(self.home.glob("*.py")):
            if path.name.startswith("_"):
                continue
            stamp = path.stat().st_mtime_ns
            held = self._seen.get(path.stem)
            if held is None or held[0] != stamp:
                held = (stamp, self._load(path))
                self._seen[path.stem] = held
            out[path.stem] = held[1]
        return out

    def playable(self) -> dict:
        """Intention: {slug: Game class} for the games that passed every check."""
        return {slug: row["game"] for slug, row in self.shelf().items() if not row["problems"]}

    def _load(self, path: Path) -> dict:
        """Intention: read first, then run — a file that fails reading is never imported."""
        text = path.read_text(encoding="utf-8", errors="replace")
        problems = source_problems(text)
        if problems:
            return {"game": None, "problems": problems}
        try:
            spec = importlib.util.spec_from_file_location(f"coded_game_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            game = module.Game
        except Exception as exc:
            return {"game": None, "problems": [f"cannot be loaded: {type(exc).__name__}: {exc}"]}
        problems = check_game(game)
        return {"game": None if problems else game, "problems": problems}
