# WARP3/warp2/train/closeness.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/closeness.py
#  Used by   : warp2/work/side/turns.py (which training step goes next),
#              warp2/train/tests/test_closeness.py.
#  Uses      : nothing.
#  Description:
#    How close each training step is to what needs to run first. Ring 1 is
#    the stage being built (the true image); ring 2 what feeds it (pictures,
#    their concepts, their datasets, image feedback, centering); ring 3 the
#    rest of the Eye (its own pairs, depth, what it made, its tasks); ring
#    4 the models and the graph (chat, the wise men, graph play, datasets,
#    the fleet); ring 5 the farthest (code, logic, maths, games). Training
#    goes closest first: of the steps due, the closest ring runs before the
#    farther ones, and within a ring the one that waited longest. A step
#    that is not training keeps its usual place (ring 0).
#  User intention (Andrew, 2026-10-28 23:41-23:44): "What about all of the
#    training it should be doing"; "it should train the closest thing to what
#    needs to be run first". BUILD_LOG 900.
# ============================================================================
"""Training closest to what needs to run first goes first.

Intention (BUILD_LOG 903): the rings are now THE ORDER ONLY — the training front (warp2/train/front.py reads them
out flat). Who runs is picked by worst times front (warp2/train/worst_first.py), not by `closest_first`, which the
side turns no longer call: sorting by ring put ring 0 (not training) ahead of every ring.
"""
from __future__ import annotations

# Intention: the rings, closest first (see the description).
RINGS = (
    ("learn_true_image",),
    ("learn_image_feedback", "measure_picture_concepts", "feed_concept_datasets", "pull_pictures",
     "practice_centering", "triage_unknown_images", "make_asked_image"),
    ("train_eye", "train_pairs", "teach_eye_what_was_made", "try_eye_on_tasks", "practice_what_is_weakest",
     "train_eye_blender", "learn_depth"),
    ("evolve_on_graph", "train_wise_men", "train_chat", "refine_datasets", "inflate_training_web",
     "test_the_fleet", "tend_the_fleet"),
    ("learn_code", "learn_logic", "learn_math", "make_and_play_game"),
)
RING_OF = {verb: number for number, ring in enumerate(RINGS, start=1) for verb in ring}


def ring(verb: str) -> int:
    """Intention: a step's ring — 1 the closest; 0 for a step that is not training."""
    return RING_OF.get(str(verb), 0)


def closest_first(verbs) -> list:
    """Intention: the verbs in the order they are given (longest waiting first), closest ring first."""
    given = list(verbs)
    return sorted(given, key=lambda v: (ring(v), given.index(v)))
