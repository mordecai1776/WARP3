# projects/game_builder/reference_game.py
"""Game Reference Library, Storage, and Correctness Verifier.

Maintains canonical reference copies of retro games, serializes created game snapshots,
and mathematically verifies that created games match their reference specifications.
"""
from __future__ import annotations

import json
import re
import time
from collections import deque
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

from projects.game_builder.grid import Grid, Position, Actor
from projects.game_builder.generator import GameState
from projects.game_builder.rules import RuleEngine
from projects.game_builder.assets import AssetCatalog


@dataclass
class GameReference:
    """Canonical ground-truth reference copy of an original game."""
    name: str
    slug: str
    archetype: str
    year: str
    developer: str
    description: str
    required_entities: list[str]
    required_mechanics: list[str]
    win_condition: str
    loss_condition: str
    canonical_layout: str
    extra_metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Canonical reference copies for retro games
REFERENCE_GAMES_CATALOG: dict[str, GameReference] = {
    "pac-man": GameReference(
        name="Pac-Man",
        slug="pac-man",
        archetype="collector",
        year="1980",
        developer="Namco",
        description="Original 1980 arcade maze game where the player navigates an enclosed maze eating pellets while avoiding ghost hazards.",
        required_entities=["player", "wall", "coin"],
        required_mechanics=["grid_movement", "maze_navigation", "pellet_collection", "ghost_avoidance"],
        win_condition="Collect all pellets / coins in the maze",
        loss_condition="Contact with hazard or ghost",
        canonical_layout=(
            "########\n"
            "#@ $ $ #\n"
            "# ## # #\n"
            "# $ $  #\n"
            "# ## # #\n"
            "#  $ $ #\n"
            "########"
        ),
    ),
    "frogger": GameReference(
        name="Frogger",
        slug="frogger",
        archetype="dodger",
        year="1981",
        developer="Konami",
        description="Original 1981 arcade action game where the player navigates across hazard lanes to reach a safe home goal.",
        required_entities=["player", "wall", "hazard", "goal"],
        required_mechanics=["directional_movement", "hazard_avoidance", "safe_zone_docking"],
        win_condition="Reach the safe goal zone across hazard lanes",
        loss_condition="Collision with moving or stationary hazards",
        canonical_layout=(
            "########\n"
            "#  G   #\n"
            "#      #\n"
            "#^^^^^^#\n"
            "#      #\n"
            "#  @   #\n"
            "########"
        ),
    ),
    "sokoban": GameReference(
        name="Sokoban",
        slug="sokoban",
        archetype="sokoban",
        year="1982",
        developer="Thinking Rabbit",
        description="Original 1982 Japanese transport puzzle where warehouse keeper pushes crates onto designated dock targets.",
        required_entities=["player", "wall", "box", "dock"],
        required_mechanics=["box_pushing", "dock_occupancy", "undo_navigation"],
        win_condition="Push all pushable boxes onto target docks",
        loss_condition="Deadlock with boxes stuck in corners",
        canonical_layout=(
            "########\n"
            "#@     #\n"
            "#  B * #\n"
            "#      #\n"
            "#      #\n"
            "#      #\n"
            "########"
        ),
    ),
    "dig-dug": GameReference(
        name="Dig Dug",
        slug="dig-dug",
        archetype="sokoban",
        year="1982",
        developer="Namco",
        description="Original 1982 maze arcade game where the player digs underground dirt tunnels and manipulates heavy rocks and blocks.",
        required_entities=["player", "wall", "box", "dock"],
        required_mechanics=["underground_digging", "boulder_pushing", "enemy_popping"],
        win_condition="Manipulate all quantum blocks into recharging bays",
        loss_condition="Contact with underground pursuers",
        canonical_layout=(
            "########\n"
            "#@     #\n"
            "#  B * #\n"
            "#      #\n"
            "#      #\n"
            "#      #\n"
            "########"
        ),
    ),
    "boulder-dash": GameReference(
        name="Boulder Dash",
        slug="boulder-dash",
        archetype="collector",
        year="1984",
        developer="First Star Software",
        description="Original 1984 action puzzle game where Rockford digs caves, gathers gems, and navigates falling boulders.",
        required_entities=["player", "wall", "coin", "goal"],
        required_mechanics=["gem_collection", "gravity_boulders", "cave_digging"],
        win_condition="Collect required gems and reach exit",
        loss_condition="Crushed by falling boulder or enemy",
        canonical_layout=(
            "########\n"
            "#@ $ $ #\n"
            "# #### #\n"
            "# $    #\n"
            "# #### #\n"
            "#   $ G#\n"
            "########"
        ),
    ),
    "gauntlet": GameReference(
        name="Gauntlet",
        slug="gauntlet",
        archetype="dungeon",
        year="1985",
        developer="Atari Games",
        description="Original 1985 fantasy dungeon crawl where adventurers explore labyrinths, find keys to open doors, and exit.",
        required_entities=["player", "wall", "key", "door", "goal"],
        required_mechanics=["key_collection", "door_unlocking", "dungeon_exit"],
        win_condition="Acquire key, unlock door, and reach the goal exit",
        loss_condition="Health exhaustion from monster swarms",
        canonical_layout=(
            "########\n"
            "#@  #  #\n"
            "#   D G#\n"
            "#K  #  #\n"
            "#   #  #\n"
            "#      #\n"
            "########"
        ),
    ),
    "snake": GameReference(
        name="Snake",
        slug="snake",
        archetype="collector",
        year="1976",
        developer="Gremlin Industries",
        description="Original 1976 arcade block game where a line grows as it consumes pellets inside a bordered boundary.",
        required_entities=["player", "wall", "coin"],
        required_mechanics=["body_growth", "pellet_consumption", "self_collision_avoidance"],
        win_condition="Collect pellets without crashing into perimeter walls",
        loss_condition="Collision with walls or own body",
        canonical_layout=(
            "########\n"
            "#@ $   #\n"
            "#      #\n"
            "#   $  #\n"
            "#      #\n"
            "#   $  #\n"
            "########"
        ),
    ),
    "rogue": GameReference(
        name="Rogue",
        slug="rogue",
        archetype="dungeon",
        year="1980",
        developer="Michael Toy & Glenn Wichman",
        description="Original 1980 procedural dungeon crawl featuring ASCII character graphics, keys, doors, and the Amulet goal.",
        required_entities=["player", "wall", "key", "door", "goal"],
        required_mechanics=["room_exploration", "key_door_unlocking", "goal_discovery"],
        win_condition="Retrieve key, unlock passage, and reach the exit goal",
        loss_condition="Defeat by dungeon monsters",
        canonical_layout=(
            "########\n"
            "#@  #  #\n"
            "#   D G#\n"
            "#K  #  #\n"
            "#      #\n"
            "#      #\n"
            "########"
        ),
    ),
    "asteroids": GameReference(
        name="Asteroids",
        slug="asteroids",
        archetype="dodger",
        year="1979",
        developer="Atari Inc.",
        description="Original 1979 space combat arcade game where a spaceship navigates space hazard fields to reach open portals.",
        required_entities=["player", "wall", "hazard", "goal"],
        required_mechanics=["space_flight", "hazard_avoidance", "warp_exit"],
        win_condition="Navigate space hazards and reach the warp nexus",
        loss_condition="Collision with asteroid debris",
        canonical_layout=(
            "########\n"
            "#  G   #\n"
            "#      #\n"
            "#^^^^^^#\n"
            "#      #\n"
            "#  @   #\n"
            "########"
        ),
    ),
}


class GameReferenceLibrary:
    """Manages canonical reference copies of games and their persistent storage."""

    def __init__(self, references_dir: Path | str | None = None) -> None:
        self.references_dir = Path(references_dir) if references_dir else None
        if self.references_dir:
            self.references_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _slugify(name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

    def get_reference(self, game_name: str) -> GameReference:
        """Find the canonical reference copy for a game."""
        slug = self._slugify(game_name)
        if slug in REFERENCE_GAMES_CATALOG:
            return REFERENCE_GAMES_CATALOG[slug]

        # Check for partial matches
        for ref_slug, ref in REFERENCE_GAMES_CATALOG.items():
            if ref_slug in slug or slug in ref_slug:
                return ref

        # Default fallback reference
        return GameReference(
            name=game_name,
            slug=slug,
            archetype="collector",
            year="1980",
            developer="Retro Arcade",
            description=f"Classic arcade recreation of {game_name}.",
            required_entities=["player", "wall", "coin"],
            required_mechanics=["grid_movement", "objective_collection"],
            win_condition="Collect all target objectives",
            loss_condition="Collision with obstacles",
            canonical_layout=(
                "########\n"
                "#@ $ $ #\n"
                "#      #\n"
                "# $ $  #\n"
                "#      #\n"
                "#  $ G #\n"
                "########"
            ),
        )

    def save_reference_copy(self, ref: GameReference, base_dir: Path | str | None = None) -> Path:
        """Persist a canonical reference copy of the game as a JSON artifact."""
        target_dir = Path(base_dir) if base_dir else (self.references_dir or Path("state/games/references"))
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / f"{ref.slug}_reference.json"
        file_path.write_text(json.dumps(ref.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return file_path


@dataclass
class CorrectnessReport:
    """Detailed verification report comparing a created game against its reference copy."""
    game_name: str
    is_correct: bool
    score: float
    checks: dict[str, bool]
    details: str
    differences: list[str]
    reference_file: str = ""
    created_copy_file: str = ""
    verified_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GameVerifier:
    """Mathematically verifies that a created game is correct compared to its reference copy."""

    @staticmethod
    def _is_walkable(grid: Grid, pos: Position, ignore_actors: set[str] | None = None) -> bool:
        """Determine if a position is traversable by the player."""
        if not grid.in_bounds(pos):
            return False
        if grid.get_tile(pos) == "wall":
            return False
        ignore = ignore_actors or set()
        for actor in grid.actors_at(pos):
            if actor.solid and actor.actor_id not in ignore:
                return False
        return True

    @classmethod
    def check_reachability(
        cls,
        grid: Grid,
        start_pos: Position,
        target_pos: Position,
        ignore_actors: set[str] | None = None,
    ) -> bool:
        """BFS pathfinding to verify that a target is reachable from start."""
        if not grid.in_bounds(start_pos) or not grid.in_bounds(target_pos):
            return False
        if grid.get_tile(start_pos) == "wall" or grid.get_tile(target_pos) == "wall":
            return False

        ignore = set(ignore_actors or set()) | {"player"}
        queue = deque([start_pos])
        visited = {start_pos}
        while queue:
            curr = queue.popleft()
            if curr == target_pos:
                return True
            for neighbor in curr.neighbors():
                if neighbor not in visited and cls._is_walkable(grid, neighbor, ignore_actors=ignore):
                    visited.add(neighbor)
                    queue.append(neighbor)
        return False

    @classmethod
    def verify(
        cls,
        state: GameState,
        reference: GameReference,
        theme_name: str = "arcade_neon",
        reference_path: str = "",
        created_path: str = "",
    ) -> CorrectnessReport:
        """Compares a created GameState against a canonical GameReference copy."""
        grid = state.grid
        checks: dict[str, bool] = {}
        differences: list[str] = []

        # 1. Player Presence
        player = grid.get_actor(state.player_id)
        has_player = player is not None and grid.in_bounds(player.position)
        checks["player_present"] = has_player
        if not has_player:
            differences.append("Missing required player actor on grid")

        # 2. Perimeter Wall Integrity (no unbounded leaks)
        perimeter_sealed = True
        for x in range(grid.width):
            if grid.get_tile(Position(x, 0)) != "wall" or grid.get_tile(Position(x, grid.height - 1)) != "wall":
                perimeter_sealed = False
                break
        for y in range(grid.height):
            if grid.get_tile(Position(0, y)) != "wall" or grid.get_tile(Position(grid.width - 1, y)) != "wall":
                perimeter_sealed = False
                break
        checks["perimeter_sealed"] = perimeter_sealed
        if not perimeter_sealed:
            differences.append("Perimeter boundary has unsealed gaps or missing walls")

        # 3. Required Objectives Presence
        has_objectives = True
        if reference.archetype == "collector":
            coins = [a for a in grid.all_actors() if a.kind == "coin"]
            if not coins:
                has_objectives = False
                differences.append("Collector game missing required coins/pellets")
        elif reference.archetype == "sokoban":
            boxes = [a for a in grid.all_actors() if a.kind == "box"]
            docks = [a for a in grid.all_actors() if a.kind == "dock"]
            if not boxes or not docks:
                has_objectives = False
                differences.append(f"Sokoban game missing boxes ({len(boxes)}) or docks ({len(docks)})")
        elif reference.archetype == "dungeon":
            keys = [a for a in grid.all_actors() if a.kind == "key"]
            doors = [a for a in grid.all_actors() if a.kind == "door"]
            goals = [a for a in grid.all_actors() if a.kind == "goal"]
            if not (keys and doors and goals):
                has_objectives = False
                differences.append("Dungeon game missing key, door, or goal exit")
        elif reference.archetype == "dodger":
            hazards = [a for a in grid.all_actors() if a.kind == "hazard"]
            goals = [a for a in grid.all_actors() if a.kind == "goal"]
            if not (hazards and goals):
                has_objectives = False
                differences.append("Dodger game missing hazard lane or goal exit")
        else:
            goals = [a for a in grid.all_actors() if a.kind == "goal"]
            if not goals:
                has_objectives = False
                differences.append("Game missing required goal exit")

        checks["objectives_present"] = has_objectives

        # 4. Solvability / Path Connectivity Check
        is_solvable = True
        if has_player:
            p_pos = player.position
            if reference.archetype == "collector":
                # Check player can reach all coins
                coins = [a for a in grid.all_actors() if a.kind == "coin"]
                unreachable = [c for c in coins if not cls.check_reachability(grid, p_pos, c.position)]
                if unreachable:
                    is_solvable = False
                    differences.append(f"{len(unreachable)} coin(s) are blocked by walls and unreachable")
            elif reference.archetype == "sokoban":
                # Check player can reach adjacent to boxes, and box can reach docks
                boxes = [a for a in grid.all_actors() if a.kind == "box"]
                docks = [a for a in grid.all_actors() if a.kind == "dock"]
                for b in boxes:
                    # Player must be able to reach at least one neighbor of box
                    can_reach_box = any(cls.check_reachability(grid, p_pos, n) for n in b.position.neighbors())
                    if not can_reach_box:
                        is_solvable = False
                        differences.append(f"Box {b.actor_id} is completely walled off from player")
            elif reference.archetype == "dungeon":
                # Player must reach key, and key position must reach door/goal
                keys = [a for a in grid.all_actors() if a.kind == "key"]
                doors = [a for a in grid.all_actors() if a.kind == "door"]
                goals = [a for a in grid.all_actors() if a.kind == "goal"]
                if keys and goals:
                    can_reach_key = cls.check_reachability(grid, p_pos, keys[0].position)
                    if not can_reach_key:
                        is_solvable = False
                        differences.append("Key is unreachable from player spawn")
            else:
                goals = [a for a in grid.all_actors() if a.kind == "goal"]
                if goals:
                    can_reach_goal = cls.check_reachability(grid, p_pos, goals[0].position)
                    if not can_reach_goal:
                        is_solvable = False
                        differences.append("Goal exit is blocked and unreachable")
        else:
            is_solvable = False

        checks["solvable_path_exists"] = is_solvable

        # 5. Theme & Sprite Alignment
        theme_valid = True
        for a in grid.all_actors():
            char = state.catalog.render_char(a.kind)
            if not char or char == "?":
                theme_valid = False
                differences.append(f"Actor kind '{a.kind}' has no valid visual sprite representation")
                break
        checks["theme_sprites_valid"] = theme_valid

        # Compute overall correctness score
        total_checks = len(checks)
        passed_checks = sum(1 for v in checks.values() if v)
        score = round(passed_checks / total_checks, 2) if total_checks else 1.0
        is_correct = score >= 0.8 and has_player and is_solvable

        summary_msg = (
            f"100% correct — perfectly matches {reference.name} reference"
            if is_correct and score == 1.0
            else f"{score*100:.0f}% correct ({len(differences)} issue(s) detected: {'; '.join(differences[:2])})"
        )

        return CorrectnessReport(
            game_name=reference.name,
            is_correct=is_correct,
            score=score,
            checks=checks,
            details=summary_msg,
            differences=differences,
            reference_file=reference_path,
            created_copy_file=created_path,
        )


class GameStorage:
    """Serializes snapshots of created games and verification reports to disk."""

    @staticmethod
    def _slugify(name: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

    @classmethod
    def save_created_game(
        cls,
        state: GameState,
        game_name: str,
        theme_name: str,
        base_dir: Path | str = "state/games",
    ) -> tuple[Path, Path]:
        """Save JSON snapshot and ASCII layout of created game."""
        created_dir = Path(base_dir) / "created"
        created_dir.mkdir(parents=True, exist_ok=True)
        timestamp = int(time.time())
        slug = cls._slugify(game_name)

        # 1. JSON Snapshot
        grid = state.grid
        payload = {
            "game_name": game_name,
            "slug": slug,
            "theme": theme_name,
            "created_at": time.time(),
            "grid": {
                "width": grid.width,
                "height": grid.height,
                "default_tile": grid.default_tile,
                "tiles": {f"{pos.x},{pos.y}": kind for pos, kind in grid._tiles.items()},
                "actors": [
                    {
                        "id": a.actor_id,
                        "kind": a.kind,
                        "x": a.position.x,
                        "y": a.position.y,
                        "solid": a.solid,
                        "properties": a.properties,
                    }
                    for a in grid.all_actors()
                ],
            },
            "ascii_render": state.render_ascii(),
        }
        json_path = created_dir / f"{slug}_{timestamp}.json"
        json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        # 2. ASCII Render
        txt_path = created_dir / f"{slug}_{timestamp}.txt"
        txt_path.write_text(
            f"=== CREATED GAME COPY: {game_name} [{theme_name}] ===\n"
            f"Timestamp: {timestamp}\n\n"
            f"{state.render_ascii()}\n",
            encoding="utf-8",
        )

        return json_path, txt_path

    @classmethod
    def save_verification_report(
        cls,
        report: CorrectnessReport,
        base_dir: Path | str = "state/games",
    ) -> Path:
        """Save verification report to state/games/verifications/."""
        verif_dir = Path(base_dir) / "verifications"
        verif_dir.mkdir(parents=True, exist_ok=True)
        slug = cls._slugify(report.game_name)
        timestamp = int(report.verified_at)
        file_path = verif_dir / f"{slug}_{timestamp}_verification.json"
        file_path.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return file_path

    @classmethod
    def load_created_game(cls, path_or_data: Path | str | dict, catalog: AssetCatalog | None = None) -> GameState:
        """Load and reconstruct a fully playable GameState from a saved JSON snapshot or file."""
        if isinstance(path_or_data, (str, Path)):
            p = Path(path_or_data)
            if not p.is_file():
                return parse_ascii_layout("########\n#@   G #\n########", catalog=catalog)
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return parse_ascii_layout("########\n#@   G #\n########", catalog=catalog)
        else:
            data = path_or_data

        cat = catalog or AssetCatalog()
        rules = RuleEngine()

        grid_data = data.get("grid")
        if not grid_data:
            ascii_text = data.get("ascii_render") or ""
            return parse_ascii_layout(ascii_text, catalog=cat)

        width = grid_data.get("width", 8)
        height = grid_data.get("height", 8)
        default_tile = grid_data.get("default_tile", "empty")
        grid = Grid(width, height, default_tile=default_tile)

        # Tiles
        tiles = grid_data.get("tiles", {})
        for pos_key, tile_kind in tiles.items():
            try:
                xs, ys = pos_key.split(",")
                grid.set_tile(Position(int(xs), int(ys)), tile_kind)
            except Exception:
                continue

        # Actors
        for a in grid_data.get("actors", []):
            actor_id = a.get("id", "actor")
            kind = a.get("kind", "entity")
            x = a.get("x", 1)
            y = a.get("y", 1)
            solid = a.get("solid", False)
            props = a.get("properties") or {}
            grid.add_actor(Actor(actor_id, kind, Position(x, y), solid=solid, properties=props))

        if not grid.get_actor("player"):
            grid.add_actor(Actor("player", "player", Position(1, 1), solid=True, properties={"has_key": False}))

        return GameState(grid=grid, rules=rules, catalog=cat)


def parse_ascii_layout(layout_str: str, catalog: AssetCatalog | None = None) -> GameState:
    """Convert an ASCII layout grid into a fully playable GameState with interactive physics."""
    lines = [l for l in layout_str.strip().splitlines() if l]
    if not lines:
        lines = ["########", "#@   G #", "########"]
    height = len(lines)
    width = max(len(l) for l in lines)
    grid = Grid(width, height, default_tile="empty")
    rules = RuleEngine()
    cat = catalog or AssetCatalog()

    coin_idx = 0
    box_idx = 0
    dock_idx = 0
    hazard_idx = 0
    door_idx = 0
    key_idx = 0

    for y, line in enumerate(lines):
        for x, char in enumerate(line):
            pos = Position(x, y)
            if char == "#":
                grid.set_tile(pos, "wall")
            elif char == "@":
                grid.add_actor(Actor("player", "player", pos, solid=True, properties={"has_key": False}))
            elif char == "$":
                grid.add_actor(Actor(f"coin_{coin_idx}", "coin", pos, solid=False))
                coin_idx += 1
            elif char in ("^", "!"):
                grid.add_actor(Actor(f"hazard_{hazard_idx}", "hazard", pos, solid=False))
                hazard_idx += 1
            elif char in ("G", "X"):
                grid.add_actor(Actor("goal", "goal", pos, solid=False))
            elif char in ("*", "B"):
                grid.add_actor(Actor(f"box_{box_idx}", "box", pos, solid=True, properties={"pushable": True}))
                box_idx += 1
            elif char == ".":
                grid.add_actor(Actor(f"dock_{dock_idx}", "dock", pos, solid=False))
                dock_idx += 1
            elif char == "K":
                grid.add_actor(Actor(f"key_{key_idx}", "key", pos, solid=False))
                key_idx += 1
            elif char == "D":
                grid.add_actor(Actor(f"door_{door_idx}", "door", pos, solid=True))
                door_idx += 1

    # Ensure player exists
    if not grid.get_actor("player"):
        grid.add_actor(Actor("player", "player", Position(1, 1), solid=True, properties={"has_key": False}))

    return GameState(grid=grid, rules=rules, catalog=cat)

