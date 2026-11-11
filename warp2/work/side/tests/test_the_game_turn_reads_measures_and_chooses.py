# WARP2/warp2/work/side/tests/test_the_game_turn_reads_measures_and_chooses.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_game_turn_reads_measures_and_chooses.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/game_work.py, projects/game_builder/*,
#              projects/game_builder/game_measure.py (as a child process).
#  Description:
#    One small piece of each a turn: a found copy read into its spec; a coded
#    game measured in its own process, kept and written to the skills table;
#    new games asked for only once every card has had its look; one variant of
#    the game that measures above the rest, not while one is still waiting.
#  User intention (Andrew, 2026-11-08 20:44): games "should be able to look for
#    new games that it wants to make ... and try to make those games either as
#    good as it is seen or better." (BUILD_LOG 1466.)
# ============================================================================
from __future__ import annotations

from pathlib import Path

from projects.game_builder.cards import CardShelf, GameCard
from projects.game_builder.game_spec import SpecShelf
from warp2.makers.skills import ranked
from warp2.work.side.game_work import GameWork, Measures

ROOT = Path(__file__).resolve().parents[4]


def test_a_found_copy_is_read_into_its_spec_once(tmp_path):
    """Intention: the copy's spec is kept; a card with a spec is not read again."""
    shelf = CardShelf(tmp_path)
    shelf.put(GameCard(name="Pong", description="Bounce.", source="import pygame\nclass Paddle:\n    pass\n"
                       "if keys[pygame.K_UP]: y -= 1\n", found_from="copy"))
    work = GameWork(ROOT, tmp_path)
    said = work.read_one(shelf)
    assert said["read"] == "Pong" and SpecShelf(tmp_path).get("pong")["actions"] == ["up"]
    assert work.read_one(shelf)["read"] == ""


def test_a_coded_game_is_measured_in_its_own_process_and_noted(tmp_path):
    """Intention: one game a turn, the measure kept with when its file was measured, and written as a skill."""
    work = GameWork(ROOT, tmp_path, seconds=0.0)
    first = work.measure_one()
    assert first["measured"] and 0.0 < first["measure"] <= 1.0, first
    kept = Measures(tmp_path).get(first["measured"])
    assert kept["file_time"] > 0 and kept["parts"]["runs"] == 1.0
    assert any(r["skill"] == f"game: {first['measured']}" for r in ranked(tmp_path))
    assert work.measure_one()["measured"] != first["measured"]


def test_new_games_wait_until_every_card_has_had_its_look(tmp_path):
    """Intention: no asking while a card has not been looked for since the last asking; then the names become cards."""
    shelf = CardShelf(tmp_path)
    work = GameWork(ROOT, tmp_path, ask=lambda p: "Breakout\n")
    assert work.new_games(shelf)["asked"] is False
    shelf.put(GameCard(name="Pong", description="Bounce.", found_from="copy"))
    said = work.new_games(shelf)
    assert said == {"asked": True, "new": ["Breakout"]}
    assert work.new_games(shelf)["asked"] is False
    assert GameWork(ROOT, tmp_path).new_games(shelf)["said"] == "no model to ask"


def test_one_variant_of_the_best_game_and_none_while_one_waits(tmp_path):
    """Intention: the game measuring above the rest is varied; its variant must be built and measured first."""
    shelf = CardShelf(tmp_path)
    shelf.put(GameCard(name="Snake", description="Grow."))
    shelf.put(GameCard(name="Maze", description="Find the way."))
    Measures(tmp_path).put("snake", {"measure": 0.9})
    Measures(tmp_path).put("maze", {"measure": 0.3})
    work = GameWork(ROOT, tmp_path, ask=lambda p: "Walls close in over time.")
    said = work.vary_one(shelf)
    assert said == {"varied": "snake", "made": "Snake variant 1", "said": ""}
    assert "still waiting" in work.vary_one(shelf)["said"]
    Measures(tmp_path).put("snake_variant_1", {"measure": 0.95})
    assert work.vary_one(shelf)["made"] == "Snake variant 2"
