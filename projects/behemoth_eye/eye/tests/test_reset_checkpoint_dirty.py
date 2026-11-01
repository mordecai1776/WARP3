# Pathway   : Eye / native helper resets / saved pair invalidation.
# Used by   : pytest.
# Uses      : keeping.py, Eye, PopNet._revive; torch, pytest.
# Description: a real reset changes a saved pair even without another training batch.
# User intention: retain learned state and prevent silent checkpoint generation mixing.
"""Read the actual saved pair bytes after a counter-neutral native revival."""
import pytest
import torch

from projects.behemoth_eye.eye import Eye, keeping
from projects.behemoth_eye.pairs.pop_pair import PopPair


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
        net.importance.levels=[torch.ones(model.node_bank_size) for _ in range(model.max_levels)]
        net.importance.levels[0][index]=0.
    target=tmp_path/'eye.pt'
    keeping.save(eye,target)
    pair_file=tmp_path/keeping.PAIRS/keeping.pair_file('fixture-reset')
    original=pair_file.read_bytes()
    counters=(pair.normal.batches,pair.inverse.batches,pair.seen)
    getattr(net,helper)()
    assert counters==(pair.normal.batches,pair.inverse.batches,pair.seen)
    assert bool((model.level_zero.weight[index]!=0).any())
    keeping.save(eye,target)
    saved=torch.load(pair_file,weights_only=False,map_location='cpu')
    torch.testing.assert_close(saved[stream]['growth']['state_dict']['level_zero.weight'][index],
        model.level_zero.weight[index],rtol=0,atol=0)
    assert pair_file.read_bytes()!=original
    after=pair_file.read_bytes()
    getattr(net,helper)()  # A healthy pair needs no second reset or rewrite.
    keeping.save(eye,target)
    assert pair_file.read_bytes()==after
    restored=PopPair.restore(saved,'cpu')
    assert keeping._fingerprint(restored)==keeping._fingerprint(pair)
    for side in ('normal','inverse'):
        saved[side].pop('checkpoint_revision',None)
    legacy=PopPair.restore(saved,'cpu')
    assert legacy.normal.checkpoint_revision==legacy.inverse.checkpoint_revision==0
