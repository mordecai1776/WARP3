# WARP3/projects/pop_growth_lab/lab/eye_census.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/eye_census.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.eye_census [state folder] [most]); tests.
#  Uses      : lab/description.py (model_bits, data_bits), lab/merge.py (said), lab/cost.py (weights_in_use);
#              behemoth_eye (held_small/door.py read_beside, pairs/pop_pair.py PopPair, pairs/targets.py
#              soft_loss) - the Eye's kept pairs are READ ONLY; torch; stdlib collections, copy, json,
#              math, sys, time, pathlib.
#  Description:
#    IS THE EYE READY FOR WHAT THE LAB BUILT? A read-only count of the live Eye's kept pairs, and a dry run of
#    the lab's merge rule on them. Nothing in the Eye is changed or written.
#      THE COUNT: every kept pair by kind (concept, hidden, synthetic, action, ...): how many, how many have
#      grown past one node, how many hold rows to be measured on, their nodes and weights.
#      THE DRY RUN: every two concept-kind pairs that hold rows of the same shape are weighed for merging by
#      description length (lab/merge.py's rule, here with each pair's own count of rows): apart, each pays for
#      its weights and its answers; merged, one pair's weights are paid once and it answers the other's rows
#      too, straight or turned over. Said: how many would merge, the weights that would save, and for each how
#      alike the two answer - with the rows each had, because on few rows weights outweigh answers and a merge
#      is cheap to accept (the research's caution; said beside every one).
#    What it shows is what the port needs first: the measure works on rows a pair holds.
#  User intention (Andrew, 2026-11-27 21:38): "Let's do something about all this and get the eye ready"; 20:11:
#    "Once we get it all in place and working right in the lab we can port everything from there into the warp
#    and convert the rest of the eye."
# ============================================================================
"""Count the Eye's kept pairs and dry-run the lab's merge rule on them. Read only."""
from __future__ import annotations

import collections
import copy
import json
import math
import sys
import time
from pathlib import Path

import torch

from .description import data_bits, model_bits

STATE = Path(__file__).resolve().parents[3] / "state"
RESULTS = Path(__file__).resolve().parents[1] / "results" / "eye_census.jsonl"

CONCEPT_KINDS = ("concept", "hidden", "synthetic")   # the kinds the Eye's concept book makes (eye/concepts.py)


def kind_of(name: str) -> str:
    """Intention: a pair's kind - what its name starts with ("concept:cat" -> "concept")."""
    return str(name).split(":", 1)[0].strip() or "?"


def weigh(a: dict, b: dict, cross: dict) -> dict:
    """Intention: two pairs - each {"name", "weights", "rows", "bits" (an answer's bits on its own rows)} - and
    `cross[(carrier name, opposite)]`, the bits an answer costs the carrier on the OTHER's rows. The bits apart,
    the fewest merged (who carries, whether turned over), and the saving (above nought: merge). The model is said
    as finely as the rows it has to account for can pin it down, so a pair carrying both is said over both."""
    apart = sum(model_bits(x["weights"], x["rows"]) + data_bits(x["bits"], x["rows"]) for x in (a, b))
    both, other, best = a["rows"] + b["rows"], {a["name"]: b, b["name"]: a}, None
    by_name = {a["name"]: a, b["name"]: b}
    for (carrier, opposite), bits_each in cross.items():
        mine, theirs = by_name[carrier], other[carrier]
        merged = model_bits(mine["weights"], both) + data_bits(mine["bits"], mine["rows"]) + data_bits(bits_each, theirs["rows"])
        if best is None or merged < best["merged_bits"]:
            best = {"carrier": carrier, "opposite": bool(opposite), "merged_bits": merged, "weights_saved": theirs["weights"]}
    return {"a": a["name"], "b": b["name"], **best, "apart_bits": apart, "saving": apart - best["merged_bits"], "merge": apart > best["merged_bits"]}


class Kept:
    """Intention: one kept pair read from the Eye's book - its name, its "is" network, its held rows."""

    def __init__(self, stem: str, eye_home: Path) -> None:
        """Intention: read it (read only); `ok` says whether it could be read."""
        from behemoth_eye.eye.held_small.door import read_beside
        from behemoth_eye.pairs.pop_pair import PopPair
        from .cost import weights_in_use
        self.stem, self.ok, self.name = stem, False, stem
        try:
            saved = read_beside(Path(eye_home) / "pairs" / f"{stem}.pt")
        except Exception:  # fault: ok a read-only look; a pair being written now is passed over and counted as not read
            saved = None
        if saved is None:
            return
        pair = PopPair.restore(copy.deepcopy(saved), "cpu")
        self.net, self.name, self.classes, self.ok = pair.normal, str(pair.name), list(pair.classes), True
        self.nodes, self.weights = int(self.net.nodes()), int(weights_in_use(self.net))
        rows = [(x.detach().cpu().float().reshape(-1), t.detach().cpu().float().reshape(-1)) for x, t in zip(self.net.held_x, self.net.held_t)]
        shape = rows[-1][0].shape if rows else None
        rows = [row for row in rows if row[0].shape == shape]
        self.x = torch.stack([x for x, _t in rows]) if rows else torch.zeros(0, 0)
        self.t = torch.stack([t for _x, t in rows]) if rows else torch.zeros(0, 0)
        if not rows:
            self.net = None     # a pair holding no rows cannot be weighed; its network is let go so thousands are not held at once
        else:
            self.net.held_x, self.net.held_t = [], []     # this copy's rows are held once, above

    def bits_on(self, x: torch.Tensor, t: torch.Tensor, opposite: bool = False) -> float:
        """Intention: the bits an answer costs this pair's network on these rows (turned over for an opposite)."""
        from behemoth_eye.pairs.targets import soft_loss
        from .merge import said
        logits = said(self.net, x)
        return float(soft_loss(logits.flip(1) if opposite else logits, t)) / math.log(2)

    def said_of(self, x: torch.Tensor) -> torch.Tensor:
        """Intention: which answer it gives each row."""
        from .merge import said
        return said(self.net, x).argmax(1)

    def as_weighed(self) -> dict:
        """Intention: what `weigh` needs of it."""
        return {"name": self.name, "weights": self.weights, "rows": int(self.x.shape[0]), "bits": self.bits_on(self.x, self.t)}


def count_table(pairs: list, not_read: int) -> list:
    """Intention: the count by kind, most pairs first."""
    lines = ["| kind | pairs | grown past one node | hold rows | mean rows held (of those) | nodes in all | weights in all |", "|---|---|---|---|---|---|---|"]
    by_kind = collections.defaultdict(list)
    for pair in pairs:
        by_kind[kind_of(pair.name)].append(pair)
    for kind, got in sorted(by_kind.items(), key=lambda item: -len(item[1])):
        holding = [p for p in got if p.x.shape[0]]
        lines.append(f"| {kind} | {len(got)} | {sum(1 for p in got if p.nodes > 1)} | {len(holding)} | "
                     f"{(sum(p.x.shape[0] for p in holding) / len(holding)) if holding else 0:.1f} | {sum(p.nodes for p in got)} | {sum(p.weights for p in got)} |")
    lines.append(f"| all | {len(pairs)} | {sum(1 for p in pairs if p.nodes > 1)} | {sum(1 for p in pairs if p.x.shape[0])} | - | {sum(p.nodes for p in pairs)} | {sum(p.weights for p in pairs)} |")
    if not_read:
        lines.append(f"\n{not_read} pairs could not be read (being written, or their file is not there).")
    return lines


def weigh_all(weights: torch.Tensor, rows: torch.Tensor, straight: torch.Tensor, turned: torch.Tensor) -> dict:
    """Intention: `weigh` for every two at once. weights[i], rows[i] of pair i; straight[i, j] / turned[i, j] the
    bits an answer costs pair i on pair j's rows (straight[i, i] is its own). Gives, for [i, j]: "saving" (apart
    less the fewest merged), "carrier_first" (i carries, else j), "opposite". The same sums as `weigh`."""
    said_model = lambda w, n: w * 0.5 * torch.log2(n.clamp(min=2.0))
    own = torch.diagonal(straight)
    alone = said_model(weights, rows) + rows * own
    apart = alone[:, None] + alone[None, :]
    both = rows[:, None] + rows[None, :]
    carried = lambda cross: said_model(weights[:, None], both) + (rows * own)[:, None] + rows[None, :] * cross   # the row's pair carries the column's
    ways = torch.stack([carried(straight), carried(turned), carried(straight).T, carried(turned).T])
    fewest, way = ways.min(0)
    return {"saving": apart - fewest, "carrier_first": way < 2, "opposite": (way % 2) == 1}


def taken(order: list) -> dict:
    """Intention: {the one merged away: (its carrier, turned over)} from merges given biggest saving first as
    (gone, carrier, opposite) - one already merged away, or already carrying, is left as it is (lab/merge.py)."""
    away, carrying = {}, set()
    for gone, carrier, opposite in order:
        if gone in away or gone in carrying or carrier in away:
            continue
        away[gone] = (carrier, opposite)
        carrying.add(carrier)
    return away


SHOWN = 40   # fault: ok how many merges the table shows; a thousand are in the jsonl


def dry_run(pairs: list, say=print) -> dict:
    """Intention: every two concept-kind pairs holding rows (of the commonest width, two answers) weighed at once.
    Each pair answers every held row once; what a pair costs on another's rows is the mean over that pair's rows.
    Little is held: two tables of pair by pair, never a list of every two."""
    from .merge import said
    able = [p for p in pairs if kind_of(p.name) in CONCEPT_KINDS and p.x.shape[0] and len(p.classes) == 2]
    widths = collections.Counter(int(p.x.shape[1]) for p in able)
    out = {"able": len(able), "weighed": 0, "merges": 0, "by_bits_alone": 0, "both_answers": 0, "merges_all_alike": 0, "turned": 0, "away": {}, "top": [], "weights_saved": 0, "other_widths": 0}
    if len(able) < 2:
        return out
    width = widths.most_common(1)[0][0]
    out["other_widths"] = sum(1 for p in able if p.x.shape[1] != width)
    able = [p for p in able if p.x.shape[1] == width]
    count = len(able)
    x, t = torch.cat([p.x for p in able]), torch.cat([p.t for p in able])
    owner = torch.cat([torch.full((p.x.shape[0],), at, dtype=torch.long) for at, p in enumerate(able)])
    rows = torch.tensor([float(p.x.shape[0]) for p in able])
    weights = torch.tensor([float(p.weights) for p in able])
    say(f"{time.strftime('%H:%M:%S')} {count} concept pairs hold rows ({int(rows.sum())} rows in all); {count * (count - 1) // 2} twos to weigh")
    own_says = torch.cat([said(p.net, p.x).argmax(1) for p in able])
    straight, turned, same, right = torch.zeros(count, count), torch.zeros(count, count), torch.zeros(count, count), torch.zeros(count, count)
    wanted_answer = t.argmax(1)
    for at, p in enumerate(able):
        logits = said(p.net, x)
        each = lambda given: torch.zeros(count).index_add_(0, owner, -(t * torch.log_softmax(given, dim=1)).sum(1) / math.log(2)) / rows
        straight[at], turned[at] = each(logits), each(logits.flip(1))
        same[at] = torch.zeros(count).index_add_(0, owner, (logits.argmax(1) == own_says).float())
        right[at] = torch.zeros(count).index_add_(0, owner, (logits.argmax(1) == wanted_answer).float()) / rows
        if at % 200 == 0:    # fault: ok how often progress is said
            say(f"{time.strftime('%H:%M:%S')} {at + 1} of {count} pairs have answered every held row")
    got = weigh_all(weights, rows, straight, turned)
    upper = torch.triu(torch.ones(count, count, dtype=torch.bool), diagonal=1)
    alike = (same + same.T) / (rows[:, None] + rows[None, :])
    by_bits_alone = int((upper & (got["saving"] > 0)).sum())
    # THE FAIR RULE (the Eye's own, eye/keep_if_better.py): the carrier must answer the other's held rows as right
    # as the other does itself, less only that reading's own noise - and both must hold rows of both answers (a
    # pair that says the same of every row it holds agrees with everything and shows nothing).
    is_share = torch.zeros(count).index_add_(0, owner, (wanted_answer == 0).float()) / rows
    both_answers = (is_share > 0) & (is_share < 1)
    own_right = torch.diagonal(right)
    smoothed = (own_right * rows + 0.5) / (rows + 1)
    bar = own_right - torch.sqrt(smoothed * (1 - smoothed) / rows)
    carries = lambda share_right: share_right >= bar[None, :]                       # [carrier, other]
    first_carries = torch.where(got["opposite"], carries(1 - right), carries(right))
    as_right = torch.where(got["carrier_first"], first_carries, first_carries.T)
    wanted = upper & as_right & both_answers[:, None] & both_answers[None, :]      # bits no longer decide (lab/judge.py): as right, and both hold both answers
    first, second = torch.where(wanted)
    order = torch.argsort(got["saving"][first, second], descending=True)
    first, second = first[order].tolist(), second[order].tolist()
    merges = []
    for i, j in zip(first, second):
        carrier, gone = (i, j) if bool(got["carrier_first"][i, j]) else (j, i)
        merges.append({"a": able[i].name, "b": able[j].name, "rows_a": int(rows[i]), "rows_b": int(rows[j]), "alike": float(alike[i, j]),
                       "carrier": able[carrier].name, "gone": able[gone].name, "opposite": bool(got["opposite"][i, j]),
                       "saving": float(got["saving"][i, j]), "weights_saved": int(weights[gone])})
    away = taken([(m["gone"], m["carrier"], m["opposite"]) for m in merges])
    by_name = {p.name: p for p in able}
    out.update({"able": count, "weighed": int(upper.sum()), "merges": len(merges), "by_bits_alone": by_bits_alone,
                "both_answers": int(both_answers.sum()), "turned": sum(1 for m in merges if m["opposite"]),
                "merges_all_alike": sum(1 for m in merges if m["alike"] in (0.0, 1.0)), "away": away, "top": merges[:1000],  # fault: ok how many are written down
                "weights_saved": sum(by_name[name].weights for name in away), "weights_able": int(weights.sum())})
    return out


def main(state: Path = STATE, most: int | None = None, say=print) -> dict:
    """Intention: read every kept pair (or the first `most`, a test's look), count, dry-run the merge, say and
    write it (results/eye_census.jsonl, EYE_CENSUS.md)."""
    eye_home = Path(state) / "models" / "eye"
    stems = sorted(note.stem for note in (eye_home / "pair_sizes").glob("*.json"))[:most]
    pairs, not_read = [], 0
    for at, stem in enumerate(stems):
        kept = Kept(stem, eye_home)
        if kept.ok:
            pairs.append(kept)
        else:
            not_read += 1
        if at % 500 == 0:    # fault: ok how often progress is said
            say(f"{time.strftime('%H:%M:%S')} read {at + 1} of {len(stems)} kept pairs")
    lines = ["## The Eye's kept pairs", ""] + count_table(pairs, not_read)
    found = dry_run(pairs, say)
    merges = found["top"]
    lines += ["", "## Dry run of the merge rule (nothing merged)", "",
              f"Concept-kind pairs holding rows: {found['able']}; holding rows of BOTH answers: {found['both_answers']}. Twos weighed: {found['weighed']}.",
              f"By bits alone {found['by_bits_alone']} twos would merge - not to be trusted: a pair's weights cost more bits than the few rows it holds, so almost any merge saves bits.",
              f"By the fair rule (fewer bits, AND the carrier answers the other's held rows as right as the other itself less its noise, AND both hold rows of both answers): {found['merges']}"
              f" ({found['turned']} turned over).",
              f"Taken biggest saving first, with no carrier itself carried: {len(found['away'])} pairs merged away, "
              f"saving {found['weights_saved']} of the {found.get('weights_able', 0)} weights those pairs use.",
              "", "| the two | rows each | answer alike | carried by | turned over | bits saved | weights saved |", "|---|---|---|---|---|---|---|"]
    for w in merges[:SHOWN]:
        lines.append(f"| {w['a']} + {w['b']} | {w['rows_a']}, {w['rows_b']} | {w['alike']:.2f} | {w['carrier']} | {'yes' if w['opposite'] else 'no'} | {w['saving']:.0f} | {w['weights_saved']} |")
    lines += ["", "On few rows weights outweigh answers, so a merge is cheap to accept. Read each line with its rows."]
    text = "\n".join(lines)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        when = time.strftime("%Y-%m-%d %H:%M:%S")
        for pair in pairs:
            out.write(json.dumps({"kind": "pair", "when": when, "name": pair.name, "pair_kind": kind_of(pair.name), "nodes": pair.nodes,
                                  "weights": pair.weights, "rows": int(pair.x.shape[0])}) + "\n")
        for w in merges:
            out.write(json.dumps({"kind": "would merge", "when": when, **w}) + "\n")
        out.write(json.dumps({"kind": "whole", "when": when, **{key: value for key, value in found.items() if key not in ("top", "away")},
                              "merged_away": len(found["away"])}) + "\n")
    (RESULTS.parent / "EYE_CENSUS.md").write_text("# Is the Eye ready: its kept pairs, and the merge rule dry-run on them\n\n" + text + "\n", encoding="utf-8")
    say(text)
    return {"pairs": len(pairs), "not_read": not_read, "weighed": found["weighed"], "merges": found["merges"]}


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "-" else STATE, int(sys.argv[2]) if len(sys.argv) > 2 else None)
