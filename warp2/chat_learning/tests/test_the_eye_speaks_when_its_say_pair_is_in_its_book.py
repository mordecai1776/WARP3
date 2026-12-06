# WARP3/warp2/chat_learning/tests/test_the_eye_speaks_when_its_say_pair_is_in_its_book.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/chat_learning/tests/test_the_eye_speaks_when_its_say_pair_is_in_its_book.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/kept_file.py (write_kept), warp2/chat_learning/speaker.py (ChatSpeaker._eye_can_say, makers, EYE),
#              projects/behemoth_eye/eye/held_small/door.py (keep_home_only).
#  Description:
#    The say pair is kept in the Eye's tensor book, not as a file; the chat speaker counts the Eye as a speaker
#    when the book holds it and it has learned to say something, and not before.
#  User intention (Andrew, 2026-12-05 19:31): "The chat should work and be trained the same way as the rest of
#    it". BUILD_LOG 2710.
# ============================================================================
"""The Eye speaks when its say pair is in its book."""
from __future__ import annotations

from warp2.record.kept_file import write_kept


def test_the_eye_is_a_speaker_once_its_book_holds_what_it_learned(tmp_path):
    """Intention: manifest says it learned an answer; the weights are in the book; the Eye is one of the speakers."""
    import torch
    from projects.behemoth_eye.eye.held_small.door import keep_home_only
    from warp2.chat_learning.speaker import EYE, ChatSpeaker
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    speaker = ChatSpeaker(None, tmp_path)
    assert EYE not in speaker.makers()
    write_kept(home / "speaking.json", {"longest": 2})
    assert EYE not in speaker.makers(), "learned, but no weights kept anywhere"
    keep_home_only(home / "speaker.pt", {"weight": torch.ones(2)})
    assert not (home / "speaker.pt").is_file() and EYE in speaker.makers()


def test_nothing_learned_is_no_speaker(tmp_path):
    """Intention: the book holds a say pair that has learned nothing - not a speaker."""
    import torch
    from projects.behemoth_eye.eye.held_small.door import keep_home_only
    from warp2.chat_learning.speaker import EYE, ChatSpeaker
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    write_kept(home / "speaking.json", {"longest": 0})
    keep_home_only(home / "speaker.pt", {"weight": torch.ones(2)})
    assert EYE not in ChatSpeaker(None, tmp_path).makers()
