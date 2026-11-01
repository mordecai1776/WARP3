# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_ensemble.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_ensemble.py
#  Used by   : pytest.
#  Uses      : spot/{ensemble,scene,reform,smear,model,config}.py.
#  Description:
#    THE COMBINED-MODEL READING, PINNED AT BOTH ENDS.
#
#    `owner_share` is the ensemble's headline: on a scene containing figure X,
#    how often does X's own model outscore all five others on X's own strokes.
#    It has two endpoints and both must hold before the number means anything.
#
#      six identical models  -> 0.00 and fully tied.  NOT 1.00 for whichever
#                               figure the loop listed first. `np.argmax`
#                               returns the first maximum, so this is the
#                               default behaviour and it manufactures a perfect
#                               result out of models that are indistinguishable.
#                               `zones.auc` shipped this exact bug once.
#      six perfect oracles   -> 1.00. If the ceiling is unreachable the floor
#                               being right proves nothing.
#
#    And the null in between: six independent noise maps must land at chance,
#    which is 1/M and is carried in the row so nobody has to remember M.
#  User intention (Andrew 2026-07-30): "We should also do test with combined
#    models."
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from spot import ensemble, reform, scene, smear
from spot.config import SpotConfig

# THE ROSTER IS THE REGISTRY, never a second copy. A hardcoded list here went
# stale the moment circle and sphere were trained, and a test that asserts an
# out-of-date roster fails for the wrong reason.
from spot.solids import TRAIN_FIGURES as FIGURES
M = len(FIGURES)


def _zones(figure="cube", counter=7):
    return scene.build(SpotConfig(), figure, counter, "test-ensemble")[1]


def _oracles(z, owner):
    """The owner is perfect; every other model correctly sees none of its own
    figure in this scene and says so. The ceiling."""
    ms = np.full((M,) + z.shape, -1.0)
    ms[owner] = np.where(z == scene.LABEL, 1.0, -1.0)
    return ms


# --------------------------------------------------------------------------
#  THE FLOOR — six models that are the same detector
# --------------------------------------------------------------------------

def test_identical_models_score_zero_not_one():
    """The loop-order trap, stated as a test."""
    z = _zones()
    one = np.random.default_rng(0).normal(size=z.shape)
    ms = np.stack([one] * M)
    a = ensemble.attribution(ms, z, owner=2)
    assert a["owner_share"] == 0.0
    assert a["tied_share"] == 1.0
    assert ensemble.agreement(ms)["agreement"] == pytest.approx(1.0)


def test_identical_models_score_zero_for_every_owner():
    """Not just for the owner that happens not to be index 0."""
    z = _zones()
    one = np.random.default_rng(1).normal(size=z.shape)
    ms = np.stack([one] * M)
    for owner in range(M):
        assert ensemble.attribution(ms, z, owner)["owner_share"] == 0.0


# --------------------------------------------------------------------------
#  THE CEILING — six models that have genuinely learned different figures
# --------------------------------------------------------------------------

@pytest.mark.parametrize("owner", range(M))
def test_perfect_oracles_reach_one(owner):
    z = _zones(FIGURES[owner])
    a = ensemble.attribution(_oracles(z, owner), z, owner)
    assert a["owner_share"] == 1.0
    assert a["tied_share"] == 0.0


def test_a_working_ensemble_makes_agreement_UNDEFINED_not_low():
    """The endpoint that is easy to state backwards, so it is stated here.

    A perfect ensemble does NOT produce six maps with low mutual correlation.
    It produces ONE map and five silences: a model that has genuinely learned
    the octahedron has nothing to say about a scene containing only a cube, so
    its map is constant and its correlation with anything is undefined rather
    than zero. `agreement` must return None and count the flat maps, because
    calling that 0.0 would put the ideal result and pure noise on the same
    number. Read `agreement` and `flat_maps` together or not at all.
    """
    z = _zones()
    same = ensemble.agreement(np.stack([np.random.default_rng(0)
                                        .normal(size=z.shape)] * M))
    assert same["agreement"] > 0.99
    assert same["flat_maps"] == 0

    ideal = ensemble.agreement(_oracles(z, 2))
    assert ideal["agreement"] is None
    assert ideal["flat_maps"] == M - 1


# --------------------------------------------------------------------------
#  THE NULL IN BETWEEN
# --------------------------------------------------------------------------

def test_independent_models_land_at_chance():
    z = _zones()
    ms = np.stack([np.random.default_rng(i).normal(size=z.shape)
                   for i in range(M)])
    a = ensemble.attribution(ms, z, owner=2)
    assert a["chance"] == pytest.approx(1.0 / M, abs=1e-4)
    assert a["owner_share"] == pytest.approx(1.0 / M, abs=0.06)
    assert abs(ensemble.agreement(ms)["agreement"]) < 0.05


# --------------------------------------------------------------------------
#  THE JOINT MAP, ON THE SAME SCALE AS A SINGLE MODEL
# --------------------------------------------------------------------------

def test_combined_map_of_oracles_re_forms_exactly():
    """Owner minus best rival must land on the reform ceiling, so that
    "combined is sharper than alone" is a comparison of like with like."""
    z = _zones()
    c = ensemble.combined_map(_oracles(z, 2), owner=2)
    d = reform.average([(c, z)])
    assert d["reform"] == pytest.approx(1.0, abs=1e-6)
    m = smear.measure(d["reform"], d["reform_fidelity"], [z], stroke_px=3.0)
    assert m["smear_stroke_widths"] == 0.0


def test_combined_map_of_identical_models_is_flat():
    """Six identical models carry no joint information, and the joint map must
    say so rather than inheriting the shared response."""
    z = _zones()
    one = np.random.default_rng(0).normal(size=z.shape)
    c = ensemble.combined_map(np.stack([one] * M), owner=2)
    assert np.allclose(c, 0.0)


# --------------------------------------------------------------------------
#  THE PLUMBING — real nets, real forward pass
# --------------------------------------------------------------------------

def test_one_loud_model_cannot_take_the_whole_picture():
    """Output gain is not concept.

    Six untrained nets differ in output spread by ~9x, and under a raw argmax
    one of them claimed half of every claimed pixel. The concept map must rank
    each model against its OWN spread, or it is a picture of which net has the
    largest gain.
    """
    z = _zones()
    rng = np.random.default_rng(3)
    base = [rng.normal(size=z.shape) for _ in range(M)]
    # One model with both a larger spread AND a higher offset — which is what a
    # net with more output gain actually looks like, and why scaling alone made
    # too weak a fixture: zero-mean noise times ten only wins where it happens
    # to be positive.
    ms = np.stack([b * 10.0 + 3.0 if i == 4 else b
                   for i, b in enumerate(base)])

    raw, _ = ensemble.concept_layers(ms, standardise=False)
    std, _ = ensemble.concept_layers(ms, standardise=True)

    def biggest(idx):
        c = idx[idx >= 0]
        return np.bincount(c, minlength=M).max() / max(1, c.size)

    # THE BAR IS WHAT WAS MEASURED, NOT A ROUND NUMBER. On six real untrained
    # nets the raw argmax gave one model 51.3% of claimed pixels and
    # standardising brought it to 25.9%. So the assertion is that the raw
    # picture is dominated well past the 1/6 it should sit at, and that
    # standardising roughly halves it — not that either hits an invented value.
    assert biggest(raw) > 0.5, "fixture should be dominated without the fix"
    assert biggest(std) < 0.6 * biggest(raw)
    assert biggest(std) < 0.35


def test_the_gate_is_on_the_raw_map_not_the_standardised_one():
    """A silent model must not be handed pixels by its own rescaling."""
    z = _zones()
    ms = np.full((M,) + z.shape, -0.5)
    ms[1] += np.random.default_rng(0).normal(scale=1e-6, size=z.shape)
    idx, _ = ensemble.concept_layers(ms)
    assert (idx < 0).all(), "nothing responds, so nothing may be claimed"


def _write_snapshot(deep, cell, figure, step, n_nodes=1, seed_index=0):
    """A snapshot on disk, shaped exactly like train.py writes one."""
    import dataclasses
    import torch
    from spot import model as spot_model
    # BUILT AT THE WIDTH IT DECLARES. Writing a default-width net under a
    # metadata claim of n_nodes=2 makes a snapshot that cannot exist, and the
    # load failure it causes is the fixture's fault, not the loader's.
    cfg = dataclasses.replace(SpotConfig(), n_nodes=n_nodes)
    d = deep / cell / "models"
    d.mkdir(parents=True, exist_ok=True)
    torch.save({"state": spot_model.build(cfg).state_dict(), "step": int(step),
                "truth": figure, "partner": "cube", "n_nodes": n_nodes,
                "batch_size": 1, "seed_index": seed_index, "seed": 7,
                "config_sha256": cfg.sha256()},
               d / f"step_{int(step):09d}.pt")


def test_partial_set_is_shown_not_withheld(tmp_path):
    """The reason this was rebuilt.

    Demanding all six figures at one exact rung meant a cell that stopped short
    on time left the panel blank with no way to tell early from broken.
    """
    for i, f in enumerate(FIGURES[:3]):
        _write_snapshot(tmp_path, f"c{i}", f, 1000)
    got = ensemble.latest_set(deep_dir=tmp_path)
    assert got is not None
    _nets, figures, _cfg, meta = got
    assert len(figures) == 3
    assert set(meta["missing"]) == set(FIGURES[3:])
    assert meta["mixed_depth"] is False


def test_one_model_alone_is_not_an_ensemble(tmp_path):
    _write_snapshot(tmp_path, "c0", "cube", 1000)
    assert ensemble.latest_set(deep_dir=tmp_path) is None


def test_deepest_snapshot_per_figure_wins(tmp_path):
    for i, f in enumerate(FIGURES[:2]):
        for step in (100, 1000, 10000):
            _write_snapshot(tmp_path, f"c{i}", f, step)
    meta = ensemble.latest_set(deep_dir=tmp_path)[3]
    assert set(meta["steps"].values()) == {10000}


def test_mixed_depths_are_flagged_not_hidden(tmp_path):
    """An ensemble of a cube at 100,000 and an octahedron at 147 measures
    DEPTH. It is still shown, but it must say so."""
    _write_snapshot(tmp_path, "c0", "cube", 100000)
    _write_snapshot(tmp_path, "c1", "octahedron", 147)
    meta = ensemble.latest_set(deep_dir=tmp_path)[3]
    assert meta["mixed_depth"] is True
    assert meta["steps"] == {"cube": 100000, "octahedron": 147}


def test_seed_replicates_are_not_merged(tmp_path):
    """Two rolls of the same die are not two concepts. Merging them would put
    one figure in the ensemble twice and misstate the chance level."""
    _write_snapshot(tmp_path, "a0", "cube", 1000, seed_index=0)
    _write_snapshot(tmp_path, "a1", "octahedron", 1000, seed_index=0)
    _write_snapshot(tmp_path, "b0", "cube", 1000, seed_index=1)
    _nets, figures, _cfg, meta = ensemble.latest_set(deep_dir=tmp_path)
    assert meta["seed_index"] == 0
    # LADDER ORDER, which is solids.ALL_FIGURES order — octahedron precedes
    # cube on the edge-count ladder. The list is built by filtering
    # TRAIN_FIGURES, so it follows the ladder rather than the write order.
    assert figures == ["octahedron", "cube"]


def test_node_widths_are_not_mixed(tmp_path):
    """Different architectures cannot be one ensemble; the fuller group wins."""
    _write_snapshot(tmp_path, "n1a", "cube", 1000, n_nodes=1)
    _write_snapshot(tmp_path, "n2a", "cube", 1000, n_nodes=2)
    _write_snapshot(tmp_path, "n2b", "octahedron", 1000, n_nodes=2)
    _write_snapshot(tmp_path, "n2c", "triangle", 1000, n_nodes=2)
    _nets, figures, cfg, meta = ensemble.latest_set(deep_dir=tmp_path)
    assert meta["n_nodes"] == 2
    assert cfg.n_nodes == 2
    assert len(figures) == 3


def test_the_snapshot_carries_the_replicate_axis():
    """`seed_index` was missing from the checkpoint entirely, so anything
    reading snapshots back could not tell four replicates apart."""
    import inspect
    from spot import train as train_mod
    assert '"seed_index": int(seed_index)' in inspect.getsource(train_mod)
    assert inspect.signature(
        train_mod.train).parameters["seed_index"].default == 0


def test_maps_runs_real_nets_and_has_an_untrained_control():
    cfg = SpotConfig()
    nets = ensemble.untrained_like(cfg, 3)
    canvas = scene.build(cfg, "cube", 7, "test-ensemble")[0]
    ms = ensemble.maps(nets, canvas)
    assert ms.shape[0] == 3
    assert ms.shape[-2:] == canvas.shape[-2:]
    # DIFFERENT SEEDS, or agreement is 1.0 for a reason that has nothing to do
    # with training and the control silently becomes the ceiling.
    assert not np.allclose(ms[0], ms[1])


# --------------------------------------------------------------------------
#  THE DISPLAY MUST KEEP UP WITH THE ROSTER
# --------------------------------------------------------------------------

def test_concept_palette_covers_the_roster():
    """One colour per model, or the tabs draw two concepts the same.

    The palette held six entries when the roster grew to eight, so hypercube4
    was drawn in segment's colour and hypercube5 in triangle's — on the two
    tabs whose whole content is WHICH MODEL claims a pixel. Nothing raised; the
    legend simply became false. This is the fifth place today where a roster was
    copied instead of read, so it is asserted rather than remembered.
    """
    from spot.solids import TRAIN_FIGURES
    assert len(ensemble.CONCEPT_RGB) >= len(TRAIN_FIGURES)
    assert len(set(ensemble.CONCEPT_RGB)) == len(ensemble.CONCEPT_RGB)


def test_short_names_cover_the_roster():
    """A missing short name overflows the grid's fixed-width columns."""
    from spot import report
    from spot.solids import TRAIN_FIGURES
    missing = [f for f in TRAIN_FIGURES if f not in report.SHORT]
    assert not missing, f"no short name for {missing}"
    assert all(len(report.SHORT[f]) <= 8 for f in TRAIN_FIGURES)


def test_snapshots_from_another_config_are_refused(tmp_path):
    """THE BUG A PERSON SAW AND NO TEST DID.

    Cell directories are sha-tagged but they all sit in one `deep/` folder, and
    the scanners glob `deep/*`. After the roster changed to eight figures the
    previous run's SIX-figure checkpoints were still on disk, still the deepest
    thing in their own directories, and were being loaded straight into the
    CONCEPT and PICTURES tabs — so the tabs kept drawing six figures because the
    models being drawn WERE the old six. Andrew reported it three times before
    it was found; nothing in the suite could see it.
    """
    import dataclasses
    import torch
    from spot import model as spot_model
    from spot.solids import TRAIN_FIGURES
    cfg = SpotConfig()
    for i, f in enumerate(TRAIN_FIGURES[:3]):
        d = tmp_path / f"stale{i}" / "models"
        d.mkdir(parents=True)
        torch.save({"state": spot_model.build(cfg).state_dict(), "step": 4000,
                    "truth": f, "partner": "cube", "n_nodes": 1,
                    "batch_size": 1, "seed_index": 0, "seed": 7,
                    # a config that is not the one running
                    "config_sha256": "0" * 64}, d / "step_000004000.pt")
    assert ensemble.latest_set(deep_dir=tmp_path) is None
    assert ensemble.all_sets(deep_dir=tmp_path) == []

    # and the same snapshots, correctly stamped, ARE accepted
    for i, f in enumerate(TRAIN_FIGURES[:3]):
        d = tmp_path / f"live{i}" / "models"
        d.mkdir(parents=True)
        torch.save({"state": spot_model.build(cfg).state_dict(), "step": 4000,
                    "truth": f, "partner": "cube", "n_nodes": 1,
                    "batch_size": 1, "seed_index": 0, "seed": 7,
                    "config_sha256": cfg.sha256()}, d / "step_000004000.pt")
    got = ensemble.latest_set(deep_dir=tmp_path)
    assert got is not None and len(got[1]) == 3


def test_a_snapshot_with_no_config_sha_is_refused(tmp_path):
    """It cannot say which experiment it belongs to, so it is not evidence
    about this one."""
    import torch
    from spot import model as spot_model
    cfg = SpotConfig()
    for i, f in enumerate(("cube", "octahedron")):
        d = tmp_path / f"old{i}" / "models"
        d.mkdir(parents=True)
        torch.save({"state": spot_model.build(cfg).state_dict(), "step": 100,
                    "truth": f, "partner": "cube", "n_nodes": 1,
                    "batch_size": 1}, d / "step_000000100.pt")
    assert ensemble.latest_set(deep_dir=tmp_path) is None


def test_the_test_section_spans_the_ladder_and_is_genuinely_unseen():
    """Two defects in one section, both visible only to a person.

    `[:3]` took the HEAD of ALL_FIGURES — polygon4, polygon5, polygon6 — so
    "figures no model has met" was represented by the three that look most
    alike, and the tetrahedron, the 4D/5D/6D polytopes and everything dense
    never appeared at all.

    And the exclusion dropped only TRAINED figures, so a partner could be shown
    under that caption while the models had met it as a training negative.
    """
    from spot import solids
    from spot.solids import TRAIN_FIGURES
    figs = list(TRAIN_FIGURES)
    scenes = ensemble._view_scenes(SpotConfig(), figs)
    test = [lab.split(" ")[0] for sec, _n, lab, _c in scenes if sec == "TEST"]
    assert test, "the TEST section is empty"

    # NO PARTNERS. Unseen means 'not trained' — every negative is void, so a
    # figure the grid does not train has genuinely never been met.
    met = set(figs)
    for f in test:
        assert f not in met, f"{f} is a partner or trained, not unseen"

    # THE UNSEEN SET IS THE PROBES NOW, and the probes are uniform prisms and
    # antiprisms — all three-dimensional. That is not a narrowing of the test,
    # it is the consequence of training the WHOLE ladder: there is no longer a
    # regular figure in any dimension that no model has met. So the span that
    # can still be asked for is complexity, not dimension.
    from spot.solids import PROBES
    assert all(f in PROBES for f in test), test
    edges = sorted(solids.counts(f)["edges"] for f in test)
    assert edges[-1] >= 2 * edges[0], f"TEST spans only edges {edges}"


# --------------------------------------------------------------------------
#  THE PANEL COUNT GROWS WITH THE ROSTER, NOT WITH ITS SQUARE
#
#  Andrew 2026-08-02: "The tabs need to be updated more than that."
#
#  Refreshing more often was only possible after bounding the pair set. Every
#  pair was 15 panels per photo at six models and 253 at twenty-three — about
#  1,400 PNGs per refresh across five photographs, which is both unreadable and
#  far too slow to do while the run is going.
# --------------------------------------------------------------------------

def test_the_pair_panels_are_bounded_so_the_view_can_be_refreshed():
    from spot import ensemble as E
    for M in (2, 6, 8, 23):
        ms = np.stack([np.random.default_rng(i).normal(size=(24, 24))
                       for i in range(M)])
        pairs = E.contested_pairs(ms, E.MAX_PAIRS)
        assert len(pairs) <= E.MAX_PAIRS, (M, len(pairs))
        assert all(len(p) == 2 and p[0] < p[1] < M for p in pairs), pairs
        assert len(set(pairs)) == len(pairs), "a pair was drawn twice"
    # the whole panel set is now LINEAR in the roster
    total = 23 + E.MAX_PAIRS + 1
    assert total < 60, total


def test_the_pairs_chosen_are_the_ones_that_actually_CONTEND():
    """A pair panel exists to show a DECISION. Two models that never both come
    near the top of the same pixel have no decision in them to look at, so
    picking the first N pairs would fill the tab with panels showing nothing."""
    from spot import ensemble as E
    rng = np.random.default_rng(0)
    H = W = 32
    base = rng.normal(size=(H, W))
    ms = np.stack([
        base + 0.001 * rng.normal(size=(H, W)),   # 0 and 1 contend closely
        base + 0.001 * rng.normal(size=(H, W)),
        rng.normal(size=(H, W)) - 8.0,            # 2 and 3 never near the top
        rng.normal(size=(H, W)) - 8.0,
    ])
    pairs = E.contested_pairs(ms, 1)
    assert pairs == [(0, 1)], pairs


def test_the_view_refresh_is_throttled_and_on_the_cell_path():
    """It has to fire DURING a pass — a valid set exists as soon as two cells
    at one width have landed — but not on every cell, or a fast stretch of the
    grid would spend its time drawing PNGs."""
    import inspect, time
    from spot import deep
    deep._view_last[0] = 0.0
    deep._view_cost[0] = 0.0
    assert deep._view_due() is True, "the first refresh must be free"
    assert deep._view_due() is False, "the throttle did not hold"
    # THE GAP IS SIZED FROM WHAT THE LAST REFRESH COST, so the view can never
    # take more than about 1/VIEW_COST_RATIO of the run on any machine. A fixed
    # number of seconds would be right on one box and wrong on the next.
    deep._view_done(time.time() - 30.0)          # pretend it took 30s
    assert deep._view_cost[0] >= 30.0
    deep._view_last[0] = time.time() - 100.0     # 100s ago
    assert deep._view_due() is False, "100s is not enough after a 30s refresh"
    deep._view_last[0] = time.time() - 400.0
    assert deep._view_due() is True, "400s is more than 10x a 30s refresh"
    src = inspect.getsource(deep.run_deep)
    assert "_view_due()" in src
    # inside the CELL loop, not only at the rung boundary
    assert src.index("_view_due()") < src.index("THE GRID, AFTER EVERY RUNG")
