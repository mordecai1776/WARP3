# WARP3/projects/behemoth_eye/eye/refined_intake.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/refined_intake.py
#  Used by   : eye/eye.py (Eye._take_refined: before a concept pair is taught by any of the Eye's teachings); projects/pop_growth_lab/lab/refine_run.py
#              (inbox, mark_of, row_mark: how a proposal is named and delivered);
#              eye/tests/test_a_refined_pair_is_taken_in_only_if_it_holds.py.
#  Uses      : eye/keep_if_better.py (share_noise, worse), pairs/pop_net.py (PopNet.restore); torch; (stdlib)
#              hashlib, json, logging, time, pathlib.
#  Description:
#    HOW A CONCEPT PAIR REFINED IN THE LAB COMES INTO THE EYE. The lab (projects/pop_growth_lab) refines a copy of
#    a kept pair and, when the copy is more right with less, leaves a PROPOSAL in the Eye's inbox
#    (<eye home>/refined_in/<mark of the pair's name>.pt): the refined network's kept form and the marks of the
#    rows it was taught on. The Eye takes it in by its own hand, here, the next time that pair is about to be
#    taught - by a set (train_set), a piece (teach), rows (teach_rows) or looks (teach_looks); it is awake, nothing
#    else is changing it, and the teaching's own flow saves it after. `waiting` keeps the look cheap:
#      1. JUDGED IN PLACE on the pair's own held-back rows that the proposal was NOT taught on. With none, it waits.
#      2. Taken only if its share right there has not fallen below the pair's own by more than that reading's
#         noise (eye/keep_if_better.py - a temperature, not a bar), AND it is more right there than always saying
#         the commoner answer of those rows (the stronger yardstick: a network that says one answer is refused).
#      3. NOTHING IS THROWN AWAY: the network it replaces is first written to <eye home>/refined_replaced/.
#      4. The pair's "is" network becomes the refined one - the same object everything else holds, its name and
#         its held-back rows kept. The pair's other network is not touched.
#      5. Taken or refused, a line goes into <eye home>/refined_ledger.jsonl and the proposal leaves the inbox
#         (to refined_in/taken or refined_in/refused), so it is judged once.
#    A proposal that cannot be read or fitted is refused and said; it never stops the training that follows.
#  User intention (Andrew, 2026-11-27 22:51): "We need to have the internals of the eyes concept pairs update
#    with the current best from the lab and have the lab as a way to refine concept pairs." 22:24: "start
#    transforming the eye as data on structure comes in."
# ============================================================================
"""A lab-refined network is taken into its pair only if it holds on rows it never saw; the old one is kept."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path

import torch

_LOG = logging.getLogger(__name__)

INBOX, REPLACED, LEDGER = "refined_in", "refined_replaced", "refined_ledger.jsonl"


def mark_of(pair_name: str) -> str:
    """Intention: a proposal's file name from the pair's name - the same on the lab's side and the Eye's."""
    return hashlib.sha256(str(pair_name).encode("utf-8")).hexdigest()[:24] + ".pt"


def row_mark(row: torch.Tensor) -> str:
    """Intention: a row's mark - the same row gives the same mark wherever it is read."""
    return hashlib.sha1(row.detach().cpu().float().contiguous().numpy().tobytes()).hexdigest()[:16]


def inbox(home) -> Path:
    """Intention: where proposals wait for the Eye."""
    return Path(home) / INBOX


_WAITING: dict = {}     # {inbox path: (the folder's change mark, the names waiting)} - looked at again only when the folder changes


def waiting(home) -> frozenset:
    """Intention: the names of the proposals waiting in the inbox - read again only when the folder itself has
    changed, so asking before every teaching costs one look at the folder, not a look at every file."""
    box = inbox(home)
    try:
        changed = box.stat().st_mtime_ns
    except OSError:  # fault: ok no inbox folder means nothing was ever left for the Eye - an empty set is the truth
        return frozenset()
    held = _WAITING.get(str(box))
    if held is None or held[0] != changed:
        held = (changed, frozenset(file.name for file in box.glob("*.pt")))
        _WAITING[str(box)] = held
    return held[1]


def right_on(net, rows: list, wanted: list) -> float:
    """Intention: the share of these rows the network answers right, the network left as it was found."""
    was = net.model.training
    net.model.train(False)
    try:
        with torch.inference_mode():
            said = net.model(torch.stack(rows).to(net.device)).float().argmax(1).cpu()
    finally:
        net.model.train(was)
    return float((said == torch.stack(wanted).float().cpu().argmax(1)).float().mean())


def _note(home: Path, line: dict) -> dict:
    """Intention: one line in the ledger of what was done with a proposal."""
    line = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), **line}
    with (Path(home) / LEDGER).open("a", encoding="utf-8") as out:
        out.write(json.dumps(line) + "\n")
    return line


def _leave(file: Path, where: str) -> None:
    """Intention: the proposal leaves the inbox for a folder beside it, never over one already there."""
    target = file.parent / where / f"{file.stem}_{time.strftime('%Y%m%d_%H%M%S')}{file.suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    file.replace(target)


def take(home, pair) -> dict | None:
    """Intention: the whole of the description above for one pair; the ledger line, or None when no proposal
    waits (or it must go on waiting for rows it was not taught on)."""
    from ..pairs.pop_net import PopNet
    from .keep_if_better import share_noise, worse
    file = inbox(home) / mark_of(pair.name)
    if not file.exists():
        return None
    try:
        proposal = torch.load(file, map_location="cpu", weights_only=False)
        own = pair.normal
        taught = set(proposal.get("taught", ()))
        rows = [(x, t) for x, t in zip(own.held_x, own.held_t) if x.shape == own.held_x[-1].shape and row_mark(x) not in taught]
        if not rows:
            return None                                    # it waits: nothing here it was not taught on
        new = PopNet.restore(proposal["net"], str(own.device))
        xs, ts = [x for x, _t in rows], [t for _x, t in rows]
        before, after = right_on(own, xs, ts), right_on(new, xs, ts)
        noise = share_noise(before, len(rows))
        said = {"pair": pair.name, "way": proposal.get("way"), "rows": len(rows), "before": before, "after": after, "noise": noise,
                "nodes_before": int(own.nodes()), "nodes_after": int(new.nodes())}
        if worse(before, after, noise):
            _leave(file, "refused")
            return _note(home, {**said, "done": "refused: it fell past the noise on rows it never saw"})
        # Intention (measured 2026-11-28, projects/pop_growth_lab results/RELATE.md: the pair as it is was a sound
        # yardstick for 5 of 30 pairs, and most "refined" networks had only learned to say the commoner answer):
        # the proposal must also be MORE right than always saying the commoner answer of these rows. One that is
        # not has learned nothing a pair is for, however poor the pair it would replace.
        tops = [int(t.argmax()) for t in ts]
        one_answer = max(tops.count(top) for top in set(tops)) / len(tops)
        said["one_answer"] = one_answer
        if after <= one_answer:
            _leave(file, "refused")
            return _note(home, {**said, "done": "refused: no more right than always saying the commoner answer"})
        kept_rows = (list(own.held_x), list(own.held_t))
        old = Path(home) / REPLACED / f"{file.stem}_{time.strftime('%Y%m%d_%H%M%S')}.pt"
        old.parent.mkdir(parents=True, exist_ok=True)
        torch.save(own.kept(), old)                        # nothing thrown away: the network it replaces
        new.name = own.name
        new.held_x.clear()
        new.held_t.clear()
        for x, t in zip(*kept_rows):
            new.held_x.append(x)
            new.held_t.append(t)
        new.checkpoint_revision = int(getattr(own, "checkpoint_revision", 0)) + 1    # the save sees the pair changed
        vars(own).clear()                                  # the same object everything else holds; only what is in it changes
        vars(own).update(vars(new))
        _leave(file, "taken")
        return _note(home, {**said, "done": "taken", "replaced_kept_as": old.name})
    except Exception as exc:  # noqa: BLE001 - a proposal that cannot be read or fitted must never stop the training that follows
        _LOG.warning("refined intake: %s: %s: %s", pair.name, type(exc).__name__, exc)
        try:
            _leave(file, "refused")
            return _note(home, {"pair": pair.name, "done": f"refused: {type(exc).__name__}: {exc}"})
        except Exception as note_error:  # noqa: BLE001 - failed refusal bookkeeping must not stop the training
            _LOG.warning("refined intake: could not record refusal for %s: %s: %s",
                         pair.name, type(note_error).__name__, note_error)
            return None
