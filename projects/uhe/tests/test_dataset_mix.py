from uhe.config import DataConfig, DecoderConfig
from uhe.data.dataset import UHEDataset, curriculum_content_size, frame_complexity_score
from uhe.data.modalities import build_binary_frame, frame_to_target
from uhe.data.generators.binary import (
    FileSamplerGenerator,
    RandomBytesGenerator,
    StructuredBytesGenerator,
)
from uhe.data.generators.real_image import (
    CustomFolderGenerator,
    HighResolutionGlobalImageGenerator,
    RealFeatureMapGenerator,
)
from uhe.overseer import (
    OverseerSignal,
    RefinementOverseerNetwork,
    apply_optimizer_adjustment,
    apply_training_shape_adjustment,
    train_global_overseer_from_batch,
    train_overseer_multi_run,
    mutate_overseer_config,
)
from uhe.tori_count import (
    ToriCountMetaNetwork,
    ToriCountSignal,
    denormalize_count,
    mutate_tori_count_config,
    normalize_count,
    train_tori_count_from_batch,
    train_tori_count_multi_run,
)
from uhe.sweep_tori import _configured_and_existing_tori_values
from uhe.trainer_alternating import _live_tori_count_signal


def test_training_mix_uses_real_image_binary_generators():
    data_cfg = DataConfig(
        epoch_samples=16,
        custom_image_dirs=[],
    )
    decoder_cfg = DecoderConfig(max_content_size=36864)

    dataset = UHEDataset(data_cfg, decoder_cfg, epoch=0, num_samples=16)

    selected_generators = [gen for _, gen in dataset._thresholds]
    assert not any(isinstance(gen, RandomBytesGenerator) for gen in selected_generators)
    assert isinstance(dataset._select_generator(0.05), RealFeatureMapGenerator)
    assert isinstance(dataset._select_generator(0.55), HighResolutionGlobalImageGenerator)


def test_file_sampler_fallback_is_structured_not_random(tmp_path):
    sampler = FileSamplerGenerator(
        scan_dirs=[str(tmp_path)],
        max_content_size=32,
        seed=0,
    )

    assert isinstance(sampler._fallback, StructuredBytesGenerator)
    assert not isinstance(sampler._fallback, RandomBytesGenerator)


def test_custom_images_use_raw_file_binary(tmp_path):
    from PIL import Image

    img_path = tmp_path / "sample.bmp"
    Image.new("RGB", (128, 96), color=(20, 40, 80)).save(img_path)

    gen = CustomFolderGenerator(str(tmp_path), seed=0, max_content_size=1024)
    frame = gen.generate()

    assert frame is not None
    assert frame.modality_name == "image"
    assert img_path.stat().st_size > 1024
    assert frame.content_shape == (img_path.stat().st_size,)
    assert len(frame.content_tensor) == img_path.stat().st_size
    assert frame.metadata_raw["source_width"] == 128.0
    assert frame.metadata_raw["source_height"] == 96.0
    assert frame.metadata_raw["raw_file_size"] == float(img_path.stat().st_size)


def test_custom_image_curriculum_starts_with_smaller_uncompressed_image_bytes(tmp_path):
    from PIL import Image

    img_path = tmp_path / "large.bmp"
    Image.new("RGB", (256, 128), color=(20, 90, 140)).save(img_path)

    early = CustomFolderGenerator(
        str(tmp_path),
        seed=0,
        max_content_size=4096,
        curriculum_progress=0.0,
        curriculum_start_image_size=32,
        curriculum_compressed_format_start=0.70,
    ).generate()
    middle = CustomFolderGenerator(
        str(tmp_path),
        seed=0,
        max_content_size=4096,
        curriculum_progress=0.80,
        curriculum_start_image_size=32,
        curriculum_compressed_format_start=0.70,
    ).generate()
    full = CustomFolderGenerator(
        str(tmp_path),
        seed=0,
        max_content_size=4096,
        curriculum_progress=1.0,
        curriculum_start_image_size=32,
        curriculum_compressed_format_start=0.70,
    ).generate()

    assert early is not None
    assert middle is not None
    assert full is not None
    assert early.metadata_raw["width"] == 32.0
    assert early.metadata_raw["height"] == 16.0
    assert early.metadata_raw["source_width"] == 256.0
    assert early.metadata_raw["source_height"] == 128.0
    assert early.metadata_raw["curriculum_encoded_format"] == "bmp"
    assert middle.metadata_raw["curriculum_encoded_format"] == "png"
    assert (early.content_tensor[:2] * 255).round().tolist() == [66.0, 77.0]
    assert len(full.content_tensor) == img_path.stat().st_size


def test_large_binary_targets_use_smooth_interleaved_passes():
    content = __import__("torch").linspace(0.0, 1.0, steps=100)
    f0 = build_binary_frame(
        "image",
        {"width": 10, "height": 10, "channels": 1, "bit_depth": 8, "format_id": 0,
         "pass_index": 0, "pass_count": 4},
        content,
        (100,),
    )
    f2 = build_binary_frame(
        "image",
        {"width": 10, "height": 10, "channels": 1, "bit_depth": 8, "format_id": 0,
         "pass_index": 2, "pass_count": 4},
        content,
        (100,),
    )

    _, _, t0 = frame_to_target(f0, 25)
    _, _, t2 = frame_to_target(f2, 25)

    assert not __import__("torch").allclose(t0, t2)
    assert __import__("torch").allclose(t0[:25], content[0::4])
    assert __import__("torch").allclose(t2[:25], content[2::4])


def test_dataset_large_raw_binary_uses_bounded_interleaved_pass_input(tmp_path):
    import torch
    from PIL import Image

    img_path = tmp_path / "large.bmp"
    Image.new("RGB", (256, 256), color=(50, 80, 120)).save(img_path)
    data_cfg = DataConfig(
        epoch_samples=1,
        custom_image_dirs=[str(tmp_path)],
    )
    decoder_cfg = DecoderConfig(max_content_size=1024)
    dataset = UHEDataset(data_cfg, decoder_cfg, epoch=0, num_samples=1)
    dataset._assignments = [0.99]

    raw_binary, _, _, content_target, mask = dataset[0]

    assert raw_binary.numel() <= 2 + 32 + 1024
    assert content_target.numel() == 1024
    assert 0 < int(mask.sum()) <= 1024


def test_curriculum_content_size_grows_with_accuracy():
    data_cfg = DataConfig(
        curriculum_enabled=True,
        curriculum_start_content_size=16,
        curriculum_accuracy_floor=0.10,
        curriculum_accuracy_ceiling=0.60,
    )
    decoder_cfg = DecoderConfig(max_content_size=128)

    low = curriculum_content_size(data_cfg, decoder_cfg, 0.10)
    mid = curriculum_content_size(data_cfg, decoder_cfg, 0.35)
    high = curriculum_content_size(data_cfg, decoder_cfg, 0.60)

    assert low == 16
    assert low < mid < high
    assert high == 128


def test_dataset_curriculum_limits_content_by_complexity_and_accuracy(tmp_path):
    from PIL import Image

    img_path = tmp_path / "curriculum.bmp"
    Image.new("RGB", (128, 128), color=(30, 70, 110)).save(img_path)
    data_cfg = DataConfig(
        epoch_samples=1,
        custom_image_dirs=[str(tmp_path)],
        curriculum_enabled=True,
        curriculum_start_content_size=128,
        curriculum_accuracy_floor=0.0,
        curriculum_accuracy_ceiling=1.0,
        curriculum_complexity_pressure=0.5,
    )
    decoder_cfg = DecoderConfig(max_content_size=1024)

    low_ds = UHEDataset(data_cfg, decoder_cfg, epoch=0, num_samples=1, curriculum_content_accuracy=0.0)
    high_ds = UHEDataset(data_cfg, decoder_cfg, epoch=0, num_samples=1, curriculum_content_accuracy=1.0)
    low_ds._assignments = [0.99]
    high_ds._assignments = [0.99]

    low_raw, _, _, _, low_mask = low_ds[0]
    high_raw, _, _, _, high_mask = high_ds[0]

    assert 0 < int(low_mask.sum()) <= 128
    assert int(low_mask.sum()) < int(high_mask.sum()) <= 1024
    assert low_raw.numel() < high_raw.numel()


def test_frame_complexity_score_increases_with_length_and_variation():
    import torch

    decoder_cfg = DecoderConfig(max_content_size=128)
    simple = build_binary_frame("image", {"width": 1, "height": 1}, torch.full((16,), 0.5), (16,))
    complex_frame = build_binary_frame(
        "image",
        {"width": 64, "height": 64, "pass_count": 8},
        torch.linspace(0.0, 1.0, steps=128),
        (128,),
    )

    assert frame_complexity_score(simple, decoder_cfg) < frame_complexity_score(complex_frame, decoder_cfg)


def test_overseer_emits_active_refinement_recommendations():
    from uhe.config import OverseerConfig

    overseer = RefinementOverseerNetwork(OverseerConfig())
    rec = overseer.recommend(OverseerSignal(
        epoch=1,
        num_tori=8,
        holo_content_pct=0.12,
        tori_content_pct=0.22,
        holo_metadata_acc=0.75,
        tori_metadata_acc=0.72,
        holo_modality_acc=1.0,
        tori_modality_acc=1.0,
        epoch_seconds=300.0,
    ))

    assert rec["active"] is True
    assert "smooth_pressures" in rec
    assert "recommendations" in rec
    assert rec["recommendations"]["learning_rate_scale"] > 0


def test_overseer_multi_run_uses_best_tested_result(tmp_path):
    from uhe.config import UHEConfig
    import torch

    sweep = tmp_path / "tori_sweep"
    for n, score in [(4, 0.15), (8, 0.25), (16, 0.20)]:
        rd = sweep / f"tori_{n:04d}"
        rd.mkdir(parents=True)
        (rd / "comparison.jsonl").write_text(
            '{"epoch": 1, "num_tori": %d, "holo_val_content_pct": 0.1, "tori_val_content_pct": %.3f, "tori_advantage_pp": 1.0}\n'
            % (n, score),
            encoding="utf-8",
        )
    cfg = UHEConfig()
    cfg.overseer.training_runs = 2
    cfg.overseer.training_epochs = 5
    best = train_overseer_multi_run(cfg, sweep, tmp_path / "overseer")

    assert best["selected_result"]["num_tori"] == 8
    assert "candidate_settings" in best
    assert best["persistent"] is True
    assert best["persistent_train_steps"] >= cfg.overseer.training_epochs
    assert (tmp_path / "overseer" / "overseer_best_result.json").exists()
    ckpt = torch.load(tmp_path / "overseer" / "overseer_best.pt", map_location="cpu", weights_only=False)
    assert "optimizer_state" in ckpt

    best2 = train_overseer_multi_run(cfg, sweep, tmp_path / "overseer")
    assert best2["persistent_train_steps"] > best["persistent_train_steps"]


def test_global_overseer_trains_persistently_from_live_batch(tmp_path):
    from uhe.config import UHEConfig
    import torch

    cfg = UHEConfig()
    out = tmp_path / "overseer"
    kwargs = {
        "modality_logits": torch.tensor([[1.0], [1.0]], dtype=torch.float32),
        "metadata_pred": torch.tensor([[0.1, 0.9], [0.2, 0.8]], dtype=torch.float32),
        "content_pred": torch.tensor([[0.1, 0.4, 0.8], [0.3, 0.7, 0.9]], dtype=torch.float32),
        "modality_target": torch.tensor([0, 0], dtype=torch.long),
        "metadata_target": torch.tensor([[0.1, 0.8], [0.25, 0.8]], dtype=torch.float32),
        "content_target": torch.tensor([[0.1, 0.5, 0.7], [0.2, 0.7, 1.0]], dtype=torch.float32),
        "content_mask": torch.ones(2, 3, dtype=torch.bool),
        "model_label": "holo",
        "epoch": 1,
        "num_tori": 8,
        "batch": 1,
        "total_batches": 2,
    }

    first = train_global_overseer_from_batch(cfg, out, **kwargs)
    second = train_global_overseer_from_batch(cfg, out, **{**kwargs, "batch": 2})

    assert first["source"] == "live_batch"
    assert second["persistent_train_steps"] == first["persistent_train_steps"] + 1
    ckpt = torch.load(out / "overseer_best.pt", map_location="cpu", weights_only=False)
    assert "optimizer_state" in ckpt
    assert ckpt["best"]["batch"] == 2
    assert (out / "overseer_live_training.jsonl").read_text(encoding="utf-8").count("\n") == 2


def test_overseer_can_mutate_its_own_settings():
    from uhe.config import OverseerConfig

    base = OverseerConfig()
    changed = mutate_overseer_config(base, 1)

    assert changed != base
    assert changed.learning_rate > 0
    assert changed.node_bank_size <= changed.max_nodes
    assert changed.initial_active_nodes <= changed.node_bank_size


def test_overseer_adjusts_optimizer_smoothly():
    import torch

    param = torch.nn.Parameter(torch.ones(1))
    opt = torch.optim.AdamW([param], lr=0.001)

    apply_optimizer_adjustment(opt, {"learning_rate_scale": 1.25})

    assert 0.001 < opt.param_groups[0]["lr"] <= 0.00105
    assert opt.param_groups[0]["meta_base_lr"] == 0.001


def test_overseer_adjusts_training_shape_smoothly(tmp_path):
    from uhe.config import UHEConfig

    cfg = UHEConfig()
    cfg.output.root = str(tmp_path)
    cfg.data.batch_size = 16
    cfg.data.epoch_samples = 10_000
    cfg.train.noise_ceiling = 0.20

    change = apply_training_shape_adjustment(
        cfg,
        OverseerSignal(
            epoch=1,
            num_tori=8,
            holo_content_pct=0.1,
            tori_content_pct=0.2,
            holo_metadata_acc=0.5,
            tori_metadata_acc=0.6,
            holo_modality_acc=1.0,
            tori_modality_acc=1.0,
            epoch_seconds=60.0,
        ),
        tmp_path,
    )

    assert change["active"] is True
    assert 1 <= cfg.data.batch_size <= 32
    assert abs(cfg.data.batch_size - 16) <= 2
    assert 2_000 <= cfg.data.epoch_samples <= 40_000
    assert abs(cfg.train.noise_ceiling - 0.20) <= 0.011


def test_tori_count_predicts_continuous_count():
    from uhe.config import ToriCountConfig

    cfg = ToriCountConfig(min_count=1, max_count=2048)
    model = ToriCountMetaNetwork(cfg)
    rec = model.recommend_count(ToriCountSignal(
        epoch=1,
        num_tori=16,
        holo_content_pct=0.1,
        tori_content_pct=0.2,
        tori_advantage_pp=10.0,
    ))

    assert cfg.min_count <= rec["predicted_count"] <= cfg.max_count
    assert denormalize_count(normalize_count(32, cfg), cfg) == 32


def test_tori_count_multi_run_uses_best_tested_result(tmp_path):
    from uhe.config import UHEConfig
    import torch

    sweep = tmp_path / "tori_sweep"
    for n, score in [(4, 0.1), (8, 0.4), (16, 0.2)]:
        rd = sweep / f"tori_{n:04d}"
        rd.mkdir(parents=True)
        (rd / "comparison.jsonl").write_text(
            '{"epoch": 1, "num_tori": %d, "holo_val_content_pct": 0.1, "tori_val_content_pct": %.3f, "tori_advantage_pp": 1.0}\n'
            % (n, score),
            encoding="utf-8",
        )

    cfg = UHEConfig()
    cfg.tori_count.training_runs = 2
    cfg.tori_count.training_epochs = 5
    best = train_tori_count_multi_run(cfg, sweep, tmp_path / "tori_count")

    assert best["best_available_tested_result"]["num_tori"] == 8
    assert "candidate_settings" in best
    assert best["persistent"] is True
    assert best["persistent_train_steps"] >= cfg.tori_count.training_epochs
    assert (tmp_path / "tori_count" / "tori_count_best.pt").exists()
    assert (tmp_path / "tori_count" / "tori_count_best_result.json").exists()
    ckpt = torch.load(tmp_path / "tori_count" / "tori_count_best.pt", map_location="cpu", weights_only=False)
    assert "optimizer_state" in ckpt

    best2 = train_tori_count_multi_run(cfg, sweep, tmp_path / "tori_count")
    assert best2["persistent_train_steps"] > best["persistent_train_steps"]


def test_tori_count_trains_persistently_from_live_batch(tmp_path):
    from uhe.config import UHEConfig
    import torch

    cfg = UHEConfig()
    out = tmp_path / "tori_count"
    signal = ToriCountSignal(
        epoch=1,
        num_tori=8,
        holo_content_pct=0.0,
        tori_content_pct=0.25,
        tori_advantage_pp=25.0,
        epoch_seconds=0.0,
    )

    first = train_tori_count_from_batch(cfg, out, signal=signal, batch=1, total_batches=2)
    second = train_tori_count_from_batch(cfg, out, signal=signal, batch=2, total_batches=2)

    assert first["source"] == "live_batch"
    assert second["persistent_train_steps"] == first["persistent_train_steps"] + 1
    ckpt = torch.load(out / "tori_count_best.pt", map_location="cpu", weights_only=False)
    assert "optimizer_state" in ckpt
    assert ckpt["best"]["batch"] == 2
    assert (out / "tori_count_live_training.jsonl").read_text(encoding="utf-8").count("\n") == 2


def test_live_tori_count_signal_is_built_for_holo_and_tori_batches():
    holo = _live_tori_count_signal(model_name="holo", epoch=1, num_tori=8, content_pct=0.25)
    tori = _live_tori_count_signal(model_name="tori", epoch=1, num_tori=8, content_pct=0.40)

    assert holo.holo_content_pct == 0.25
    assert holo.tori_content_pct == 0.0
    assert holo.tori_advantage_pp == -25.0
    assert tori.holo_content_pct == 0.0
    assert tori.tori_content_pct == 0.40
    assert tori.tori_advantage_pp == 40.0


def test_tori_count_can_mutate_its_own_settings():
    from uhe.config import ToriCountConfig

    base = ToriCountConfig()
    changed = mutate_tori_count_config(base, 1)

    assert changed != base
    assert changed.learning_rate > 0
    assert changed.node_bank_size <= changed.max_nodes
    assert changed.initial_active_nodes <= changed.node_bank_size


def test_sweep_resumes_existing_dynamic_tori_counts(tmp_path):
    sweep = tmp_path / "tori_sweep"
    (sweep / "tori_0010").mkdir(parents=True)
    (sweep / "tori_0010" / "epoch.txt").write_text("3", encoding="utf-8")

    values = _configured_and_existing_tori_values([4, 8, 16], sweep)

    assert values == [4, 8, 10, 16]
