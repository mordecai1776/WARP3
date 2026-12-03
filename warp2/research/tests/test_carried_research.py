# WARP3/warp2/research/tests/test_carried_research.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_carried_research.py
#  Used by   : pytest.
#  Uses      : warp2/research/carried.py.
#  Description:
#    Research dropped in state/research_inbox/ is stated once, in the shape of
#    the warp's own findings, and never again.
#  User intention (Andrew, 2026-10-01): "store the research in the kg for later".
# ============================================================================
from __future__ import annotations

import json

from warp2.research.carried import carry_in


class _Store:
    """Intention: records what would be stated - AND ANSWERS IT BACK.

    Intention (BUILD_LOG 2510): a source's confidence is measured now, from what the store knows about the source
    at the moment the edge is written (warp2/store/sureness.py), so a stand-in that only swallowed facts made the
    measurement raise and the whole batch read as a file that could not be carried. It answers `current` the way
    the real store does - the facts it was told, filtered - which also means this test now exercises the
    measurement instead of stepping around it.
    """

    def __init__(self) -> None:
        self.facts = []

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None, confidence=None):
        self.facts.append((subject, relation, obj, attr, value))
        self.said = {"subject": subject, "relation": relation, "object": obj, "attr": attr, "value": value,
                     "confidence": confidence}

    def current(self, subject=None, relation=None, obj=None, attr=None):
        """Intention: the facts told so far that match what is asked for, as rows of the real store's shape."""
        rows = []
        for held, told, to, name, value in self.facts:
            if subject is not None and held != subject:
                continue
            if relation is not None and told != relation:
                continue
            if obj is not None and to != obj:
                continue
            if attr is not None and name != attr:
                continue
            rows.append({"subject": held, "relation": told, "object": to, "attr": name, "value": value,
                         "key": f"{held}|{told}|{to}|{name}", "proof": None})
        return rows


def test_a_batch_is_carried_in_once_in_the_findings_shape(tmp_path):
    """Intention: one finding with a method and a source becomes kind/question/derives/supports facts, and a second pass states nothing."""
    inbox = tmp_path / "research_inbox"
    inbox.mkdir()
    (inbox / "b.json").write_text(json.dumps({"findings": [{
        "question": "how to prune without losing ability", "summary": "fold the removed node into its stand-in",
        "methods": [{"name": "neuron merging", "definition": "compensate pruned neurons"}],
        "sources": [{"url": "https://arxiv.org/abs/2010.13160", "title": "Neuron Merging"}]}]}))
    store = _Store()
    made = carry_in(store, tmp_path)
    assert len(made) == 1 and made[0].startswith("finding:")
    rels = {(f[1], f[3]) for f in store.facts}
    assert ("has", "kind") in rels and ("derives", None) in rels and ("supports", None) in rels
    # Intention (2510): the source's own confidence, measured - a source carried in with a title and no bytes kept
    # is "not known", the bottom step of the ladder across the range, and not the 700 a setting used to hand out.
    assert store.said["relation"] == "supports" and store.said["confidence"] == 167
    assert carry_in(_Store(), tmp_path) == []
