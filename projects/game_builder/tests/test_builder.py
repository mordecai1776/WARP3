# projects/game_builder/tests/test_builder.py
import pytest
from projects.game_builder.grid import Grid, Position, Actor
from projects.game_builder.rules import RuleEngine, UP, DOWN, LEFT, RIGHT, WAIT, GameAction
from projects.game_builder.assets import Sprite, AssetCatalog
from projects.game_builder.generator import LevelGenerator, GameState


def test_position_math():
    p = Position(2, 3)
    p2 = p.add(1, -1)
    assert p2 == Position(3, 2)
    assert p.manhattan_distance(Position(5, 7)) == 7
    neighbors = p.neighbors()
    assert len(neighbors) == 4
    assert Position(2, 2) in neighbors
    assert Position(2, 4) in neighbors


def test_grid_boundaries_and_actors():
    g = Grid(5, 5)
    assert g.in_bounds(Position(0, 0))
    assert not g.in_bounds(Position(5, 5))

    a = Actor("p1", "player", Position(1, 1), solid=True)
    g.add_actor(a)
    assert g.get_actor("p1") == a
    assert g.actors_at(Position(1, 1)) == [a]
    assert g.is_blocked(Position(1, 1))

    moved = g.move_actor("p1", Position(1, 2))
    assert moved
    assert a.position == Position(1, 2)


def test_rule_engine_movement_and_rewards():
    g = Grid(6, 6)
    rules = RuleEngine()
    player = Actor("player", "player", Position(1, 1))
    g.add_actor(player)

    coin = Actor("c1", "coin", Position(2, 1), solid=False)
    coin2 = Actor("c2", "coin", Position(3, 1), solid=False)
    g.add_actor(coin)
    g.add_actor(coin2)

    # Move right into coin
    res = rules.apply_action(g, "player", RIGHT)
    assert res.success
    assert res.reward == 1.0
    assert g.get_actor("c1") is None
    assert player.position == Position(2, 1)

    # Test wall collision
    g.set_tile(Position(2, 0), "wall")
    res_wall = rules.apply_action(g, "player", UP)
    assert not res_wall.success


def test_box_pushing_and_docking():
    g = Grid(6, 6)
    rules = RuleEngine()
    player = Actor("player", "player", Position(1, 2))
    box = Actor("b1", "box", Position(2, 2), solid=True, properties={"pushable": True})
    dock = Actor("d1", "dock", Position(3, 2), solid=False)
    g.add_actor(player)
    g.add_actor(box)
    g.add_actor(dock)

    # Push box right into dock
    res = rules.apply_action(g, "player", RIGHT)
    assert res.success
    assert res.won  # Reached dock, win!
    assert box.position == Position(3, 2)
    assert player.position == Position(2, 2)


def test_keys_and_locked_doors():
    g = Grid(6, 6)
    rules = RuleEngine()
    player = Actor("player", "player", Position(1, 1), properties={"has_key": False})
    key = Actor("k1", "key", Position(2, 1), solid=False)
    door = Actor("dr1", "door", Position(3, 1), solid=True)
    g.add_actor(player)
    g.add_actor(key)
    g.add_actor(door)

    # Move into key
    res_k = rules.apply_action(g, "player", RIGHT)
    assert res_k.success
    assert player.properties["has_key"] is True
    assert g.get_actor("k1") is None

    # Move into door with key
    res_d = rules.apply_action(g, "player", RIGHT)
    assert res_d.success
    assert g.get_actor("dr1") is None  # Door unlocked!
    assert player.position == Position(3, 1)




def test_online_game_mechanics_analysis():
    from projects.game_builder.online_games import analyze_mechanics_from_text

    pac_text = "Pac-Man is a 1980 maze video game where the player navigates a maze eating dots while avoiding ghosts."
    info = analyze_mechanics_from_text("Pac-Man", pac_text)
    assert info.title == "Pac-Man"
    assert info.year == "1980"
    assert info.has_maze
    assert info.has_collectibles
    assert info.has_hazards
    assert info.archetype == "collector"

    soko_text = "Sokoban is a 1982 transport puzzle game in which the player pushes boxes or crates to docks."
    soko_info = analyze_mechanics_from_text("Sokoban", soko_text)
    assert soko_info.has_pushables
    assert soko_info.archetype == "sokoban"



