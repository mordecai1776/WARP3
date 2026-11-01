# WARP2/projects/behemoth_eye/eye/tests/test_quality_reference_identity.py
# Pathway   : WARP2 / Eye / painter diagnostics / evaluated reference identity.
# Used by   : pytest.
# Uses      : eye/warp_pictures.py; Pillow, numpy, hashlib, types.
# Description: actual assessment retains explicit seeds and byte-bound matches.
# User intention: record what was measured without inventing a held-out gain.
import hashlib
from types import SimpleNamespace

import numpy as np
from PIL import Image

from behemoth_eye.eye.warp_pictures import EyePictures


def test_quality_retains_seed_and_nearest_reference_bytes(tmp_path):
    paths=[]
    for name, value in [('black',0),('white',255)]:
        p=tmp_path/(name+'.png')
        Image.fromarray(np.full((4,4,3),value,dtype=np.uint8)).save(p)
        paths.append(str(p))
    calls=[]
    class Drawer:
        def paint(self, subject, high, wide, seed, conditioning):
            calls.append(seed)
            return np.full((high,wide,3),0.0 if seed==7 else 1.0,dtype=np.float32)
    model=SimpleNamespace(longest=4,subject_of=lambda tag:'fixture',
        _draw_condition=lambda tag,subject:None,seen={},
        eye=SimpleNamespace(concepts=SimpleNamespace(pairs={})),
        warp=SimpleNamespace(painters={'fixture':Drawer()},best=None))
    scores=EyePictures.assess_painters(model,'fixture',paths,seeds=(7,19),size=(4,4))
    metric=model.quality_metrics['fixture']
    assert calls==[7,19]
    assert scores=={'fixture':0.0}
    assert {k:metric[k] for k in ('pixel','edge','coarse','structure','score')}==dict.fromkeys(('pixel','edge','coarse','structure','score'),0.0)
    assert metric['reader'] is None and metric['size']==[4,4]
    evidence=metric['evaluation']
    assert evidence['record_kind']=='painter_diagnostic'
    assert evidence['evaluation_split']=='unspecified'
    assert evidence['seeds']==[7,19]
    refs=[{'path':p,'sha256':hashlib.sha256(open(p,'rb').read()).hexdigest()} for p in paths]
    assert evidence['references']==refs
    assert [r['reference'] for r in evidence['per_seed']]==refs
    assert [r['seed'] for r in evidence['per_seed']]==[7,19]
    assert all(r['errors']['edge']==0.0 for r in evidence['per_seed'])
    Image.fromarray(np.full((4,4,3),127,dtype=np.uint8)).save(paths[0])
    assert evidence['references'][0]['sha256']==refs[0]['sha256']
