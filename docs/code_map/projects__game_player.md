# `projects/game_player`

11 files of code (1,463 lines), 4 test files (276 lines). Made by `bench/code_map.py` from each file's own header.

## Code

### `projects/game_player/coded_arena.py` (91 lines)

One turn of play: pick the coded game with the most left to learn for what it costs, and let the learner play it until the turn's time is up. Run as a child process by the loop, so a coded game that hangs or crashes can only take its own process with it.

- **Used by:** warp2/work/side/games.py (run as its own process, one turn at a time), warp2/ask/window.py (the game panel), warp2/run.py (`game`).
- **Uses:** projects/game_builder/library.py, projects/game_player/learner.py; stdlib argparse, json, random, time.
- **User intention:** "the player should learn to play them." "It should also train on what resources said game takes."

### `projects/game_player/coded_session.py` (113 lines)

A coded game played by a person: the keys become the game's own moves, the board is the game's own text, and "let the player move" asks the learner for its best move. The same surface the panel used before, so the panel needs no second way of drawing.

- **Used by:** warp2/ask/window.py (play a coded game by hand in the game panel).
- **Uses:** projects/game_builder/library.py, projects/game_player/learner.py.
- **User intention:** "we need to make it actually able to code games" — and see them played.

### `projects/game_player/evaluator.py` (88 lines)

Measure reward, progress, survivability, and score across game steps. Used by: Game Player Evaluation System Uses: Evaluates the performance of a game-playing policy over multiple episodes. User Intention: To measure reward, progress, survivability, and score across game steps.

- **Used by:** projects/game_player/tests/test_player.py
- **Uses:** dataclasses typing projects/game_builder/generator.py projects/game_player/observer.py projects/game_player/policy.py
- **User intention:** Measure reward, progress, survivability, and score across game steps. (from: stated)

### `projects/game_player/eye_observer.py` (133 lines)

EyeVisualObserver: Perceives game state visually from rendered screen frames.


### `projects/game_player/interactive.py` (257 lines)

Interactive Playable Game Session with Dynamic Control Legend and Real-Time Controls.


### `projects/game_player/learner.py` (217 lines)

A player that learns a coded game by playing it: what each move was worth in each thing it saw, updated after every move (Q-learning over the game's own text frames), trying what it has tried least while it is unsure. It also keeps what the game costs to play — time, processor time and memory — as part of what it knows about the game.

- **Used by:** projects/game_player/coded_arena.py, projects/game_player/coded_session.py, projects/game_player/planner.py (known_best, value).
- **Uses:** projects/game_player/planner.py (GameCopier, Lookahead — each move looked ahead for, BUILD_LOG 1118); stdlib hashlib, json, math, random, time, tracemalloc, pathlib.
- **User intention:** "the player should learn to play them." And: "It should also train on what resources said game takes."

### `projects/game_player/observer.py` (124 lines)

Read screen or grid states into structured feature representations.

- **Used by:** projects/game_player/evaluator.py projects/game_player/eye_observer.py projects/game_player/interactive.py projects/game_player/policy.py projects/game_player/replay.py projects/game_player/tests/test_player.py
- **Uses:** dataclasses projects/game_builder/grid.py projects/game_builder/generator.py
- **User intention:** Read screen or grid states into structured feature representations. (from: stated)

### `projects/game_player/planner.py` (143 lines)

The player looks ahead before it moves. Every coded game replays the same way from the same seed and moves (the interface's own rule), so a copy of the game is a true picture of what each move leads to. Each move it may make is tried in copies, played on by what the player has learned (its table) where it knows the screen and at random where it does not; what each move led to is added up, and the move whose best line went furthest is made. What the table knows is the value at the end of each line, so the more it learns, the further it sees. Measured 2026-11-02 (BUILD_LOG 1118): the table alone, keyed by whole screens, won snake 0 times in 419,041 games — snake almost never shows the same screen twice, so nothing it learned carried over. Looking ahead this way won snake 10 of 10 and catch 10 of 10.

- **Used by:** projects/game_player/learner.py (Learner.episode — the move to make), projects/game_player/tests/test_the_player_looks_ahead.py.
- **Uses:** stdlib copy, math, random, time.
- **User intention:** "lets look at logic chat and games and make sure they have proper datasets and that they are given proper leaning methods and test". (2026-09-18: "the player should learn to play them.")

### `projects/game_player/play.py` (107 lines)

Standalone CLI Terminal Runner for Interactive Playable Retro Games with Control Legend.


### `projects/game_player/policy.py` (141 lines)

Situational firing and action-value selection to choose the next move.

- **Used by:** projects/game_player/evaluator.py projects/game_player/interactive.py projects/game_player/tests/test_player.py
- **Uses:** random dataclasses typing projects/game_builder/grid.py projects/game_builder/rules.py projects/game_player/observer.py
- **User intention:** Situational firing and action-value selection to choose the next move. (from: stated)

### `projects/game_player/replay.py` (49 lines)

Store game runs, learn from winning and losing sequences, and update play strategies.


## Tests

- `projects/game_player/tests/conftest.py` - 
- `projects/game_player/tests/test_learner.py` - The player learns a coded game by playing it, keeps what the game costs to play, chooses games by what there is to learn for the cost, and can be driven by hand in the panel.
- `projects/game_player/tests/test_player.py` - 
- `projects/game_player/tests/test_the_player_looks_ahead.py` - The player looks ahead before each move (BUILD_LOG 1118): it wins snake, which the table alone never won in 419,041 games; catch and maze too; the look-ahead reaches as far as the player's own look-ahead; a game that cannot be deep-copied is made again from its seed and moves; the table still learns from every real move; one game fits the turn; and the arena plays this way.
