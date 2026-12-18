# Experiment Report

- Run directory: `20260525T222446-holographic-cifar10`
- Experiment: `holographic-cifar10`
- Dataset: `cifar10`
- Encoder mode: `holographic` (dim=2048)
- Epochs: `18` / `30` (early stopped at epoch 18)
- Best validation accuracy: `0.2148`
- Test accuracy: `0.2064`
- Total parameters: `929995`
- Active parameters: `45501`
- Active nodes: `2`
- Active groups: `1`
- Active levels: `1`
- Forward FLOPs per sample: `256`
  *(Note: holographic FLOPs are approximate — HDC ops are not counted by standard hooks)*
- Max net pressure: `5.1357`
- Min gap to fire: `-4.9357`

## Artifacts

- `config.toml`
- `metrics.jsonl`
- `progress.jsonl`
- `events.jsonl`
- `summary.json`
- `checkpoints/best.pt`
