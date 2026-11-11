# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/run.py
#
# Intention: one run = one set of choices, trained with repeats on CIFAR-10 the
# same way the holographic project trained its conv stem (AdamW, cosine, 30
# epochs, 10% of train held out), then scored on the test set at the trained size
# and at sizes never seen. The record (runs/front_rig/<id>.json) holds every
# choice, every repeat, mean and spread, so a choice is a number, not a claim.
#
# Usage (from the project folder):
#   python -m front_rig.run --id fr_1108_a --front circles --centre fixed --carried beside --reading stacked
#   python -m front_rig.run --id fr_1108_stem --front stem

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from front_rig.fronts import make_front  # noqa: E402

MEAN, STD = (0.4914, 0.4822, 0.4465), (0.2470, 0.2435, 0.2616)  # CIFAR-10, as the sibling project


class Data:
    """CIFAR-10 split as the holographic baseline split it: 10% of train held out, test kept apart.

    Intention: the same rows in the same places as the 85.1% run, so the numbers
    are comparable.
    """

    def __init__(self, root: Path, batch: int, seed: int) -> None:
        tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
        train = datasets.CIFAR10(root, train=True, download=True, transform=tf)
        test = datasets.CIFAR10(root, train=False, download=True, transform=tf)
        order = list(range(len(train)))
        random.Random(seed).shuffle(order)
        cut = len(order) // 10
        self.train = DataLoader(Subset(train, order[cut:]), batch_size=batch, shuffle=True, num_workers=0)
        self.held = DataLoader(Subset(train, order[:cut]), batch_size=batch, shuffle=False, num_workers=0)
        self.test = DataLoader(test, batch_size=batch, shuffle=False, num_workers=0)


class Sizes:
    """The sizes a picture is shown at during training, and the unseen ones it is scored at.

    Intention: "fed in from any scale". Training sizes are drawn per batch; test
    sizes include ones never trained on, so the record shows whether the front
    kept its inclination of where things came from when the scale changed.
    """

    def __init__(self, train_sizes: list[int], test_sizes: list[int]) -> None:
        self.train_sizes, self.test_sizes = train_sizes, test_sizes

    @staticmethod
    def at(pictures: torch.Tensor, size: int) -> torch.Tensor:
        if pictures.shape[-1] == size:
            return pictures
        return F.interpolate(pictures, size=(size, size), mode="bilinear", align_corners=False)


def write_record(out: Path, record: dict) -> None:
    # Intention: the record is whole or absent - written beside, then swapped in.
    tmp = out.with_suffix(".json.tmp")
    text = json.dumps(record, indent=1)
    tmp.write_text(text, encoding="utf-8")  # fault: ok whole-then-swap, the atomic write the kept_file rule asks for
    tmp.replace(out)


def score(front: nn.Module, loader: DataLoader, size: int, device: torch.device) -> float:
    # Intention: right answers over all rows, with every picture shown at one size.
    front.eval()
    right = seen = 0
    with torch.no_grad():
        for x, y in loader:
            x, y = Sizes.at(x.to(device), size), y.to(device)
            right += (front(x).argmax(1) == y).sum().item()
            seen += y.numel()
    return right / seen


def train_once(choices: dict, data: Data, sizes: Sizes, seed: int, device: torch.device) -> dict:
    # Intention: one repeat, the baseline's way (AdamW, cosine), keeping the best held-out epoch.
    torch.manual_seed(seed)
    random.seed(seed)
    front = make_front(choices, 3, 10).to(device)
    params = sum(p.numel() for p in front.parameters())
    opt = torch.optim.AdamW(front.parameters(), lr=choices["lr"], weight_decay=choices["weight_decay"])
    steps = choices["epochs"] * len(data.train)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=choices["lr"] / 100)
    best, best_state, best_epoch, held_by_epoch = -1.0, None, -1, []
    t0 = time.time()
    for epoch in range(choices["epochs"]):
        front.train()
        for x, y in data.train:
            x, y = x.to(device), y.to(device)
            x = Sizes.at(x, random.choice(sizes.train_sizes))
            loss = F.cross_entropy(front(x), y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
        held = score(front, data.held, max(sizes.train_sizes), device)
        held_by_epoch.append(held)
        if held > best:  # keep the best held-out epoch (the tori run lost its best by not doing this)
            best, best_epoch = held, epoch
            best_state = {k: v.detach().clone() for k, v in front.state_dict().items()}
    front.load_state_dict(best_state)
    tests = {str(s): score(front, data.test, s, device) for s in sizes.test_sizes}
    return {"seed": seed, "params": params, "seconds": round(time.time() - t0, 1), "best_held": best,
            "best_epoch": best_epoch, "held_by_epoch": held_by_epoch, "test_by_size": tests}


def spread(values: list[float]) -> dict:
    # Intention: a choice is reported as mean and spread over repeats, never one number.
    return {"mean": statistics.fmean(values), "sd": statistics.stdev(values) if len(values) > 1 else 0.0, "n": len(values)}


def main(argv: list[str] | None = None) -> Path:
    # Intention: the operator's choices by name, repeats, and one record per dated id.
    p = argparse.ArgumentParser(description="measure one front design against the conv stem, with repeats")
    p.add_argument("--id", required=True, help="dated run id, never reused, e.g. fr_1108_0900_a")
    p.add_argument("--front", default="circles", choices=["circles", "stem"])
    p.add_argument("--centre", default="fixed", choices=["fixed", "predicted"])
    p.add_argument("--carried", default="beside", choices=["none", "beside", "bound"])
    p.add_argument("--reading", default="stacked", choices=["stacked", "harmonic", "polar"])
    p.add_argument("--rings", type=int, default=6)
    p.add_argument("--spokes", type=int, default=16)
    p.add_argument("--ratio", type=float, default=1.5, help="each ring is this many times the one inside it")
    p.add_argument("--overlap", type=float, default=1.5, help="how far each circle reaches past half the ring gap")
    p.add_argument("--disc-points", type=int, default=24)
    p.add_argument("--spacing", default="geometric", choices=["geometric", "even"], help="how the rings step outward")
    p.add_argument("--views", default="eight", choices=["eight", "one"], help="Andrew's eight offset views, or one")
    p.add_argument("--centre-width", type=int, default=16)
    p.add_argument("--centre-look", type=int, default=16)
    p.add_argument("--hidden", type=int, default=512)
    p.add_argument("--polar-widths", type=int, nargs="+", default=[32, 64, 128], help="the stem's widths, on the ring x spoke grid")
    p.add_argument("--stem-size", type=int, default=32)
    p.add_argument("--stem-widths", type=int, nargs="+", default=[32, 64, 128])
    p.add_argument("--stem-blocks", type=int, nargs="+", default=[2, 2, 2])
    p.add_argument("--epochs", type=int, default=30, help="the holographic baseline's 30, for the same runs")
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--weight-decay", type=float, default=5e-4)
    p.add_argument("--batch", type=int, default=128)
    p.add_argument("--train-sizes", type=int, nargs="+", default=[32])
    p.add_argument("--test-sizes", type=int, nargs="+", default=[32, 24, 48])
    p.add_argument("--seeds", type=int, nargs="+", default=[7, 8, 9])
    p.add_argument("--data", default=str(HERE.parent.parent / "data"))
    p.add_argument("--out", default=str(HERE.parent / "runs" / "front_rig"))
    a = p.parse_args(argv)
    choices = {k: v for k, v in vars(a).items() if k not in ("id", "seeds", "data", "out", "train_sizes", "test_sizes")}
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out = Path(a.out) / f"{a.id}.json"
    if out.exists():
        raise SystemExit(f"{out} exists; ids are never reused - pick a new dated id")
    out.parent.mkdir(parents=True, exist_ok=True)
    sizes = Sizes(a.train_sizes, a.test_sizes)
    repeats = []
    for seed in a.seeds:
        data = Data(Path(a.data), a.batch, seed)
        repeats.append(train_once(choices, data, sizes, seed, device))
        record = {"id": a.id, "choices": choices, "train_sizes": a.train_sizes, "test_sizes": a.test_sizes,
                  "device": str(device), "repeats": repeats,
                  "held": spread([r["best_held"] for r in repeats]),
                  "test_by_size": {s: spread([r["test_by_size"][s] for r in repeats]) for s in repeats[0]["test_by_size"]},
                  "standard": {"what": "conv stem, holographic_input runs 2026-05-25, CIFAR-10 test", "test": 0.8508}}
        write_record(out, record)  # after every repeat, so a cut run still says what it saw
        print(f"{a.id} seed {seed}: held {repeats[-1]['best_held']:.4f} test {repeats[-1]['test_by_size']} params {repeats[-1]['params']} in {repeats[-1]['seconds']}s", flush=True)
    print(f"{a.id}: held {record['held']} test {record['test_by_size']}", flush=True)
    return out


if __name__ == "__main__":
    main()
