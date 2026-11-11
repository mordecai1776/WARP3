# WARP2/warp2/work/side/games.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/games.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : projects/game_builder/{cards,commission}.py (finding games and
#              turning each into build work), projects/game_builder/fetch_copy.py
#              (an open copy of one game a turn, with its licence),
#              projects/game_builder/game_spec.py (a copy read into its spec),
#              warp2/work/side/game_work.py (reading, measuring, new games and
#              variants, one small piece of each a turn),
#              projects/game_player/coded_arena.py (run as a child process),
#              warp2/record/children.py (run_watched), warp2/makers/{asker,skills}.py,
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
#    Andrew, 2026-11-08 20:44: "look for files they can find of those games,
#    and try to make those games either as good as it is seen or better."
#    Each turn one card with no copy gets a look for an open copy of its game
#    (fetch_copy.py); a copy found replaces the card's sentence, and the game
#    is coded again from the copy (BUILD_LOG 1463).
#    23:40: "Build the whole system." Each turn now also: one found copy is
#    read into its spec and the spec goes into the build work; one changed
#    coded game is measured by two players in its own process and the measure
#    goes into the skills table; once every card has had its look, a model is
#    asked for new games to make; one game that measures above the rest gets
#    a changed-rule variant (BUILD_LOG 1466).
# ============================================================================
from __future__ import annotations

import json
import sys

from warp2.settings import number
from warp2.work.side.step import Step

# Intention: how long one turn of learning lasts. A setting, because it is
# Andrew's to say how much of the machine play may take in one go; the
# loop's cadence decides how often the turn comes round. A measure plays for
# the same time - it is play too.
TURN_SECONDS = number("WARP2_GAME_TURN_SECONDS", 10, minimum=1)


class GamesStep(Step):
    """Find games, read them, have them coded as build work, learn one, measure one, and choose more."""

    verb = "make_and_play_game"
    target = "practice:games"
    produced = ("state:games", "state:training_blocks")
    learning = True

    def found_folder(self):
        """Intention: where found copies are kept - in the tree, beside the game maker."""
        return self.shared.root / "projects" / "game_builder" / "found"

    def body(self) -> dict:
        """Intention: commission first, so a game found this turn is in the work at once; then play, measure, choose."""
        from warp2.makers.asker import model_asker
        from warp2.work.side.game_work import GameWork
        loop = self.shared.loop
        work = GameWork(self.shared.root, self.shared.state, ask=model_asker(loop, "build"),
                        stop=loop.pathway.stop, seconds=float(TURN_SECONDS))
        commissioned = self._commission(work)
        played = self._play()
        if played.get("status") == "played":
            self._record(played)
        from projects.game_builder.cards import CardShelf
        shelf = CardShelf(self.shared.state)
        measured = self._piece("measured", work.measure_one)
        asked = self._piece("asked", lambda: work.new_games(shelf))
        varied = self._piece("varied", lambda: work.vary_one(shelf))
        return {"commissioned": commissioned, "fetched": self.fetched, "read": self.read,
                "measured": measured, "new_games": asked, "variant": varied,
                **{k: v for k, v in played.items() if k != "last_frame"}}

    @staticmethod
    def _piece(name: str, run) -> dict:
        """Intention: one piece of the turn; one that fails says why, and the rest of the turn still goes."""
        try:
            return run()
        except Exception as exc:
            from warp2.record.swallowed import noted
            noted(f"warp2/work/side/games.py:GamesStep.{name}", exc)
            return {name: "", "said": f"{type(exc).__name__}: {exc}"}

    def _commission(self, work) -> list:
        """Intention: a card for every game found, one copy looked for, one copy read, and build work for every card that lacks it."""
        from projects.game_builder.cards import CardShelf, cards_from_copies, cards_from_known
        from projects.game_builder.commission import Commission
        from projects.game_builder.fetch_copy import FetchCopies
        from projects.game_builder.game_spec import SpecShelf, spec_text
        shelf = CardShelf(self.shared.state)
        found = self.found_folder()
        cards_from_known(shelf)
        self.fetched = self._piece("fetched", lambda: FetchCopies(self.shared.state, found).one())
        cards_from_copies(shelf, found)
        self.read = self._piece("read", lambda: work.read_one(shelf))
        specs = SpecShelf(self.shared.state)
        commission = Commission(self.shared.loop.projects)
        return [row["artifact"] for row in (commission.ensure(card, spec_text(specs.get(card.slug)))
                                            for card in shelf.all()) if row["made"]]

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
        """Intention: the turn and what the game costs to play, as one training block, and the game's win rate as a skill."""
        learned = played.get("learned") or {}
        episodes = max(1, int(played.get("episodes", 1)))
        self.shared.ingestor.ingest_game(
            game_name=played["game"], won=played["won"] * 2 >= episodes, steps=episodes,
            score=played["won"] / episodes, details=played.get("last_frame", "")[:400],
            theme="coded", correctness=1.0, resources=learned.get("resources"))
        from warp2.makers.skills import note_skill
        note_skill(self.shared.state, f"play: {played['game']}", "play", played["won"] / episodes,
                   f"won {played['won']} of {episodes} this turn")
        self.shared.tell(
            f"Game: {played['game']} — won {played['won']} of {episodes} this turn; "
            f"learning {round(100 * float(learned.get('win_rate', 0.0)))}% won over "
            f"{learned.get('episodes', 0)} games",
            game=played["game"], won=played["won"], episodes=episodes)
