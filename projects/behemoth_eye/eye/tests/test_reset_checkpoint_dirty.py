# Pathway   : Eye / native helper resets / saved pair invalidation.
# Used by   : pytest.
# Uses      : keeping.py, Eye, PopNet._revive, held_small/door.py (read_beside, SMALL); torch, pytest.
# Description: a real reset changes a saved pair even without another training batch.
# User intention: retain learned state and prevent silent checkpoint generation mixing.
"""Read the actual saved pair bytes after a counter-neutral native revival."""
import pytest
import torch

from projects.behemoth_eye.eye import Eye, keeping
from projects.behemoth_eye.pairs.pop_pair import PopPair
from projects.behemoth_eye.eye.held_small.door import SMALL, read_beside


@pytest.mark.parametrize('stream', ['normal', 'inverse'])
@pytest.mark.parametrize('helper', ['_revive', '_refresh_dormant', '_keep_one'])
def test_native_revival_is_saved_without_new_training_counters(tmp_path, stream, helper):
    """Intention: both streams save reinitialized weights and leave no-op saves unchanged."""
    eye=Eye(slots=4,device='cpu')
    eye.concepts.add_synthetic('fixture-reset','isolated test')
    pair=eye.concepts.pairs['fixture-reset'].pair
    net=getattr(pair,stream)
    model=net.model
    index=int(torch.where(model.active_mask[0]>.5)[0][0])
    with torch.no_grad():
        model.level_zero.weight[index].zero_()
        model.level_zero.bias[index].zero_()
        model.classifier.weight[:,index].zero_()
        if helper=='_keep_one':
            model.active_mask.zero_()
    if helper=='_refresh_dormant':
        # Intention (2026-11-24, Andrew: "only be starting off with one node in every model"): a pair starts at one node,
        # and a dormant node is only quiet beside another - so a second node is grown here for the quiet one to be weighed against.
        other=1-index
        model.active_mask[0,other]=1.
        with torch.no_grad():
            model.level_zero.weight[other].normal_()
        net.importance.levels=[torch.ones(model.node_bank_size) for _ in range(model.max_levels)]
        net.importance.levels[0][index]=0.
    target=tmp_path/'eye.pt'
    keeping.save(eye,target)
    pair_file=tmp_path/keeping.PAIRS/keeping.pair_file('fixture-reset')
    # Intention (2026-11-21: the Eye from its book alone): the pair is kept only small - its kept form is what is read.
    small=tmp_path/SMALL/(pair_file.stem+'.tags')
    original=small.read_bytes()
    counters=(pair.normal.batches,pair.inverse.batches,pair.seen)
    getattr(net,helper)()
    assert counters==(pair.normal.batches,pair.inverse.batches,pair.seen)
    assert bool((model.level_zero.weight[index]!=0).any())
    keeping.save(eye,target)
    saved=read_beside(pair_file)
    torch.testing.assert_close(saved[stream]['growth']['state_dict']['level_zero.weight'][index],
        model.level_zero.weight[index],rtol=0,atol=0)
    assert small.read_bytes()!=original
    after=small.read_bytes()
    getattr(net,helper)()  # A healthy pair needs no second reset or rewrite.
    keeping.save(eye,target)
    assert small.read_bytes()==after
    restored=PopPair.restore(saved,'cpu')
    assert keeping._fingerprint(restored)==keeping._fingerprint(pair)
    for side in ('normal','inverse'):
        saved[side].pop('checkpoint_revision',None)
    legacy=PopPair.restore(saved,'cpu')
    assert legacy.normal.checkpoint_revision==legacy.inverse.checkpoint_revision==0


def test_a_pair_at_one_node_has_no_dormant_node_to_refresh():
    """Intention (2026-11-24): Andrew's design starts every network at one node; that one node is never "the quietest of several",
    so refresh_dormant leaves it alone (a network with NO node is _keep_one's work) and nothing is marked to save."""
    eye=Eye(slots=4,device='cpu')
    eye.concepts.add_synthetic('fixture-one','isolated test')
    net=eye.concepts.pairs['fixture-one'].pair.normal
    model=net.model
    assert int((model.active_mask[0]>.5).sum())==1
    net.importance.levels=[torch.zeros(model.node_bank_size) for _ in range(model.max_levels)]
    before=net.checkpoint_revision
    net._refresh_dormant()
    assert net.checkpoint_revision==before
    assert not [e for e in net.events if e.get('type')=='node_refreshed']
