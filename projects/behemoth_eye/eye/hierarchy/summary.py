# WARP3/projects/behemoth_eye/eye/hierarchy/summary.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/summary.py
#  Used by   : eye/warp_eye.py (WarpEye.save writes it beside the Eye, as
#              state/models/eye/hierarchy.json), state/diagnostics/probes/
#              eye_hierarchy_probe.py, warp2/app/pages/eye_tree.py (reads the
#              file), eye/tests/test_hierarchy.py.
#  Uses      : eye/relations/book.py (the relations), eye/relations/pair_rows.py (standing_rows), eye/relations/
#              space.py (the real concepts' scale), eye/relations/link.py
#              (through the Eye), eye/hierarchy/
#              hierarchy.py (the tree); (stdlib) time.
#  Description:
#    WHAT A PERSON NEEDS TO SEE OF THE HIERARCHY, small enough to read in a
#    window without opening the Eye (eye.pt and its pairs are gigabytes).
#    For each side (concepts, actions): the tree, group by group (members,
#    how it was cut, what it gained, whether its sides are opposites, its
#    pair, the tokens placed at it); every relation that stands, as
#    [a, b, value, shared]; the proven mix of each name the relations can
#    explain; and how steady the relations are (sets of looks, mean gap).
#    On the concept side too: the scale the real concepts set (closest and
#    usual distance) with the models too close to them (relations/space.py),
#    and each model's link to the activation layer (relations/link.py); the
#    same link on the action side; and each task — its concept, how its
#    concept and action things have done, and what it uses (tasks.py).
#    Mixes are worked out again only when the relations have taken in new
#    looks since the last time — the rest is carried over.
#    A FEW AT A TIME (2026-11-08, BUILD_LOG 1451): working out every name's
#    mix at once took hours inside the Eye's save (1,840 names; the main
#    runner held in teach_eye_what_was_made and train_pairs for 2-5 hours).
#    Each write now works out mixes, oldest first, for no longer than the
#    time since the last write's mixes ended, so mixes never take more than
#    half the time; the rest wait their turn and the last ones found are shown.
#    ONLY THE NAMES THAT MOVED (2026-11-18, BUILD_LOG 1721): when the sets
#    move, only names whose own count of looks moved since their mix was
#    worked out come due — not every name.
#    BY ITS OWN ANSWERS (2026-12-06, BUILD_LOG 2738): "its own looks" is now
#    counted from the sets of the models' own answers (book.own), since the
#    activation layer's look on every pair moved every count every cascade.
#    A carried mix shows its drift (share of its looks taken in since it was
#    worked out), and the most drifted are worked out again, hottest first,
#    for as long as the due ones took (Muse 3250).
#    KEPT WHEN NOTHING MOVED (2026-11-23, BUILD_LOG 2214): given `kept`
#    (hierarchy/kept_relations.py), a side's relations are copied from the
#    last hierarchy.json when their key is the same - 452 MB made again in
#    ~100 s of every save while the book had not moved.
#  User intention (Andrew, 2026-09-25): "Add an Eye tree tab" — "The shown
#    data needs to be pruned out to what is needed to understand with more
#    of a visuals centered concept".
# ============================================================================
"""The hierarchy and relations of both sides, as small plain data for the window."""
from __future__ import annotations

import time


def standing(book) -> list:
    """Intention: every relation that stands, once per two names: [a, b, value, shared]."""
    return list(each_standing(book))


def each_standing(book):
    """Intention: one relation at a time; never make the whole upper triangle's Python rows for a save."""
    if not book.train.names:
        return
    from ..relations.pair_rows import standing_rows
    table = book.table()
    names = book.train.names
    # Intention (BUILD_LOG 2749): a row's standing twos read out of the two tables at once, not one tensor
    # element at a time - 13.2M twos took 143 s of each save that way (save_phases.jsonl 2026-12-06 20:40Z).
    # Same rows, same numbers (tolist gives what float() of each element gave), same order.
    # Intention (BUILD_LOG 2931): the rows come from pair_rows.standing_rows - through the table's pairs when it is
    # held as pairs, never a row of the full table for every name.
    for i, js, values, shared in standing_rows(table, len(names)):
        for j, value, share in zip(js.tolist(), values.tolist(), shared.tolist()):
            yield [names[i], names[j], round(float(value), 4), round(float(share), 1)]


def looks_of(book) -> dict:
    """How many looks each name has taken in (learned-from plus held-back): {name: count}; None when the book cannot say.

    Intention (2026-11-18, BUILD_LOG 1721): a name's own relations are
    written only in the sets of looks it was in, and each such set adds to
    its count — so a count that has not moved since its mix was worked out
    says its own relations have not moved either.
    """
    return _counts_of((book.train, getattr(book, "held", None)))


def own_looks_of(book) -> dict:
    """How many sets of the models' OWN answers each name was in: {name: count}; None when the book keeps none.

    Intention (BUILD_LOG 2738; 2736: every save had ~4,800 of ~4,800 mixes due, 184-204 s a save): the
    activation layer's answer for every pair is written as one look each cycle (eye.py _relate), so every
    name's train+held count moves on every cascade and the 1721 rule never left a name out. A name's own
    count moves only when its own model answered — that is what "its own looks moved" means.
    """
    return _counts_of((getattr(book, "own", None),))


def _counts_of(grams) -> dict:
    """Intention: each name's count of looks summed over the given sets of sums; None when one cannot say."""
    out = {}
    for gram in grams:
        single = getattr(gram, "single", None) if gram is not None else None
        index = getattr(gram, "index", None) if gram is not None else None
        if single is None or index is None or "n" not in single:
            return None
        counts = single["n"].tolist()
        for name, i in index.items():
            out[name] = round(out.get(name, 0.0) + float(counts[i]), 4)
    return out


def drift_of(then: float, now: float) -> float:
    """Intention (Muse 3250: a carried mix shows how far it may have moved): the share of a name's looks taken in
    since its mix was worked out, 0..1 — a temperature, not a bar."""
    if then is None or not now or now <= then:
        return 0.0
    return round(1.0 - float(then) / float(now), 4)


def mixes(book, before: dict = None, clock=time.time, work: bool = True) -> dict:
    """Each name's proven mix, {name: {part: weight}} with how much of the held-back looks it explains, and which names wait their turn.

    Returns {"mixes", "mixes_sets", "mixes_left", "mixes_ended",
    "mixes_looks", "mixes_due", "mixes_total", "mixes_seconds"}. Intention
    (Andrew, 2026-11-08: "It says its still not running fix it"; BUILD_LOG
    1445): carried over while the relations are unchanged. When they have
    moved, the names whose own looks moved since their mix was worked out
    are due again (BUILD_LOG 1721, 2026-11-18: before, EVERY name came due
    whenever any set moved — about 3,555 names, 6 of 11 samples of a
    37-minute save; that was a builder's rule, not Andrew's word, muse-1975).
    A name never worked out under a count, or a book that cannot say its
    counts, is due as before. Names still waiting keep their place at the
    front, the ones just worked out go to the back, so every due name comes
    round. One write works on them only as long as the time since the last
    write's mixes ended (at least one name) — a calculable share, never a
    set number — so the Eye's save hands control back instead of holding the
    runner for hours. `mixes_due` and `mixes_seconds` say how many came due
    this write and how long the mixes took, so a slow save shows its share.
    `clock` is how time is read, so a test can say it.
    """
    before = before or {}
    # Intention (BUILD_LOG 2737): the denominator is this same relation-name population, not concept pairs.
    # This is receipt metadata only; neither the due rule nor the mix calculations change.
    names = list(book.train.names)
    here = set(names)
    out = {n: v for n, v in (before.get("mixes") or {}).items() if n in here}
    left = [n for n in before.get("mixes_left", []) if n in here]
    counts = looks_of(book)
    own = own_looks_of(book)
    seen = {n: c for n, c in (before.get("mixes_looks") or {}).items() if n in here}
    seen_own = {n: c for n, c in (before.get("mixes_own_looks") or {}).items() if n in here}
    due = 0
    moved_sets = before.get("mixes_sets", before.get("sets")) != book.sets
    if moved_sets:
        waiting = set(left)
        if own is None or counts is None:
            moved = [n for n in names if n not in waiting
                     and (counts is None or n not in seen or seen[n] != counts.get(n))]
        else:
            # Intention (BUILD_LOG 2738): due when the name's OWN answers moved (or it was never worked out under
            # an own count); a name only the activation layer's looks touched is carried over with its drift.
            moved = [n for n in names if n not in waiting
                     and (n not in seen_own or n not in seen or seen_own[n] != own.get(n, 0.0))]
        due = len(moved)
        left = left + moved
    out = {n: dict(v) for n, v in out.items()}
    ended = before.get("mixes_ended")
    # Intention (BUILD_LOG 2135; 2026-11-20 06:31 exit_stacks.txt): `work` False when the process is ending - no
    # new mix is worked out, every due name keeps its place for the next process, so the ending write never holds
    # the runner past the watcher's patience (it was still in combined_corr 120 s after the run ended).
    if not left or not work:
        _mark_drift(out, seen, counts)
        return {"mixes": out, "mixes_sets": book.sets, "mixes_left": left, "mixes_ended": ended,
                "mixes_looks": seen, "mixes_own_looks": seen_own, "mixes_due": due, "mixes_drift_worked": 0,
                "mixes_total": len(names), "mixes_seconds": 0.0}
    started = clock()
    allowance = started - float(ended) if ended else 0.0
    while left:
        _work_out(book, left.pop(0), out, seen, seen_own, counts, own)
        if clock() - started >= allowance:
            break
    # Intention (Muse 3250 condition 2; BUILD_LOG 2738): the carried mixes that drifted most are worked out again,
    # hottest first, for as long as the due ones just took (at least one name), so every drifted mix comes round.
    drifted = 0
    if moved_sets and not left and own is not None and counts is not None:
        spent = clock() - started
        hot = sorted((n for n in out if n in seen and drift_of(seen[n], counts.get(n)) > 0.0),
                     key=lambda n: -drift_of(seen[n], counts.get(n)))
        begun = clock()
        for name in hot:
            _work_out(book, name, out, seen, seen_own, counts, own)
            drifted += 1
            if clock() - begun >= spent or clock() - started >= allowance:
                break
    _mark_drift(out, seen, counts)
    finished = clock()
    return {"mixes": out, "mixes_sets": book.sets, "mixes_left": left, "mixes_ended": finished,
            "mixes_looks": seen, "mixes_own_looks": seen_own, "mixes_due": due, "mixes_drift_worked": drifted,
            "mixes_total": len(names), "mixes_seconds": round(finished - started, 3)}


def _work_out(book, name, out, seen, seen_own, counts, own) -> None:
    """Intention: one name's mix worked out now, and the counts it was worked out under kept beside it."""
    found = book.mix(name)
    if found:
        out[name] = {"parts": {p: round(w, 4) for p, w in found["parts"].items()},
                     "held": round(found["held"], 4)}
    else:
        out.pop(name, None)
    if counts is not None and name in counts:
        seen[name] = counts[name]
    if own is not None:
        seen_own[name] = own.get(name, 0.0)


def _mark_drift(out, seen, counts) -> None:
    """Intention (Muse 3250 condition 1): each mix shows, beside itself, how far it may have drifted since it was
    worked out (0 = just worked out), so the window and the judge see a carried mix as carried."""
    if counts is None:
        return
    for name, mix in out.items():
        mix["drift"] = drift_of(seen.get(name), counts.get(name))


def side(book, hierarchy, before: dict = None, streamed: bool = False, work: bool = True, kept=None,
         name: str = "") -> dict:
    """Intention: one side's tree, relations, mixes and steadiness; `work` False carries the mixes over unworked;
    `kept` (BUILD_LOG 2214) gives a streamed side's relations copied from the last write when nothing moved."""
    if streamed and kept is not None:
        relations = kept.of(name, book)
    else:
        relations = each_standing(book) if streamed else standing(book)
    return {"tree": hierarchy.tree.as_dict() if hierarchy.tree is not None else None,
            "relations": relations,
            **mixes(book, before, work=work),
            "sets": book.sets, "gap": book.gaps.get("mean", 0.0),
            # Intention (BUILD_LOG 2948; muse-3769 "name the first receipt"): the whole gap record on the file's
            # face - measured, not measured, partial, dropped-not-a-number and the set its counting began at.
            "gaps": dict(getattr(book, "gaps", None) or {}),
            "builds": hierarchy.rebuild.builds, "moved": hierarchy.rebuild.moved,
            "pairs_made": sum(1 for n in hierarchy.tree.walk() if n.pair) if hierarchy.tree is not None else 0}


def space(eye, before: dict = None) -> dict:
    """Intention: show the scale without waking deferred models just to write a display snapshot."""
    deferred = sum(p.kind == "concept" and p.peek_pair() is None
                   for p in eye.concepts.pairs.values())
    if deferred:
        prior = before or {}
        return {"closest_real": prior.get("closest_real"), "usual_real": prior.get("usual_real"),
                "too_close": prior.get("too_close", []), "measured_at": prior.get("measured_at"),
                "current": False, "deferred_pairs": deferred}
    from ..relations.space import ConceptSpace, trusted
    known = ConceptSpace(eye.concept_relations, {n: p.kind for n, p in eye.concepts.pairs.items()}, trusted(eye))
    return {"closest_real": known.closest_real(), "usual_real": known.usual_real(),
            "too_close": [[a, b, round(d, 4)] for a, b, d in known.too_close()],
            "current": True, "deferred_pairs": 0, "measured_at": time.time()}


def summary(eye, before: dict = None, streamed: bool = False, work: bool = True, kept=None) -> dict:
    """Intention: both sides, as the window reads them, the scale, each model's link to the layer, and when it was
    written; `work` False (the process is ending) works out no new mix; `kept` as in side()."""
    before = before or {}
    concepts = side(eye.concept_relations, eye.concept_hierarchy, before.get("concepts"), streamed, work, kept,
                    "concepts")
    concepts["space"] = space(eye, (before.get("concepts") or {}).get("space"))
    concepts["link"] = links(eye.concept_link)
    actions = side(eye.action_relations, eye.action_hierarchy, before.get("actions"), streamed, work, kept, "actions")
    link = getattr(eye, "action_link", None)
    actions["link"] = links(link) if link is not None else {}
    return {"written": time.time(), "concepts": concepts, "actions": actions, "tasks": tasks_of(eye)}


def links(link) -> dict:
    """Intention: every name's link to its side's activation layer, rounded for the window."""
    return {n: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in got.items()} for n, got in link.all().items()}


def tasks_of(eye) -> dict:
    """Intention: each task — its concept, how its two sides have done, whether its action thing answers, and what it uses."""
    tasks = getattr(eye, "tasks", None)
    if tasks is None:
        return {}
    return {part: {"concept": f"task: {part}", "record": dict(tasks.record.get(part, {})),
                   "proven": tasks.proven(part), "used": dict(tasks.used.get(part, {}))}
            for part in tasks.actions}
