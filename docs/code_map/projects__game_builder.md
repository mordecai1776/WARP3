# `projects/game_builder`

34 files of code (7,935 lines), 7 test files (639 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/game_builder/assets.py` (48 lines)

Sprites, tiles, visual descriptions, and entity attributes.


### `projects/game_builder/cards.py` (137 lines)

A game card: one game the warp has found and means to code — its name, what it is, and, when a copy of it was found, the copy itself. Cards come from copies dropped into projects/game_builder/found/, from the classics the builder already knows, and from searching a name online.

- **Used by:** projects/game_builder/commission.py, warp2/work/side/games.py, warp2/run.py (`game find`).
- **Uses:** projects/game_builder/online_games.py (the known classics and the online search), stdlib dataclasses, json, re, pathlib.
- **User intention:** "The game maker program should code up games it finds a copy of or a description of."

### `projects/game_builder/commission.py` (78 lines)

Turns a game card into build work: an area of the game_builder project whose artifact is projects/game_builder/games/<slug>.py and whose intention is the game, its copy when there is one, and the interface. From there the loop's own build lane writes it — in parts, through the gate, proven by its test — like any other piece of code.

- **Used by:** warp2/work/side/games.py (every card becomes build work).
- **Uses:** projects/game_builder/{cards,interface}.py; the Projects board it is handed (warp2/store/projects.py `add_area`).
- **User intention:** "we need to make it actually able to code games." Chosen: as project work, through the normal build and gate path. Andrew, 2026-11-08 20:44: "try to make those games either as good as it is seen or better." A copy's spec (game_spec.py) goes into the intention too, so the builder is told every thing, move and rule the found copy has; a card that gains a spec is commissioned again, the same as one that gains a copy (BUILD_LOG 1466).

### `projects/game_builder/fetch_copy.py` (237 lines)

FILES OF THE GAMES IT WANTS TO MAKE. For a game on a card that has no copy yet, an open copy of that game is looked for on GitHub: public repositories that name the game, written in Python, with a licence that lets it be used (MIT, BSD, Apache, GPL and the like - "no licence" is never taken). From the first such repository, the Python file that is most the game (it names the game, then the longest) is put in projects/game_builder/found/<game>.py, where the card shelf turns it into a card made from a copy, and the game is coded again from it. Beside it, found/sources/<game>.json keeps where it came from: the repository, its licence, its author, the file's address and when it was fetched. A game tried and not found is noted too, so it is not asked for every turn; it is asked again once every other card has had its turn.

- **Used by:** warp2/work/side/games.py (GamesStep._commission, one card a turn), projects/game_builder/tests/test_a_copy_is_fetched_with_its_licence.py.
- **Uses:** projects/game_builder/cards.py (CardShelf, GameCard, slug_of, COPY_SUFFIXES), warp2/record/kept_file.py (the source notes); stdlib json, re, time, urllib.
- **User intention:** games "should be able to look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better." (BUILD_LOG 1463; plan design/plans/GAMES_CODE_PRACTICE.md, piece 3.)

### `projects/game_builder/found/asteroids.py` (384 lines)

_(no description in its header)_


### `projects/game_builder/found/boulder_dash.py` (504 lines)

_(no description in its header)_


### `projects/game_builder/found/castle_adventure.py` (719 lines)

_(no description in its header)_


### `projects/game_builder/found/dig_dug.py` (581 lines)

_(no description in its header)_


### `projects/game_builder/found/frogger.py` (124 lines)

_(no description in its header)_


### `projects/game_builder/found/galaga.py` (11 lines)

_(no description in its header)_


### `projects/game_builder/found/lode_runner.py` (495 lines)

_(no description in its header)_


### `projects/game_builder/found/minesweeper.py` (256 lines)

_(no description in its header)_


### `projects/game_builder/found/pac_man.py` (574 lines)

_(no description in its header)_


### `projects/game_builder/found/pacman.py` (34 lines)

an open copy of the game, fetched from https://github.com/BaggerFast/Pacman (file run.py, author BaggerFast, licence MIT); where it came from is kept in found/sources/pacman.json. The copy's own text follows unchanged.

- **Used by:** projects/game_builder/cards.py (cards_from_copies: the card made from this copy).
- **Uses:** nothing of the warp - another author's game, kept as it was found.
- **User intention:** games "should be able to look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better."

### `projects/game_builder/found/pong.py` (189 lines)

an open copy of the game, fetched from https://github.com/QPong/QPong (file main.py, author QPong, licence Apache-2.0); where it came from is kept in found/sources/pong.json. The copy's own text follows unchanged.

- **Used by:** projects/game_builder/cards.py (cards_from_copies: the card made from this copy).
- **Uses:** nothing of the warp - another author's game, kept as it was found.
- **User intention:** games "should be able to look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better." Copyright 2022 the original author or authors. Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except in compliance with the License.

### `projects/game_builder/found/q_bert.py` (84 lines)

_(no description in its header)_


### `projects/game_builder/found/rogue.py` (111 lines)

_(no description in its header)_


### `projects/game_builder/found/snake.py` (197 lines)

_(no description in its header)_


### `projects/game_builder/found/sokoban.py` (319 lines)

_(no description in its header)_


### `projects/game_builder/found/space_invaders.py` (173 lines)

an open copy of the game, fetched from https://github.com/Amegma/Galaxy-Attack (file constants.py, author Amegma, licence MIT); where it came from is kept in found/sources/space_invaders.json. The copy's own text follows unchanged.

- **Used by:** projects/game_builder/cards.py (cards_from_copies: the card made from this copy).
- **Uses:** nothing of the warp - another author's game, kept as it was found.
- **User intention:** games "should be able to look for new games that it wants to make, look for files they can find of those games, and try to make those games either as good as it is seen or better."

### `projects/game_builder/found/t.py` (239 lines)

_(no description in its header)_


### `projects/game_builder/game_choice.py` (129 lines)

WHICH GAMES IT WANTS TO MAKE NEXT. Three ways, all kept as cards so the rest of the game maker (fetch a copy, read it, code it, measure it) takes them the same as any other: new games  - a model is shown every game on the shelf and asked for other games worth making, one name a line; each name not on the shelf becomes a card, said to be asked for; novelty    - how new a game is: 1 - its largest overlap of spec words with any other game's spec (research: novelty measured by what a game is, not a model's taste - OMNI-EPIC, POET); variants   - a game that measures above the mean of all measured games is given one changed rule by a model; the variant is a new card made from the same copy plus the changed rule, coded and measured like the rest; it stands beside its parent, and the measures say which was better.

- **Used by:** warp2/work/side/games.py (new games asked for once every card has had its look for a copy; one variant of a game that measures above the rest a turn), projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
- **Uses:** projects/game_builder/cards.py (CardShelf, GameCard, slug_of), projects/game_builder/game_spec.py (PARTS); stdlib re.
- **User intention:** "It should be able to look for new games that it wants to make ... and try to make those games either as good as it is seen or better" (BUILD_LOG 1466; plan piece 6).

### `projects/game_builder/game_measure.py` (197 lines)

A MADE GAME, MEASURED BY PLAYING IT. Two players play it by turns until the turn's time is used: one moves at random, one looks one move ahead (it tries every move on a copy of the game and takes the one that scores most). What is measured comes from what happened, never from the game's say-so alone (research: the evaluator keeps its own record - design/ research/GAMES_CODE_PRACTICE_SURVEY_2026-11-08.md, section 2): runs     - the share of games played to their end, or to the probe length, without an error; actions  - the share of the found copy's moves (its spec) that the made game offers; things   - the share of the found copy's things whose words are in the made game's code; skill    - room for skill: how far the looking-ahead player beats the random one, (ahead - random) / (|ahead| + |random|), as 0..1; variety  - the share of the frames seen that were new, so play changes.

- **Used by:** warp2/work/side/games.py (one made game measured a turn, when its file changed), projects/game_builder/game_choice.py (a variant is kept when it measures as well as what it came from), projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
- **Uses:** projects/game_builder/interface.py (PROBE_MOVES - how long a probe game runs, the length the checks already use), projects/game_builder/game_spec.py (PARTS); stdlib copy, random, re, time.
- **User intention:** "try to make those games either as good as it is seen or better" (BUILD_LOG 1466; plan piece 5).

### `projects/game_builder/game_spec.py` (189 lines)

A FOUND GAME, READ INTO WHAT IT IS. A copy of a game (found/<game>.py) is read into a short spec: its things, its actions, its rules, how it is won, how it is lost, and what scores. Two readings, joined: the code itself (the keys it reads become actions; its classes become things; its lines about hits, eating, lives, score, winning and game over become rules) and, when a model is there to ask, the model's reading of the same code as JSON. What the model adds is joined to what the code shows; a model answer that is not JSON is said, and the code's own reading stands. The spec is kept in state/games/specs/<game>.json; it is what the game is coded from, measured against, and changed by.

- **Used by:** warp2/work/side/games.py (one copy read a turn), projects/game_builder/commission.py (the spec goes into the build work), projects/game_builder/game_measure.py and game_choice.py (what a made game is measured and varied by), projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
- **Uses:** warp2/record/kept_file.py; stdlib json, re, pathlib.
- **User intention:** "try to make those games either as good as it is seen or better" (BUILD_LOG 1466; plan piece 4).

### `projects/game_builder/games/catch.py` (83 lines)

Arcade catch game: move paddle left or right to catch falling items.

- **Used by:** projects/game_builder/library.py, projects/game_player/coded_arena.py.
- **Uses:** random.
- **User intention:** "the player should learn to play them."

### `projects/game_builder/games/maze.py` (88 lines)

Arcade maze game: navigate through a 7x7 labyrinth to reach the goal.

- **Used by:** projects/game_builder/library.py, projects/game_player/coded_arena.py.
- **Uses:** random.
- **User intention:** "the player should learn to play them."

### `projects/game_builder/games/snake.py` (134 lines)

Classic Snake arcade game implemented for the WARP3 game interface. A snake navigates an enclosed grid eating food dots while avoiding walls and self-collision.

- **Used by:** projects.game_player.coded_arena, warp2.work.side.games.
- **Uses:** stdlib random.
- **User intention:** "The game maker program should code up games it finds a copy of or a description of and the player should learn to play them."

### `projects/game_builder/generator.py` (134 lines)

Procedural and learned generator composing game levels and rules into playable specifications.

- **Used by:** projects/game_builder/reference_game.py projects/game_builder/tests/test_builder.py projects/game_builder/tests/test_reference_game.py
- **Uses:** random dataclasses projects/game_builder/grid.py projects/game_builder/rules.py projects/game_builder/assets.py
- **User intention:** Procedural and learned generator that composes game levels and rules into playable specifications. (from: stated)

### `projects/game_builder/grid.py` (97 lines)

Spatial 2D and grid representations for maps, boards, and actor positions.


### `projects/game_builder/interface.py` (136 lines)

The one shape every coded game has, stated once: the words a model is given when it is asked to write a game, and the check a written game must pass before any player may play it.

- **Used by:** projects/game_builder/commission.py (the shape a game is asked for in), projects/game_builder/library.py (the shape a game must have to be played).
- **Uses:** stdlib ast, random, sys.
- **User intention:** "we need to make it actually able to code games." "The game maker program should code up games it finds a copy of or a description of and the player should learn to play them."

### `projects/game_builder/library.py` (74 lines)

The games the warp has coded: every file in projects/game_builder/games/ that reads clean and passes the interface check. A game that fails is listed with why, and is never handed to a player.

- **Used by:** projects/game_player/coded_arena.py (which games can be played), projects/game_player/coded_session.py, warp2/ask/window.py.
- **Uses:** projects/game_builder/interface.py, stdlib importlib.
- **User intention:** "the player should learn to play them" — them being the games the game maker coded, and only games that can really be played.

### `projects/game_builder/online_games.py` (366 lines)

Online Game Discovery and Recreation Engine: searches online for retro/arcade games and reconstructs them.


### `projects/game_builder/reference_game.py` (678 lines)

Game Reference Library, Storage, and Correctness Verifier.


### `projects/game_builder/rules.py` (136 lines)

Define valid game states, actions, transitions, and win/loss conditions.

- **Used by:** projects/game_builder/generator.py projects/game_builder/reference_game.py projects/game_builder/tests/test_builder.py projects/game_builder/tests/test_reference_game.py
- **Uses:** dataclasses typing projects/game_builder/grid.py
- **User intention:** Define valid game states, actions, transitions, and win/loss conditions. (from: stated)

## Tests

- `projects/game_builder/tests/conftest.py` - 
- `projects/game_builder/tests/test_a_copy_is_fetched_with_its_licence.py` - A game on a card gets an open copy fetched: only a repository with an open licence is read, the file most the game is kept in found/, its source (repository, licence, author, address) is kept beside it, and the card shelf then turns it into a card made from the copy.
- `projects/game_builder/tests/test_a_found_copy_says_why_it_is_kept.py` - A game copy the warp finds is kept with a header in Andrew's form - where it came from, its licence, why it is kept - and the copy's own text after it, unchanged.
- `projects/game_builder/tests/test_builder.py` - 
- `projects/game_builder/tests/test_coded_games.py` - A game found as a copy or a description becomes a card and then build work with the interface in its intention; a coded game is played only when it reads clean and passes the interface check.
- `projects/game_builder/tests/test_games_are_read_measured_and_chosen.py` - A found copy is read into its spec (by its code, and by a model when one answers in JSON); the spec goes into the build work and a card that gains one is commissioned again; a made game is measured by playing it; new games and variants are chosen from what is on the shelf and measured.
- `projects/game_builder/tests/test_reference_game.py` - 
