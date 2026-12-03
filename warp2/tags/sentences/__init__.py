# WARP3/warp2/tags/sentences/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/__init__.py
#  Used by   : warp2/tags/sentences/* (the package's own parts).
#  Uses      : nothing.
#  Description:
#    THE PARTS OF A SENTENCE, FOUND AND NOT DECLARED. The tag system has always
#    broken a thing's text into single words (`point`), short phrases
#    (`phrase`) and carried values (`category`) - by position and repetition,
#    never by what kind of word a word is. Code has had the other half since
#    2026-09-23: warp2/parts/atoms.py reads a file with Python's own parser, so
#    every part carries its KIND (FunctionDef, Assign, If, Return - 20 of them
#    in warp2) and its SHAPE, with names replaced by where they first appear.
#    This is that half for text: a word's ROLE, found the same way a part's
#    shape is found - from where it sits, with nothing hand-written.
#  User intention (Andrew, 2026-12-01 01:20: "then lets get the sentence parts
#    in", after asking whether the tag system tags parts of sentences like verb
#    and noun, and parts of code - code yes, sentences no).
#    His standing rules this follows: no word list and no outside tagger ("the
#    design of the program itself is the limitation needed"); how many roles
#    there are is chosen by what the text supports, not set; and a role is
#    named by its own most central word, because things can be "just called by
#    where they are in the structure of what it works with" (2026-09-23).
#    BUILD_LOG 2482.
# ============================================================================
"""The parts of a sentence, found from where each word sits."""
