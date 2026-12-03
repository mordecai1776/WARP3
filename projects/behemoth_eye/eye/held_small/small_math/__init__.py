# WARP3/projects/behemoth_eye/eye/held_small/small_math/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/small_math/__init__.py
#  Used by   : python (the package marker).
#  Uses      : nothing.
#  Description:
#    ARITHMETIC ON THE SMALL FORM - A FIRST FORM, TO BE ALTERED AND REFINED.
#    The tensor book keeps a tensor small; until now every tensor was made
#    whole again before anything was worked out with it. Here the working is
#    done on what is kept:
#      rows.py    - a weight as its DISTINCT ROWS, each once, and where each
#                   goes (what the book's form 4 keeps; forms.py Rows);
#      linear.py  - the two workings a layer needs, on that form: a layer's
#                   multiply (each distinct row worked ONCE, its answer put in
#                   every place the row stands) and a table's look-up; and
#                   the tally of how much was worked against how much was
#                   asked;
#      layers.py  - a layer and a table that hold their weight in that form
#                   and are run with it, in place of the ordinary ones.
#    Who puts them into a model: warp2/house/held_small/small_fill.py, while
#    a house model is filled from the book.
#    MEASURED 2026-11-13 BEFORE THIS WAS BUILT (state/control/commands/out/
#    ms_1040.txt, every weight of every house model, 15.66 GB): of 5,743,676
#    rows, 5,740,372 are distinct. Only the two token tables repeat a row
#    (1,992 and 1,312 of 151,936). So on the models as they are today this
#    saves 0.07% of the multiplying - next to nothing. It is here because
#    Andrew asked for something to be in place; what will make it pay is
#    weights that share parts by how they are made or taught.
#  User intention (Andrew, 2026-11-11 17:59): "The machinery for tensors is
#    not made for these compressed forms. Do you think it would be worth
#    looking into making our own to try to take advantage of its dehydrated
#    form?" - "that is the direction we need to go anyway". 2026-11-13 10:06:
#    "it should have been part of something greater that allowed the models
#    to be used in a dehydrated form. Stop it do all of it and build
#    something for that just to have something in place and then we will
#    alter or refine from there." BUILD_LOG 1600c.
# ============================================================================
"""Arithmetic on the small form: a weight worked as its distinct rows, each once."""
