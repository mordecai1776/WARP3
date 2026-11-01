"""Cross-complexity comparisons are equal-depth before adaptation."""
from spot import deep


def test_common_phase_catches_every_cell_up_to_the_exact_same_step():
    live = [
        {"tag": "segment", "step": 100},
        {"tag": "hypercube", "step": 170},
    ]
    share, weights, total, phase = deep._pass_plan(215, 147, live, {}, {})
    assert phase == "equal"
    assert share == {"segment": 115, "hypercube": 45}
    assert total == 160
    assert weights == {"segment": 1.0, "hypercube": 1.0}
    assert {sp["step"] + share[sp["tag"]] for sp in live} == {215}


def test_selected_deep_tracks_stay_equal_after_the_common_depth():
    live = [{"tag": "a", "step": deep.COMMON_DEPTH_TARGET}]
    share, _weights, total, phase = deep._pass_plan(
        deep.COMMON_DEPTH_TARGET + 1000, deep.COMMON_DEPTH_TARGET,
        live, {}, {}, force_equal=True)
    assert phase == "deep-equal"
    assert share == {"a": 1000}
    assert total == 1000


def _selection_rows(seeds=2, figures=("segment", "triangle", "cube",
                                      "octahedron", "hypercube4",
                                      "hypercube5")):
    rows = []
    for n in (1, 2):
        for fig in figures:
            for k in range(seeds):
                rows.append({
                    "step": deep.COMMON_DEPTH_TARGET,
                    "n_nodes": n,
                    "batch_size": deep.GRID_BATCH_SIZE,
                    "truth": fig,
                    "arm": "ladder",
                    "seed_index": k,
                    "mem_finds_image_excess": 0.2 + 0.1 * n,
                    "test_false_alarm_ratio": 0.4 - 0.1 * n,
                    # Deliberately make the scientifically worse learner look
                    # perfect on every premise metric. Selection must ignore
                    # all three.
                    "grade": 1.0 if n == 1 else -1.0,
                    "angle_grade": 1.0 if n == 1 else -1.0,
                    "reform_excess": 1.0 if n == 1 else -1.0,
                })
    return rows


def test_deep_architecture_selection_never_reads_ruler_results():
    picked = deep._select_deep_architecture(_selection_rows(), 6, 2)
    assert picked["selected"]["n_nodes"] == 2
    assert "ruler" in picked["rule"] and "excluded" in picked["rule"]
    assert "reform" in picked["rule"]


def test_deep_selection_requires_every_seed_before_it_will_choose():
    """A width with three of four seeds measured is not yet a result.

    v8 selected from single cells because there was only ever one. With a
    replicate axis, choosing before the seeds are in would be choosing the
    luckiest draw — the exact failure the axis was added to prevent.
    """
    import pytest
    rows = _selection_rows(seeds=2)
    with pytest.raises(RuntimeError):
        deep._select_deep_architecture(rows, 6, 4)


def test_deep_selection_ignores_the_angle_arm():
    """Arm figures run at one width only and must not steer the ladder.

    Left in, they would both inflate the figure count for that one width and
    let figures no other width ever trained decide the deep architecture.
    """
    rows = _selection_rows()
    for fig in ("cross4", "cross5", "simplex4"):
        for k in range(2):
            rows.append({
                "step": deep.COMMON_DEPTH_TARGET,
                "n_nodes": 1, "batch_size": deep.GRID_BATCH_SIZE,
                "truth": fig, "arm": "angle", "seed_index": k,
                # Loud enough to flip the answer if it were ever counted.
                "mem_finds_image_excess": 9.0,
                "test_false_alarm_ratio": 0.0,
            })
    picked = deep._select_deep_architecture(rows, 6, 2)
    assert picked["selected"]["n_nodes"] == 2
    assert all(c["figures"] == 6 for c in picked["candidates"])


def test_the_training_axis_is_the_whole_ladder_with_no_holes():
    """EVERY REGULAR FIGURE STANDS ON ITS OWN, and every one of them is
    trained. Andrew 2026-08-02: "all the platonic solids and the sphere and the
    2d images should stand on their own."

    This used to assert the last trained figure was hypercube5, back when
    training was a six-figure "spanning subset" — which left the tetrahedron,
    icosahedron and dodecahedron untrained, three of the five Platonic solids,
    and every 4D/5D/6D family but the hypercube. A ladder read across gaps is
    not a ladder, so the assertion is now that there are no gaps.
    """
    from spot import solids
    assert tuple(solids.TRAIN_FIGURES) == tuple(solids.ALL_FIGURES)
    dims = [solids.dimension(name) for name in solids.TRAIN_FIGURES]
    assert min(dims) == 1 and max(dims) >= 6
    assert set(dims) >= {1, 2, 3, 4, 5, 6}
    # all five Platonic solids, the sphere, the circle, and the 2D polygons
    for f in solids.SOLIDS + solids.CURVED + solids.PRIMITIVES + solids.POLYGONS:
        assert f in solids.TRAIN_FIGURES, f


def test_node_axis_starts_at_one_and_increases_by_one():
    order = deep._grid_order(
        ["segment", "triangle", "cube", "hypercube4", "hypercube5"],
        deep.GRID_MAX_NODES, deep.GRID_SEEDS)
    nodes = [n for _fi, _solid, n, _k in order]
    assert sorted(set(nodes)) == list(range(1, deep.GRID_MAX_NODES + 1))
    assert nodes == sorted(nodes)                 # node is the outer loop


def test_every_cell_gets_every_seed_and_the_seeds_are_the_inner_loop():
    """The replicate axis is real, and a cell's seeds land together.

    v8 wrote a figure index into a field called "replica" while running each
    cell exactly once, so 1,167 rows advertised replicates that did not exist.
    This is the guard that the axis is now what its name says.
    """
    solids = ["segment", "triangle", "cube"]
    order = deep._grid_order(solids, deep.GRID_MAX_NODES, deep.GRID_SEEDS)
    assert len(order) == (deep.GRID_MAX_NODES * len(solids)
                          * deep.GRID_SEEDS)
    # every (node, figure) cell carries the complete set of seeds
    per_cell = {}
    for fi, _solid, n, k in order:
        per_cell.setdefault((n, fi), []).append(k)
    assert all(sorted(v) == list(range(deep.GRID_SEEDS))
               for v in per_cell.values())
    # and they are contiguous, so an interrupted run leaves whole cells
    assert [k for _fi, _s, _n, k in order[:deep.GRID_SEEDS]] == list(
        range(deep.GRID_SEEDS))


def test_the_batch_axis_is_retired_to_a_single_value():
    """Batch explained no variance across 1,152 v8 measurements.

    Kept as a named constant rather than deleted, so the decision is visible
    and reversible instead of being an absence nobody can see.
    """
    assert deep.GRID_BATCH_SIZE == 1
    assert not hasattr(deep, "GRID_MAX_BATCH")


def test_the_common_depth_must_land_on_a_rung():
    """FAIL AT LAUNCH, NOT AT THE TRANSITION.

    `_pass_plan` switches phase on `rung <= COMMON_DEPTH_TARGET` and
    `_select_deep_architecture` then looks for rows at exactly that step. If no
    rung lands on it, every cell steps past, the selection finds nothing, and
    the run dies with "the grid is incomplete" — after the entire equal stage
    has trained. On the registered budget that is days of GPU time before the
    failure is visible. It was found by a real launch of run_deep with edited
    constants, which is the only way it could have been found.
    """
    import pytest
    from spot import deep
    # the shipped shape is sound
    assert deep.check_run_shape() == deep.ladder(
        deep.TARGET_STEPS, deep.RUNGS_PER_DECADE)
    assert deep.COMMON_DEPTH_TARGET in deep.check_run_shape()
    # and a shape that would have crashed mid-run is refused at the door
    with pytest.raises(ValueError, match="not a rung"):
        deep.check_run_shape(steps=300, per_decade=2, common=150)
    with pytest.raises(ValueError, match="below TARGET_STEPS"):
        deep.check_run_shape(steps=1000, per_decade=6, common=1000)


def test_a_protocol_change_retires_the_previous_experiment(tmp_path):
    """CAUGHT ON A LIVE RUN, 2026-07-30.

    v9 launched and adopted v8's session id `20260727T115113`, because
    experiment.json was still in the local run directory. Everything downstream
    keys on the session: the report filters by it, the per-cell keys collide
    across the batch->seed axis change, and `_select_deep_architecture` would
    have chosen the deep architecture from v8's 96 rows sitting at exactly the
    common depth — an experiment with a different batch axis and no reform.

    The session id was added to stop runs being interleaved. It could not do
    that while it outlived the protocol change that makes two runs
    incomparable.
    """
    import json
    import time
    from spot import deep

    d = tmp_path / "deep"
    d.mkdir()
    (d / "experiment.json").write_text(json.dumps({
        "session": "20260727T115113",
        "started_epoch": time.time() - 3 * 86400,
        "depth_unit": "positive_examples"}))
    (d / "rung_report.jsonl").write_text(
        json.dumps({"session": "20260727T115113", "step": 10000}) + "\n")

    session, started = deep._experiment_identity(d, fingerprint="v9")
    assert session != "20260727T115113", "the old session absorbed the new run"
    assert abs(time.time() - started) < 30, "the elapsed clock was inherited"
    assert not (d / "rung_report.jsonl").is_file(), \
        "two protocols would share one append-only report"

    # DEHYDRATE, NEVER DELETE — the previous run is moved aside intact.
    retired = list((d / "_retired_experiments").glob("*"))
    assert len(retired) == 1
    assert (retired[0] / "rung_report.jsonl").is_file()
    assert (retired[0] / "experiment.json").is_file()
    assert "different protocol" in (retired[0] / "WHY.txt").read_text()


def test_the_same_protocol_still_resumes_its_own_session(tmp_path):
    """The identity must survive an ordinary restart, which is the whole
    reason it is persisted — only a PROTOCOL change may break it."""
    from spot import deep
    d = tmp_path / "deep"
    d.mkdir()
    first = deep._experiment_identity(d, fingerprint="same")
    second = deep._experiment_identity(d, fingerprint="same")
    assert first == second
    assert not (d / "_retired_experiments").exists()


def test_the_fingerprint_moves_when_the_grid_shape_does(tmp_path):
    """A config change alone is not the only thing that makes two runs
    incomparable — the batch->seed swap changed no cfg field for a cell that
    was already batch 1."""
    from spot import deep
    d = tmp_path / "deep"
    d.mkdir()
    a, _ = deep._experiment_identity(d, fingerprint="sha|4|1|4|3|4|100000|10000|6")
    b, _ = deep._experiment_identity(d, fingerprint="sha|4|1|2|3|4|100000|10000|6")
    assert a != b, "a different grid shape kept the same session"
    # AND THE IDS MUST DIFFER EVEN IN THE SAME SECOND. A bare timestamp is not
    # an identity: this test generated two sessions inside one second and they
    # collided, which is the very thing the retirement exists to prevent. The
    # id now carries four hex digits of the fingerprint.
    assert a.split("-")[-1] != b.split("-")[-1]
    assert len(list((d / "_retired_experiments").glob("*"))) == 1
