# WARP3/projects/behemoth_eye/eye/tests/test_a_conversation_is_one_instance_with_its_history.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_conversation_is_one_instance_with_its_history.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/conversation_look.py (Conversation, ConversationLook, KeptInstance, PREVIOUS),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook, WarpEye.learn_to_say), warp2/chat_learning/lessons.py
#              (see, said), projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A conversation is one instance of the Eye: its turns seen in order with the turn before beside each, every
#    response looked at from the same history with its agreed tags on it (the instance put back after each, so no
#    response sees another), and the Eye's speaking reads the conversation the same way, keeping it as its turns.
#  User intention (Andrew, 2026-12-05 19:31): "The chat should work and be trained the same way as the rest of it
#    where everything happens in a single instance with a history and a network part of the conversation. It
#    should be that way for each time it responds." BUILD_LOG 2710.
# ============================================================================
"""A conversation is one instance of the Eye with its history."""
from __future__ import annotations


def _book(tmp_path):
    """Intention: the Eye as it is set up, in its own folder."""
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    return EyeBook(tmp_path / "state", device="cpu")


def _simulation() -> dict:
    """Intention: a user turn, two candidate answers (one agreed a greeting), the greeting said."""
    hello = {"text": "hello there", "speaker": "a", "agreed": [{"name": "greeting", "weight": 1.0}]}
    asking = {"text": "what time is it", "speaker": "b", "agreed": [{"name": "question", "weight": 1.0}]}
    user = {"role": "user", "text": "hi", "speaker": "user"}
    return {"turns": [user, {"role": "assistant", "text": "hello there", "speaker": "a"}],
            "steps": [{"context": [user], "candidates": {"model:a": hello, "model:b": asking}, "chosen": "model:a"}]}


def test_the_instance_is_put_back_exactly():
    """Intention: what a response is looked at from is the same history for every response."""
    import torch
    from types import SimpleNamespace
    from projects.behemoth_eye.eye.conversation_look import KeptInstance
    eye = SimpleNamespace(prime=SimpleNamespace(settled=torch.ones(3), mass=2.0), history=[1])
    kept = KeptInstance(eye)
    eye.prime.settled += 5.0
    eye.prime.mass, eye.history = 9.0, [1, 2]
    kept.put_back(eye)
    assert torch.equal(eye.prime.settled, torch.ones(3)) and eye.prime.mass == 2.0 and eye.history == [1]


def test_every_response_is_looked_at_in_its_conversations_instance(tmp_path):
    """Intention: both candidates looked at with their tags on them, and the tags become the Eye's concepts."""
    from projects.behemoth_eye.eye.turn_clock import turn
    from warp2.chat_learning import lessons
    book = _book(tmp_path)
    with turn(60.0):
        looked = lessons.see(book.warp, _simulation(), seconds=60.0)
    eye = book.warp.eye
    assert looked == 2
    assert eye.named("greeting") in eye.concepts.pairs and eye.named("question") in eye.concepts.pairs
    assert len(book.warp.master_practice.inputs) == 2


def test_each_response_sees_the_history_and_not_the_one_before_it(tmp_path):
    """Intention: after a response the instance is as it was before it - the next response starts from the same
    history; the turn before is beside each response as the previous response."""
    import torch
    from projects.behemoth_eye.eye.conversation_look import PREVIOUS, ConversationLook
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.turn_clock import turn
    book = _book(tmp_path)
    warp = book.warp
    look = ConversationLook(warp)
    with turn(60.0):
        look.begin()
        first = warp.piece("hi", WEB)
        look.go_on(first)
        before = warp.eye.prime.settled.clone()
        assert look.beside() == {PREVIOUS: first}
        look.responses([(warp.piece("hello there", WEB), ["greeting"]), (warp.piece("what time", WEB), ["question"])])
        assert torch.equal(warp.eye.prime.settled, before)
        look.end()


def test_speaking_reads_the_conversation_and_keeps_it_as_its_turns(tmp_path):
    """Intention: an answer learned after a conversation is kept with the conversation's turns, read back as one,
    and the Eye's reading of it makes nothing."""
    from projects.behemoth_eye.eye.conversation_look import Conversation, ConversationLook
    from projects.behemoth_eye.eye.heads import WEB
    from projects.behemoth_eye.eye.turn_clock import turn
    book = _book(tmp_path)
    warp = book.warp
    with turn(60.0):
        talk = Conversation([warp.piece("hi", WEB), warp.piece("hello", WEB), warp.piece("how are you", WEB)])
        pairs = set(warp.eye.concepts.pairs)
        master = ConversationLook(warp).read(talk)
        assert master.numel() > 0 and set(warp.eye.concepts.pairs) == pairs
        warp.learn_to_say(talk, ["fine", "thanks"])
    kept = (warp.to_say + warp.watched)[-1]["prompt"]
    assert isinstance(kept, dict) and len(kept["turns"]) == 3
    again = warp._prompt_from(kept)
    assert isinstance(again, Conversation) and len(again.pieces) == 3
