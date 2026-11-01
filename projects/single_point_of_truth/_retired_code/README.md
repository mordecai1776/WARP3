# WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/README.md
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/README.md
#  Used by   : nobody at runtime — this folder is off the import path on purpose.
#  Uses      : nothing.
#  Description:
#    SUPERSEDED CODE, KEPT WHOLE. Clean says dehydrate, never delete: a retired
#    module moves here intact rather than being removed, so the reasoning it
#    contains stays recoverable. Nothing here is imported by the run.
#  User intention (Andrew): old parts of code, if saved, move to their own folder.
# ============================================================================

## search.py — retired 2026-07-25

The paper's adaptive multi-fidelity search over the configuration space. It was
superseded by `spot/battery.py` (per node x batch cell champion) plus
`spot/deep.py` (round-robin over log-spaced rungs), and had been unwired for
some time. It was found BROKEN — `from spot.battery import model_config`, a
name battery.py no longer exports — which no test caught, because nothing
imported it. It sat in `spot/` looking live.

Retired rather than deleted. If adaptive search is wanted again, the allocation
logic here is the starting point; the import will need re-pointing at
battery.py's current surface first.

## train_old.py — retired 2026-07-25

The trainer as it stood when the measurement set was cut to two. It carried
eleven evaluation surfaces accumulated one worry at a time — concept eta2 with
a permutation null, whiteness, blackness, level_range, reform and its null, the
untrained structure-match baseline, difference_ordering, mem/void/nonvoid
mastery, weakest-presence, the grok clock. None were removed as they were
superseded, so the file measured far more than anyone read.

Replaced by a trainer built around the three-zone scene and the two metrics
Andrew specified: can it point at the object, and does it give different
objects different values. Kept whole because the probe implementations here —
particularly the permutation null and the untrained control — are correct and
would be the starting point if any of them is wanted back.
