# Path: APEX/UHE/src/uhe/twonet/model.py
#
# Used by: twonet trainer + GUI
# Uses:    uhe.config, uhe.encoder.pipeline (holo), uhe.encoder.tori_pipeline (tori)
#
# Description:
#   The new holo/tori test format. Two networks with a neutral transform between:
#       raw bytes -> [holo OR tori encoder] -> representation vector v
#                 -> WRITER  (node bank: v -> N node vectors)
#                 -> MIDDLE  (neutral learned mix N nodes -> P slots)
#                 -> READER  (expansion ladder -> pixels)
#   This REPLACES the PopUpGraph global-vector decoder, which collapsed to a
#   tiled/averaged motif because a single global vector has no spatial address.
#   The writer/reader gives the decode more structure. The middle is just a
#   learned transform -- not a prime space, not the point. The test is still
#   holo vs tori: which representation reconstructs the image better.
#
# User intention (2026-06-03): "two-network writer/reader ... a better decoder
#   than the PopUpGraph global-vector path. Compare holo vs tori by
#   reconstruction quality. The prime space should not matter at all here."
#   SMOOTH: continuous linear/relu/sigmoid throughout. ADAPTIVE: node/slot/dim
#   counts and the reader ladder are all config knobs.

from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from uhe.config import UHEConfig
from uhe.encoder.pipeline import HolographicEncoder
from uhe.encoder.tori_pipeline import ToriEncoder


class WriterReaderDecoder(nn.Module):
    """Writer -> neutral middle transform -> Reader -> pixels.

    Writer: representation vector -> num_nodes node vectors.
    Middle: a learned (num_slots x num_nodes) mix -> the slots are a transformed
            view of the node vectors (neutral; not a prime space).
    Reader: flatten slots, expand through stage_widths to pixel space, sigmoid.
    """

    def __init__(self, rep_dim: int, out_dim: int, *, num_nodes: int = 64,
                 num_slots: int = 64, node_dim: int = 256,
                 stage_widths: tuple[int, ...] = (1024,)) -> None:
        super().__init__()
        self._n = num_nodes
        self._nd = node_dim
        self.writer = nn.Linear(rep_dim, num_nodes * node_dim)
        self.mix = nn.Parameter(torch.randn(num_slots, num_nodes) / num_nodes ** 0.5)
        layers: list[nn.Module] = []
        cur = num_slots * node_dim
        for w in stage_widths:
            layers += [nn.Linear(cur, w), nn.ReLU()]
            cur = w
        layers += [nn.Linear(cur, out_dim), nn.Sigmoid()]
        self.reader = nn.Sequential(*layers)

    def forward(self, v: Tensor) -> Tensor:
        b = v.shape[0]
        nodes = self.writer(v).view(b, self._n, self._nd)          # (B, N, Dn)
        mid = torch.einsum("pn,bnd->bpd", self.mix, nodes)         # (B, P, Dn)
        return self.reader(mid.reshape(b, -1))                     # (B, out_dim)


class WRModel(nn.Module):
    """holo or tori encoder -> WriterReaderDecoder -> pixels."""

    def __init__(self, encoder: nn.Module, decoder: WriterReaderDecoder) -> None:
        super().__init__()
        self.encoder = encoder
        self.decoder = decoder

    def forward(self, raw_binary: Tensor) -> Tensor:
        v = self.encoder(raw_binary)        # (B, rep_dim)
        return self.decoder(v)              # (B, out_dim) pixels in [0, 1]


def _decoder_for(config: UHEConfig, rep_dim: int) -> WriterReaderDecoder:
    d = config.decoder
    return WriterReaderDecoder(
        rep_dim=rep_dim,
        out_dim=d.max_content_size,
        num_nodes=getattr(d, "node_bank_size", 64),
        num_slots=getattr(d, "node_bank_size", 64),
        node_dim=256,
        stage_widths=tuple(d.stage_widths),
    )


def build_holo_wr(config: UHEConfig) -> WRModel:
    enc = HolographicEncoder(config.encoder)
    return WRModel(enc, _decoder_for(config, enc.output_dim))


def build_tori_wr(config: UHEConfig) -> WRModel:
    from dataclasses import replace
    tori_cfg = replace(config.tori_encoder, dim=config.encoder.dim)
    enc = ToriEncoder(tori_cfg)
    return WRModel(enc, _decoder_for(config, enc.output_dim))
