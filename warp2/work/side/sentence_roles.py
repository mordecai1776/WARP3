# WARP3/warp2/work/side/sentence_roles.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/sentence_roles.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/tags/sentences/learn.py (one turn of finding the roles),
#              warp2/work/side/step.py.
#  Description:
#    THE TURN THAT FINDS THE PARTS OF A SENTENCE. The tag system has always
#    broken text into single words, short phrases and carried values, and
#    never into what KIND of word a word is - while code has had its kinds
#    (FunctionDef, Assign, If) and its shapes since 2026-09-23. This turn
#    finds the kinds for words, from the warp's own sentences, and keeps them
#    where anything that tags text can read them.
#    It does nothing on a turn where the text has not changed, so it costs the
#    lane one count of sentences rather than one pass, and the pass itself is
#    one reading and one set of sums - about twenty seconds on the whole of
#    the warp's prose when measured.
#  User intention (Andrew, 2026-12-01 01:20): "then lets get the sentence parts
#    in". BUILD_LOG 2482.
# ============================================================================
"""One turn of finding the roles words play in the warp's own sentences."""
from __future__ import annotations

from warp2.work.side.step import Step


class SentenceRolesStep(Step):
    """The parts of a sentence, found from the warp's own words and kept."""

    verb = "find_sentence_roles"
    target = "state:sentence_roles"
    produced = ("state:sentence_roles",)
    learning = False

    def body(self) -> dict:
        """Intention: one turn; said in the thread only when roles were found, with what they came out as."""
        from warp2.tags.sentences.learn import turn
        said = turn(self.shared.root, self.shared.state)
        if said.get("did") == "found":
            names = ", ".join(f"{name} ({many})" for name, many in list((said.get("each") or {}).items())[:8])
            self.shared.tell(f"Sentence parts: {said['roles']} roles found over {said['words']:,} words "
                             f"from {said['sentences']:,} sentences ({said['directions']} directions worth "
                             f"keeping, a frame of {said['frame']}); the largest are {names}.")
        return said
