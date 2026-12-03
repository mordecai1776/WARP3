# Path: WARP3/projects/adaptive_layers_by_attention/front_rig/report.py
#
# Intention (Andrew, 16:36, "see what sticks ... then put that in place"): the wall's
# records turned into one plain table - every combination, every data amount, every
# circumstance, mean and spread - and under it, for each circumstance and data amount,
# which combination came out on top and by how much over the plain pixels+conv row.
# What "sticks" is read off this table, not declared.

from __future__ import annotations

import json
from pathlib import Path


def load(out: Path, pass_id: str) -> list[dict]:
    # Intention: every wall record of this pass, oldest first.
    records = []
    for path in sorted(out.glob(f"{pass_id}_*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))  # fault: ok a torn record is reported, not skipped silently
        except ValueError as why:
            print(f"{path.name}: unreadable record ({why}); left out of the table", flush=True)
            continue
        if record.get("kind") == "wall":
            records.append(record)
    return records


def rows(records: list[dict]) -> list[dict]:
    # Intention: one flat row per record: the combination, the amount, and each circumstance's mean/sd.
    flat = []
    for r in records:
        c = r["choices"]
        amount = "all" if c["per_class"] == 0 else str(c["per_class"])
        grid = c["grid"] + ("" if c.get("centre", "fixed") == "fixed" else "(found centre)")
        grid += "" if c.get("join", "concat") == "concat" or c["grid"] != "both" else "(gated)"
        grid += "" if c.get("augment", "none") == "none" else "(shown)"
        flat.append({"grid": grid, "fixed": c["fixed"], "reader": c["reader"], "amount": amount,
                     "params": r["repeats"][0]["params"], "n": r["held"]["n"],
                     "under": {k: (v["mean"], v["sd"]) for k, v in r["under"].items()}})
    return flat


def table(flat: list[dict]) -> str:
    # Intention: the whole wall as one markdown table, percentages with their spread.
    if not flat:
        return "(no wall records yet)"
    conditions = list(flat[0]["under"].keys())
    head = "| amount | grid | fixed | reader | params | n | " + " | ".join(conditions) + " |"
    sep = "|" + "---|" * (6 + len(conditions))
    lines = [head, sep]
    for row in sorted(flat, key=lambda r: (r["amount"] != "all", -int(r["amount"]) if r["amount"] != "all" else 0, r["grid"], r["fixed"], r["reader"])):
        cells = [f"{100 * m:.1f} ± {100 * s:.1f}" for m, s in row["under"].values()]
        lines.append(f"| {row['amount']} | {row['grid']} | {row['fixed']} | {row['reader']} | {row['params']} | {row['n']} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def what_sticks(flat: list[dict]) -> str:
    # Intention: per data amount and circumstance, the top combination and its lead over plain pixels+conv.
    lines = []
    for amount in sorted({r["amount"] for r in flat}, key=lambda a: (a != "all", -int(a) if a != "all" else 0)):
        group = [r for r in flat if r["amount"] == amount]
        plain = next((r for r in group if (r["grid"], r["fixed"], r["reader"]) == ("pixels", "none", "conv")), None)
        lines.append(f"\n{amount} per class:" if amount != "all" else "\nall data:")
        for name in group[0]["under"]:
            best = max(group, key=lambda r: r["under"][name][0])
            m, s = best["under"][name]
            lead = "" if plain is None else f"; plain pixels+conv {100 * plain['under'][name][0]:.1f}, lead {100 * (m - plain['under'][name][0]):+.1f}"
            lines.append(f"  {name}: {best['grid']}+{best['fixed']}+{best['reader']} {100 * m:.1f} ± {100 * s:.1f}{lead}")
    return "\n".join(lines)


def write(out: Path, pass_id: str) -> Path:
    # Intention: the report file beside the records, rebuilt whole each time.
    flat = rows(load(out, pass_id))
    text = f"# The wall: {pass_id}\n\nCIFAR-10 test accuracy (%) under each circumstance, mean ± sd over repeats. " \
           f"size32 is the trained size; size24/size48 are the same pictures shown smaller/bigger; quarter_turn, turn15 and shift are the test pictures turned or shifted.\n\n" \
           f"{table(flat)}\n\n## What sticks (top combination per circumstance)\n{what_sticks(flat)}\n"
    path = out / f"{pass_id}_report.md"
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)
    return path


if __name__ == "__main__":
    import sys
    print(write(Path(sys.argv[1]), sys.argv[2]).read_text(encoding="utf-8"))
