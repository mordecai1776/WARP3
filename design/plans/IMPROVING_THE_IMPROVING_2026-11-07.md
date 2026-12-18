# Improving the improving (2026-11-07)

Andrew (04:01): "look at what else we can do to improve it improving, and make sure that all of the automations
follow that."

## What improves the warp today, and whether it follows the rules now
1. The hourly workers (Claude, Codex, Antigravity, Grok, Muse, Remy, Gemini, Copilot). They patched live errors at
   the crash site (the flat-count fallback, "accept a bare concept", the 500 cap). Now: design/tests/test_no_new_faults.py
   in CHECK_FIXES and the start gate refuses the result; design/RULES_FOR_EVERY_WORKER.md says why, with the paragraph
   for their prompts. The paste into each prompt is Andrew's.
2. The warp's own repair lane (self_repair -> improve/proof -> promote). Its sentence WAS the crash-site patch. Now
   the sentence asks for the cause and proof refuses a candidate that adds a fault.
3. The Eye's own learning (train_eye, true image, depth, parts search, practice). Each measures itself; none of them
   reads the others. There is no one number for "the Eye is better than yesterday".

## What to build next, in order
A. ONE MEASURE OF THE WHOLE. A small step that, once a day, reads every held-out score the parts keep (held_out.json,
   true image error, depth off_m, fashion against the standard, the parts tree's size) and writes one row to
   state/progress/eye_day.jsonl, and says in the thread whether the Eye is better, the same, or worse than yesterday
   and where. Everything that claims to improve the Eye is then judged against that row, not its own number.
B. THE PARTS PATH, PROVEN LIVE. Eight CIFAR picture classes are queued. Watch one go all the way: flagged -> parts
   named -> pictures found -> taught -> linked -> on disk -> read as company -> the whole's held-out score moves.
   Until that is seen once, "learning from the bottom up" is a design, not a fact.
C. THE REPAIR LANE LEARNS FROM THE SWEEP. A repair offered for a file is given the audit's entries for that file
   (design/plans/AUDIT_2026-11-07.md) in its sentence, so the lane fixes the cause the sweep already named.
D. THE BASELINE GOES DOWN ON PURPOSE. Each worker's hour takes the worst file in `python -m warp2.builders.faults`
   and takes its faults out at the cause (A/B/C/D of the audit first); --rebase after. 1202 today.
E. THE SET NUMBERS BECOME SETTINGS OR MEASUREMENTS. organic_scale.py, reactive_policy.py, diagnostics.py first:
   either a measured gate (keep-if-better) moves them, or they go.
F. WHOLE-FILE WRITES MERGE. parts.json, used_by_master.json, the kept sets: the same merge as prerequisites.json
   (entry 1327), so no child wipes another's work.
