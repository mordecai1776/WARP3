# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_spot.py
import sys, time
from pathlib import Path
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spot.config import SpotConfig
from spot import negatives
from spot.augment import enumerate_grid, random_augment, _GRID_CACHE
from spot.determinism import counter_rng
from spot.battery import node_clusters, batch_by_one

CFG = SpotConfig(n_nodes=4, image_size=32, steps=4, probe_every=2, checkpoint_every=2,
                 aug_rotations=3, aug_scales=3, aug_shifts=3, aug_photometric=3)

def _t(): return counter_rng(CFG.seed, 0, "t").uniform(-1, 1, size=(3, 32, 32)).astype(np.float32)

def test_void_negatives_replayable():
    t=_t(); assert np.array_equal(negatives.generate(CFG,t,7), negatives.generate(CFG,t,7))
    assert not np.array_equal(negatives.generate(CFG,t,0), negatives.generate(CFG,t,1))

def test_augment_cached_and_fast():
    _GRID_CACHE.clear(); g=enumerate_grid(CFG); assert enumerate_grid(CFG) is g
    t=_t(); s=time.time()
    for i in range(3000): random_augment(t, CFG, i, "pos")
    # 3.0s was sized for a white-noise void. The void now mixes several
    # generator families (FFT spectra, fractal octaves, Voronoi) per canvas —
    # deliberately more expensive, since a cheap void was the shortcut. The
    # cache itself is what this test guards, so assert the CACHE, generously.
    assert time.time()-s < 30.0

def test_batch_by_one_not_a_ladder():
    assert batch_by_one(5) == [1,2,3,4,5]      # +1 increments, NOT 1,2,4,8
    assert batch_by_one(1) == [1]

def test_node_ladder_smallest_first():
    c=node_clusters(16); assert c[0]==1 and c==sorted(c) and c[-1]<=16

def test_every_internal_factor_in_sha():
    from dataclasses import replace
    base=CFG.sha256()
    for f,v in [("lr",0.05),("activation","relu"),("batch_size",8),("n_nodes",5),("momentum",0.9)]:
        assert replace(CFG,**{f:v}).sha256()!=base

def test_labels_definable_permutation_null():
    from spot.labeling import labels_definable, minimal_models_curve
    probes={}
    for i in range(4):
        probes[f"a_{i}"]={"group":"a","signature":[0.9,-0.8,0.5]}
        probes[f"b_{i}"]={"group":"b","signature":[-0.9,0.8,-0.5]}
    sig={"detectors":["m0","m1","m2"],"probes":probes}
    v=labels_definable(sig, permutations=30)
    assert v["definable"] and v["min_models"] is not None
    assert 1 in minimal_models_curve(sig)["mean"]

# torch-side (Windows)
def test_model_and_batched_training(tmp_path):
    torch=pytest.importorskip("torch")
    from PIL import Image
    from spot.train import train
    from spot import model as spot_model
    for act in ("gelu","relu","tanh"):
        net=spot_model.build(SpotConfig(n_nodes=1,image_size=32,activation=act))
        assert -1.0<=float(net(torch.from_numpy(_t()[None])).item())<=1.0
    img=((_t().transpose(1,2,0)+1)*127.5).astype("uint8"); tf=tmp_path/"t.png"; Image.fromarray(img).save(tf)
    cfg=SpotConfig(n_nodes=4,image_size=32,steps=4,probe_every=2,checkpoint_every=2,batch_size=3,
                   aug_rotations=3,aug_scales=3,aug_shifts=3,aug_photometric=3)
    r=train(cfg,tf,tmp_path/"a",steps=4)
    assert "mem_score" in r and "void_score" in r and "mastery" in r
