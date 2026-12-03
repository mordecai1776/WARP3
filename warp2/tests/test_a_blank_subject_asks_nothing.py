# WARP3/warp2/tests/test_a_blank_subject_asks_nothing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_a_blank_subject_asks_nothing.py
#  Used by   : CHECK_FIXES.bat, run by hand or by the builders.
#  Uses      : warp2/store/unstated.py, warp2/store/questions.py,
#              warp2/store/schema.py (the same gate every fact passes).
#  Description:
#    A unit of work with no thing named must not end the web lane. Seen
#    2026-11-17/18 in state/lanes/web.log: loop.obligation_context ->
#    Unstated.working_intention -> note_to_ask -> Questions.ask asserted a
#    "derives" fact with an empty object, the schema refused it, and the whole
#    lane died and was started again, over and over (BUILD_LOG 1811a).
#  User intention (Andrew, 2026-09-07):
#    "When user intention is not known it needs to make a note to ask and use
#    the best known practice for the situation." A blank subject has nothing
#    to ask about, so the work goes on and nothing is asked.
# ============================================================================
from __future__ import annotations

from warp2.store import schema
from warp2.store.questions import Questions
from warp2.store.unstated import Unstated


class _Store:
    """Intention: a store that checks every fact through the real schema gate and keeps them, nothing more."""

    def __init__(self) -> None:
        """Intention: start with no facts."""
        self.facts = []

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None, **_):
        """Intention: refuse what the real store refuses; keep the rest."""
        schema.validate({"subject": subject, "relation": relation, "object": obj, "key": attr})
        self.facts.append((subject, relation, obj, attr, value))
        return str(len(self.facts))

    def current(self, **_):
        """Intention: nothing is stated about anything here."""
        return []


class _Needs:
    """Intention: research raised is only counted."""

    def __init__(self) -> None:
        """Intention: no needs yet."""
        self.raised = []

    def raise_need(self, about, question, seed=""):
        """Intention: keep the need and name it."""
        self.raised.append(about)
        return {"need": f"need:{len(self.raised)}"}


def _unstated():
    """Intention: Unstated wired to the gate-checking store."""
    store = _Store()
    return Unstated(store, Questions(store), _Needs()), store


def test_a_blank_subject_asks_nothing_and_does_not_raise():
    """Intention: the old code raised SchemaError here; now no note is made and the answer still comes."""
    unstated, store = _unstated()
    for blank in ("", "   "):
        said = unstated.working_intention(blank, kind="research")
        assert said["asked"] == ""
        assert said["source"] in ("practice", "unknown")
    assert store.facts == []


def test_a_named_subject_is_still_asked_about():
    """Intention: the guard is only for a blank subject - a real thing still gets its note to ask."""
    unstated, store = _unstated()
    said = unstated.working_intention("warp2/work/loop.py", kind="build")
    assert said["asked"].startswith("question:")
    assert ("derives" in [f[1] for f in store.facts])
