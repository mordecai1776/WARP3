# WARP3/warp2/chat_learning/tests/test_what_the_eye_said_in_chat_is_written_down.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/tests/
#              test_what_the_eye_said_in_chat_is_written_down.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/chat_learning/eye_said.py.
#  Description:
#    THE EYE'S OWN CHAT RECORD. It answers every turn and the ledger had no row
#    for it, because no tagger ever agreed a tag on its answer - so nothing
#    said how its talking was going. What is kept is what happened: how often
#    it was asked, how often it said nothing, how often its answer was one word
#    repeated (measured 2026-11-30: "Health" 1,164 times), the longest reply
#    and the last one. Nothing here is a score, because nobody measured one.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - judging the
#    Eye's own chat answer was one of the ways to improve things.
#    BUILD_LOG 2467.
# ============================================================================
"""What the Eye said in chat is written down, turn by turn."""
from warp2.chat_learning import eye_said


def test_one_word_repeated_is_known_for_what_it_is():
    assert eye_said.one_word_repeated("Health Health Health") is True
    assert eye_said.one_word_repeated("health HEALTH") is True        # the same word however it is written
    assert eye_said.one_word_repeated("Health") is False              # one word once is a short answer
    assert eye_said.one_word_repeated("") is False
    assert eye_said.one_word_repeated("a fever is a high temperature") is False


def test_every_answer_is_counted_and_the_last_one_kept(tmp_path):
    eye_said.note(tmp_path, "Health Health Health Health", 0)
    eye_said.note(tmp_path, "", 0)
    kept = eye_said.note(tmp_path, "a fever is a high temperature", 2)
    assert kept["asked"] == 3 and kept["said_nothing"] == 1 and kept["one_word_repeated"] == 1
    assert kept["agreed_on"] == 1 and kept["longest_words"] == 6
    assert kept["last_said"] == "a fever is a high temperature" and kept["last_words"] == 6
    assert eye_said.read(tmp_path) == kept


def test_the_record_says_itself_in_one_line(tmp_path):
    assert "has not been asked" in eye_said.said(tmp_path)
    eye_said.note(tmp_path, "Health Health", 0)
    line = eye_said.said(tmp_path)
    assert "asked 1 time(s)" in line and "0 answer(s) had a tag agreed" in line
    assert "1 were one word repeated" in line
