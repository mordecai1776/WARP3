# Games, code and general practice — plan (2026-11-08)

Andrew, 2026-11-08 20:44: "games should be trying to make games and play games. It should be able to look for new
games that it wants to make, look for files they can find of those games, and try to make those games either as good
as it is seen or better. That sounds like a problem of the design not following the intentions there. As far as
practice, it was meant to practice on, well, I guess it would be general practice, but it was probably attached to
something else at the beginning. As far as code goes, it should be looking for new types of code. It should look at
the codes it has seen and try to figure out different ways to write different types of codes. It should also be
looking for examples as well, the same as games. I mean, it sounds like that those two parts just don't have enough
machinery to do what they're supposed to be doing."
Andrew, 2026-11-08 20:41 (asked): "What can we do about the rest of the training that is lacking"; 20:44: "Go ahead and
follow the fixes".

## What is there now (measured 2026-11-08)
- Games: projects/game_builder has local models code each game as one file (`class Game`, step/observe/score/done)
  from a short description; projects/game_player learns to play. The step make_and_play_game (warp2/work/side/games.py)
  has run 103 times; for weeks it has played only Snake (419,117 episodes) and commissioned nothing new. The September
  "references" were templates: "Galaga" was a grid of coins with player, wall and coin. Nothing looks for new games,
  finds real files of them, or measures a made game against the real one.
- Eye block training: the "game" domain sits at 0.50 on held-back blocks every turn (one answer for all).
- Code: learn_code reads one known algorithm's summary (Wikipedia) and builds one recipe file. Nothing looks for new
  kinds of code, nor writes code it has seen in other ways, nor gathers examples.
- Practice: practice_what_is_weakest looks only at the Eye's top level (one example, already right): "nothing to
  practise" for days. practice_centering practises pictures only.
- The judge part never learns "task" (one example a turn, wrong before and after).

## What the research says
Survey: design/research/GAMES_CODE_PRACTICE_SURVEY_2026-11-08.md. One loop serves all three (OMNI-EPIC, Voyager, POET,
MAGELLAN, FunSearch): an archive of what was made; pick next what is new and still being learned (learning progress);
make it in code; check it by running it; keep graded scores; feed failures back. Scores come from running things,
never from a model's say-so; a judge model is never the maker, and is trusted by how often it agrees with what is
measured.

## The plan, in the order it is built (each piece: research note, tests, BUILD_LOG, then the next)
1. One skills table, and general practice by learning progress. Every part writes its graded scores (0..1) to one
   table: Eye levels, block domains, the judge, each game, each code task. Practice time goes to what is moving
   (recent change in score), plus a share for what has not been tried lately; the window and that share come from the
   scores' own measured noise. Snake falls away by itself when its scores stop changing.
2. Mistakes replayed until right. A wrong answer goes back in, weighted by how often and how recently it failed;
   retrained and retested until right, up to the point where its loss stops falling; then another model is tried.
   The judge's "task" misses are the first users.
3. A fetcher that keeps where things came from. Reference games and code examples are taken only with a licence that
   allows it, and the source, licence and author are kept with each file. First sources: Gymnasium and MiniGrid
   (game rules in Python), VGDL game descriptions, Exercism problem specifications (with tests), Rosetta Code (one task
   written many ways).
4. A game's spec, then the game. A found game is read into a short spec (things, actions, rules, win, lose, score
   events); the spec is what is coded, compared and changed.
5. Measuring a made game against the real one. The same players play both; scored from what happens (events), not the
   game's own score: it runs, the rules are covered, the play looks alike, a good player beats a random one by as much
   or more, and a learner gets better at it. "Better" is the same rules with more room for skill or more kinds of play.
6. Choosing what to make next: games and code tasks proposed by a model, kept when they are new by how they play or
   run (not by the model's taste) and the learner still improves on them; cheap variants of what works.
7. Code: write, test, fix; several solutions agreeing with the tests give a graded score; examples mined from licensed
   code become new tasks with tests, kept only when they run; the same task written other ways (loop or recursion,
   plain or functional, shorter, faster), each way still passing the tests. Generated code runs in a separate process
   with time and memory limits and no network.

## Not changed
The store's one door, the Eye's growth, Andrew's action cycle, the runner's steps other than the ones named.
