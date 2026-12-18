# Project: game_builder

**Path:** projects/game_builder/_project.md

- **What it is for:** A system to create game rules, maps, and objects from learned patterns and user prompts.
- **State:** open
- **Areas:** 26 (5 files present, 19%)
- File presence does not establish passing tests, integration, or project acceptance.

| Area | What it is for | Artifact | File present |
|---|---|---|---|
| assets | Sprites, tiles, visual descriptions, and entity attributes. | `projects/game_builder/assets.py` | yes |
| game #decide:_gate_accepts:_accept | Code the game #decide:_gate_accepts:_accept so a player can play it and learn it.
What it is: #decide:_gate_accepts:_accept: a game the game maker asked to make.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/decide_gate_accepts_accept.py` | no |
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
| game [[kind_finding] right] | Code the game [[kind_finding] right] so a player can play it and learn it.
What it is: [[kind_finding] right]: a game the game maker asked to make.

Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/kind_finding_right.py` | no |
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
| game galaga | Code the game galaga so a player can play it and learn it.
What it is: A 1981 fixed shooter arcade game where the player controls a starfighter dodging incoming alien tractor beams and formations.
What the found copy of galaga does (keep all of it):
A copy of the game was found (C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\game_builder\found\galaga.py). Keep its rules; rewrite it to the shape below:
#!/usr/bin/env python3

import sys
import pygame
from source import main

if __name__ == '__main__':
    main.main()
    pygame.quit()
    sys.exit()


Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/galaga.py` | no |
| game lode runner | Code the game lode runner so a player can play it and learn it.
What it is: A 1983 puzzle-platformer video game where the player collects gold chests while avoiding enemy guards and climbing ladders.
What the found copy of lode runner does (keep all of it) | `projects/game_builder/games/lode_runner.py` | no |
| game minesweeper | Code the game minesweeper so a player can play it and learn it.
What it is: A classic logic puzzle video game where the player clears a grid containing hidden mines or bombs without detonating any.
What the found copy of minesweeper does (keep all of it):
 | `projects/game_builder/games/minesweeper.py` | no |
| game pac man | Code the game pac man so a player can play it and learn it.
What it is: A classic 1980 arcade maze game where the player maneuvers through a maze, eating pellets while avoiding colored ghosts.
What the found copy of pac man does (keep all of it):
- rules:  | `projects/game_builder/games/pac_man.py` | no |
| game pacman | Code the game pacman so a player can play it and learn it.
What it is: Pacman: a game the game maker asked to make.
What the found copy of pacman does (keep all of it):
- things: pygame; font; mixer; transform; Game; misc; load_image
- actions: pg_setup(); display.init(); display.set_icon(icon); display.set_caption('PACMAN'); game = Game(); game.main_loop()
- rules: pygame setup; initialize fonts and mixer; set window icon and caption; create game instance; start game loop
- win: game ends when player wins
- lose: game ends when player loses
A copy of the game was found (C:\Users\morde\OneDrive\Desktop\APEX\WARP3\projects\game_builder\found\pacman.py). Keep its rules; rewrite it to the shape below:
# WARP3/projects/game_builder/found/pacman.py
#
#  Pathway   : WARP3/projects/game_builder/found/pacman.py
#  Used by   : projects/game_builder/cards.py (cards_from_copies: the card made from this copy).
#  Uses      : nothing of the warp - another author's game, kept as it was found.
#  Description: an open copy of the game, fetched from https://github.com/BaggerFast/Pacman (file run.py, author BaggerFast, licence MIT); where it came from is kept in found/sources/pacman.json. The copy's own text follows unchanged.
#  User intention (Andrew, 2026-11-08 20:44): games "should be able to look for new games that it wants
#    to make, look for files they can find of those games, and try to make those games either as good as
#    it is seen or better."
#
from pygame import display, font, mixer, transform

from pacman import Game
from pacman.misc import load_image


def pg_setup():
    icon = transform.scale(load_image("ico"), (256, 256))
    font.init()
    mixer.init()
    display.init()
    display.set_icon(icon)
    display.set_caption("PACMAN")


def main():
    pg_setup()
    game = Game()
    game.main_loop()


if __name__ == "__main__":
    main()


Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/pacman.py` | no |
| game pong | Code the game pong so a player can play it and learn it.
What it is: Pong: a game the game maker asked to make.
What the found copy of pong does (keep all of it):
- things: pygame; ball; paddle; level; input; screen; clock
- actions: update; draw; handle_i | `projects/game_builder/games/pong.py` | no |
| game q bert | Code the game q bert so a player can play it and learn it.
What it is: A 1982 arcade action game where Q*bert hops around isometric pyramids changing cube colors while dodging coiled snakes and hazards.
What the found copy of q bert does (keep all of it):
- things: field
- rules: deathly = False
A copy of the game was found (C:\Users\morde\OneDrive\Desktop\APEX\WARP2\projects\game_builder\found\q_bert.py). Keep its rules; rewrite it to the shape below:
import pygame
import math
from settings import *

pygame.init()
running = True
clock = pygame.time.Clock()

segments = []


def mapSegment(edge_size, segment_object):
    x = segment_object.pos_x
    y = segment_object.pos_y
    a = edge_size
    pygame.draw.polygon(
        surface,
        segment_object.color1,
        [
            (x, y),
            (x + math.sqrt(3) / 2 * a, y + a / 2),
            (x, y + a),
            (x - math.sqrt(3) / 2 * a, y + a / 2),
        ],
    )
    pygame.draw.polygon(
        surface,
        segment_object.color2,
        [
            (x, y + a),
            (x + math.sqrt(3) / 2 * a, y + a / 2),
            (x + math.sqrt(3) / 2 * a, y + a * 1.5),
            (x, y + 2 * a),
        ],
    )
    pygame.draw.polygon(
        surface,
        segment_object.color3,
        [
            (x, y + a),
            (x - math.sqrt(3) / 2 * a, y + a / 2),
            (x - math.sqrt(3) / 2 * a, y + a * 1.5),
            (x, y + 2 * a),
        ],
    )


class Field:
    visited = False
    deathly = False
    pos_x = 0
    pos_y = 0
    color1 = "red"
    color2 = "blue"
    color3 = "green"


temp = 0
for y in range(map_size):
    for x in range(y):
        segments.append(Field())
        segments[temp].pos_x = (
            surface_x / 2
            - (y - 1) * edge_size * math.sqrt(3) / 2
            + x * edge_size * math.sqrt(3)
        )
        segments[temp].pos_y = (y - 1) * 3 / 2 * edge_size + 2 * edge_size
        temp = temp + 1

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Map Generation
    for x in range(len(segments)):
        mapSegment(edge_size, segments[x])

    screen.blit(pygame.transform.scale(surface, (resolution_x, resolution_y)), (0, 0))
    pygame.display.flip()
    clock.tick(60)

pygame.quit()


Write the game as one Python file that defines `class Game`:
- Game(seed: int = 0) starts a new game; the same seed always plays out the same way.
- actions() -> list[str] gives the moves allowed right now (for example "up", "down", "left", "right", "fire", "wait"); it is empty only when the game is over.
- step(action: str) -> None makes one move; the game moves on one tick.
- observe() -> str is what the player sees now, as text (a grid of characters is best).
- done() -> bool says whether the game is over.
- won() -> bool says whether the player won; it is only ever True once done() is True.
- score() -> float is the score so far.
Use only the Python standard library. No input(), printing, files, network, sleeping or threads. | `projects/game_builder/games/q_bert.py` | no |
| game rogue | Code the game rogue so a player can play it and learn it.
What it is: A 1980 dungeon crawling video game where the player navigates multi-room dungeons, unlocks doors, and seeks the Amulet of Yendor.
What the found copy of rogue does (keep all of it):
- th | `projects/game_builder/games/rogue.py` | no |
| game snake | Code the game snake so a player can play it and learn it.
What it is: A classic arcade genre where a growing snake navigates a bordered area, eating food dots while avoiding collisions with walls.
What the found copy of snake does (keep all of it):
- thing | `projects/game_builder/games/snake.py` | yes |
| game sokoban | Code the game sokoban so a player can play it and learn it.
What it is: A 1982 transport puzzle game in which the player pushes boxes or crates around in a warehouse, trying to get them to storage locations.
What the found copy of sokoban does (keep all of | `projects/game_builder/games/sokoban.py` | no |
| game space invaders | Code the game space invaders so a player can play it and learn it.
What it is: space invaders: a game the game maker asked to make.
What the found copy of space invaders does (keep all of it):
- things: path; font; image; sound; player space ship; enemy sp | `projects/game_builder/games/space_invaders.py` | no |
| game t | Code the game t so a player can play it and learn it.
What it is: T: a game the game maker asked to make.
What the found copy of t does (keep all of it):
- things: sift map tracker app
- rules: self.clahe = cv2.createCLAHE(clipLimit=config.SIFT_CLAHE_LIMIT | `projects/game_builder/games/t.py` | no |
| generator | Procedural and learned generator that composes game levels and rules into playable specifications. | `projects/game_builder/generator.py` | yes |
| grid | Spatial 2D/grid representations of boards, maps, and actor positions. | `projects/game_builder/grid.py` | yes |
| rules | Define valid game states, actions, transitions, and win/loss conditions. | `projects/game_builder/rules.py` | yes |

This card is written from the store every time it changes, so it cannot say something the store does not.
