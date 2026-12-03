# WARP3/warp2/pieces_book/compiled/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/__init__.py
#  Used by   : warp2/pieces_book/parts.py (through compiled/door.py).
#  Uses      : nothing itself - each file here is one small part.
#  Description:
#    THE PIECES BOOK'S WALK, COMPILED. The same walk as walk.py, state.py,
#    guess.py, coder.py, numbers.py, named.py and reader.py, written again so
#    numba turns it into machine code: keys.py (the guesser's and the book's
#    settings as whole numbers), coding.py (the exact coder, the plain bits,
#    the guesser), learned.py (trust, walk orders and what is learned),
#    offer_read.py (a way's offer worked out one field at a time on the
#    reading side), named_ways.py (a field kept by a named way), walking.py
#    (one field walked, and runs of fields), door.py (the Python side: it
#    runs the compiled walk and does the few steps that stay in Python - the
#    number mine's and the vault's ways). What it writes is the same, bit for
#    bit, as the Python walk writes; when numba is not there the Python walk
#    runs, as before.
#  User intention (Andrew, 2026-11-20 "do it all", item 4 of the
#    improvements: the pieces book compiled, bit for bit; 2026-11-22 "Keep
#    going").
# ============================================================================
"""The pieces book's walk as machine code - the same bytes as the Python walk, many times faster."""
