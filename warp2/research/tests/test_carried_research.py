# WARP2/warp2/research/tests/test_carried_research.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/tests/test_carried_research.py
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
    """Intention: records what would be stated."""

    def __init__(self) -> None:
        self.facts = []

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None, confidence=None):
        self.facts.append((subject, relation, obj, attr, value))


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
    assert carry_in(_Store(), tmp_path) == []
