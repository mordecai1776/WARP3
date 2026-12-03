# WARP3/projects/pop_growth_lab/lab/forms_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/forms_run.py
#  Used by   : run by hand or by the lane (python -m pop_growth_lab.lab.forms_run <seconds> <seeds>).
#  Uses      : lab/forms.py (FORMS, Forms, right_by_form), lab/carry.py (Carried), lab/subgroups.py (reads, ladder, own,
#              eye_wide, at_least_human, Subgroups, GroupSays, PRICES), lab/concept_world.py (Learned, Plugged),
#              lab/plug_run.py (taught), lab/description.py, lab/modalities.py (MODALITIES); torch; stdlib json,
#              math, sys, time, pathlib.
#  Description:
#    RECOVERY FROM ONE FORM TO ANOTHER, AND SUBGROUPS AS THE DATA COMES IN. A concept of three named forms
#    (lab/forms.py) is met in a misleading order, one pair carried all the way:
#      "one then the rest" - the usual form first, then the second, then the rare one;
#      "rare first"        - the rare form first, then the usual ones.
#    All the way it is read on the WHOLE true concept (pieces never shown, every form): how right in all and on
#    each form apart, its nodes and weights. Every stretch ends when the pair rests on what it has met (lab/rest.py);
#    its share of the time is only a cap. Beside it two fresh pairs given every form from the start: one with the
#    cap of one stretch ("fresh, same time on all"), one with the cap of them all.
#    RECOVERY is said two ways: how many batches after the last form came the carried pair first did as well as
#    the fresh pair's end; and whether, in the same time on the same pieces, it ended as right for as few weights
#    (can a pair that learned a misleading form still learn like a new one).
#    SUBGROUPS: when each stretch ends the concept's "is" pieces met so far are grouped as its own pair reads
#    them, at every price (lab/subgroups.py): the count at the concept's own price, the count never coarser than
#    the named forms met, and - when the run ends - the count at the one Eye-wide price. That is the flux.
#    HIDDEN CONCEPTS: when every form has come, each subgroup (at human use) is taught to an Eye hidden concept
#    pair; it is said which named form it holds, and which modality (a subgroup that is one modality and not one
#    form is said so); the concept is taught again with them plugged in the Eye's way and weighed by description
#    length against the carried pair alone.
#    Said and written (results/forms.jsonl); the tables at the end (results/FORMS.md).
#  User intention (Andrew, 2026-11-27 20:11): "test if the pairs can recover from one form to another ... use
#    hidden networks to define out subgroups that we adapt to data we can find. This will cause the space to be
#    in a constant state of flux as data comes in. In time it will lessen".
# ============================================================================
"""A concept's forms arrive in a misleading order: recovery, subgroups over time, subgroups as hidden concepts."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import torch

from .carry import Carried
from .concept_world import Learned, Plugged
from .description import description_bits, model_bits
from .judge import pays
from .forms import FORMS, Forms, right_by_form
from .modalities import MODALITIES
from .plug_run import taught
from .subgroups import PRICES, GroupSays, Subgroups, at_least_human, eye_wide, ladder, own, reads

RESULTS = Path(__file__).resolve().parents[1] / "results" / "forms.jsonl"

READS = 8   # fault: ok how many times a stretch is read - a measure's own grid

# Intention: each order - the forms met in each stretch, one after another.
ORDERS = {"one then the rest": (("corner",), ("corner", "low_band"), ("corner", "low_band", "far_corner")),
          "rare first": (("far_corner",), ("far_corner", "corner"), ("far_corner", "corner", "low_band"))}


def reading(carried: Carried, task: Forms) -> dict:
    """Intention: where the pair stands on the whole true concept, and on each form apart."""
    return {**carried.got(), "by_form": right_by_form(carried.net, task, carried.seed)}


def met_is(task: Forms, seed: int) -> tuple:
    """Intention: the "is" pieces the teaching holds now - (rows, each one's form, each one's modality)."""
    keep = task.met_rows(seed)
    rows, spread, came_by = task.whole(seed, True)
    form = task.form_of(seed, True)
    there = keep[spread[keep][:, 0] > 0.5]
    return rows[there], form[there], [came_by[int(at)] for at in there]


def grouped(net, task: Forms, seed: int) -> dict:
    """Intention: the ladder of groupings of the "is" pieces met so far, as the pair reads them; the own price's
    place, and the place never coarser than the named forms met."""
    rows, form, _by = met_is(task, seed)
    points = reads(net, rows)
    rungs = ladder(points, form)
    mine = own(rungs)
    return {"points": points, "rungs": rungs, "own": mine, "human": at_least_human(rungs, mine, len(task.met)), "pieces": int(rows.shape[0])}


def said_price(price: float) -> float | None:
    """Intention: a price as it is written down - None for the price nothing can pay (the concept kept whole)."""
    return None if math.isinf(price) else float(price)


def holds(inside: list, names: list) -> tuple:
    """Intention: what most of these pieces are - (the name, its share of them)."""
    counts = {name: int(sum(1 for value in inside if value == name)) for name in names}
    best = max(counts, key=counts.get)
    return best, counts[best] / max(len(inside), 1)


def tables(rows: list) -> str:
    """Intention: the recovery table, the flux table, the hidden-concept table - means over the seeds."""
    mean = lambda values: sum(values) / len(values) if values else float("nan")
    seeds = sorted({r["seed"] for r in rows if "seed" in r})
    lines = ["## Recovery", "", "| order | stretch | forms met | right on the whole | " + " | ".join(FORMS) + " | nodes | weights |", "|---|---|---|---|---|---|---|---|---|"]
    ends = [r for r in rows if r["kind"] == "reading" and r["last_of_stretch"]]
    for order in ORDERS:
        for stretch in range(len(ORDERS[order])):
            got = [r for r in ends if r["order"] == order and r["stretch"] == stretch]
            if got:
                lines.append(f"| {order} | {stretch + 1} | {', '.join(ORDERS[order][stretch])} | {mean([r['right'] for r in got]):.3f} | "
                             + " | ".join(f"{mean([r['by_form'].get(name, float('nan')) for r in got]):.3f}" for name in FORMS)
                             + f" | {mean([r['nodes'] for r in got]):.1f} | {mean([r['weights'] for r in got]):.0f} |")
    for way in ("fresh, same time on all", "fresh, the whole time"):
        got = [r for r in rows if r["kind"] == "fresh" and r["way"] == way and r["last"]]
        if got:
            lines.append(f"| {way} | - | all from the start | {mean([r['right'] for r in got]):.3f} | "
                         + " | ".join(f"{mean([r['by_form'].get(name, float('nan')) for r in got]):.3f}" for name in FORMS)
                         + f" | {mean([r['nodes'] for r in got]):.1f} | {mean([r['weights'] for r in got]):.0f} |")
    lines.append("")
    for order in ORDERS:
        soon = []
        for seed in seeds:
            fresh = [r for r in rows if r["kind"] == "fresh" and r["way"] == "fresh, same time on all" and r["seed"] == seed and r["last"]]
            last = [r for r in rows if r["kind"] == "reading" and r["order"] == order and r["seed"] == seed and r["stretch"] == len(ORDERS[order]) - 1]
            if fresh and last:
                began = last[0]["batches_at_stretch_start"]
                reached = [r["batches"] - began for r in last if r["right"] >= fresh[0]["right"]]
                soon.append(f"seed {seed}: {str(reached[0]) + ' batches' if reached else 'not in the time'}"
                            f" (ended {last[-1]['right']:.3f} with {last[-1]['weights']} weights; fresh {fresh[0]['right']:.3f} with {fresh[0]['weights']})")
        if soon:
            lines.append(f"{order} - after the last form came, as right as the fresh pair's end after: " + "; ".join(soon))
    lines += ["", "## Subgroups as the forms come in", "", "| order | stretch | forms met | is pieces | subgroups: own price | never coarser than human use | at the Eye-wide price | own price (x whole spread) |", "|---|---|---|---|---|---|---|---|"]
    for order in ORDERS:
        for stretch in range(len(ORDERS[order])):
            got = [r for r in rows if r["kind"] == "subgroups" and r["order"] == order and r["stretch"] == stretch]
            if got:
                wide = [r.get("count_eye_wide") for r in got if r.get("count_eye_wide") is not None]
                lines.append(f"| {order} | {stretch + 1} | {len(ORDERS[order][stretch])} | {mean([r['pieces'] for r in got]):.0f} | {mean([r['count_own'] for r in got]):.1f} | "
                             f"{mean([r['count_human'] for r in got]):.1f} | {(f'{mean(wide):.1f}' if wide else '-')} | {', '.join('whole' if r['price_own'] is None else format(r['price_own'], '.3f') for r in got)} |")
    wide = [r for r in rows if r["kind"] == "eye_wide"]
    if wide:
        lines += ["", f"The Eye-wide price (fewest bits over every reading together): {'none paid - every concept kept whole' if wide[-1]['price'] is None else format(wide[-1]['price'], '.3f') + ' x the whole spread'}."]
    lines += ["", "## Subgroups as hidden concepts", "", "| order | seed | subgroup | pieces | mostly the form | share | mostly the modality | share | hidden pair right |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["kind"] == "hidden":
            lines.append(f"| {r['order']} | {r['seed']} | {r['group']} | {r['pieces']} | {r['form']} | {r['form_share']:.2f} | {r['modality']} | {r['modality_share']:.2f} | {r['right']:.3f} |")
    lines += ["", "| order | carried pair alone: right | weights | bits | with its subgroups plugged in: right | weights | bits | kept |", "|---|---|---|---|---|---|---|---|"]
    for order in ORDERS:
        got = [r for r in rows if r["kind"] == "with_subgroups" and r["order"] == order]
        if got:
            lines.append(f"| {order} | {mean([r['alone']['right'] for r in got]):.3f} | {mean([r['alone']['weights'] for r in got]):.0f} | {mean([r['alone_bits'] for r in got]):.0f} | "
                         f"{mean([r['with']['right'] for r in got]):.3f} | {mean([r['with']['weights'] for r in got]):.0f} | {mean([r['with_bits'] for r in got]):.0f} | "
                         f"{sum(1 for r in got if r['kept'])} of {len(got)} |")
    lines += ["", "bits = description length: the weights in use (each subgroup's pair counted once) and the answers still to be said, over the taught pieces."]
    return "\n".join(lines)


def main(seconds: float, seeds: int, say=print, pool: int | None = None, orders=None, reads_each: int = READS) -> list:
    """Intention: every seed - the two fresh pairs, then each order carried through its stretches, its subgroups
    read at each stretch's end, and at the end its subgroups taught as hidden concepts and plugged back. The time
    is shared: a share a stretch, two shares for the hidden pairs together, one for the plugged concept, one and
    a stretch-count of shares for the fresh pairs."""
    orders = {name: ORDERS[name] for name in (ORDERS if orders is None else orders)}
    longest = max(len(stretches) for stretches in orders.values())
    shares = 1 + longest + sum(len(stretches) + 3 for stretches in orders.values())
    share, rows, ladders = seconds / (seeds * shares), [], []
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as out:
        def keep(row: dict) -> None:
            row["when"] = time.strftime("%Y-%m-%d %H:%M:%S")
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            out.flush()
        for seed in range(1, seeds + 1):
            for way, stretches in (("fresh, same time on all", 1), ("fresh, the whole time", longest)):
                task = Forms(pool)
                fresh = Carried(task, seed)
                for at in range(stretches * reads_each):
                    rested = fresh.teach(share / reads_each)                   # to rest; the time is only the cap
                    last = rested or at == stretches * reads_each - 1
                    keep({"kind": "fresh", "way": way, "seed": seed, "last": last, "rested": rested, **reading(fresh, task)})
                    if last:
                        break
                say(f"{time.strftime('%H:%M:%S')} seed {seed} {way}: right {rows[-1]['right']:.3f}, by form {rows[-1]['by_form']}, weights {rows[-1]['weights']}")
            for order, stretches in orders.items():
                task = Forms(pool)
                task.meet(stretches[0])
                carried, found = Carried(task, seed), None
                for stretch, met in enumerate(stretches):
                    task.meet(met)
                    began = carried.number
                    carried.new_stretch()
                    for at in range(reads_each):
                        rested = carried.teach(share / reads_each)             # to rest on the forms met so far; the time is only the cap
                        last = rested or at == reads_each - 1
                        keep({"kind": "reading", "order": order, "seed": seed, "stretch": stretch, "met": list(met), "last_of_stretch": last, "rested": rested,
                              "batches_at_stretch_start": began, **reading(carried, task)})
                        if last:
                            break
                    found = grouped(carried.net, task, seed)
                    ladders.append(found["rungs"])
                    keep({"kind": "subgroups", "order": order, "seed": seed, "stretch": stretch, "met": list(met), "pieces": found["pieces"],
                          "ladder": [[None if math.isinf(r["price"]) else r["price"], r["count"], r["bits"], r["homes"]] for r in found["rungs"]], "ladder_at": len(ladders) - 1,
                          "price_own": said_price(found["rungs"][found["own"]]["price"]), "count_own": found["rungs"][found["own"]]["count"],
                          "price_human": said_price(found["rungs"][found["human"]]["price"]), "count_human": found["rungs"][found["human"]]["count"]})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {order}, stretch {stretch + 1} ({', '.join(met)}): right on the whole {rows[-2]['right']:.3f}, "
                        f"by form {rows[-2]['by_form']}, weights {rows[-2]['weights']}; subgroups {rows[-1]['count_own']} at its own price, "
                        f"{rows[-1]['count_human']} never coarser than human use")
                alone = reading(carried, task)
                groups = found["rungs"][found["human"]]["groups"]
                is_rows, form, came_by = met_is(task, seed)
                subgroups, hidden = Subgroups(carried.net, found["points"], groups), []
                count = int(groups.max()) + 1 if groups.numel() else 0
                for g in range(count):
                    part = GroupSays(task, subgroups, g, f"subgroup {g} of forms")
                    inside = [at for at in range(len(came_by)) if int(groups[at]) == g]
                    is_form, form_share = holds([list(task.forms)[int(form[at])] for at in inside], list(task.forms))
                    by, by_share = holds([came_by[at] for at in inside], list(MODALITIES))
                    if not part.splits(seed):
                        continue
                    net, got = taught(part, seed, 2 * share / count)
                    hidden.append((Learned(part.name, part, net), got))
                    keep({"kind": "hidden", "order": order, "seed": seed, "group": g, "pieces": len(inside), "form": is_form, "form_share": form_share,
                          "modality": by, "modality_share": by_share, **got})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {order}: subgroup {g} ({len(inside)} pieces) is mostly {is_form} ({form_share:.2f}), "
                        f"mostly {by} ({by_share:.2f}); hidden pair right {got['right']:.3f}")
                if hidden:
                    _net, with_got = taught(Plugged(task.rung, [learned for learned, _got in hidden], pool), seed, share)
                    with_got = {**with_got, "bits": with_got["loss"] / math.log(2)}
                    alone_bits = description_bits(alone["bits"], alone["weights"], task.pool)
                    with_bits = description_bits(with_got["bits"], with_got["weights"], task.pool) + sum(model_bits(got["weights"], task.pool) for _l, got in hidden)
                    # THE DECISION (lab/judge.py): as right as the carried pair alone, for fewer weights with the subgroups' counted in
                    kept = pays(with_got["right"], alone["right"], int(task.whole(seed, False)[0].shape[0]),
                                with_got["weights"] + sum(got["weights"] for _l, got in hidden), alone["weights"])
                    keep({"kind": "with_subgroups", "order": order, "seed": seed, "alone": alone, "with": with_got, "alone_bits": alone_bits,
                          "with_bits": with_bits, "kept": kept})
                    say(f"{time.strftime('%H:%M:%S')} seed {seed} {order}: carried pair alone right {alone['right']:.3f} weights {alone['weights']} bits {alone_bits:.0f}; "
                        f"with {len(hidden)} subgroups plugged in right {with_got['right']:.3f} weights {with_got['weights']} bits {with_bits:.0f} -> "
                        f"{'kept' if kept else 'not kept'} (as right for fewer weights)")
        if ladders:
            wide = eye_wide(ladders)
            for row in rows:
                if row["kind"] == "subgroups":
                    rungs = ladders[row["ladder_at"]]
                    row["count_eye_wide"] = rungs[wide]["count"]
                    row["count_eye_wide_human"] = rungs[at_least_human(rungs, wide, len(row["met"]))]["count"]
            keep({"kind": "eye_wide", "price": said_price(PRICES[wide]), "counts": [[r["order"], r["seed"], r["stretch"], r["count_eye_wide"], r["count_eye_wide_human"]]
                                                                      for r in rows if r["kind"] == "subgroups"]})
            say(f"{time.strftime('%H:%M:%S')} the Eye-wide price is {PRICES[wide]:.3f} x the whole spread (inf: none paid, every concept kept whole)")
    text = tables(rows)
    (RESULTS.parent / "FORMS.md").write_text("# A concept of several forms met in a misleading order\n\n" + text + "\n", encoding="utf-8")
    say(text)
    return rows


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]))
