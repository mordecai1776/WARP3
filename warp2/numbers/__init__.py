# WARP3/warp2/numbers/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/numbers/__init__.py
#  Used by   : warp2/numbers/{form,book,least}.py and their tests; whatever
#              keeps a number by what makes it rather than by its digits.
#  Uses      : nothing.
#  Description:
#    THE NUMBER BOOK. One place for "the least it takes to generate a number",
#    kept so that a number already in the book costs a pointer, a number made
#    from numbers in the book costs a few bytes, and the book itself is kept
#    in the warp's own compression.
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number and we need to store that in a nested form that is
#    compressed in its own compression." 2026-11-16 17:47: "first the entire
#    system with the numbers in a book holding each number's shortest known
#    generation." 2026-11-17 00:53: "find that form, save it to the number in
#    the book, then it is a matter of just mining them out."
# ============================================================================
"""The number book: the least known way to make a number, nested, in the warp's own compression."""
