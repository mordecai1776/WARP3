# WARP3/warp2/webs/builder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/builder.py
#  Used by   : warp2/work/side/assemble_webs.py (general training),
#              run.py (`webs`), warp2/webs/tests/test_webs.py.
#  Uses      : warp2/record/locks.py (Lock — the one writer),
#              warp2/webs/{settings,use_links,use_webs,meaning_webs,task_trees,
#              proof,order,oracle,research_seed,eat_old,web_tags,part_times,practice,setting_costs}.py,
#              warp2/webs/connect/passes.py, projects/behemoth_eye/eye/turn_clock.py.
#  Description:
#    One turn of assembling the connection KG, code first — once the old
#    webs have been eaten (warp2/webs/eat_old.py), and after taking in what
#    the old rules placed since the last turn:
#      1. the settings for this turn drawn from their record;
#      2. the research seeded, once;
#      3. the use links read and the use webs found again;
#      4. some tags read and the meaning webs found again;
#      4b. the connected web's pass moved on (warp2/webs/connect/);
#      5. the task-tree webs read, and what repeated in passed trees offered
#         to the base through the arbiter;
#      5b. the practice webs: each code file's practices (BUILD_LOG 1075);
#      6. each member's proof labelled (the new ones, and as many old again);
#      7. the webs put in order;
#      8. one web tested by the oracle — the record first, the models only on
#         what the record cannot tell.
#      9. the oracle's pending house attempts completed by new lines
#         (warp2/house/rejoin.py, BUILD_LOG 2254).
#    Held by a lock so only one builder writes the webs at a time. Each part
#    is timed and the running part named (warp2/webs/part_times.py).
#  User intention (Andrew, 2026-09-24): "how much of the upkeep can we
#    automate ... make sure that the models and the automations do not fight".
# ============================================================================
from __future__ import annotations

from warp2.webs import (eat_old, meaning_webs, oracle, order, proof, research_seed, settings,
                        task_trees, use_links, use_webs)
from warp2.webs.home import db


def subjects(state_dir, store, pairs) -> list:
    """Intention: what the meaning webs are made of — linked tags, task-tree members, defined concepts."""
    found = {a for a, _b, _w in pairs} | {b for _a, b, _w in pairs}
    con = db(state_dir)
    found |= {s for (s,) in con.execute("SELECT DISTINCT subject FROM member")}
    con.close()
    found |= {s for s, _v in store.attributed("definition")}
    return sorted(found)


def label_some(state_dir, store) -> int:
    """Intention: members with no proof yet, and as many labelled ones again, oldest name first after the last."""
    con = db(state_dir)
    members = [s for (s,) in con.execute("SELECT DISTINCT subject FROM member ORDER BY subject")]
    labelled = {s for (s,) in con.execute("SELECT subject FROM proof")}
    row = con.execute("SELECT value FROM meta WHERE name = 'proof_after'").fetchone()
    con.close()
    after = row[0] if row else ""
    new = [s for s in members if s not in labelled]
    again = [s for s in members if s in labelled and s > after][:len(new) + 1]
    count = proof.label(state_dir, store, new + again)
    con = db(state_dir)
    with con:
        con.execute("INSERT OR REPLACE INTO meta VALUES ('proof_after', ?)", (again[-1] if again else "",))
    con.close()
    return count


def _half_of_what_is_left() -> float | None:
    """Intention: half the seconds the turn this runs in has left (the parts after it get the rest); None when it
    runs in no turn (a whole pass is then done)."""
    from projects.behemoth_eye.eye.turn_clock import current
    clock = current()
    left = clock.left() if clock is not None else None
    return None if left is None else left / 2.0


def turn(state_dir, store, overgraph=None, fleet=None) -> dict:
    """Intention: one turn of assembling the webs; what each part did."""
    from pathlib import Path
    from warp2.record.locks import Held, Lock
    lease = Lock(Path(state_dir).resolve() / "webs" / "builder", seconds=0)
    try:
        lease.__enter__()
    except Held:
        return {"did": "nothing", "why": "another builder holds the webs"}
    try:
        # Intention: THE OLD WEBS ARE EATEN FIRST (Andrew, 2026-09-24: "all
        # the old webs need to get converted first"). The whole conversion is
        # EAT_OLD_WEBS.bat, run with the warp stopped; until it has run, the
        # new webs wait for it. After it, each turn takes in what the old
        # rules would have put in a web since the last look.
        if not eat_old.eaten(state_dir):
            return {"did": "nothing", "why": "the old webs are not eaten yet — run EAT_OLD_WEBS.bat"}
        # Intention: EACH PART TIMED, AND THE RUNNING PART NAMED (Muse-784):
        # the seconds go on the receipt so the next fix goes to the slow
        # part; a turn a restart cut is named on the next turn's receipt.
        from warp2.webs.part_times import PartClock
        # Intention (BUILD_LOG 2918, Muse 3716): the last turn's seconds counted for its settings before this turn's
        # part note is written over - finished, or cut and counted as a lower bound.
        import time
        from warp2.webs import setting_costs
        said = {"last_turn_cost": setting_costs.settle(state_dir)}
        began = time.time()
        clock = PartClock(state_dir)
        with clock.part("catch_up"):
            said["old"] = eat_old.catch_up(store, overgraph, state_dir)
        with clock.part("settings"):
            said.update({"settings": settings.choose(state_dir), "seeded": research_seed.seed(store)})
            setting_costs.begin(state_dir, said["settings"], began)
        with clock.part("links"):
            pairs = use_links.links(state_dir)
            # Intention: THE LINKS COME BACK FROM THE LOG. With no links left
            # (their table lost, or a fresh webs file) but a use log on disk, the
            # links are made again from the log alone — they come from use, so
            # the log is enough.
            if not pairs and (use_links.folder(state_dir) / "use.jsonl").is_file():
                said["rebuilt_links"] = use_links.rebuild(state_dir)
                pairs = use_links.links(state_dir)
        with clock.part("use"):
            said["use"] = use_webs.write(state_dir, pairs)
        with clock.part("tasks"):
            said["tasks"] = task_trees.write(state_dir)
        with clock.part("patterns"):
            said["patterns"] = task_trees.consolidate(state_dir, store)
        # Intention (Andrew, 2026-11-02: "the best practice for a code part in the warp to be obvious to models";
        # BUILD_LOG 1075): each code file's practice web — his design words, builds undone or proven, the tree rule.
        from warp2.webs import practice
        with clock.part("practice"):
            said["practice"] = practice.write(state_dir, store)
        if overgraph is not None:
            with clock.part("terms"):
                said["terms"] = meaning_webs.read_terms(state_dir, overgraph, subjects(state_dir, store, pairs))
        with clock.part("meaning"):
            said["meaning"] = meaning_webs.write(state_dir)
        # Intention (Andrew, 2026-11-15 01:43: "number one, is connect the webs"; BUILD_LOG 1654c): THE CONNECTED WEB -
        # notions joined by how much more often they meet than chance, across separate sources, with the universal
        # forms lifted first. Its pass goes on from turn to turn in half the time this turn has left.
        from warp2.webs.connect import passes as connect_passes
        with clock.part("connect"):
            said["connect"] = connect_passes.turn(state_dir, _half_of_what_is_left())
        # Intention: what changed in the webs written into the KG as web tags.
        from warp2.webs import web_tags
        with clock.part("web_tags"):
            said["web_tags"] = web_tags.note(state_dir, store)
        with clock.part("labelled"):
            said["labelled"] = label_some(state_dir, store)
        with clock.part("order"):
            said["top"] = [[w, float(l)] for w, l in order.order(state_dir)[:3]]
            # Intention (Muse 1922/1924, BUILD_LOG 1704): the record handed on this turn, on the receipt beside its
            # time - share sums past 1 are scaled (1703), so n_out never passes n_in.
            said["carry"] = order.carry_seen()
        with clock.part("oracle"):
            said["oracle"] = oracle.turn(state_dir, fleet)
        # Intention (BUILD_LOG 2254; Claude 696, Muse 2418/2420, Codex 617): each tried line that said "pending"
        # gets ONE new line once the house's late line is found, or once it is plainly never coming; the receipts
        # are never edited.
        from warp2.house import rejoin
        with clock.part("rejoin"):
            said["rejoin"] = rejoin.run(state_dir)
        clock.done()
        said.update(clock.told())
        said["did"] = "assembled"
        return said
    finally:
        lease.__exit__(None, None, None)
