# WARP3/projects/behemoth_eye/eye/held_small/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/__init__.py
#  Used by   : python (the package marker).
#  Uses      : nothing.
#  Description:
#    THE EYE'S MODELS HELD SMALL, AS TAGS. Each distinct tensor of the Eye's
#    saved pairs is kept once in a book; a pair is kept as its own structure
#    with a tag where each tensor was. Built BESIDE the pair files
#    (state/models/eye/pairs_small). The pair files stay the saved copies.
#    Proven 2026-11-11 on all 2,374 pairs: read back bit for bit, and faster
#    than the files - so the Eye reads through it (BUILD_LOG 1547).
#      forms.py      - the forms a tensor can be kept in (whole now; a slot
#                      for base + difference and for chunks);
#      book.py       - the tensor book: each distinct tensor once;
#      pair_form.py  - a pair as its structure with tags for its tensors;
#      door.py       - the door the Eye writes and reads its pairs through
#                      (BUILD_LOG 1547): kept small beside each pair file,
#                      read from the small form while it matches the file;
#      same.py       - whether two saved pairs are the same, bit for bit;
#      whole.py      - every pair held small, read back, compared and timed.
#  User intention (Andrew, 2026-11-11, by voice): "We need to look in the
#    feasibility of storing the actual models themselves. As dehydrated
#    tokens ... compress them down like we do with the tokens ... In the same
#    way and function." 16:51-16:53: "Do you see enough data to say weather we
#    should start putting it in?" - "yes and get something in for when the
#    other part is done". BUILD_LOG 1535.
# ============================================================================
"""The Eye's models held small: each distinct tensor kept once, a pair kept as tags."""
