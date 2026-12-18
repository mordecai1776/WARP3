# The perfections list

Andrew, 2026-11-05 23:22: "First, we need to make sure everything's following the basic principles. Clean, adaptive,
smooth, and modular. Then, we need to make a perfections list. Things that are going wrong, things I've already noted,
and things we need to test on later dates, along with the processes that you've already mentioned. Basically, we need
to do some refinement at this point, because things are actually growing."

Also his design statement, kept whole because it says what the Eye is for: "The eye itself is not learning just
fashion. It's learning every component of that fashion. So it's less like the bigger models that we're listening to,
and more like something that learns everything from base principles. That's the main reason it's set up like that.
That way you can have this super model for the smaller parts that feeds into this gigantic, faster and larger model
that allows you to get deeper introspection." And: "Small parts from larger parts only work when the small parts are
found out to the part layers they need to be done at."

This list is kept current: a line moves to "done" with its BUILD_LOG number, or to "measured" with the numbers.

## 0. What the parts are for (Andrew, 2026-11-06 02:09)

The pair: "I don't quite think you get the point of the dual network. Is to have a point of the best and worst case scenarios. From two different points of view. From a pure duality of reality." So the normal and inverse networks are the two points of view on every concept - the best and the worst case - not a positive and a tolerated negative. The bigger-than-average signal reads both because both are the concept. And (02:10): "In order to observe a landscape, you have to do a polar search. Two known points to escape from, no matter what you are dealing with or how many dimensions you start from." The pair is the two known points; a reading is where the input stands between them; that is what makes a one-node pair a measurement and not a guess, in any number of dimensions.

The concepts: "The point of having everything broken down into the concepts is to have everything spring from that, to connect the modalities and the internal structure. The modalities become the heads that you learn from, while everything feeds into the knowledge that you have." So a concept is one node whatever head showed it - a collar seen, heard of, read about is one collar. The parts search is pictures-only today because pictures are the only head that can find a part's examples yet; that is a limit of the heads, not of the concept, and the answered-not-searched line for words concepts (BUILD_LOG 1291) is a stopgap until the other heads can find evidence too. Modalities are built as heads onto the same concept layer, never as separate towers.

## 1. The four principles, as Andrew defines them

Andrew, 2026-11-06 00:06: "Smooth is nothing done in chunks. Clean is nothing left behind. Adaptive means that
situations adapt to something, not settle for a certain point of view. And modular is breaking down into its smallest
atomic parts." The knowledge graph reads the same way, file by file (state/facts/facts.jsonl, carry-2026-08-27):
Smooth - "continuous weights, no thresholds", "magnitudes, not flags", "no hard hop cutoff"; Adaptive - "the math is
the limit, not a cap", "work is derived, not a fixed backlog"; Clean - "read-only, no side effects on the store", "a
save can never land in a second home"; Modular - "each verb stands alone".

As checks on the tree:
- **Smooth - nothing done in chunks.** No batch, round, epoch, turn-slice or "N per round" where the thing itself
  could flow: a lesson that teaches until right rather than for N steps; an epoch that ends when the probe is full,
  not after 500 batches; pictures gathered as they come, not "8 per sub-concept per round"; magnitudes everywhere a
  flag or a threshold sits (fire_point, activation_point, a share "at or above").
- **Clean - nothing left behind.** No stale copy, no second home for one piece of state, no file nothing calls, no
  kept row that is stale against the reading it came from, no dump or script left where the next run will trip on it
  (the lane's scripts by id; set-aside files; late_* dumps that pile up).
- **Adaptive - the situation adapts to what is there, it does not settle for a point of view.** Nothing set once and
  held: a size measured against the Eye's own average, not a number; a part taught at the layer it reads best at, not
  the layer the whole was taught at; a search that stops where the data stops, not where a limit says; a start gate
  that sets aside what broke, not everything.
- **Modular - broken down to the smallest atomic parts.** The Eye learns the atoms of a thing (stitches, buttons,
  fabric) and reads the thing from them; every concept pair is one atom with its own parts; every processor
  (pictures, depth, words, video) breaks its thing down the same way; every file is one part with one intention.

## 2. Going wrong now (measured 2026-11-05)

| What | Measured | Where | Breaks |
|---|---|---|---|
| A concept pair learns slowly per step | line fit: 98% of its set in 300 steps, 0.7 s; the pair: 59% in 300 steps, 70 s (why9) | pairs/pop_net.py, pop_pair.py | Smooth (the step is a chunk of machinery) |
| Growth is greedy and uneven | after 27 epochs some class pairs at 25-46 nodes, 80k-145k weights; others 3-4 nodes; which ones changes run to run (why11) | pairs/pop_net.py _grow_where_it_helps, the controller | Adaptive (grows on a schedule of epochs, not on need) |
| The Eye costs far more than the minimum | 11x the small network's weights, 40-220x its seconds (meas4) | rate check | Modular (the whole is learned as one lump, not from its atoms) |
| Picture search is slow | 7-15 min per part; profiled: search 16 s, the readers judging 8 pictures 885 s - three vision-model asks per picture, ~110 s each (prof_1106_0055) | projects/centering_image/readers.py test_searched_image | Smooth (three lumps of model time per picture; one magnitude would do) |
| Lesson steps run over their time | learn_depth, learn_true_image, practice late most turns (state/diagnostics/late_*) | warp2/work/side/*_lessons.py | Smooth (chunks bigger than the turn) |
| The start-gate triage strips too much | one stale file -> 117 files set aside across every author, a new file removed while another still imported it (BUILD_LOG 1267) | warp2/builders/triage.py | Adaptive (settles for "strip until it passes") |
| ~~The command lane keys scripts by id silently~~ done 2026-11-05 18:31 by the warp's builders: a reused id is refused | (BUILD_LOG 1267) | warp2/control/commands.py | Clean |
| ~~The capability step spends turns on datasets the hub cannot read~~ done (BUILD_LOG 1295) | 4 of the last 6 tries (2026-11-05) learned nothing: viewer disabled, gated, no classes on the card | warp2/work/side/capability.py _task/_datasets | Adaptive (keeps to the hub's order instead of what can be read) |
| The picture part holds caption words as classes | "close", "upper", "prominent", "slightly", "likely" are concepts (state/models/eye/parts.json) | the picture pipeline's class naming | Clean (left behind) |
| Parts for words and sound are not searched yet | a words concept is answered, not searched (BUILD_LOG below) | warp2/capability/components.py kind_of | Modular (only pictures break down) |
| Two tests fail from before today | test_the_eye_learns_to_say_answers_word_by_word; test_tensegrity_and_warp_eye times out past 25 min | projects/behemoth_eye/eye/tests | Clean (left behind) |
| The "everything" part takes the turn after the task part | the task part's fit ran to the turn's end; everything got one step (why6) | eye/warp_eye.py EyeBook.learn | Smooth (two lumps in one turn) |
| A lone found part needs the whole's own pictures beside it | by design now, but another search per lone part | warp2/capability/components.py teach | Adaptive (one more search for a fixed shape) |

## 3. Andrew's directives, and where each stands

Done today: scale on task parts (1244); every class read (1253); epochs by the probe (1257); parts named, found,
taught, linked as a tree the read uses as company (1269, 1277); bigger-than-average signal; growth held while parts
are taught; no caps in the Eye or the guesser; prior concepts linked without a search; deeper on a re-flag; random
pairs tried as parts (1281); the lesson reads with the company (1281).

Open:
- **Every processor breaks things into parts the way the picture set does** (23:22). Depth, true-image, words/say,
  video lessons teach their part straight; none asks for the parts of what it is learning. Route each through the same
  bigger-than-average signal and component search. Words: a word's parts are its letters/sounds and the concepts it
  names; depth: edges, planes, occlusion; video: a frame's parts plus motion.
- **Small parts at the right layer** (23:22). Today a found part is taught on whole pictures of it. A stitch or a
  button is a small-look concept; it belongs at the look size where it is visible, and the whole should read it
  there. Needs: the component search to say which look size a part is taught at (measured from where it reads best,
  not set), and the tree read to bring a part's strength from its own layer.
- **Nothing hampering the intended process** (23:22). Audit list, each to be measured, not guessed: HOLD_EVERY (one
  in five examples held back - a set number); EVENTS_KEPT, HELD_BACK deques; TRIES_PER_ROUND, PICTURES_PER_SUBCONCEPT,
  SUBCONCEPTS_PER_ROUND in warp2/ask/subconcept_tries.py; FIRST_TRY in the capability step; PICTURE_SIDE in the trial;
  ASK_SECONDS in the guesser; the fire_point and activation_point settings; the probe's `each`; 500 batches per epoch
  for stream networks. Any that is a cap goes; any that is a number gets a measured source.
- **The rate check's caveat** (23:22): the Eye learns every component, not the task alone. Added to CAVEATS now
  (BUILD_LOG below); the efficiency measure should count the parts reused across tasks, not charge each task for them.
- ~~Lane ids~~ done by the warp's builders 2026-11-05 18:31.
- **Triage**: set aside one author's change, retry, stop when the gate cannot pass; never remove a file another file
  imports.
- Earlier this week, still open: why-behind probes built into the warp (design/plans/EYE_LEARNS_AT_THE_STANDARD_RATE.md
  part 3); proven scores from hub model cards into the KG; the image shelf (stand-in, synthetic pictures, depth soft
  labels); video: first lesson, UCF101, Wan 2.2 clips.

## 4. To test on later dates

- The parts tree on fashion over several days: does Coat's pair get smaller and read better once collar, sleeves,
  cuffs are in? (compare nodes, weights, unseen-right per try in state/capability/notes.jsonl)
- Does the activation layer learn to give parts a share, so parts fire for the pictures they are in? (count fires per
  part per read)
- The random-parts rule: how many kept per turn, and do kept ones stay useful a day later?
- The hold: is a held pair smaller after its parts are in than one left to grow? (A/B on two class pairs)
- The whole/everything part: one lesson with everything=False against True, same turn.
- The gate triage after its fix: a deliberately broken file from one author sets aside only that author's files.
- The Wan 2.2 and FLUX.2 shelf pieces, once built: time per picture/clip, and the Eye's score on a set they made
  against a searched set of the same size.
- The word-by-word and tensegrity tests: why each fails, with a probe each.

## 5. The processes (as run today; keep them)

1. **Find why**: rate check verdict -> one small probe at a time (run_tests.py with a tree kill; prints flushed) ->
   name the cause with numbers -> fix with a test that fails on the old code -> measure before/after -> BUILD_LOG.
2. **Deploy**: dated command ids (never reused); archive before editing; the new test on the old code first; the
   change; the new test with its neighbours, the capability tests and Andrew's design tests; on any failure, put back.
3. **Restore**: archive/set_aside_by_gate/<stamp>/<author>/<rel> holds every set-aside file; the earliest stamp's copy
   is the live one; RESTORE_TREE.bat (bat.request) puts them back, runs the gate, asks the restart.
4. **Live check**: after a build that touches the Eye's reading or lessons, one real try plus the step it feeds, with
   timings per stage, before calling it done.

- 2026-11-06 15:50 (Claude): the Eye still holds the part "parts: core_control" (five CPU-part concepts taught by mistake before entry 1291); its book pages and links are gone, the part itself is to be removed from state/models/eye once it is clear nothing reads it.

### 3b. Sweep of 2026-11-06 (Andrew 15:34: no more set numbers, caps, or fallbacks that take the wrong shape)
Done (entry 1324): kept-set cut at 500; replay room 500; suspects 64/200/10; MOST_PARTS 3; MAX_ACTIVATED_CONCEPTS; flat-count fallback.
Loop caps - done in entry 1325 except the picture head's MOST_PASSES re-run count (held by design test line 505, Andrew's call) and the four below:
- warp_eye.py sync_from_kg_blocks(limit=32); growing.py train_held(limit=1)
- work/side/depth_lessons.py MOST_LOOKS = 256; work/side/true_image_lessons.py MOST_PIXELS = 4096
- warp_eye.py 1543: pending.pt cut at 500 (done in 1324); depth_lessons before_lesson[-500:]
Set thresholds still in (points of view; each needs a measured replacement):
- warp_pictures.py: concept score > 0.25 (four places); round_no >= 3 or trials >= 10
- reactive_policy.py: 0.12 / 0.55 / 0.20 / 0.75 / 0.35; organic_scale.py: 0.12 / 0.28 / 0.35 / 0.60
- readings/edge_bend.py FEWEST_EDGES 12, EXPLAINED 0.15; readings/plumb_line.py count >= 20, SURE_DROP
- errors/unexplained.py SEEN = 20, ALIKE = 0.9, last >= 0.9 * first; picture_head/reality.py sure >= 0.75
- painter_training.py len(groups) < 10; taxonomy.py sig_val > 0.50; hierarchy/tree.py best_j > 0.5
- growth/close.py while steps < 100; warp_eye.py right_after >= 0.999
Shape fallbacks (take whatever comes, silently): 185 "isinstance(...) else" lines and 144 bare "except:" in the Eye and the side steps - to be read one by one; the ones that hide a wrong input (like the flat count) go, the ones that read two honest shapes (a tag as a dict or a name) stay.
- 2026-11-07 06:10 (Claude): children save JSON files beside the Eye whole, so a child that opened the Eye earlier wipes what a later child wrote (measured on prerequisites.json; fixed there by merging, entry 1327). To go through the same way: parts.json, used_by_master.json, state/capability/components.json, pending.pt/replay.pt (the kept sets).

## 9. Before it is taken up by others (Andrew, 2026-11-10 02:22)

"We need to actually make sure if somebody downloads it, we need to make sure what the saturation is of the market. I mean, after all, if 1,000 people download it and make their own thing, we need to know that. It is fine, we simply dissolve. But if not, and 1,000 people do it and nothing is made, we need to know that too, because somebody may be copying our work for a [commercial] style program. Either way, we need to add perfections. The situation is not built. We need to make sure everything is correct before someone actually tries to run off with their own."

The page went public that night (github.com/mordecai1776/Warp): the seed, the public side of the graph (27 chunks, 5,043,403 facts), the MIT licence.

Knowing who takes it and what comes of it:
- What GitHub tells the owner today: visitors and clones over the last 14 days (the Traffic page), and forks and stars. It does not count downloads of a file kept inside the repository.
- To do: publish each seed as a Release as well; a Release counts its downloads.
- What the system itself can know: every seed carries its family line (warp2/seed/card.py), so a warp grown from this one shows where it came from - if its maker shares it. A person who chose "build on" is tied to the maker and seen. A person who chose "start your own" has no tie, by design, and is not seen.
- Not to be done without his word: any report sent home by a warp someone else runs. It would go against the private side and zero trust, and would have to be asked for and plainly said on the page.
- The licence and copying: MIT lets anyone take it into a closed, sold program without saying so. If knowing or stopping that matters more than "free and easy", the licence is the tool, and that is his choice to revisit.

Correct before others run with it (found 2026-11-09/10, none fixed yet unless marked):
- The seed has never been started from an empty folder on a second machine. Test it; fix what stops.
- The Eye's speaker is built wrong: one word at a time. His design: the whole reply in one pass as one pattern (design/plans/PHONE_GOLEM_RESEARCH_2026-11-09.md, section 11).
- One look of the Eye reads back 762 pairs and spends a third of its time on clean-up; of 656 parts let go, 137 gave no memory back. The runner grew from 3.7 GB to 6.6 GB in one long step.
- try_eye_on_tasks held the runner for over three hours and kept every other step waiting.
- The start check holds the graphics card for its whole run.
- The seed's hardware fit would call an S21 Ultra a nexus.
- The seed's card carries the maker's share folder as a path on his own PC, which is of no use to anyone else.
- The public page: the code is only inside a zip; nothing shows what the system does; no guide to reading the graph; no guide to recreating the work with no one to ask.
- Publishing is by hand. It is to be a step of the warp's own, after the seed is grown, with the check for anything that could help someone into the machine run before every send.
- The signed notes in the published graph should be marked so line endings are never changed.
- design/plans/IMPROVEMENTS_2026-11-09.md holds the rest of that night's list (steps with no gain on record, memory, red tests).

Andrew, 02:25, on others making their own: "This was already figured out from the cultural multi-view pattern, the Americans versus Chinese situation of they might want to create their own situation. So, we already have a head start on that. So, there's a lot to be done. We need to understand how multiple entities interact together and that sort of thing. And the sharing situation, which is the biggest part of it."

So others taking the seed and going their own way is not a loss to be guarded against; it is the many points of view the webs were made for (2026-11-02: there will always be multiple points of view, and the system must adapt to them and find and promote the best). What is built toward it: the webs; families and levels (warp2/nexus); trust given by each person to each connection (plan section 10); internal and external coins; the signed public feed that is now published. What is not built: how separate families that never tied to each other find one another, compare what each has made, and share the best of it. That - the sharing between entities - is the biggest piece ahead.
