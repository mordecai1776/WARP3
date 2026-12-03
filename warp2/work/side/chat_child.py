# WARP3/warp2/work/side/chat_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/chat_child.py
#  Used by   : warp2/work/side/chat.py (ChatStep.child),
#              warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py.
#  Uses      : warp2/models/roster.py (assemble — the same models the runner
#              has, without the coding worker), warp2/work/side/asked_child.py
#              (ChildShared — the plain-paths stand-in), warp2/research/look.py
#              (web_fetcher), warp2/work/side/chat.py (ChatStep — its own body).
#  Description:
#    The chat's learning turn (train_chat) runs in a child process of its own,
#    as train_eye does. Measured 2026-11-02: it read pictures through the Eye
#    inside the runner for 20+ minutes a turn (its usual turn was 75 minutes),
#    so the runner wrote nothing for minutes at a time and every other step
#    waited. In the child the same body runs, on the seconds the runner
#    measured, with a fleet of the same models built from the roster — the
#    chat asks models by name and nothing else of the fleet. The child never
#    writes the store: the fleet is built through a quiet tag network that
#    keeps nothing (the runner's fleet already registered every model), and
#    the coding worker, which reads the store and the tree, is not built.
#    When the child ends, the memory the Eye took ends with it.
#  User intention (Andrew, 2026-11-02 01:01): "do the fix" — move train_chat
#    out of the runner, as train_eye was. Andrew, 2026-10-08 ("go on with 3"):
#    a long, heavy body runs in a child so the runner keeps beating.
# ============================================================================
from __future__ import annotations


class _QuietStore:
    """Intention: what the fleet writes as it enlists a model, kept nowhere — the runner's fleet already wrote it."""

    def assert_fact(self, *args, **kwargs) -> str:
        """Intention: accept the registration and keep nothing."""
        return ""


class QuietTagnet:
    """The tag network a child's fleet is built with: it registers nothing and writes nothing.

    Intention: the fleet only needs it to enlist models (register, and a
    store to say "is a model"); choosing among models by weight is the
    runner's work, and the chat names the model it asks.
    """

    def __init__(self) -> None:
        """Intention: a store that keeps nothing."""
        self.store = _QuietStore()

    def register(self, name: str) -> None:
        """Intention: nothing to register in a child."""
        return None


class ChildFleet:
    """The runner's models, built again in the child from the roster."""

    @staticmethod
    def build(root, state, assemble=None):
        """Intention: the fleet the roster makes, through the quiet tag network, with no coding worker."""
        if assemble is None:
            from warp2.models.roster import assemble
        built = assemble(root, QuietTagnet(), state=state, with_worker=False)
        return built["fleet"]


class ChatInChild:
    """The chat's learning turn (train_chat), as a callable that crosses into a child process."""

    def __init__(self, root, state, seconds: float) -> None:
        """Intention: only paths and the seconds the runner measured for this turn, so it can be sent to a spawned child."""
        self.root, self.state, self.seconds = str(root), str(state), float(seconds)

    def __call__(self) -> dict:
        """Intention: the very same turn the runner ran inline, with the runner's seconds and the same models."""
        from warp2.work.side.asked_child import ChildShared
        from warp2.work.side.chat import ChatStep
        shared = ChildShared(self.root, self.state, "")
        shared.loop.fleet = ChildFleet.build(self.root, self.state)
        step = ChatStep(shared)
        step.given = self.seconds
        said = step.body()
        return {**said, "in_child": True}
