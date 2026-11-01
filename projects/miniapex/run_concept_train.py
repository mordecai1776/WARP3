# Path: APEX/MiniAPEX/run_concept_train.py
#
# Used by: human operators, model hands
# Uses:    miniapex/concept_trainer.py, miniapex/model.py, uhe/config.py
#
# Description:
#   CLI entry point for concept specialisation training. Trains Holo or Tori
#   MiniAPEX concept pairs to specialise on CIFAR-10 classes, then runs
#   alignment analysis and prints the concept-class report.
#
# Usage:
#   cd MiniAPEX
#   PYTHONPATH=src;../UHE/src;../Adaptive layers by attention/src
#   python run_concept_train.py --encoder holo --epochs 10
#   python run_concept_train.py --encoder tori --epochs 10
#   python run_concept_train.py --both                  # compare holo vs tori
#
# User intention (2026-06-05): make MiniAPEX a real APEX concept test by
#   measuring concept specialisation on labeled data, not only reconstruction.

from __future__ import annotations
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APEX_ROOT = HERE.parent
sys.path.insert(0, str(HERE / "src"))
sys.path.insert(0, str(APEX_ROOT / "UHE" / "src"))
sys.path.insert(0, str(APEX_ROOT / "adaptive_layers_by_attention" / "src"))

CIFAR_ROOT = APEX_ROOT / "data"


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="MiniAPEX concept specialisation training.")
    p.add_argument("--encoder", choices=["holo", "tori"], default="holo")
    p.add_argument("--both", action="store_true",
        help="Train and compare both holo and tori encoders.")
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=64)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--run-dir", type=Path,
        default=HERE / "runs" / "concept_training")
    p.add_argument("--num-concepts", type=int, default=16,
        help="Number of concept pairs in the APEX loop (default 16 for speed).")
    return p


def _run_one(encoder_name: str, args: argparse.Namespace) -> None:
    from uhe.config import default_config
    from miniapex.model import build_holo_apex, build_tori_apex
    from miniapex.concept_trainer import (
        ConceptTrainer, ConceptAssignment,
    )
    from dataclasses import replace

    cfg = default_config()

    # Use smaller num_concepts for faster iteration; default 16
    model = (
        build_holo_apex(cfg) if encoder_name == "holo" else build_tori_apex(cfg)
    )
    # Override num_concepts in model if needed — rebuild with smaller K
    # (for now use the model as-is; ConceptAssignment will limit to K)

    K = model.concept_loop.K
    assignment = ConceptAssignment.one_to_one(
        num_concepts=K, num_classes=10
    )

    run_dir = args.run_dir / encoder_name
    trainer = ConceptTrainer(
        model=model,
        assignment=assignment,
        cifar_root=CIFAR_ROOT,
        run_dir=run_dir,
        batch_size=args.batch_size,
        lr=args.lr,
    )

    print(f"\n{'='*50}")
    print(f"Concept training: {encoder_name.upper()} encoder")
    print(f"Concepts: {K}  CIFAR-10 classes: 10")
    print(f"{'='*50}\n")

    trainer.train(epochs=args.epochs)

    print(f"\n{'='*50}")
    print(f"Alignment analysis: {encoder_name.upper()}")
    print(f"{'='*50}")
    alignment = trainer.analyse()
    print(alignment.report(assignment))

    # Save alignment report
    import json
    report_path = run_dir / "alignment.json"
    report_path.write_text(
        json.dumps({
            "encoder": encoder_name,
            "epochs": args.epochs,
            "mean_gate_by_class": {
                str(k): {str(c): v for c, v in by_class.items()}
                for k, by_class in alignment.mean_gate_by_class.items()
            },
            "best_class": {
                str(k): {"class": bc, "score": sc}
                for k, (bc, sc) in alignment.best_class.items()
            },
        }, indent=2)
    )
    print(f"\nAlignment saved to {report_path}")


def main() -> None:
    args = _build_parser().parse_args()
    encoders = ["holo", "tori"] if args.both else [args.encoder]
    for enc in encoders:
        _run_one(enc, args)


if __name__ == "__main__":
    main()
