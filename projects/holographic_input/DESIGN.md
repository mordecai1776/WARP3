# Holographic Input — Design

## Problem Statement

The tori (donut-shaped topology) input encoding used in prior APEX experiments hit a
50% accuracy ceiling on CIFAR-10. The root cause is a spatial information bottleneck:
the torus encodes 2D spatial structure, but the encoding compresses spatial information
through a narrow topological funnel. High-frequency local detail — the information that
distinguishes class boundaries — is lost before the downstream adaptive network sees it.

## Solution: Holographic Encoding

Hyperdimensional Computing (HDC) distributes information across all dimensions of a
high-dimensional vector simultaneously. No single dimension carries the full signal;
every dimension carries a fraction of every encoded fact. This is the holographic
property: damage to a subset of dimensions degrades quality gracefully rather than
destroying specific features.

For image encoding, the key advantages over tori are:

1. **No bottleneck.** Spatial position is encoded via cyclic shift — position p and
   position p+1 produce nearly orthogonal versions of the same base vector. No
   compression into a narrow topological structure occurs.

2. **Superposition is lossless in expectation.** Combining N holographic vectors into
   one via weighted superposition produces a vector that still encodes all N items,
   recoverable with a query operation. Tori cannot superpose without destructive
   interference.

3. **Attention budget maps naturally.** The holographic pipeline uses a learned patch
   attention mechanism that allocates representational budget across image patches.
   High-attention patches dominate the superposed output; low-attention patches
   contribute weakly. This is a continuous, differentiable form of spatial focus.

## Architecture

```
Image (batch, C, H, W)
   │
   ▼
[HolographicPipeline or BaselinePipeline]  ← the encoder under test
   │
   ▼
feature vector (batch, dim)
   │
   ▼
[PopUpGraphModel — shared across both modes]
   │
   ▼
class logits (batch, num_classes)
```

### Holographic Mode

1. Convert image pixels to raw byte values (×255, clamp, cast to long).
2. Divide image into `num_patches` non-overlapping patches of `patch_size × patch_size` pixels.
3. For each patch, flatten to a byte sequence and encode via `HolographicEncoder`:
   - Lookup base vectors from `Codebook` (256 bipolar vectors of dim N, fixed at init).
   - Apply cyclic shift per byte position to encode sequence order (binding position).
   - Bind position-encoded vectors with raw codebook vectors (element-wise multiply).
   - Superpose all bound vectors uniformly → one holographic vector of dim N.
4. Compute a summary feature per patch: mean byte value / 255.
5. Feed summary features to `PatchAttention` MLP → softmax weights over patches.
6. Superpose all patch holographic vectors with attention weights → one vector of dim N.
7. Output: `(batch, N)` tensor, passed to `PopUpGraphModel.level_zero`.

### Baseline Mode

Standard ResidualFeatureExtractor: resize + normalize → conv stages → global avg pool.
Output dimension equals `stage_widths[-1]`. Identical to the adaptive-layers-attention
sibling project's input stem.

## Variable Under Test

Only the input encoding stage changes between holographic and baseline modes.
The downstream `PopUpGraphModel` (adaptive sparse graph network) and training loop
are identical in both conditions. This isolates the encoder as the independent variable.

## Comparison Axes

- `encoder_mode`: `holographic` vs `baseline`
- `holo_dim`: holographic vector dimension (512, 1024, 2048, 4096)
- `num_patches`: spatial granularity (16, 32, 64, 128)
- `patch_size`: pixels per patch side

## Design Principles

All APEX design principles apply:

- **Clean**: no dead code, no stubs, no placeholder logic.
- **Adaptive**: no hard-coded limits — all parameters read from config.
- **Smooth**: all operations are continuous functions — no discrete state switches.
- **Minimal residue**: no data that no longer serves a purpose persists.
