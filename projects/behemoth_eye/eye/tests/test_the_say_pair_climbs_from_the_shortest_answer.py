# WARP3/projects/behemoth_eye/eye/tests/
#   test_the_say_pair_climbs_from_the_shortest_answer.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/
#              test_the_say_pair_climbs_from_the_shortest_answer.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye._within_turn,
#              _longest_said, can_say).
#  Description:
#    HOW THE EYE LEARNS TO SPEAK. The shortest answer it still cannot say is
#    taught first, so it climbs; and the longest it may SAY is the longest it
#    has LEARNED to say, not the longest ever taught.
#    Measured on the live Eye 2026-11-30: 66 answers waiting, 15 of them one to
#    five words, not one learned, and the kept "longest" at 1,164 - so every
#    turn was spent fitting a 1,160-word answer that was never learned, the
#    short ones were never reached, and asked to speak it said "Health" 1,164
#    times.
#  User intention (Andrew, 2026-11-30 17:32): "keep going" - the say pair was
#    the next thing owed, because nothing in chat can improve while the Eye
#    answers with one word repeated. BUILD_LOG 2470.
# ============================================================================
"""The say pair is taught the shortest answer first, and says only what it has learned."""
from projects.behemoth_eye.eye.warp_eye import SAY_READS, WarpEye


def _eye(to_say, watched, longest):
    """Intention: a WarpEye with only the speaking parts this test reads, and no Eye behind it."""
    eye = WarpEye.__new__(WarpEye)
    eye.to_say = [{"words": ["w"] * count} for count in to_say]
    eye.watched = [{"words": ["w"] * count} for count in watched]
    eye.speaking = {"longest": longest, "reads": SAY_READS}
    eye.speaker = object()
    return eye


def test_the_longest_it_may_say_is_the_longest_it_has_learned():
    # Intention: the live Eye, exactly - nothing learned and a kept number of 1,164.
    eye = _eye(to_say=[1, 4, 4, 5, 1164], watched=[], longest=1164)
    assert eye._longest_said() == 0
    assert eye.can_say() is False                      # it cannot, so it says it cannot
    eye.watched = [{"words": ["hello", ",", "friend", "!"]}]
    assert eye._longest_said() == 4 and eye.can_say() is True


def test_a_say_pair_that_reads_the_old_way_still_cannot_say():
    eye = _eye(to_say=[], watched=[4], longest=4)
    eye.speaking["reads"] = "an older way of reading"
    assert eye.can_say() is False


def test_the_shortest_answer_it_cannot_say_is_taught_first():
    # Intention: the gradient. The newest answer used to go first whatever its size, and chat hands over a whole
    # model reply - so a 1,160-word answer took every turn and the one-word answer was never reached.
    eye = _eye(to_say=[4, 4, 1164, 5], watched=[], longest=0)
    eye._say_rows = lambda entry, prompt, tags: f"rows for {len(entry['words'])}"
    eye._turn_over = lambda: False
    new = {"words": ["w"] * 1160}
    eye.to_say = eye.to_say + [new]
    taught, rows = eye._within_turn(new, "a prompt", "tags")
    assert [len(entry["words"]) for entry in taught] == [4, 4, 5, 1160, 1164]
    assert rows[0] == "rows for 4"


def test_a_turn_that_ends_leaves_the_rest_of_the_set_for_later():
    # Intention: the first is always taught, however short the turn; what is not reached keeps its place in the
    # set and its lessons, and is taught at a later turn.
    eye = _eye(to_say=[2, 3, 4], watched=[], longest=0)
    eye._say_rows = lambda entry, prompt, tags: len(entry["words"])
    eye._turn_over = lambda: True
    new = {"words": ["w"]}
    taught, rows = eye._within_turn(new, "a prompt", "tags")
    assert [len(entry["words"]) for entry in taught] == [1] and rows == [1]
    assert len(eye.to_say) == 3                        # the set is untouched by the choosing
