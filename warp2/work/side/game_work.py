# WARP3/warp2/work/side/game_work.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/game_work.py
#  Used by   : warp2/work/side/games.py (GamesStep, each turn),
#              warp2/work/side/tests/test_the_game_turn_reads_measures_and_chooses.py.
#  Uses      : projects/game_builder/{cards,fetch_copy,game_spec,game_measure,
#              game_choice,library}.py, warp2/makers/skills.py,
#              warp2/record/{children,kept_file}.py, warp2/makers/sandbox.py
#              (last_line); stdlib json, sys, time.
#  Description:
#    WHAT THE GAME TURN DOES BESIDE PLAYING, one small piece of each a turn:
#      read     - one found copy that has no spec yet is read into its spec
#                 (game_spec.py), by its code and by a model;
#      measure  - one coded game whose file changed since it was last measured
#                 is played by the two players in a child process
#                 (game_measure.py); the measure is kept in
#                 state/games/measures/<game>.json and written to the skills
#                 table as "game: <game>";
#      new      - once every card has had its look for a copy since the last
#                 time, a model is asked for new games to make (game_choice.py);
#      variant  - when no variant is waiting to be built and measured, the game
#                 that measures above the rest gets one changed-rule variant.
#    Each piece says what it did; one that cannot be done says why and the
#    rest still go.
#  User intention (Andrew, 2026-11-08 20:44): "games should be trying to make
#    games and play games. It should be able to look for new games that it
#    wants to make, look for files they can find of those games, and try to
#    make those games either as good as it is seen or better." 23:40: "Build
#    the whole system." (BUILD_LOG 1466.)
# ============================================================================
"""The game turn's reading, measuring, choosing and varying - one small piece of each a turn."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept


class Measures:
    """state/games/measures/<game>.json: each coded game's last measure and when its file was measured."""

    def __init__(self, state) -> None:
        """Intention: the measures live with the warp's games."""
        self.home = Path(state) / "games" / "measures"

    def get(self, slug: str) -> dict:
        """Intention: a game's last measure; {} when it was never measured."""
        return read_kept(self.home / f"{slug}.json", {})

    def put(self, slug: str, got: dict) -> None:
        """Intention: a measure written whole."""
        write_kept(self.home / f"{slug}.json", got, indent=1)

    def all(self) -> dict:
        """Intention: {game: its measure (0..1)} for every game measured."""
        if not self.home.is_dir():
            return {}
        out = {}
        for path in sorted(self.home.glob("*.json")):
            row = self.get(path.stem)
            if isinstance(row.get("measure"), (int, float)):
                out[path.stem] = float(row["measure"])
        return out


class GameWork:
    """One small piece of reading, measuring, choosing and varying, for the game turn."""

    def __init__(self, root, state, ask=None, stop=None, seconds: float = 0.0) -> None:
        """Intention: the tree, the state, how a model is asked (None: none), the stop, and how long a measure plays."""
        self.root, self.state = Path(root), Path(state)
        self.ask = ask
        self.stop = stop
        self.seconds = float(seconds)
        self.measures = Measures(self.state)

    def read_one(self, shelf) -> dict:
        """Intention: one card made from a copy, without a spec yet, read into its spec."""
        from projects.game_builder.game_spec import SpecShelf, read_spec
        specs = SpecShelf(self.state)
        waiting = [c for c in shelf.all() if c.found_from == "copy" and not specs.get(c.slug)]
        if not waiting:
            return {"read": "", "said": "every copy has its spec"}
        card = waiting[0]
        spec = specs.put(card.slug, read_spec(card.name, card.source, self.ask))
        return {"read": card.name, "said": spec.get("read", ""),
                "parts": {k: len(v) for k, v in spec.items() if isinstance(v, list)}}

    def measure_one(self) -> dict:
        """Intention: the coded game changed longest ago without a measure since, measured in a child process."""
        from projects.game_builder.library import GAMES, Library
        home = self.root / GAMES
        waiting = []
        for slug, row in Library(self.root).shelf().items():
            if row["problems"]:
                continue
            changed = (home / f"{slug}.py").stat().st_mtime
            if float(self.measures.get(slug).get("file_time") or 0.0) < changed:
                waiting.append((changed, slug))
        if not waiting:
            return {"measured": "", "said": "every coded game is measured since it last changed"}
        changed, slug = min(waiting)
        got = self._measure_in_child(slug)
        if got.get("status") != "measured":
            return {"measured": slug, "said": got.get("status", "no answer"), "why": got.get("said", "")}
        got["file_time"] = changed
        got["at"] = time.time()
        self.measures.put(slug, got)
        from warp2.makers.skills import note_skill
        note_skill(self.state, f"game: {slug}", "game", got["measure"],
                   "measured: " + ", ".join(f"{k} {v}" for k, v in got["parts"].items()))
        return {"measured": slug, "measure": got["measure"], "parts": got["parts"]}

    def _measure_in_child(self, slug: str) -> dict:
        """Intention: the measure in its own process - a game that never ends cannot hold the turn."""
        from projects.game_builder.game_measure import ANSWER
        from warp2.makers.sandbox import last_line
        from warp2.record.children import FINISHED, run_watched
        command = [sys.executable, "-m", "projects.game_builder.game_measure", "--root", str(self.root),
                   "--state", str(self.state), "--game", slug, "--seconds", str(self.seconds)]
        done = run_watched(command, seconds=self.seconds * 3 + 60, stop=self.stop, cwd=str(self.root))
        if done["how"] != FINISHED or done["code"] != 0:
            return {"status": f"the measure ended {done['how']}", "said": last_line(done["said"])}
        for line in reversed(str(done["said"]).splitlines()):
            if line.startswith(ANSWER):
                return json.loads(line[len(ANSWER):])
        return {"status": "the measure gave no answer", "said": last_line(done["said"])}

    def new_games(self, shelf) -> dict:
        """Intention: new games asked for, once every card has had its look for a copy since the last asking."""
        from projects.game_builder.fetch_copy import FoundFolder
        from projects.game_builder.game_choice import NewGames
        if self.ask is None:
            return {"asked": False, "said": "no model to ask"}
        asked_file = self.state / "games" / "asked_for_new.json"
        last = float(read_kept(asked_file, {}).get("at") or 0.0)
        folder = FoundFolder(self.root / "projects" / "game_builder" / "found")
        cards = shelf.all()
        if not cards or any(float(folder.note_of(c.slug).get("fetched") or 0.0) < last
                            for c in cards if c.found_from != "copy"):
            return {"asked": False, "said": "cards still waiting for their look"}
        made = NewGames(self.ask).carded(shelf)
        write_kept(asked_file, {"at": time.time(), "made": [c.name for c in made]}, indent=1)
        return {"asked": True, "new": [c.name for c in made]}

    def vary_one(self, shelf) -> dict:
        """Intention: one changed-rule variant of the game that measures above the rest, when no variant is waiting."""
        from projects.game_builder.game_choice import Variants
        from projects.game_builder.game_spec import SpecShelf
        if self.ask is None:
            return {"varied": "", "said": "no model to ask"}
        measured = self.measures.all()
        waiting = [c.slug for c in shelf.all() if "_variant_" in c.slug and c.slug not in measured]
        if waiting:
            return {"varied": "", "said": f"{waiting[0]} is still waiting to be built and measured"}
        slug = Variants.worth_varying(measured, shelf)
        if not slug:
            return {"varied": "", "said": "no game measures above the rest yet"}
        card = Variants(self.ask).make(shelf, slug, SpecShelf(self.state).get(slug))
        return {"varied": slug, "made": card.name if card else "", "said": "" if card else "the model gave no rule"}
