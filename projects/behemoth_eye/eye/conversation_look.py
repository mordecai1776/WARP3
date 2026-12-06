# WARP3/projects/behemoth_eye/eye/conversation_look.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/conversation_look.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._look_to_say, learn_to_say, _say_rows, _prompt_part - a
#              conversation as what the Eye answers), warp2/chat_learning/lessons.py (see - every response looked at in
#              the conversation's one instance), warp2/chat_learning/learning.py (_eye_answer),
#              projects/behemoth_eye/eye/tests/test_a_conversation_is_one_instance_with_its_history.py.
#  Uses      : projects/behemoth_eye/eye/lesson_look.py (LessonLook.look_many, TurnLeft), projects/behemoth_eye/eye/
#              eye.py (Eye.see with continuing and alongside, new_instance, new_source, prime, history).
#  Description:
#    A CONVERSATION IS ONE INSTANCE OF THE EYE, WITH ITS HISTORY AND THE CONVERSATION'S OWN PART. Every turn is seen
#    in order in the same instance (continuing), each with the turn before it beside it as the previous response
#    (the network part of the conversation). Where a response is given, the instance as it stands - the history
#    so far - is kept, and each response is looked at in it, one at a time, with what was agreed of it on it as a
#    person's tags (labels are concepts, eye/lesson_look.py); after each, the instance is put back as it was, so
#    every response has the same history and none sees another. Then the conversation goes on with the turn that
#    was said. Speaking is the same: the Eye answers from the conversation read in its one instance (quietly -
#    nothing made), not from one flattened piece.
#    THE HISTORY IS A CUT (BUILD_LOG 2718): what a response is given as history is the turns since the conversation
#    came to what its last turn is about (ConversationCut), and every cut is written down to be judged later.
#  User intention (Andrew, 2026-12-05 19:31): "The chat should work and be trained the same way as the rest of it
#    where everything happens in a single instance with a history and a network part of the conversation. It
#    should be that way for each time it responds." (2026-09-19): continual input "is only for things like chat".
#    (22:54): "The history should be a cut of the conversation and that should be something that is judged later."
#    BUILD_LOG 2710.
# ============================================================================
"""A conversation as one instance of the Eye: its history, and the previous response beside each turn."""
from __future__ import annotations

PREVIOUS = "previous response"


class Conversation:
    """Intention: a conversation's turns as pieces through the door, oldest first; the last is the one answered."""

    def __init__(self, pieces) -> None:
        """Intention: the pieces; at least one."""
        self.pieces = list(pieces)
        if not self.pieces:
            raise ValueError("a conversation has at least one turn")

    @property
    def last(self):
        """Intention: the turn being answered."""
        return self.pieces[-1]


class ConversationCut:
    """Intention (BUILD_LOG 2718; Andrew 2026-12-05 22:54: "The history should be a cut of the conversation and that
    should be something that is judged later"): which turns are a response's history - the turns since the
    conversation came to the thing its last turn is about. The Eye's own way of telling one thing from another in
    continual input (eye/continual.py: a turn is about the same thing unless it is less alike than usual by more
    than the usual spread) is asked over the turns' first readings; nothing is set. Every cut is written down and
    judged later (warp2/chat_learning/cuts.py)."""

    HOW = "the turns since the conversation came to what its last turn is about"

    def __init__(self, eye) -> None:
        """Intention: the Eye whose first readings tell the turns apart."""
        self.eye = eye

    def start(self, pieces) -> int:
        """Intention: where the cut starts - the first turn of the stage the last turn is in. Nothing is learned."""
        from .continual import Continual
        from .space import SPACE_WIDTH
        pieces = list(pieces)
        if len(pieces) < 2:
            return 0
        stages = []
        way = Continual()
        for at, piece in enumerate(pieces):
            reading = self.eye.first_state(piece)[:2 * SPACE_WIDTH]
            stage, _how = way.place(reading)
            stage.take(f"turn {at}", reading)
            stages.append(stage.number)
        begin = len(pieces) - 1
        while begin > 0 and stages[begin - 1] == stages[-1]:
            begin -= 1
        return begin


class KeptInstance:
    """Intention: what an instance is at one moment - the settled prime space and the Eye's previous actions - so
    each response can be looked at from the same history."""

    def __init__(self, eye) -> None:
        """Intention: taken now, as copies."""
        self.settled = eye.prime.settled.clone()
        self.mass = float(eye.prime.mass)
        self.history = list(getattr(eye, "history", []) or [])

    def put_back(self, eye) -> None:
        """Intention: the instance as it was when taken."""
        eye.prime.settled = self.settled.clone()
        eye.prime.mass = self.mass
        eye.history = list(self.history)


class ConversationLook:
    """Intention: one conversation in one instance of the Eye."""

    def __init__(self, warp) -> None:
        """Intention: the WARP's Eye; no instance open yet."""
        self.warp = warp
        self.eye = warp.eye
        self.previous = None

    def begin(self) -> None:
        """Intention: a new instance from a new source - nothing settled, no previous actions, no turn before."""
        self.eye.new_instance()
        self.eye.new_source()
        self.eye.history = []
        self.previous = None

    def beside(self) -> dict | None:
        """Intention: the turn before, beside the next look as the previous response."""
        return {PREVIOUS: self.previous} if self.previous is not None else None

    def go_on(self, piece, quiet: bool = False):
        """Intention: the next turn seen in the instance, the one before beside it; learned from unless `quiet`."""
        from .lesson_look import TurnLeft
        with self.eye.within(TurnLeft.seconds()):
            seen = self.eye.see(piece, continuing=True, alongside=self.beside(), quiet=quiet)
        self.previous = piece
        return seen

    def responses(self, answers) -> list:
        """Intention: each response ((piece, labels)) looked at from the instance as it stands - the history so far -
        with its labels on it; the instance put back after each. At least one; the rest while the turn has time."""
        from .lesson_look import LessonLook, TurnLeft
        kept = KeptInstance(self.eye)
        said = []
        for piece, labels in TurnLeft.each(list(answers)):
            said.append(LessonLook(self.warp).look_many(piece, labels, continuing=True, alongside=self.beside()))
            kept.put_back(self.eye)
        return said

    def end(self) -> None:
        """Intention: the instance closed - the next look starts its own."""
        self.eye.new_instance()
        self.eye.history = []
        self.previous = None

    def read(self, conversation: Conversation):
        """Intention: what the Eye concludes on a conversation before it answers - its turns read in one instance,
        quietly (nothing made, nothing learned), the turn answered looked at last with the Eye's previous actions.
        The master's reading."""
        from .lesson_look import TurnLeft
        self.begin()
        for piece in conversation.pieces[:-1]:
            self.go_on(piece, quiet=True)
        with self.eye.within(TurnLeft.seconds()):
            seen = self.eye.see(conversation.last, previous=True, continuing=True, alongside=self.beside(),
                                quiet=True)
        self.end()
        return seen.master
