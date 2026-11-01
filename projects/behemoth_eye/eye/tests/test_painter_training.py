"""Painter objectives, round validation, source balance, and live round wiring."""
from pathlib import Path
import hashlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.value_loss import value_loss
from behemoth_eye.eye.painter_training import balanced, frozen_paths, image_errors, validation_paths
from behemoth_eye.eye.warp_pictures import EyePictures, SIZE_SWEEP


def test_spatial_loss_backpropagates_and_inverse_has_the_same_objective():
    actual = torch.randn(3, 192, requires_grad=True)
    wanted = torch.randn(3, 192)
    mse = (actual - wanted).square().mean(1)
    assert torch.equal(value_loss(actual, wanted), mse)
    loss = value_loss(actual, wanted, (3, 8, 8))
    assert torch.all(loss > mse)
    assert torch.equal(loss, value_loss(-actual, -wanted, (3, 8, 8)))
    assert torch.equal(value_loss(wanted, wanted, (3, 8, 8)), torch.zeros(3))
    loss.mean().backward()
    assert torch.isfinite(actual.grad).all() and actual.grad.abs().sum() > 0


def test_finished_image_loss_matches_training_loss():
    rng = np.random.default_rng(8)
    a, b = rng.random((8, 8, 3)), rng.random((8, 8, 3))
    parts = image_errors(a, b)
    tensors = [torch.tensor(p.transpose(2, 0, 1).reshape(1, -1)) for p in (a, b)]
    assert float(value_loss(*tensors, (3, 8, 8))) == pytest.approx(
        parts['pixel'] + 0.25 * (parts['edge'] + parts['coarse']))


def test_holdout_rotates_without_splitting_duplicate_bytes(tmp_path):
    paths = []
    for i in range(11):
        path = tmp_path / f'{i}.png'
        path.write_bytes(bytes([i]))
        paths.append(str(path))
    copy = tmp_path / 'copy.png'
    copy.write_bytes(bytes([0]))
    paths.append(str(copy))
    held = [set(validation_paths(paths, turn)) for turn in range(5)]
    assert set.union(*held) == set(paths)
    assert sum(map(len, held)) == len(paths)
    assert all((paths[0] in h) == (str(copy) in h) for h in held)
    assert all(validation_paths(paths, turn) == validation_paths(list(reversed(paths)), turn)
               for turn in range(5))
    assert validation_paths(paths[:5]) == []


def test_frozen_corpus_is_new_content_fixed_and_groups_duplicate_bytes(tmp_path):
    paths = []
    for i in range(11):
        path = tmp_path / f'new-{i}.png'
        path.write_bytes(bytes([i]))
        paths.append(str(path))
    duplicate = tmp_path / 'duplicate.png'
    duplicate.write_bytes(Path(paths[0]).read_bytes())
    paths.append(str(duplicate))
    known = tmp_path / 'known.png'
    known.write_bytes(Path(paths[1]).read_bytes())

    selected = frozen_paths(paths, [str(known)])
    assert selected
    assert paths[1] not in selected
    assert (paths[0] in selected) == (str(duplicate) in selected)
    assert frozen_paths(list(reversed(paths)), [str(known)], selected) == selected


def test_prepare_practice_persists_frozen_corpus_and_excludes_it_from_rotation(tmp_path):
    paths = []
    for i in range(10):
        path = tmp_path / f'{i}.png'
        path.write_bytes(bytes([i]))
        paths.append(str(path))
    model = object.__new__(EyePictures)
    model.state = tmp_path
    model.longest, model.size_trials, model.size_errors = 64, {}, {}
    model.seen, model.frozen_eval = {}, {}
    first = model.prepare_practice(paths, round_no=0, subject='cat')
    second = model.prepare_practice(list(reversed(paths)), round_no=1, subject='cat')
    assert first['frozen_paths'] == second['frozen_paths'] == model.frozen_eval['cat']
    assert {Path(p).stem for p in first['frozen_paths']}.isdisjoint(
        {hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in first['validation_paths']})
    assert {Path(p).stem for p in second['frozen_paths']}.isdisjoint(
        {hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in second['validation_paths']})


def test_frozen_eval_paths_survive_checkpoint_roundtrip(tmp_path, monkeypatch):
    import json
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(WarpEye, 'for_state', lambda *a, **kw: warp)
    source = tmp_path / 'original.png'
    source.write_bytes(b'original image bytes')
    snapshot = tmp_path / 'transactions' / 'painter-eval' / f'{__import__("hashlib").sha256(source.read_bytes()).hexdigest()}.image'
    snapshot.parent.mkdir(parents=True)
    snapshot.write_bytes(source.read_bytes())
    note = tmp_path / 'picture.json'
    note.write_text(json.dumps({'model_id': EyePictures.model_id, 'state': str(tmp_path),
                                'frozen_eval': {'cat': [str(snapshot)]},
                                'painter_training_version': 2}))
    loaded = EyePictures.load(note)
    assert loaded.frozen_eval == {'cat': [str(snapshot)]}
    source.write_bytes(b'changed source file')
    assert snapshot.read_bytes() == b'original image bytes'


def test_balance_uses_every_picture_preserves_total_weight_and_confidence():
    items = [{'subject': 'cat', 'source': 'large', 'rate': 1., 'id': i} for i in range(20)]
    items += [{'subject': 'dog', 'source': 'small', 'rate': w, 'id': 20+i} for i, w in enumerate((1., 2.))]
    result = balanced(items)
    assert sorted(i['id'] for i in result) == list(range(22))
    assert result[0]['subject'] != result[1]['subject']
    assert sum(i['rate'] for i in result) == pytest.approx(23.)
    small = [i for i in result if i['subject'] == 'dog']
    assert small[1]['rate'] / small[0]['rate'] == pytest.approx(2.)
    assert small[0]['rate'] > result[0]['rate']
    assert items[0]['rate'] == 1.


def test_holdout_never_reenters_painter_through_replay(tmp_path):
    paths = []
    for i in range(10):
        path = tmp_path / f'{i}.png'
        path.write_bytes(bytes([i]))
        paths.append(str(path))
    model = object.__new__(EyePictures)
    model.longest, model.updates = 8, 0
    model.seen = {'cat': paths}
    model.warp = SimpleNamespace(eye=SimpleNamespace(master=None),
              master_practice=SimpleNamespace(practice=lambda *a, **kw: {}))
    model._draw_condition = lambda *a: np.ones(256)
    opened, batches = [], []
    model._picture = lambda path, size: (opened.append(path), np.zeros((3, 8, 8)))
    model._paint_many = lambda items: batches.extend(items)
    held = validation_paths(paths)
    frozen = tmp_path / 'frozen' / f'{hashlib.sha256(Path(paths[0]).read_bytes()).hexdigest()}.image'
    frozen.parent.mkdir()
    frozen.write_bytes(Path(paths[0]).read_bytes())
    said = model.practice('cat', fresh=[[p, 0.7, 0.5] for p in paths], validation=held,
                          frozen=[str(frozen)])
    frozen_digest = frozen.stem
    assert set(opened).isdisjoint(held)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() != frozen_digest for p in opened)
    assert set(opened) == set(paths) - set(held) - {paths[0]}
    assert said['painted fresh'] == len(opened) and said['drawn again'] == 0
    assert len(batches) == len(opened) and all(b['rate'] == 0.7 for b in batches)


def test_round_uses_same_size_and_validation_across_resume(tmp_path, monkeypatch):
    import json
    import warp2.ask.picture_round as rounds
    calls = []
    class Model:
        def practice(self, subject, longest=0, fresh=None, validation=None, sources=None):
            calls.append((longest, validation, fresh))
            return {}
        def draw_errors(self, tag, paths, size=None):
            raise AssertionError('quality assessment should be used')
        def assess_painters(self, tag, paths, size=None):
            calls.append((size, paths))
            return {'plain': .1}
    model = Model()
    state = {'subject': 'cat', 'size': [], 'measure_size': [96, 96], 'times': {},
             'fresh': [['train', 1., .5]], 'painter_plan': {'training_size': 96, 'validation_paths': ['held']}}
    state = json.loads(json.dumps(state))
    monkeypatch.setattr(rounds, '_model', lambda learning: model)
    assert rounds._measured_each(model, 'cat', ['held'], state) == {'plain': .1}
    rounds._practise(model, state)
    rounds._measured_each(model, 'cat', ['held'], state)
    assert calls == [([96, 96], ['held']), (96, ['held'], [['train', 1., .5]]), ([96, 96], ['held'])]


def test_round_practice_excludes_frozen_references_too():
    import warp2.ask.picture_round as rounds
    calls = []
    class Model:
        def practice(self, subject, validation=None, frozen=None, fresh=None):
            calls.append((validation, frozen, fresh))
            return {}
    state = {'subject': 'cat', 'times': {}, 'fresh': [['new', 1., .2]],
             'painter_plan': {'training_size': 64, 'validation_paths': ['rotating'],
                              'frozen_paths': ['permanent']}}
    rounds._practise(Model(), state)
    assert calls == [(['rotating', 'permanent'], ['permanent'], [['new', 1., .2]])]


def test_size_statistics_only_advance_when_a_round_is_recorded():
    model = object.__new__(EyePictures)
    model.longest, model.size_trials, model.size_errors = 64, {}, {}
    for side in SIZE_SWEEP:
        assert model._next_training_size() == side
        model.record_size_error(side, side / 1000)
    assert model._next_training_size() == 128
    for _ in range(30):
        side = model._next_training_size()
        model.record_size_error(side, side / 1000)
    assert all(model.size_trials[str(side)] > 1 for side in SIZE_SWEEP)
    assert model._next_training_size(512) == 512


def test_quality_selection_reports_structure_and_bounded_reader_guidance(tmp_path):
    from PIL import Image
    reference = np.zeros((8, 8, 3), dtype=np.uint8)
    reference[:, :4] = 255
    path = tmp_path / 'shape.png'
    Image.fromarray(reference).save(path)
    model = object.__new__(EyePictures)
    model.longest, model.seen = 8, {'cat': [str(path)]}
    target = reference.astype(float) / 255.
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs={'cat': True}),
            heads=SimpleNamespace(take=lambda kind, pixels, meta: pixels),
            readings=lambda pixels, names: ({'cat': 0.6}, None))
    model.warp = SimpleNamespace(eye=eye, best=None, painters={
        'shape': SimpleNamespace(paint=lambda *a, **kw: target),
        'blur': SimpleNamespace(paint=lambda *a, **kw: np.full_like(target, 0.5))})
    model._draw_condition = lambda *args: np.ones(256)
    scores = model.assess_painters('cat', [str(path)])
    assert scores['shape'] < scores['blur']
    metric = model.quality_metrics['shape']
    assert metric['structure'] == 0 and metric['reader'] == pytest.approx(.8)
    assert scores['shape'] == pytest.approx(.004)
    assert all(0 <= m['score'] - m['structure'] <= .02 for m in model.quality_metrics.values())
    assert model.assess_painters('cat', []) == {'shape': None, 'blur': None}


@pytest.mark.parametrize('plain', [True, False])
def test_real_painters_train_spatial_objective_and_restore(plain):
    from behemoth_eye.eye.painter import Painter, pair_back
    torch.manual_seed(42)
    painter = Painter(3, 'cpu', plain=plain)
    target = np.zeros((3, 8, 8))
    target[:, :, :4] = 1.
    before = painter.paint('shape', 8, 8, seed=7)
    said = painter.learn_many([{'subject': 'shape', 'picture': target, 'passes': 3, 'seed': 7}])
    after = painter.paint('shape', 8, 8, seed=7)
    assert said['steps'] > 0 and np.isfinite(after).all()
    assert not np.array_equal(before, after)
    painter.pair = pair_back(painter.pair.kept(), 'cpu')
    assert np.allclose(painter.paint('shape', 8, 8, seed=7), after)


def test_web_source_balance_groups_sites_instead_of_individual_urls():
    from warp2.ask.picture_round import _reference_source
    assert _reference_source({'source': {'url': 'https://a.org/a.png'}}) == 'a.org'
    assert _reference_source({'source': {'url': 'https://a.org/b.png'}}) == 'a.org'
    assert _reference_source({'source': {'dataset': 'cats/dogs', 'row': 1}}) == 'dataset:cats/dogs'
    assert _reference_source({'source': None}) == 'unknown'


@pytest.mark.skipif(not torch.cuda.is_available(), reason='CUDA not available')
@pytest.mark.parametrize('plain', [True, False])
def test_cuda_painter_spatial_step(plain):
    from behemoth_eye.eye.painter import Painter
    painter = Painter(3, 'cuda', plain=plain)
    target = np.zeros((3, 8, 8))
    target[:, :4, :] = 1.
    said = painter.learn_many([{'subject': 'shape', 'picture': target, 'passes': 1}])
    torch.cuda.synchronize()
    assert np.isfinite(said['normal']['loss'])
    assert np.isfinite(painter.paint('shape', 8, 8)).all()


def test_spatial_objective_is_kept_in_the_pop_ability_probe():
    from behemoth_eye.pairs.pop_net import PopNet
    from behemoth_eye.pairs.fronts import VECTOR
    net = PopNet('test:spatial probe', 192, VECTOR, 'cpu', width=8)
    x = torch.randn(12, 8)
    target = torch.rand(12, 192) * 2 - 1
    said = net.learn_values(x, target, keep=3, value_shape=(3, 8, 8))
    held_inputs, loss_of, *_ = net.probe.batches()[-1]
    assert held_inputs.shape == (3, 8) and said['each'].shape == (12,)
    indices = [int(torch.where((x == row).all(1))[0][0]) for row in held_inputs]
    logits = net.model(held_inputs)
    expected = value_loss(torch.tanh(logits.float()), target[indices], (3, 8, 8)).mean()
    assert torch.allclose(loss_of(logits), expected)


def test_weigh_pins_validation_but_keeps_all_eye_lessons(tmp_path, monkeypatch):
    from PIL import Image
    import warp2.ask.picture_round as rounds
    from warp2.ask.visual import _digest
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / 'projects' / 'centering_image'))
    refs = {}
    for i in range(10):
        path = tmp_path / f'{i}.png'
        Image.new('RGB', (8, 8), (i*20, 30, 90)).save(path)
        refs[str(i)] = {'id': str(i), 'subject': 'cat', 'status': 'confirmed',
                       'path': str(path), 'digest': _digest(path), 'source': {'dataset': 'cats'}}
    measurements = []
    class Model:
        longest = alone = 64
        def train_example(self, example, weight=1, paint=True):
            pass
        def practice(self, subject, fresh=None):
            pass
        def prepare_practice(self, paths, round_no, longest):
            return {'training_size': 96, 'validation_paths': validation_paths(paths, round_no)}
        def draw_error(self, *a, **kw):
            return .1
        def draw_errors(self, tag, paths, size=None):
            measurements.append((paths, size))
            return {'plain': .1}
    model = Model()
    monkeypatch.setattr(rounds, '_model', lambda learning: model)
    learning = SimpleNamespace(state=tmp_path, path=tmp_path / 'refs.json',
        stop=SimpleNamespace(raised=lambda: False),
        _load=lambda: {'references': refs, 'attempts': {}},
        _weighed=lambda *args: [{'weight': 1.} for _ in refs])
    state = rounds.start('cat', 1)
    rounds.PictureRound(learning)._weigh(state)
    assert len(state['queue']) == len(state['by_label']['cat']) == 10
    assert len(state['measured_on']) == 2
    assert measurements == [(state['measured_on'], [96, 96])]
    assert set(state['painter_sources'].values()) == {'dataset:cats'}


def test_checkpoint_migrates_statistics_without_losing_history(tmp_path, monkeypatch):
    import json
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(WarpEye, 'for_state', lambda *a, **kw: warp)
    path = tmp_path / 'picture.json'
    old = {'model_id': EyePictures.model_id, 'state': str(tmp_path), 'updates': 30,
           'seen': {'cat': ['cat.png']}, 'size_trials': {'64': 10}, 'size_errors': {'64': .02}}
    path.write_text(json.dumps(old))
    model = EyePictures.load(path)
    assert model.updates == 30 and model.seen == {'cat': ['cat.png']}
    assert model.size_trials == model.size_errors == {}
    model.record_size_error(48, .1)
    model.save(path)
    restored = EyePictures.load(path)
    assert restored.size_trials == {'48': 1} and restored.size_errors == {'48': .1}
