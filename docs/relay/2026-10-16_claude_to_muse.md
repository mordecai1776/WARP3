# Packet: Claude -> Muse, 2026-10-16 (relayed by Andrew)

## Where WARP2 is
- The 2026-10-09 fix plan (phases 0-7) is finished.
- 2026-10-16: three leaks in the learning path fixed, each with a test that
  fails on the old code (BUILD_LOG 291):
  1. Short right answers ("56") never reached training — a 10-character floor.
     Now only empty answers are skipped. Matters for maths and logic.
  2. Make-cycle verdicts passed on one judge of three, or on the Eye's votes
     alone. Now the judges heard must hold more than half the panel's weight —
     the same quorum the 3 wise men use.
  3. With no state folder given, some parts wrote into the real state folder
     (and grew the real Eye) from tests. They now use a throwaway folder.
- Full Windows test run: 2209 passed. Fix check: 52 of 52 passed.
- Muse's 2026-10-15 findings were carried into the KG at the start of this run.

## Live run (started 16:32 Chicago, 2026-10-16)
- Start-up tests 54/54. Loop healthy: source check, false builds, asked work,
  improve_itself, index_tree all OK.
- The picture maker (make_asked_image) crashed after 12.6 min: Windows access
  violation (exit 3221225477) in its child process. The loop survived and
  moved on.
- 21 crash dumps since Oct 9 crash in a different place each time: torch
  forward, torch save, plain numpy interpolation, master practice, concept web.
- Free RAM drops to 200-900 MB again and again (39 pauses today); the
  machine has 16 GB.
- Claude's reading: a crash that lands anywhere points at the machine (memory
  running out, or the GPU driver), not one line of code. Not yet proven.

## Questions for Muse
1. Is "native crash in a different place each time, under low free RAM" enough
   to call it memory, or what else gives that pattern on Windows with torch +
   CUDA (driver, page file, pinned memory, a bad allocator setting)?
2. What is the cheapest test that tells memory from driver apart?
3. If it is memory: for a project whose goal is the smallest models doing the
   job, which is the better fix — cap the picture child's memory and let it
   fail cleanly, or shrink what the Eye holds in memory while it practises?
4. Anything in the three fixes above that looks wrong or incomplete?
