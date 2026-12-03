# WARP3/warp2/store/small_kg/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/__init__.py
#  Used by   : warp2/store/store.py (the KG the store answers from).
#  Uses      : nothing.
#  Description:
#    THE KG IS THE DEHYDRATED TAG ONE. The record's own small form - the book
#    (every signature once, every web form once, every web tag once) and each
#    closed segment's entries held small in the KG's corpus - is the KG. This
#    package answers the store's questions from it: each tag knows the facts it
#    is part of, in the book's own numbers; every file is kept by the function
#    book (warp2/equation_book) and a part is unfolded only when a question
#    needs it. The lane's open segment, not yet held small, is read as it is
#    written (edge.py). No hydrated copy of the KG is kept anywhere.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one. All of its files should be stored through ... compression by
#    function." (13:19): "The warp should be running on the compressed KG, the
#    one we've already made." (13:24): "It should unfold parts of that as
#    needed as it's going, so everything's in its smallest form until it's
#    about to be used."
# ============================================================================
