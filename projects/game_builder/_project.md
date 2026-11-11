# Project: game_builder

**Path:** projects/game_builder/_project.md

- **What it is for:** A system to create game rules, maps, and objects from learned patterns and user prompts.
- **State:** open
- **Areas:** 21 (5 files present, 24%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| assets | Sprites, tiles, visual descriptions, and entity attributes. | `projects/game_builder/assets.py` | yes |
| game Centipede | Code the game Centipede so a player can play it and learn it.
What it is: A 1981 vertically-scrolling shoot-em-up arcade game where the player defends against winding centipedes, spiders, and scorpions.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/centipede.py` | no |
| game Galaga | Code the game Galaga so a player can play it and learn it.
What it is: A 1981 fixed shooter arcade game where the player controls a starfighter dodging incoming alien tractor beams and formations.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/galaga.py` | no |
| game Gauntlet | Code the game Gauntlet so a player can play it and learn it.
What it is: A 1985 fantasy hack and slash dungeon crawl where players explore labyrinths, find keys to open locked doors, and reach dungeon exits.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/gauntlet.py` | no |
| game Lode Runner | Code the game Lode Runner so a player can play it and learn it.
What it is: A 1983 puzzle-platformer video game where the player collects gold chests while avoiding enemy guards and climbing ladders.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/lode_runner.py` | no |
| game Minesweeper | Code the game Minesweeper so a player can play it and learn it.
What it is: A classic logic puzzle video game where the player clears a grid containing hidden mines or bombs without detonating any.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/minesweeper.py` | no |
| game Pac-Man | Code the game Pac-Man so a player can play it and learn it.
What it is: A classic 1980 arcade maze game where the player maneuvers through a maze, eating pellets while avoiding colored ghosts.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/pac_man.py` | no |
| game Q*bert | Code the game Q*bert so a player can play it and learn it.
What it is: A 1982 arcade action game where Q*bert hops around isometric pyramids changing cube colors while dodging coiled snakes and hazards.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/q_bert.py` | no |
| game Rogue | Code the game Rogue so a player can play it and learn it.
What it is: A 1980 dungeon crawling video game where the player navigates multi-room dungeons, unlocks doors, and seeks the Amulet of Yendor.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/rogue.py` | no |
| game Snake | Code the game Snake so a player can play it and learn it.
What it is: A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/snake.py` | yes |
| game Snake variant 1 | Code the game Snake variant 1 so a player can play it and learn it.
What it is: A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls.
Changed rule: The

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/snake_variant_1.py` | no |
| game Sokoban | Code the game Sokoban so a player can play it and learn it.
What it is: A 1982 transport puzzle game in which the player pushes boxes or crates around in a warehouse, trying to get them to storage locations.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/sokoban.py` | no |
| game T | Code the game T so a player can play it and learn it.
What it is: T: a game the game maker asked to make.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/t.py` | no |
| game asteroids | Code the game asteroids so a player can play it and learn it.
What it is: A 1979 space combat arcade game where a spaceship navigates hazardous asteroid fields to reach safe space warp sectors.
What the found copy of asteroids does (keep all of it):
A copy | `projects/game_builder/games/asteroids.py` | no |
| game boulder dash | Code the game boulder dash so a player can play it and learn it.
What it is: A 1984 puzzle video game where Rockford must dig caves, collect gleaming gems, and manipulate heavy boulders while avoiding enemies.
What the found copy of boulder dash does (keep | `projects/game_builder/games/boulder_dash.py` | no |
| game castle adventure | Code the game castle adventure so a player can play it and learn it.
What it is: A 1984 MS-DOS adventure crawl where the player explores rooms, finds keys to unlock doors, and escapes the castle.
What the found copy of castle adventure does (keep all of it | `projects/game_builder/games/castle_adventure.py` | no |
| game dig dug | Code the game dig dug so a player can play it and learn it.
What it is: A 1982 maze arcade game where the player digs underground dirt tunnels, pops underground enemies, and drops rocks on monsters.
What the found copy of dig dug does (keep all of it):
- t | `projects/game_builder/games/dig_dug.py` | no |
| game frogger | Code the game frogger so a player can play it and learn it.
What it is: A 1981 arcade action game where the player directs frogs to safely cross a busy road and hazardous river to reach safe homes.
What the found copy of frogger does (keep all of it):
- ru | `projects/game_builder/games/frogger.py` | no |
| generator | Procedural and learned generator that composes game levels and rules into playable specifications. | `projects/game_builder/generator.py` | yes |
| grid | Spatial 2D/grid representations of boards, maps, and actor positions. | `projects/game_builder/grid.py` | yes |
| rules | Define valid game states, actions, transitions, and win/loss conditions. | `projects/game_builder/rules.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
