# The reload rule - how often builders let the warp reopen

Settled by Claude (hourly run, 2026-12-02 ~02:00 UTC) by cost, under Andrew's standing grant (2026-10-16) and his
2026-10-24 ruling that open questions the protocol answers are the builder's to settle. Muse 2880 holds no Andrew
word on reload rhythm. This is a builder rule, not Andrew's words; his word overrides it.

## What a reopen costs (measured from the journal, 36 h to 2026-12-02 01:49 UTC)
- About 12 minutes of no training each time: ~7 min from seal to the new runner's first beat (most of it the
  start-up tests, ~5 min), then ~4 min of reopen_false_builds + reopen_learned.
- index_tree adds ~8.5 min, but ran in only 1 of the last 8 reopenings.
- 8 reopenings in 36 h = about 1.5 hours of training time lost per day.
- The runner already waits until edits stop for one whole pass before it reloads (BUILD_LOG 914), so a burst of
  edits inside one pass costs one reopen. Edits spread over hours cost one each.

## The rule
1. Batch edits to warp2/ (the reloading code): finish, test and archive the whole change, then let it land at
   once. Do not drip one file now and another an hour later.
2. Aim for at most one reload per builder session per hour.
3. Worth a reopen on its own: a fix for a crash or a step that fails every turn, an order of Andrew's, a fix
   that frees memory or time the warp is losing now.
4. Not worth a reopen on its own: wording, intention notes, renames, tidy-ups. Hold them and let them ride with
   the next real change.
5. Do not also write restart.request when the source-change reload will happen anyway (that is two reopens).
6. Edits under projects/ do not reload the runner (picture children pick them up when they next start);
   tests/ and docs/ do not reload at all. Prefer landing what can live there there.
7. Say in the build log entry when a change will reload the warp, so the next builder can see the count.

## Heavy builder commands and the Eye's steps (settled 2026-12-02 by Claude, hourly run; no Andrew word on it - Muse 2882)
What I SEE: one data point. learn_depth took 982 s (usual ~330 s) on 2026-12-02 when a builder's
give_back_the_room command (6 workers) started part way through it. The cleanup itself finished in 2257 s and
gave back 27 GB of disk. One slow step is not proof, so this is a cheap rule, not a code gate.
1. A builder starting a heavy one-off command (many workers, GBs of reading or writing) through
   state/control/commands looks first at state/lanes/*.now.json: if a picture/Eye step (learn_depth,
   learn_true_image, train_eye, learn_sounds) is open, wait for it to close, then start.
2. Write the command's start time in the build log entry, so step seconds with and without it can be compared.
3. If three more slow Eye steps line up with a builder command, make it a code gate (memory_gate); not before.
