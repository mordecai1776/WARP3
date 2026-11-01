# projects/game_builder/tests/test_reference_game.py
from __future__ import annotations

import json
from pathlib import Path
import pytest

from projects.game_builder.grid import Grid, Position, Actor
from projects.game_builder.rules import RuleEngine
from projects.game_builder.assets import AssetCatalog
from projects.game_builder.generator import GameState
from projects.game_builder.reference_game import (
    GameReference,
    GameReferenceLibrary,
    GameVerifier,
    GameStorage,
    CorrectnessReport,
)


def test_game_reference_library_retrieval(tmp_path: Path):
    lib = GameReferenceLibrary(tmp_path)
    pacman_ref = lib.get_reference("Pac-Man")
    assert pacman_ref.name == "Pac-Man"
    assert pacman_ref.archetype == "collector"
    assert "player" in pacman_ref.required_entities
    assert "coin" in pacman_ref.required_entities

    sokoban_ref = lib.get_reference("Sokoban")
    assert sokoban_ref.archetype == "sokoban"
    assert "box" in sokoban_ref.required_entities
    assert "dock" in sokoban_ref.required_entities

    frogger_ref = lib.get_reference("Frogger")
    assert frogger_ref.archetype == "dodger"
    assert "hazard" in frogger_ref.required_entities


def test_game_reference_library_persistence(tmp_path: Path):
    lib = GameReferenceLibrary(tmp_path)
    ref = lib.get_reference("Dig Dug")
    saved_path = lib.save_reference_copy(ref, tmp_path)
    assert saved_path.is_file()

    data = json.loads(saved_path.read_text(encoding="utf-8"))
    assert data["name"] == "Dig Dug"
    assert data["slug"] == "dig-dug"
    assert "box" in data["required_entities"]












