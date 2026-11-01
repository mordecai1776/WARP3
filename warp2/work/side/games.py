# WARP2/warp2/work/side/games.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/games.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : projects/game_builder/{cards,commission}.py (finding games and
#              turning each into build work), projects/game_player/coded_arena.py
#              (run as a child process), warp2/record/children.py (run_watched),
#              warp2/settings.py, warp2/work/side/{step,shared}.py.
#  Description:
#    The game turn. Every game the warp has found — a copy put in
#    projects/game_builder/found/, or a game it knows a description of —
#    becomes build work, so the loop CODES it like any other file. Then the
#    player takes a turn learning one of the coded games, in its own process,
#    and how it went and what it cost go into the training blocks.
#  User intention (Andrew, 2026-09-18):
#    "we need to make it actually able to code games. Not that." "The game
#    maker program should code up games it finds a copy of or a description
#    of and the player should learn to play them." "It should also train on
#    what resources said game takes."
#    (The template builder this replaced is in archive/2026-09-18_template_games/.)
# ============================================================================
from __future__ import annotations

import json
import sys

from warp2.settings import number
from warp2.work.side.step import Step

# Intention: how long one turn of learning lasts. A setting, because it is
# Andrew's to say how much of the machine play may take in one go; the
# loop's cadence decides how often the turn comes round.
TURN_SECONDS = number("WARP2_GAME_TURN_SECONDS", 10, minimum=1)


class GamesStep(Step):
    """Find games, have them coded as build work, and learn one coded game."""

    verb = "make_and_play_game"
    target = "practice:games"
    produced = ("state:games", "state:training_blocks")
    learning = True

    def body(self) -> dict:
        """Intention: commission first, so a game found this turn is in the work at once."""
        commissioned = self._commission()
        played = self._play()
        if played.get("status") == "played":
            self._record(played)
        return {"commissioned": commissioned, **{k: v for k, v in played.items() if k != "last_frame"}}

    def _commission(self) -> list:
        """Intention: a card for every game found, and build work for every card that lacks it."""
        from projects.game_builder.cards import CardShelf, cards_from_copies, cards_from_known
        from projects.game_builder.commission import Commission
        shelf = CardShelf(self.shared.state)
        cards_from_copies(shelf, self.shared.root / "projects" / "game_builder" / "found")
        cards_from_known(shelf)
        commission = Commission(self.shared.loop.projects)
        return [row["artifact"] for row in (commission.ensure(card) for card in shelf.all()) if row["made"]]

    def _play(self) -> dict:
        """One turn of learning, in a child process the stop and a deadline can end.

        Intention: THE GAMES ARE CODE A MODEL WROTE. However well checked, a
        game that loops for ever or crashes must not take the loop with it.
        """
        from warp2.record.children import FINISHED, run_watched
        from projects.game_player.coded_arena import ANSWER
        loop = self.shared.loop
        command = [sys.executable, "-m", "projects.game_player.coded_arena",
                   "--root", str(self.shared.root), "--state", str(self.shared.state),
                   "--seconds", str(int(TURN_SECONDS))]
        done = run_watched(command, seconds=float(TURN_SECONDS) * 3 + 60, stop=loop.pathway.stop,
                           cwd=str(self.shared.root))
        if done["how"] != FINISHED or done["code"] != 0:
            return {"status": f"the game turn ended {done['how']}", "said": str(done["said"])[-400:]}
        for line in reversed(str(done["said"]).splitlines()):
            if line.startswith(ANSWER):
                return json.loads(line[len(ANSWER):])
        return {"status": "the game turn gave no answer", "said": str(done["said"])[-400:]}

    def _record(self, played: dict) -> None:
        """Intention: the turn and what the game costs to play, as one training block."""
        learned = played.get("learned") or {}
        episodes = max(1, int(played.get("episodes", 1)))
        self.shared.ingestor.ingest_game(
            game_name=played["game"], won=played["won"] * 2 >= episodes, steps=episodes,
            score=played["won"] / episodes, details=played.get("last_frame", "")[:400],
            theme="coded", correctness=1.0, resources=learned.get("resources"))
        self.shared.tell(
            f"Game: {played['game']} — won {played['won']} of {episodes} this turn; "
            f"learning {round(100 * float(learned.get('win_rate', 0.0)))}% won over "
            f"{learned.get('episodes', 0)} games",
            game=played["game"], won=played["won"], episodes=episodes)
