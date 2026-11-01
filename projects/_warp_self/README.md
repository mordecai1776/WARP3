# projects/_warp_self — the self project

Candidates for changes to the warp itself (warp2/), each at the same path it
will have in the tree: `projects/_warp_self/warp2/work/loop.py` is a candidate
for `warp2/work/loop.py`.

A model writes a change to a warp part; it is proven in a sandboxed copy of
the whole warp against every test named for that part (and the record and gate
suites for a part that governs change). Only a proven candidate is kept here.
It waits in `state/improve/waiting.jsonl` and is swapped into the live tree at
the next start, before the warp is built, with the old file archived under
`archive/<day>_improved/`. Every swap is kept in `state/improve/swapped.jsonl`.

Andrew, 2026-09-25: "make sure that the models can improve all the parts of the
warp itself they just have to prove the new parts in a project first."
