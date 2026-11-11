# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/wall_run.py
#
# Intention: one wall run = one combination (grid x fixed front x reader), one data
# amount (all of CIFAR-10's training set, or so many pictures per class), trained the
# same way as every other run on this rig, then scored under every circumstance.
# The record holds all of it, per repeat, with mean and spread.
#
# Usage: python -m front_rig.wall_run --id w_1108_a --grid circles --fixed scattering --reader conv --per-class 100

from __future__ import annotations

import argparse
import json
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
sys.path.insert(0, str(HERE.parents[2]))

from front_rig.run import MEAN, STD, spread, write_record  # noqa: E402
from front_rig.wall import Conditions, make_wall_front  # noqa: E402
from warp2.record.kept_file import read_kept  # noqa: E402
from warp2.record.locks import Lock  # noqa: E402


class FewData:
    """CIFAR-10 with so many training pictures per class (or all), a held-out piece, and the test set.

    Intention: the few-data curve the field draws (100 / 500 / 1000 per class). The
    held-out piece comes from the pictures NOT chosen for training, so with few
    pictures nothing is spent twice.
    """

    def __init__(self, root: Path, batch: int, seed: int, per_class: int, held: int) -> None:
        tf = transforms.Compose([transforms.ToTensor(), transforms.Normalize(MEAN, STD)])
        train = datasets.CIFAR10(root, train=True, download=True, transform=tf)
        test = datasets.CIFAR10(root, train=False, download=True, transform=tf)
        rng = random.Random(seed)
        by_class = {}
        for i, y in enumerate(train.targets):
            by_class.setdefault(y, []).append(i)
        chosen, rest = [], []
        for y, ids in sorted(by_class.items()):
            rng.shuffle(ids)
            take = len(ids) if per_class <= 0 else min(per_class, len(ids))
            if per_class <= 0:
                cut = len(ids) // 10  # all data: the baseline's 10% held out
                chosen += ids[cut:]
                rest += ids[:cut]
            else:
                chosen += ids[:take]
                rest += ids[take:]
        rng.shuffle(rest)
        held_ids = rest[: max(held, 1)]
        self.rows = len(chosen)
        self.train = DataLoader(Subset(train, chosen), batch_size=min(batch, len(chosen)), shuffle=True, num_workers=0)
        self.held = DataLoader(Subset(train, held_ids), batch_size=batch, shuffle=False, num_workers=0)
        self.test = DataLoader(test, batch_size=batch, shuffle=False, num_workers=0)


def score_under(front: nn.Module, loader: DataLoader, conditions: Conditions, name: str, device: torch.device) -> float:
    # Intention: right answers over all rows, every picture changed the same way first.
    front.eval()
    right = seen = 0
    with torch.no_grad():
        for x, y in loader:
            x, y = conditions.apply(name, x.to(device)), y.to(device)
            right += (front(x).argmax(1) == y).sum().item()
            seen += y.numel()
    return right / seen


def train_once(choices: dict, data: FewData, conditions: Conditions, seed: int, device: torch.device) -> dict:
    # Intention: one repeat, the rig's way (AdamW, cosine, best held-out epoch kept), then every circumstance.
    torch.manual_seed(seed)
    random.seed(seed)
    front = make_wall_front(choices, 3, 10).to(device)
    params = sum(p.numel() for p in front.parameters() if p.requires_grad)
    opt = torch.optim.AdamW([p for p in front.parameters() if p.requires_grad], lr=choices["lr"], weight_decay=choices["weight_decay"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, choices["epochs"] * len(data.train), eta_min=choices["lr"] / 100)
    best, best_state, best_epoch = -1.0, None, -1
    t0 = time.time()
    for epoch in range(choices["epochs"]):
        front.train()
        for x, y in data.train:
            x, y = x.to(device), y.to(device)
            if choices["augment"] == "circumstances":
                # Intention (BUILD_LOG 1372): shown the circumstances while learning, so what training
                # buys can be told apart from what the front gives by construction.
                x = conditions.apply(random.choice(["size32", *conditions.names()]), x)
            loss = F.cross_entropy(front(x), y)
            for side in getattr(front, "side_losses", []):
                loss = loss + F.cross_entropy(side, y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
        held = score_under(front, data.held, conditions, f"size{conditions.trained_size}", device)
        if held > best:
            best, best_epoch = held, epoch
            best_state = {k: v.detach().clone() for k, v in front.state_dict().items()}
    front.load_state_dict(best_state)
    under = {name: score_under(front, data.test, conditions, name, device) for name in conditions.names()}
    return {"seed": seed, "rows": data.rows, "params": params, "seconds": round(time.time() - t0, 1),
            "best_held": best, "best_epoch": best_epoch, "under": under}


def main(argv: list[str] | None = None, *, resume: bool = False) -> Path:
    # Intention: the operator's combination and data amount by name; one record per dated id.
    p = argparse.ArgumentParser(description="one combination of front pieces, one data amount, every circumstance")
    p.add_argument("--id", required=True)
    p.add_argument("--grid", default="pixels", choices=["pixels", "circles", "both"])
    p.add_argument("--centre", default="fixed", choices=["fixed", "predicted"], help="the circles' centre: the middle, or found by a small net")
    p.add_argument("--centre-width", type=int, default=16)
    p.add_argument("--centre-look", type=int, default=16)
    p.add_argument("--join", default="concat", choices=["concat", "gated"], help="how the two reads are joined")
    p.add_argument("--augment", default="none", choices=["none", "circumstances"], help="show the circumstances while learning")
    p.add_argument("--fixed", default="none", choices=["none", "scattering", "random"])
    p.add_argument("--reader", default="conv", choices=["conv", "rotated", "flex"])
    p.add_argument("--per-class", type=int, default=0, help="training pictures per class; 0 = all")
    p.add_argument("--held", type=int, default=1000, help="held-out pictures for picking the best epoch")
    p.add_argument("--rings", type=int, default=16)
    p.add_argument("--spokes", type=int, default=48)
    p.add_argument("--spacing", default="even", choices=["geometric", "even"])
    p.add_argument("--views", default="eight", choices=["eight", "one"])
    p.add_argument("--overlap", type=float, default=1.5)
    p.add_argument("--disc-points", type=int, default=24)
    p.add_argument("--scat-scales", type=int, default=2)
    p.add_argument("--scat-angles", type=int, default=6)
    p.add_argument("--scat-size", type=int, default=7)
    p.add_argument("--random-width", type=int, default=64)
    p.add_argument("--random-size", type=int, default=5)
    p.add_argument("--widths", type=int, nargs="+", default=[32, 64, 128])
    p.add_argument("--flex-share", type=float, default=0.2, help="kernel size as a share of the grid side")
    p.add_argument("--flex-hidden", type=int, default=32)
    p.add_argument("--flex-basis", type=int, default=9, help="learned kernel shapes mixed per channel pair (a 3x3 conv has 9)")
    p.add_argument("--epochs", type=int, default=30)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--weight-decay", type=float, default=5e-4)
    p.add_argument("--batch", type=int, default=128)
    p.add_argument("--sizes", type=int, nargs="+", default=[32, 24, 48])
    p.add_argument("--small-turn", type=float, default=15.0)
    p.add_argument("--shift-share", type=float, default=0.25)
    p.add_argument("--seeds", type=int, nargs="+", default=[7, 8, 9])
    p.add_argument("--data", default=str(HERE.parent.parent / "data"))
    p.add_argument("--out", default=str(HERE.parent / "runs" / "front_rig"))
    a = p.parse_args(argv)
    if len(set(a.seeds)) != len(a.seeds):
        p.error("--seeds must contain distinct values")
    out = Path(a.out) / f"{a.id}.json"
    input_fields = ("data", "sizes", "small_turn", "shift_share", "held")
    inputs = {k: getattr(a, k) for k in input_fields}
    defaults = {k: p.get_default(k) for k in input_fields}
    with Lock(out):
        return _run(a, out, inputs, defaults, resume)


def _run(a, out: Path, inputs: dict, defaults: dict, resume: bool) -> Path:
    choices = {k: v for k, v in vars(a).items() if k not in ("id", "seeds", "data", "out", "sizes", "small_turn", "shift_share", "held")}
    if out.exists() and not resume:
        raise SystemExit(f"{out} exists; ids are never reused - pick a new dated id")
    conditions = Conditions(a.sizes[0], a.sizes, a.small_turn, a.shift_share)
    missing_file = object()
    record = read_kept(out, missing_file)
    repeats = [] if record is missing_file else record["repeats"]
    saved_seeds = {r["seed"] for r in repeats}
    if len(saved_seeds) != len(repeats) or not saved_seeds.issubset(a.seeds):
        raise ValueError(f"{out} has repeats outside the requested seed set or duplicate seeds")
    pending = [seed for seed in a.seeds if seed not in saved_seeds]
    if not pending:
        print(f"{a.id}: all requested repeats recorded, skipped", flush=True)
        return out

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if record is not missing_file:
        # Older records omitted these settings. Resume those with the original defaults.
        if (record["id"] != a.id or record["kind"] != "wall" or record["choices"] != choices
                or record["conditions"] != conditions.names() or record.get("inputs", defaults) != inputs
                or record["device"] != str(device)):
            raise ValueError(f"{out} has different run settings; use a new dated id")
    out.parent.mkdir(parents=True, exist_ok=True)
    for seed in pending:
        data = FewData(Path(a.data), a.batch, seed, a.per_class, a.held)
        repeats.append(train_once(choices, data, conditions, seed, device))
        record = {"id": a.id, "kind": "wall", "choices": choices, "inputs": inputs,
                  "conditions": conditions.names(), "device": str(device),
                  "repeats": repeats, "held": spread([r["best_held"] for r in repeats]),
                  "under": {n: spread([r["under"][n] for r in repeats]) for n in conditions.names()}}
        write_record(out, record)
        print(f"{a.id} seed {seed}: rows {data.rows} held {repeats[-1]['best_held']:.4f} "
              f"under { {k: round(v, 4) for k, v in repeats[-1]['under'].items()} } params {repeats[-1]['params']} in {repeats[-1]['seconds']}s", flush=True)
    print(f"{a.id}: { {k: round(v['mean'], 4) for k, v in record['under'].items()} }", flush=True)
    return out


if __name__ == "__main__":
    main()
