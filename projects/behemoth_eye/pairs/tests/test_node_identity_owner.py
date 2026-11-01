# WARP2/projects/behemoth_eye/pairs/tests/test_node_identity_owner.py
# Pathway   : Eye / identity owner / committed effects and checkpoint drift.
# Used by   : pytest.
# Uses      : pairs/node_identity_owner.py; types, copy, json, pytest.
# Description: commit/read/checkpoint boundaries protect learned connection identities.
# User intention: preserve node hierarchies and learned connections during growth.
"""No live observer or production checkpoint is used by these checks."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from projects.behemoth_eye.pairs.node_identity_owner import NodeIdentityOwner


class _Mask:
    """Intention: a minimal mask lets cursor/schema cases avoid neural allocation."""

    def __init__(self, rows=None):
        """Intention: two levels and two slots, with one initial active node."""
        self.rows = rows if rows is not None else [[1., 0.], [0., 0.]]
        self.shape = (len(self.rows), len(self.rows[0]))

    def tolist(self):
        """Intention: expose the same mask-reading interface as the native tensor."""
        return deepcopy(self.rows)


def _pair():
    """Intention: distinct normal/inverse models with matching physical slots."""
    return SimpleNamespace(**{s: SimpleNamespace(model=SimpleNamespace(active_mask=_Mask()))
                              for s in ("normal", "inverse")})


def _birth():
    """Intention: the committed add payload used by the controller."""
    return {"type": "edit_applied", "action": "add_node", "node_id": "L1_N0"}


def test_bootstrap_streams_and_committed_births_preserve_existing_ids():
    """Intention: reading after a committed birth preserves old columns and both streams."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    before = owner.identities(pair, "normal", ["L0_N0"], sequence=0)
    inverse = owner.identities(pair, "inverse", ["L0_N0"], sequence=0)
    assert before != inverse
    pair.normal.model.active_mask.rows[1][0] = 1.
    changed = owner.commit(pair, "normal", [_birth()], sequence=1)
    assert owner.identities(pair, "normal", ["L0_N0"], sequence=1) == before
    assert owner.identities(pair, "normal", ["L1_N0"], sequence=1) == tuple(changed["born"])


@pytest.mark.parametrize("sequence", [0, 2, True])
def test_skipped_duplicate_or_invalid_sequence_refuses_without_registry_change(sequence):
    """Intention: replay/gaps cannot publish identities under a new revision."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    before = owner.kept()
    with pytest.raises(ValueError):
        owner.commit(pair, "normal", [_birth()], sequence=sequence)
    assert owner.kept() == before


def test_missing_effect_or_extra_mask_change_refuses_publication_and_reads():
    """Intention: staged registry failure leaves metadata intact but blocks inconsistent model reads."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    before = owner.kept()
    pair.normal.model.active_mask.rows[1][0] = 1.
    pair.inverse.model.active_mask.rows[1][1] = 1.  # An undelivered second-stream effect.
    with pytest.raises(ValueError):
        owner.commit(pair, "normal", [_birth()], sequence=1)
    assert owner.kept() == before
    with pytest.raises(ValueError):
        owner.identities(pair, "normal", ["L0_N0"], sequence=0)


@pytest.mark.parametrize("change", ["replacement", "resize"])
def test_unmapped_model_rebuild_refuses_even_with_same_active_addresses(change):
    """Intention: a replaced model or larger bank cannot silently reuse connection columns."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    if change == "replacement":
        pair.normal.model = SimpleNamespace(active_mask=_Mask())
    else:
        pair.normal.model.active_mask = _Mask([[1., 0., 0.], [0., 0., 0.]])
    with pytest.raises(ValueError):
        owner.check(pair, sequence=0)


def test_checkpoint_requires_external_revision_and_binds_new_runtime_models():
    """Intention: roundtrip keeps identities, but wrong external revisions reject rollback."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    pair.normal.model.active_mask.rows[1][0] = 1.
    owner.commit(pair, "normal", [_birth()], sequence=1)
    kept = json.loads(json.dumps(owner.checkpoint(pair, sequence=1)))
    back = NodeIdentityOwner.restore(deepcopy(pair), kept, expected_sequence=1)
    assert back.kept() == owner.kept()
    for revision in (0, 2, True):
        with pytest.raises(ValueError):
            NodeIdentityOwner.restore(pair, kept, expected_sequence=revision)


def test_review_only_batch_does_not_advance_revision():
    """Intention: speculative favorable reviews do not become committed identities."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    event = {**_birth(), "type": "edit_reviewed", "accepted": True}
    with pytest.raises(ValueError):
        owner.commit(pair, "normal", [event], sequence=1)
    assert owner.sequence == 0


def test_checkpoint_save_refuses_undelivered_active_mask_change():
    """Intention: metadata cannot be saved as if an unobserved birth were committed."""
    pair = _pair()
    owner = NodeIdentityOwner(pair)
    pair.normal.model.active_mask.rows[1][0] = 1.
    with pytest.raises(ValueError):
        owner.checkpoint(pair, sequence=0)


def test_native_pair_add_and_prune_effects_cross_explicit_commit_boundary():
    """Intention: real model receipts and mask changes agree without attaching a live hook."""
    from projects.behemoth_eye.pairs.fronts import VECTOR
    from projects.behemoth_eye.pairs.pop_pair import PopPair
    from adaptive_layers.group_graph import EditProposal

    pair = PopPair("test:identity-owner", ["is", "is not"], VECTOR, "cpu", width=8)
    owner = NodeIdentityOwner(pair)
    model = pair.normal.model
    model._build_graph_state()
    group = next(iter(model.last_graph_state.groups.values()))
    effect = model.apply_edit(EditProposal("add_node", group.group_id, 0, 1., "test", {}))
    assert effect is not None
    owner.commit(pair, "normal", [{"type": "edit_applied", **effect}], sequence=1)
    birth = owner.identities(pair, "normal", [effect["node_id"]], sequence=1)[0]
    model._build_graph_state()
    death = model.apply_edit(EditProposal("prune_node", "no-group", 0, 1., "test",
                                         {"target_node_id": effect["node_id"]}))
    assert death is not None
    owner.commit(pair, "normal", [{"type": "edit_applied", **death}], sequence=2)
    owner.check(pair, sequence=2)
    assert birth in owner.registry.retired
