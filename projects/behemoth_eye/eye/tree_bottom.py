# WARP3/projects/behemoth_eye/eye/tree_bottom.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_bottom.py
#  Used by   : eye/eye.py (Eye.teach_looks - who is given what it rests on), eye/fed.py (Fed - who waits for
#              feeders, who is asked by its own token only), eye/tree_shape.py (tree_shape - who is counted above
#              the tokens), eye/tree_explore.py (Explorer - who is tried outside its tree),
#              eye/subnetwork_hold.py (SubnetworkHold - who has a chain to hold or free);
#              eye/tests/test_a_label_a_lesson_gave_is_not_the_bottom_of_a_tree.py.
#  Uses      : nothing but builtins.
#  Description:
#    WHICH PAIRS ARE THE BOTTOM OF A TREE. A token's own pair is: it is made for something in the data itself,
#    nothing feeds it but its own token, and it has no chain. A label a lesson or a person put on a piece ("cat",
#    "sphere", "can_opening") is NOT - it is what the trees are for: it is made of smaller concepts, it is asked
#    when what feeds it is on the piece, it is given what it rests on, its chain is taught, and it is counted
#    above the tokens. Both kinds of pair are made the same way (ConceptBook.add_synthetic, kind "synthetic")
#    and differ only in who gave them, which each pair keeps in `defined_by`. Before this file every place asked
#    "is its kind synthetic?" and so filed the labels with the tokens: read from the Eye's own saved web
#    (state/models/eye/concept_web.json, 2026-12-13 21:36 UTC) 32 pairs given by a lesson and 6 by a person's
#    confirmed word stood among the 14,563 token pairs - never asked on a piece without their own label on it,
#    given no feeders by a lesson, taught no chain, and left out of the trees' count.
#  User intention (Andrew): "every concept is bore out of smaller and smaller concepts" (design/ANDREW_DESIGN.md);
#    2026-12-05 13:18: "EVERY PART THAT TRAINS THE EYE SHOULD BREAK ITSELF DOWN INTO BASIC CONCEPTS";
#    2026-12-13 13:51: "they should form trees that funnel into bigger concepts"; 2026-12-13 23:48, of a tree
#    growing from few looks: "AND IT COULD GROW FROM TWO".
# ============================================================================
"""Which pairs are the bottom of a tree: a token's own pair is, a label given on a piece is not."""
from __future__ import annotations

# Intention: who puts a label on a piece, as each writes itself into the pair it makes (`defined_by`) - a lesson
# (eye/lesson_look.py WholeTag.BY), a picture's subject (eye/warp_pictures.py _subject_tag), and a person's
# confirmed word (warp2/work/side/eye.py, which may add more words after a comma).
LESSON = "lesson"
SUBJECT = "subject"
PERSON = "a person's confirmed reference"
LABEL_GIVERS = (LESSON, SUBJECT, PERSON)


def given_label(pair) -> bool:
    """Intention: whether this pair was made for a label put on a piece, by who gave it. A pair that does not say
    who gave it (a stand-in) is not taken for a label."""
    by = str(getattr(pair, "defined_by", "") or "")
    return any(by == giver or by.startswith(giver + ",") for giver in LABEL_GIVERS)


def is_bottom(pair) -> bool:
    """Intention: whether this pair is the bottom of its tree - made the way a token's pair is, and not a label
    given on a piece. No pair at all is not a bottom."""
    return getattr(pair, "kind", "") == "synthetic" and not given_label(pair)
