# Path: APEX/UHE/tests/test_model_integration.py
#
# Description:
#   Integration tests for the UHE model, verifying construction, forward/backward
#   passes, loss computation, and snapshot rebuild compatibility.

import sys
from pathlib import Path
from dataclasses import replace

import pytest
import torch

from adaptive_layers.model import PopUpGraphModel
from uhe.config import default_config
from uhe.loss import UHELoss
from uhe.model import build_tori_uhe_model, build_uhe_model, rebuild_uhe_model
from uhe.overseer import main_model_parameters, train_overseers_independent


def test_model_build():
    """Verify that UHEModel builds successfully with default configuration."""
    cfg = default_config()
    model = build_uhe_model(cfg)

    # Check component structure
    assert hasattr(model, "encoder")
    assert hasattr(model, "backbone")
    assert model.config == cfg

    # Verify that features stem is swapped to Identity
    assert isinstance(model.backbone.features, torch.nn.Identity)

    # Check level_zero matches encoder output dim (default 2048)
    assert model.backbone.level_zero.in_features == cfg.encoder.dim
    assert model.backbone.level_zero.out_features == cfg.decoder.node_bank_size


def test_forward_pass():
    """Verify that UHEModel forward pass produces correct output shapes."""
    cfg = default_config()
    model = build_uhe_model(cfg)

    batch_size = 4
    # Frame size = NUM_MODALITIES + MAX_METADATA + max_content_size
    # 1 + 32 + 4096 = 4129
    frame_size = 1 + 32 + cfg.decoder.max_content_size
    dummy_input = torch.rand(batch_size, frame_size)

    # Evaluate model
    model.eval()
    with torch.no_grad():
        modality_logits, metadata_pred, content_pred = model(dummy_input)

    assert modality_logits.shape == (batch_size, cfg.decoder.num_modalities)
    assert metadata_pred.shape == (batch_size, cfg.decoder.max_metadata_size)
    assert content_pred.shape == (
        batch_size,
        cfg.decoder.refine_passes,
        cfg.decoder.max_content_size,
    )

    # Sigmoid should keep pred in [0, 1]
    assert (metadata_pred >= 0.0).all() and (metadata_pred <= 1.0).all()
    assert (content_pred >= 0.0).all() and (content_pred <= 1.0).all()


def test_loss_and_backward():
    """Verify that UHELoss computes correctly and gradients flow in backward pass."""
    cfg = default_config()
    model = build_uhe_model(cfg)
    loss_fn = UHELoss(cfg.loss)

    batch_size = 2
    frame_size = 1 + 32 + cfg.decoder.max_content_size
    dummy_input = torch.rand(batch_size, frame_size)

    # Targets
    modality_target = torch.zeros(batch_size, dtype=torch.long)
    metadata_target = torch.rand(batch_size, 32)
    content_target = torch.rand(batch_size, cfg.decoder.max_content_size)
    content_mask = torch.ones(batch_size, cfg.decoder.max_content_size, dtype=torch.bool)

    # Forward
    model.train()
    modality_logits, metadata_pred, content_pred = model(dummy_input)

    # Loss computation
    loss, components = loss_fn(
        modality_logits,
        metadata_pred,
        content_pred,
        modality_target,
        metadata_target,
        content_target,
        content_mask,
    )

    assert loss.item() > 0.0
    assert components.total == loss.item()

    # Zero grad, backward and check gradients
    model.zero_grad()
    loss.backward()

    # Verify that gradients exist for learnable parameters
    # The codebook is fixed (no grad), but attention and backbone weights should have grads
    assert model.encoder.attention.mlp[0].weight.grad is not None
    assert model.backbone.level_zero.weight.grad is not None
    assert model.backbone.classifier.modality_head.weight.grad is not None


def test_tori_uses_popup_meta_network():
    """Verify TORI replaces ScalarAttention with PopUpGraph meta-networks."""
    cfg = default_config()
    cfg = replace(
        cfg,
        encoder=replace(cfg.encoder, dim=64, chunk_size=16),
        tori_encoder=replace(cfg.tori_encoder, dim=64, num_tori=4, chunk_size=16),
        decoder=replace(
            cfg.decoder,
            max_content_size=64,
            max_metadata_size=8,
            node_bank_size=32,
            initial_active_nodes=16,
            max_nodes=32,
            max_levels=2,
            stage_widths=[32],
        ),
    )
    model = build_tori_uhe_model(cfg, num_tori=4)

    assert isinstance(model.backbone, PopUpGraphModel)
    assert not hasattr(model.encoder, "attention")
    assert isinstance(model.encoder.meta.attention_graph, PopUpGraphModel)
    assert isinstance(model.encoder.meta.frequency_graph, PopUpGraphModel)

    dummy_input = torch.rand(2, 1 + cfg.decoder.max_metadata_size + cfg.decoder.max_content_size)
    modality_logits, metadata_pred, content_pred = model(dummy_input)
    loss = modality_logits.mean() + metadata_pred.mean() + content_pred.mean()

    model.zero_grad()
    loss.backward()

    assert model.encoder.meta.attention_graph.level_zero.weight.grad is not None
    assert model.encoder.meta.frequency_graph.level_zero.weight.grad is not None


def test_all_new_popup_networks_have_overseer():
    cfg = default_config()
    cfg = replace(
        cfg,
        encoder=replace(cfg.encoder, dim=64, chunk_size=16),
        tori_encoder=replace(cfg.tori_encoder, dim=64, num_tori=4, chunk_size=16),
        decoder=replace(
            cfg.decoder,
            max_content_size=64,
            max_metadata_size=8,
            node_bank_size=32,
            initial_active_nodes=16,
            max_nodes=32,
            max_levels=2,
            stage_widths=[32],
        ),
    )
    holo = build_uhe_model(cfg)
    tori = build_tori_uhe_model(cfg, num_tori=4)

    assert hasattr(holo.backbone, "overseer_network")
    assert hasattr(tori.backbone, "overseer_network")
    assert hasattr(tori.encoder.meta.attention_graph, "overseer_network")
    assert hasattr(tori.encoder.meta.frequency_graph, "overseer_network")
    assert any(p.requires_grad for p in holo.backbone.overseer_network.parameters())


def test_overseer_trains_with_independent_optimizer():
    cfg = default_config()
    cfg = replace(
        cfg,
        encoder=replace(cfg.encoder, dim=64, chunk_size=16),
        decoder=replace(
            cfg.decoder,
            max_content_size=64,
            max_metadata_size=8,
            node_bank_size=32,
            initial_active_nodes=16,
            max_nodes=32,
            max_levels=2,
            stage_widths=[32],
        ),
    )
    model = build_uhe_model(cfg)
    loss_fn = UHELoss(cfg.loss)

    batch_size = 2
    dummy_input = torch.rand(batch_size, 1 + cfg.decoder.max_metadata_size + cfg.decoder.max_content_size)
    modality_target = torch.zeros(batch_size, dtype=torch.long)
    metadata_target = torch.rand(batch_size, cfg.decoder.max_metadata_size)
    content_target = torch.rand(batch_size, cfg.decoder.max_content_size)
    content_mask = torch.ones(batch_size, cfg.decoder.max_content_size, dtype=torch.bool)

    model.train()
    modality_logits, metadata_pred, content_pred = model(dummy_input)
    loss, _ = loss_fn(
        modality_logits,
        metadata_pred,
        content_pred,
        modality_target,
        metadata_target,
        content_target,
        content_mask,
    )
    before = [
        p.detach().clone()
        for p in model.backbone.overseer_network.parameters()
        if p.requires_grad
    ]

    model.zero_grad()
    loss.backward()
    train_overseers_independent(
        model,
        modality_logits=modality_logits.detach(),
        metadata_pred=metadata_pred.detach(),
        content_pred=content_pred.detach(),
        modality_target=modality_target,
        metadata_target=metadata_target,
        content_target=content_target,
        content_mask=content_mask,
    )

    after = [
        p.detach()
        for p in model.backbone.overseer_network.parameters()
        if p.requires_grad
    ]
    assert any(not torch.allclose(a, b) for a, b in zip(after, before))
    main_param_ids = {id(param) for param in main_model_parameters(model)}
    assert all(
        ".overseer_network." not in name
        for name, param in model.named_parameters()
        if id(param) in main_param_ids
    )


def test_snapshot_and_rebuild():
    """Verify state snapshotting, rebuilding, and state transfer correctness."""
    cfg = default_config()
    model_orig = build_uhe_model(cfg)

    # Mutate a weight to verify it transfers
    with torch.no_grad():
        model_orig.backbone.level_zero.weight.fill_(4.2)

    # Take a growth snapshot
    snapshot = model_orig.snapshot_growth_state()
    head_state = model_orig.backbone.classifier.state_dict()

    # Rebuild model from snapshot
    model_rebuilt = rebuild_uhe_model(cfg, snapshot, head_state)

    # Verify weight was successfully copied
    assert torch.allclose(
        model_rebuilt.backbone.level_zero.weight,
        model_orig.backbone.level_zero.weight
    )

    # Verify predictions are identical
    frame_size = 1 + 32 + cfg.decoder.max_content_size
    dummy_input = torch.rand(2, frame_size)

    model_orig.eval()
    model_rebuilt.eval()
    with torch.no_grad():
        out_orig = model_orig(dummy_input)
        out_rebuilt = model_rebuilt(dummy_input)

    for orig, rebuilt in zip(out_orig, out_rebuilt):
        assert torch.allclose(orig, rebuilt, atol=5e-3, rtol=5e-3)
