# WARP3/warp2/make/tests/test_the_agents_ask_models_in_plain_json.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_the_agents_ask_models_in_plain_json.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/make/agents/{kg_plan,wiring,proposal}.py; warp2/tags/dehydrate.py (trees).
#  Description:
#    BUILD_LOG 2647. The three agents that asked a model to answer in dehydrated tags ask in plain words for
#    plain JSON: no tag is in what the model is sent, a JSON answer is read, and an answer that still comes as
#    tags is read too.
#  User intention (Andrew, 2026-12-04 18:51): "the dehydrated tags should just need to be hydrated they should
#    not need a adapter and trying to use then in the dehydrated form with anything other than the eye will
#    just make them do worse."
# ============================================================================
"""Models are asked in plain words and answer in plain JSON; the warp makes the tags."""
from __future__ import annotations

import json

from warp2.make.agents import kg_plan, proposal, wiring
from warp2.tags.dehydrate import trees


class _Fleet:
    """Intention: a stand-in fleet that answers with what it is handed and keeps what it was asked."""

    def __init__(self, answer: str) -> None:
        self.answer, self.asked = answer, []

    def ask(self, model, prompt):
        self.asked.append(prompt)
        return self.answer

    def names(self):
        return ["small"]


KNOWN = "- priority queue: a queue by rank\n- shortest path queue: a queue for paths\n- heap: a tree in an array"


def test_the_wiring_plan_is_asked_for_and_read_as_json():
    """Intention: no tag in the ask; the JSON facts between offered concepts are the plan."""
    fleet = _Fleet('Here it is: [{"subject": "priority queue", "relation": "supports", "object": "shortest path queue"}]')
    text, why = wiring.ask(fleet, "small", "", KNOWN)
    assert why == "" and json.loads(text) == [{"object": "shortest path queue", "relation": "supports",
                                               "subject": "priority queue"}]
    assert not trees(fleet.asked[0].split(KNOWN)[1].replace("[]", "")), "the ask still shows a tag form"


def test_a_wiring_plan_that_still_comes_as_tags_is_read():
    """Intention: an answer in the old form is not wasted."""
    text, why = wiring.ask(_Fleet('[[supports "shortest path queue"] "priority queue"]'), "small", "", KNOWN)
    assert why == "" and json.loads(text)[0]["relation"] == "supports"


def test_a_proposal_is_asked_for_and_read_as_json():
    """Intention: one JSON object with the project, what it is for, and its areas."""
    said = json.dumps({"project": "header_help", "for": "help files carry their header",
                       "areas": [{"name": "read_headers", "for": "read a file's header"}]})
    fleet = _Fleet("Sure.\n" + said)
    text, why = proposal.ask(fleet, "small", "headers", "")
    assert why == "" and json.loads(text)["project"] == "header_help"
    assert "[[" not in fleet.asked[0]
    tagged, why = proposal.ask(_Fleet('[[project header_help] proposal]\n[[for "help files carry their header"] header_help]\n'
                                      '[[area read_headers] header_help]\n[[for "read a header"] read_headers]'),
                               "small", "headers", "")
    assert why == "" and json.loads(tagged)["project"] == "header_help"


def test_the_kg_plan_is_asked_for_and_read_as_json(monkeypatch):
    """Intention: the planned facts come from a JSON list; a list with one bad row scores the model by its share."""
    monkeypatch.setattr(kg_plan, "who", lambda fleet, ledger, role: "small")
    fleet = _Fleet('[{"subject": "priority queue", "relation": "depends_on", "object": "heap"}, {"subject": "x"}]')
    got = kg_plan.call(fleet, None, "work", "a queue was made", "", "queue.py")
    assert got == {"model": "small", "facts": [("priority queue", "depends_on", "heap")]}
    assert "[[" not in fleet.asked[0] and "JSON list" in fleet.asked[0]
