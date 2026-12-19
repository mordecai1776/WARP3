# WARP3/warp2/run.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/run.py
#  Used by   : a person, from a shell:
#                python -m warp2.run go     [--passes N] [--state DIR]
#                python -m warp2.run web    (the web lane; go --continuous starts it)
#                python -m warp2.run sweep [--dry]  (slop out of the work and the KG)
#                python -m warp2.run assemble_webs  (the connection KG, one builder turn)
#                python -m warp2.run eat_old_webs   (the old webs into the new, warp stopped)
#                python -m warp2.run eat_kg_into_tags (the whole KG into the three tag types, warp stopped)
#                python -m warp2.run tag_types      (the tag types, their families and rules)
#                python -m warp2.run stop   [why]
#                python -m warp2.run clear
#                python -m warp2.run doctor
#                python -m warp2.run window   (one page saying where it stands)
#                python -m warp2.run needs [ask <thing> <question>]
#                python -m warp2.run question [ask|answer|drop ...]
#                python -m warp2.run gate | models | terms | look <subject>
#                python -m warp2.run why <thing>   (a file, or a subject)
#                python -m warp2.run recipes | learned [model] | procedural [name]
#                python -m warp2.run machine   (who is holding it)
#                python -m warp2.run who       (who may work here)
#                python -m warp2.run did       (what the record says happened)
#                python -m warp2.run vault capture <folder> [name] | drift <name>
#                python -m warp2.run harvest   (is there anything to learn from)
#                python -m warp2.run agree     (do the judges agree)
#                python -m warp2.run merge <contribution> [--yes]
#                python -m warp2.run legacy [find <hash> | sync]
#                python -m warp2.run causal [discover <data.json>]
#                python -m warp2.run wheel [status | eval <id> <score>]
#                python -m warp2.run train [plan <skill> | run <skill>]
#                python -m warp2.run app       (open the one window)
#                python -m warp2.run cockpit   (launch desktop GUI window)
#                python -m warp2.run karma     (inspect tension & equilibrium)
#                python -m warp2.run assist    (higher model bridge & escalated tasks)
#                python -m warp2.run projects [open <name> <what for>]
#                python -m warp2.run projects area <project> <area> <what for>
#  Uses      : warp2/work/loop.py and, through it, every other piece; warp2/control/reload_wait_count.py (BUILD_LOG 3074);
#              warp2/improve/promote.py (proven improvements swapped in at start);
#              warp2/work/card_beat.py (the card lane's beat and its stuck check);
#              warp2/control/person_ended.py (a person ending the run takes
#              down the watcher's "runner expected" mark);
#              warp2/control/watcher_alive.py (the runner keeps the watcher
#              up, and holds a reload while none beats); and
#              warp2/integrity/deepen.py for `why`; warp2/work/web_lane.py
#              (`web`, and the web lane `go --continuous` keeps beside it);
#              warp2/sweep/ (`sweep`); warp2/webs/builder.py (`assemble_webs`);
#              warp2/webs/eat_old.py (`eat_old_webs`); warp2/tags/convert.py
#              (`eat_kg_into_tags`); warp2/tags/types.py (`tag_types`).
#  Description:
#    The entry surface. One command per question a person actually asks, and
#    every one of them says what it found in words rather than in a shape only
#    this tree understands.
#  User intention (Andrew):
#    ALL_STOP has to be reachable without thinking, and "what is wrong" has to
#    be one command. A capability nobody can run is the same as one that does
#    not exist — which is what WARP's never-produced deep verify receipt was.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

from warp2.integrity.deepen import probe
from warp2.record.processes import Processes
from warp2.work.participants import NotSigned, sign
from warp2.work.queue import Refused
from warp2.record.stop import Stop
from warp2.record import bytecode
from warp2.work import sources
from warp2.work.loop import SCORE_DERIVE, Loop
from warp2.work.session import Session, sittings
from warp2.record.swallowed import noted

# Where the record and the store live, unless a person says otherwise. Beside
# the tree rather than inside the package, so the thing being built and the
# thing recording it are never the same directory.
STATE = "state"


def build(root: Path, state: Path, run_id: str = "run") -> Loop:
    """Assemble the loop for a person.

    Intention: one place it is built, so every command below is looking at the
    same system rather than at its own copy of one.
    """
    from warp2.research.look import web_fetcher
    return Loop(root, state, run_id=run_id, fetch=web_fetcher)


# -- the commands -----------------------------------------------------------

def go(root: Path, state: Path, passes: int = 1) -> int:
    """Only one runner may own a workspace, including while it is starting."""
    from warp2.record.locks import Held, Lock, close_handles
    ownership = Lock(Path(state).resolve() / "runner", seconds=0)
    try:
        ownership.__enter__()
    except Held:
        _say("WARP3 is already running for this workspace; no duplicate runner started.")
        return 0
    # Intention: AND THE RUNNER SAYS IT IS HERE. Nothing in this tree ever
    # called `register`, so the register ALL_STOP kills from was always empty —
    # `stop_all()` has always said "nothing was registered as running", and the
    # cockpit's list of workers (which reads role "run") has always been blank.
    # Registered beside the ownership lock because they are the same statement:
    # this process owns this workspace.
    from warp2.record.processes import Processes
    board = Processes()
    try:
        board.register("run")
    except Exception as exc:
        noted("warp2/run.py:go", exc)
    # Intention (BUILD_LOG 2594; Andrew 2026-12-03 20:16): the Eye is started again here when that has been asked
    # for (warp2/control/eye_reset.py) - the workspace is this process's now and nothing has opened the Eye yet.
    try:
        from warp2.control.eye_reset import take as take_eye_reset
        started_again = take_eye_reset(state)
        if started_again:
            _say(f"the Eye was started again; the old one is kept whole at {started_again['old_eye_kept_at']}")
    except Exception as exc:
        noted("warp2/run.py:go.eye_reset", exc)
    try:
        return _go_owned(root, state, passes)
    finally:
        try:
            board.unregister()
        except Exception as exc:
            noted("warp2/run.py:go", exc)
        # Intention: THE ORDER IS THE FIX. Ownership is released first, then
        # the cached lock handles — because letting go of the handles is
        # process-wide and would otherwise close the ownership handle this very
        # line is about to use, which is what "seek of closed file" was.
        ownership.__exit__(None, None, None)
        close_handles()


def _go_owned(root: Path, state: Path, passes: int = 1) -> int:
    """Run the one loop, inside a sitting, and say what moved.

    User intention (Andrew, 2026-09-18): "First we need to make sure all of
    the parts are hooked up inside of it." Chose: hook them into Loop.run.

    Intention: THIS RUNS Loop.run AND NOTHING ELSE. From 2026-09-15 to
    2026-09-18 this function was its own hand-made loop. It called one
    `pass_once` a round and ran nine other steps around it, outside the
    pathway. So training, index_tree, reading and hand-over never ran — ten
    hours of the 09-17 run show none of them — and the nine steps left 3 to 4
    hour gaps in the journal. Those steps now take their turns inside
    Loop.run (warp2/work/side/). The old body is in
    archive/2026-09-18_unhooked_runner/.

    Returns 3 at a clean reload boundary, so WARP3.bat starts a fresh
    interpreter; 0 otherwise.
    """
    # Intention (BUILD_LOG 2551; Andrew, 2026-12-02 22:52): the runner stands behind the window for the processor,
    # the disk and memory (warp2/room/priority.py); the children it starts take its standing.
    try:
        from warp2.room.priority import background
        background()
    except Exception as trouble:  # noqa: BLE001 - a standing that cannot be set must never stop the run
        from warp2.record.swallowed import noted
        noted("warp2/run.py:_go_owned.background", trouble)
    from warp2.record.stop import Halt

    # Intention (Andrew, 2026-10-08): A CONTINUOUS RUN STARTS ONLY ON THE RIGHT
    # PYTHON — his own, with the card, never another tool's environment (the
    # 10-06 run was on the Hermes agent's). See warp2/control/interpreter.py.
    if passes <= 0 and sys.platform == "win32":
        from warp2.control.interpreter import problem
        wrong = problem()
        if wrong:
            _say(f"Not starting: {wrong}")
            return 2
    halt = Halt(state)
    if halt.raised():
        _stop_notice(halt)
        if _lifted_by_hand(state, halt):
            _say("ALL_STOP lifted. Running.")
        else:
            # Intention (2026-10-09, check F2): A STOP THAT STAYS UP MEANS
            # NOTHING HAPPENS. Without this return the run went on to swap
            # proven improvements into the live source files and build the
            # whole machine, and only the loop noticed the stop afterwards.
            _say("took 0 pass(es); stopped because ALL_STOP is raised")
            return 0
    # Intention (Andrew, 2026-09-25): THE PROVEN IMPROVEMENTS ARE SWAPPED IN
    # HERE, before the warp is built, so no running warp ever has a part
    # changed under it (warp2/improve/promote.py). The old files are archived.
    _swap_proven_improvements(root, state)
    machine = build(root, state, run_id="continuous" if passes <= 0 else "run")
    _say_what_changed_since(machine)
    reload = _Reload(root, state)
    # Intention: A CONTINUOUS RUN KEEPS THE WEB LANE BESIDE IT (warp2/work/
    # web_lane.py): research and the dataset search run in their own process
    # while this one builds and trains. Asked between passes with the reload.
    keeper = None
    if passes <= 0:
        from warp2.work.web_lane import WebKeeper
        keeper = WebKeeper(root, state)
    asked = (lambda: keeper.check() or reload.asked()) if keeper else reload.asked
    # Intention (2026-09-25): THE CARD LANE BEATS, AND WATCHES ITS OWN SILENCE
    # (warp2/work/card_beat.py) — the web lane ends when this beat dies, and a
    # runner quiet past the silence bound writes where every thread is.
    beat = None
    if passes <= 0:
        from warp2.work.card_beat import CardBeat
        journal = Path(machine.pathway.journal.path)
        # Intention (2026-10-04): the web lane is also kept from the beat, so
        # a long pass never leaves it down (warp2/work/card_beat.py `also`).
        # Intention (2026-10-18): the beat also keeps the restart watcher up,
        # so a watcher that vanished is asked back within a minute even
        # during a long pass (warp2/control/watcher_alive.py).
        def also() -> None:
            """Intention: keep the web lane, then the watcher; each on its own, as before."""
            if keeper:
                keeper.check()
            reload.watcher.check()
            # Intention (BUILD_LOG 2780): a settled source change asks for the reload during a long pass.
            try:
                reload.look()
            except Exception as exc:  # noqa: BLE001 - a look that breaks must never stop the beat
                from warp2.record.swallowed import noted
                noted("warp2/run.py:also reload.look", exc)
        beat = CardBeat(state, moved=lambda: journal.stat().st_mtime, also=also)
        beat.keep_beating()
    # Intention (2026-10-09, check F1): A PERSON ENDING THE RUN TAKES DOWN
    # THE "RUNNER EXPECTED" MARK, so the restart watcher does not start a
    # hidden runner again. Ctrl+C arrives as KeyboardInterrupt; a closed
    # console as SIGBREAK (warp2/control/person_ended.py). A crash leaves the
    # mark, so recovery from a crash still works.
    from warp2.control.person_ended import ConsoleClose, withdraw
    closing = ConsoleClose(state).watch() if passes <= 0 else None
    try:
        if not machine.fleet or not machine.fleet.names():
            _say("no models, so nothing can do the work — only the kinds code can decide will close.")
        with Session(machine, role="run") as sitting:
            # Intention: EVERY CHANGE TO WARP3'S OWN SOURCE IS CHECKED HERE,
            # once, at the start of the sitting that first runs it. Andrew,
            # 2026-09-18: "build things into the right system to keep those
            # from happening again." See warp2/integrity/source_watch.py.
            from warp2.integrity.source_watch import ChangedSourceCheck
            machine.pathway.act(
                "check_changed_source",
                ChangedSourceCheck(root, state, machine.queue, machine.store),
                target="warp2:source", mutating=True, isolate=False,
                score=int(SCORE_DERIVE), basis="every changed source file, checked once",
                produced=("store:facts", "work:queue"))
            report = machine.run(passes=passes, boundary=asked)
            sitting.because(report["reason"])
        _say_what_moved(report)
        return 3 if reload.fired else 0
    except KeyboardInterrupt:
        if passes <= 0:
            withdraw(state)
        raise
    finally:
        # Intention (BUILD_LOG 934): THE RUN IS OVER, SO THE PROCESS ENDS — the closing-down below gets the
        # silence bound, then the process is ended with the run's code whatever is still holding it
        # (warp2/control/ending.py). Measured 2026-10-29: the runner never once ended on its own.
        from warp2.control.ending import Ending
        Ending(state, 3 if reload.fired else 0).start()
        if closing is not None:
            closing.restore()
        if keeper is not None:
            keeper.stop()
        if beat is not None:
            beat.stop()
        machine.close()


# Intention: the notice for a raised stop, kept apart from `go` so it reads as
# one thing. A stop nobody can find is a stop nobody can lift: it names who
# raised it, when, why, the file holding it, and the one command that lifts it.
def eat_kg_into_tags(root: Path, state: Path) -> int:
    """The whole KG turned into the three tag types, checked, then the old lane set aside.

    Intention: it holds the runner's lock, so it cannot run beside the warp.
    Every entry is read back from its tags and compared with the one it came
    from; the old lane is only set aside (never deleted) if every one came
    across exactly. Andrew, 2026-09-24: "All of the kg and its parts should be
    in the form of the 3 tag types."
    """
    from warp2.record.locks import Held, Lock, close_handles
    from warp2.store.store import store_home
    from warp2.tags import convert
    ownership = Lock(Path(state).resolve() / "runner", seconds=0)
    try:
        ownership.__enter__()
    except Held:
        _say("The warp is running. Stop it first (ALL_STOP.bat), then run this again.")
        return 1
    try:
        home = store_home(state)
        _say("Writing every entry of the KG as tags, and reading each one back to check it ...")
        said = convert.convert(home, say=_say)
        if said["did"] == "already in tags":
            _say("The KG is already in tags.")
        elif said["did"] != "converted":
            _say(said["did"])
            return 1
        else:
            convert.set_aside(home, say=_say)
            # Intention (BUILD_LOG 1656c): no view is built - the KG is asked where the record holds it.
        convert.convert_use_log(state, say=_say)
        _say("Done. The KG is in the three tag types.")
    finally:
        ownership.__exit__(None, None, None)
        close_handles()
    return 0


def tag_types(root: Path, state: Path) -> int:
    """Intention: every tag type — its family, who made it, and its rule — said plainly."""
    from warp2.store.store import store_home
    import json
    from warp2.tags.types import TypeBook
    book = TypeBook(store_home(state), seed=False)
    for name, kind in sorted(book.types.items(), key=lambda kv: (kv[1]["family"], kv[0])):
        rule = kind["rule"].get("code") or json.dumps(kind["rule"], sort_keys=True)
        _say(f"{kind['family']:>9}  {name:<16} by {kind['made_by']}: {rule[:110]}")
    return 0


def eat_old_webs(root: Path, state: Path) -> int:
    """The old webs copied, tagged and taken into the new webs, all of it, with the warp stopped.

    Intention: it holds the runner's own lock, so it cannot run beside the
    warp and the warp cannot start in the middle of it. It keeps its place,
    so if it is stopped, running it again carries on. Andrew, 2026-09-24:
    "all the old webs need to get converted first with the existing tag
    system ... keep all the data that was stored in its structure."
    """
    from warp2.record.locks import Held, Lock, close_handles
    from warp2.webs import eat_old
    ownership = Lock(Path(state).resolve() / "runner", seconds=0)
    try:
        ownership.__enter__()
    except Held:
        _say("The warp is running. Stop it first (ALL_STOP.bat), then run this again.")
        return 1
    try:
        _say("Opening the live store ...")
        machine = build(root, state, run_id="eat_old_webs")
        try:
            said = eat_old.snapshot(machine.store, state, say=_say)
            if said["did"] == "already copied":
                _say("The old webs were already copied; carrying on from where it stopped.")
            _say("Taking every thing into the tag system and the new webs ...")
            ate = eat_old.eat(machine.store, machine.overgraph, state, say=_say)
            _say(f"  {ate['at']} of {ate['of']} things taken in; {ate['tags']} new tag link(s) written")
            if ate["done"]:
                caught = eat_old.catch_up(machine.store, machine.overgraph, state)
                _say(f"  and {caught['things']} thing(s) written while it ran")
                from warp2.webs.home import db
                con = db(state)
                for name, size in con.execute("SELECT name, size FROM web WHERE kind = 'old' ORDER BY size DESC"):
                    _say(f"  old web {name}: {size} member(s)")
                links = con.execute("SELECT COUNT(*) FROM given_link").fetchone()[0]
                crosses = con.execute("SELECT COUNT(*) FROM web_cross").fetchone()[0]
                con.close()
                _say(f"  {links} given link(s), {crosses} crossing(s) between webs")
                _say("Done. The old webs are in the new ones; the web builder will now run each turn.")
        finally:
            machine.close()
    finally:
        ownership.__exit__(None, None, None)
        close_handles()
    return 0


def assemble_webs(root: Path, state: Path) -> int:
    """One turn of the connection KG, now, by code alone, and what it did.

    Intention: the same turn the general training phase takes
    (warp2/work/side/assemble_webs.py), with no models — so it can be run
    with the warp stopped, and the research is seeded into the KG even
    before the next run. Andrew, 2026-09-24: "lets get it in there and all
    of this reaserch to the kg".
    """
    from warp2.webs.builder import turn
    machine = build(root, state, run_id="webs")
    try:
        said = turn(state, machine.store, getattr(machine, "overgraph", None), None)
        if said.get("did") != "assembled":
            _say(f"webs: {said.get('why')}")
            return 0
        _say(f"research: {said['seeded']['ideas']} idea(s) seeded now, {said['seeded']['needs']} need(s) raised"
             f" ({said['seeded']['known']} ideas in the plan)")
        _say(f"use webs: {said['use']['webs']} from {said['use']['things']} linked tag(s)")
        _say(f"task trees: {said['tasks']['trees']} ({said['tasks']['passed']} passed); "
             f"patterns: {said['patterns']['patterns']} found, {said['patterns']['offered']} offered")
        _say(f"meaning webs: {said['meaning']['webs']} over {said['meaning']['things']} thing(s)"
             f" (each holds at least {said['meaning']['least']})")
        _say(f"proof labelled: {said['labelled']}; oracle: {said['oracle'].get('why') or said['oracle'].get('did')}")
    finally:
        machine.close()
    return 0


def sweep(root: Path, state: Path, dry: bool = False) -> int:
    """The doctor's sweep by code, now: slop out of the loop's files and the KG.

    Intention: the same sweep the general training phase runs a turn at a
    time (warp2/work/side/doctor.py), all at once and said plainly — with
    `--dry`, only listed. The judged half is left to the warp, since it asks
    every model. Andrew, 2026-09-24: "a doctor sweep of the work and the kg".
    """
    from warp2.sweep import kg_sweep, work_sweep
    machine = build(root, state, run_id="sweep")
    try:
        work = work_sweep.by_code(root, state, machine.store, machine.queue, apply=not dry)
        _say(f"work: {work['looked']} file(s) the loop made were checked; {len(work['slop'])} are slop"
             + (" (listed only)" if dry else " — archived under archive/_slop and set to be made again"))
        for row in work["slop"]:
            _say(f"  {row['path']}: {row['why'][0][:120]}")
        kg = kg_sweep.by_code(machine.store, apply=not dry)
        _say(f"kg: {kg['concepts']} concept(s); {len(kg['echoes'])} echo(es) and {len(kg['orphans'])} orphan(s)"
             + (" (listed only)" if dry else f" taken out ({kg['facts_taken_out']} fact(s) marked untrue)"))
        for cid in (kg["echoes"] + kg["orphans"])[:40]:
            _say(f"  {cid}")
    finally:
        machine.close()
    return 0


def _swap_proven_improvements(root: Path, state: Path) -> list:
    """Intention: every proven change to the warp waiting for this start, swapped in and said."""
    from warp2.improve.promote import apply_waiting
    done = apply_waiting(root, state)
    for one in done:
        if one.get("swapped"):
            _say(f"improved: {one['live']} (proven by {len(one.get('tests') or [])} test file(s); "
                 f"the old one is in {one.get('old_kept_at') or 'nothing — it is new'})")
        else:
            _say(f"not swapped: {one['live']} — {one.get('why')}")
    return done


def _stop_notice(halt) -> None:
    """Intention: say who raised ALL_STOP, when, why and which file holds it, so lifting it is a choice made knowing all that."""
    held = halt.record()
    _say("ALL_STOP is raised — nothing will run until it is lifted.")
    _say(f"  raised by {held.get('by') or '?'} at {held.get('ts') or '?'}: "
         f"{held.get('reason') or 'no reason given'}")
    holding = []
    for flag in halt.flags:
        for where in (flag.path, flag.mirror):
            if where and Path(where).is_file() and str(where) not in holding:
                holding.append(str(where))
    for where in holding:
        _say(f"  the flag holding it: {where}")
    _say("  lift it with:  WARP3.bat clear")


# Intention: WHAT IS DIFFERENT FROM THE LAST RUN, said before this one starts.
# `record/stamp.py` carries on every entry the code, model, prompt, clause set
# and policy in force, and `comparable` is the one question to ask before two
# records are read as the same kind of evidence. It was declared for the
# launcher and nothing called it (found 2026-09-18). Now a person is told when
# the last run's refusals were judged under different conditions than this
# run's will be — a Monday refusal and a Thursday one are not the same thing
# if the clauses changed between them.
def _say_what_changed_since(machine) -> dict:
    import os
    from warp2.record.stamp import comparable, differences
    now = machine.pathway.stamps.of()
    before = {}
    for entry in reversed(machine.pathway.journal.tail(50)):
        stamp = entry.get("stamp") if isinstance(entry, dict) else None
        if isinstance(stamp, dict) and stamp.get("pid") != os.getpid():
            before = stamp
            break
    if not before:
        return {"compared": False}
    if comparable(before, now):
        return {"compared": True, "changed": []}
    changed = differences(before, now)
    _say(f"since the last run, these changed: {', '.join(changed)} — its results "
         f"were judged under different conditions than this run's will be.")
    return {"compared": True, "changed": changed}


# Intention: WHAT MOVED, in the words a person reads at the end of a run — the
# pass count, the reason it stopped, and the ledger before and after.
def _say_what_moved(report: dict) -> None:
    before, after = report["before"], report["after"]
    _say(f"took {report['passes']} pass(es); stopped because {report['reason']}")
    _say(f"closed {report['closed']}, set down {report['sunk']}")
    _say(f"ledger: done {before['done']} -> {after['done']}, "
         f"open {before['open']} -> {after['open']}, "
         f"sunk {before['sunk']} -> {after['sunk']}")
    _say(f"share done {float(after.get('share_done') or 0.0):.0%}")


class _Reload:
    """The clean reload boundary, asked by Loop.run before every pass.

    Intention: kept from the hand-made runner, because it was the one part of
    it that was right. Source edits and a reload request are only taken up
    between whole passes, and a fresh interpreter is the reload — so no pass
    mixes old and new code.
    """

    # Intention: ONLY THE RUNNER'S OWN PACKAGE IS WATCHED, not the whole tree.
    # The machine writes into projects/ — that is its work — so watching the
    # tree restarted the runner after every accepted build. And walking the
    # whole tree measured 26.8 s against 2.9 s for warp2/ alone on the mount,
    # asked before every pass. A project module the side steps import is
    # taken up at the next restart for any other reason.
    def __init__(self, root: Path, state: Path) -> None:
        """Intention: the source fingerprint is taken once, at start."""
        self.root = Path(root) / "warp2"
        self.state = Path(state)
        self.flag = Path(state) / "locks" / "reload.flag"
        self.snapshot = _source_snapshot(self.root)
        # Intention (BUILD_LOG 914): the source as it was at the last pass, so a change is taken up only once it has
        # STOPPED changing — measured 2026-10-27..29: all 34 sitting ends in two days were "the source changed", many
        # sittings 12–16 minutes of one pass, because several builders edit the tree in bursts and each file landed
        # restarted the runner (about eight minutes of relaunch, preflight and index_tree each time). Now a burst
        # restarts the runner once, after it ends.
        self.last_seen = self.snapshot
        self.fired = False
        # Intention (BUILD_LOG 2780): a change also counts as settled once no changed file was written for 120
        # minutes (warp2/control/settled_source.py) - the burst rule alone held changes one or two 12-hour passes
        # while builders edit hourly. `first_seen` is when the change was first seen (kept for the record).
        from warp2.control.settled_source import SettledSource
        self.settled = SettledSource()
        self.first_seen = None
        self._looked = 0.0
        # Intention (BUILD_LOG 3074, Muse 3992/3995/3998): the wait is counted in the open while it happens -
        # hours waited, pass ends passed, files waiting (warp2/control/reload_wait_count.py). It decides nothing.
        from warp2.control.reload_wait_count import ReloadWaitCount
        self.wait_count = ReloadWaitCount(state)
        # Intention (2026-10-18): a runner the watcher started does not leave
        # for a reload while no watcher beats — nothing else would start it
        # again (warp2/control/watcher_alive.py).
        from warp2.control.watcher_alive import WatcherKeeper
        self.watcher = WatcherKeeper(state)

    def asked(self) -> str:
        """Intention: "" to go on; otherwise the reason, and the flag is consumed."""
        import time
        if self.flag.exists():
            if self.watcher.hold_reload("a reload was requested"):
                return ""
            try:
                self.flag.replace(self.flag.with_name(
                    f"reload.{time.strftime('%Y%m%d-%H%M%S')}.consumed"))
            except OSError:
                pass
            self._count_taken("a reload was requested")
            self.fired = True
            return "a reload was requested"
        now = _source_snapshot(self.root)
        if now != self.snapshot:
            if self.first_seen is None:
                self.first_seen = time.time()
            self._count_seen(now, pass_end=True)
            # Intention (BUILD_LOG 914): still being edited — changed again since the last pass — so wait a pass,
            # unless it has settled by quiet time or by age (BUILD_LOG 2780).
            if now != self.last_seen and not self.settled.why(self.snapshot, now, self.first_seen):
                self.last_seen = now
                return ""
            if self.watcher.hold_reload("the source changed"):
                return ""
            # Intention (2026-12-03): which of the changed files this process had loaded is written down - a
            # measurement of how many of these restarts were needed (warp2/control/changed_source.py). It decides
            # nothing here.
            from warp2.control.changed_source import write_down
            write_down(self.state, self.root, self.snapshot, now)
            self._count_taken("the source changed")
            self.fired = True
            return "the source changed"
        self.last_seen = now
        return ""

    def look(self, every_seconds: float = 600.0) -> str:
        """Intention (BUILD_LOG 2780): DURING A PASS, A SETTLED CHANGE ASKS FOR THE RELOAD. Called from the card
        beat (once a minute); looks at most once every `every_seconds`, because walking the package costs about
        3 s on the mount. When the source changed and has settled (warp2/control/settled_source.py) it writes
        state/locks/reload.flag with the reason, so the round makes way (warp2/control/reload_waiting.py) and the
        door above takes it between passes, as it takes any reload asked for. "" when nothing was asked."""
        import time
        if self.fired or self.flag.exists() or time.time() - self._looked < every_seconds:
            return ""
        self._looked = time.time()
        now = _source_snapshot(self.root)
        if now == self.snapshot:
            return ""
        if self.first_seen is None:
            self.first_seen = time.time()
        self._count_seen(now, pass_end=False)
        reason = self.settled.why(self.snapshot, now, self.first_seen)
        if not reason:
            return ""
        try:
            self.flag.parent.mkdir(parents=True, exist_ok=True)
            self.flag.write_text(reason + "\n", encoding="utf-8")
        except OSError as exc:
            from warp2.record.swallowed import noted
            noted("warp2/run.py:_Reload.look writing reload.flag", exc)
            return ""
        return reason

    def _count_seen(self, now_snapshot: tuple, pass_end: bool) -> None:
        """Intention (BUILD_LOG 3074): the waiting change's line on the face; a failed write is noted and the
        reload door goes on as before - the count must never hold up or force a reload."""
        try:
            self.wait_count.seen(self.first_seen, self.snapshot, now_snapshot, pass_end)
        except Exception as exc:  # noqa: BLE001 - fault: ok the count only says; the door does not depend on it
            from warp2.record.swallowed import noted
            noted("warp2/run.py:_Reload counting the wait", exc)

    def _count_taken(self, reason: str) -> None:
        """Intention (BUILD_LOG 3074): the reload is taken - the wait's whole line is kept in the history."""
        try:
            self.wait_count.taken(reason)
        except Exception as exc:  # noqa: BLE001 - fault: ok the count only says; the door does not depend on it
            from warp2.record.swallowed import noted
            noted("warp2/run.py:_Reload keeping the wait's line", exc)


def _source_snapshot(root: Path) -> tuple[tuple[str, int, int], ...]:
    """Return a cheap deterministic fingerprint of editable Python sources."""
    found = []
    for path in Path(root).rglob("*.py"):
        # Intention (BUILD_LOG 914): a test file is not the running code — the runner never imports it — so an edit
        # to one does not restart the runner (it is run by the preflight at the next start for any other reason).
        if any(part in {".git", "state", "__pycache__", "tests"} for part in path.parts):
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        found.append((path.relative_to(root).as_posix(), stat.st_mtime_ns, stat.st_size))
    return tuple(sorted(found))


def stop(state: Path, why: str = "") -> int:
    """Raise ALL_STOP.

    Intention: the human control surface, and it does exactly one thing. It is
    deliberately not clever — a stop that has conditions is not a stop.
    """
    Stop(mirror=Path(state) / "locks" / "stop.flag").raise_stop(why or "a person said so")
    _say("ALL_STOP is raised. Nothing new will run.")
    # Intention: THE FLAG FIRST, THEN THE PROCESSES. A process that dies and
    # restarts must come back to a raised stop instead of racing into the work
    # it was killed for — so the order here is not cosmetic.
    said = Processes().stop_all()
    if not said:
        _say("nothing was registered as running.")
    for row in said:
        _say(f"  {row['role'] or '?'} (pid {row['pid']}): {row['outcome']} — {row['why']}")
    return 0


# Intention: the question, and the two ways it can go unanswered. Kept apart
# from `go` so the asking can be tested without a run, and so there is exactly
# one place that decides what counts as a person saying yes.
def _lifted_by_hand(state: Path, stop) -> bool:
    stream = getattr(sys, "stdin", None)
    try:
        if stream is None or not stream.isatty():
            return False
    except (AttributeError, ValueError):
        return False
    try:
        answer = input("  lift ALL_STOP and run? [y/N] ")
    except (EOFError, KeyboardInterrupt, OSError):
        return False
    if str(answer).strip().lower() not in ("y", "yes"):
        return False
    # Intention: THE SAME LIFT THE `clear` VERB DOES, by calling it — there are
    # three files that can hold a stop (the authority, the pathway's mirror and
    # the cockpit's) and a second implementation here would eventually miss one.
    clear(state)
    return not stop.raised()


def clear(state: Path) -> int:
    """Take ALL_STOP down again — deliberately its own command.

    Intention: explicit, so resuming is an act somebody performed rather than
    something that happened while nobody was looking.
    """
    Stop(mirror=Path(state)).clear()
    Stop(mirror=Path(state) / "locks" / "stop.flag").clear()
    _say("ALL_STOP is cleared.")
    return 0


def reload_runner(state: Path) -> int:
    """Request a clean interpreter reload at the next continuous-pass boundary and a live GUI reload."""
    locks = Path(state) / "locks"
    locks.mkdir(parents=True, exist_ok=True)
    flag = locks / "reload.flag"
    flag.write_text("requested by operator\n", encoding="utf-8")
    gui_flag = locks / "gui_reload.flag"
    gui_flag.write_text("requested by operator\n", encoding="utf-8")
    _say("Reload requested; the running loop will restart between passes and the GUI will reload.")
    return 0


def doctor(root: Path, state: Path) -> int:
    """One command that says what is wrong.

    Intention: everything that can report on itself, reporting at once, in the
    order a person would want to hear it — is it stopped, is the record whole,
    is the gate sane, is anything half-done, and is there anything to do.
    """
    machine = build(root, state, run_id="doctor")
    trouble = []

    halted = machine.pathway.stop.raised()
    _say(f"ALL_STOP: {'RAISED — ' + str(machine.pathway.stop.record().get('reason', '')) if halted else 'clear'}")

    # Intention: the record verifies in two lanes and BOTH have to hold. An
    # earlier draft of this read one key that neither lane returns and reported
    # a broken chain on an empty tree — a doctor that cries wolf on a healthy
    # system is worse than no doctor, because the next real alarm is ignored.
    chain = machine.pathway.verify()
    for lane, found in sorted(chain.items()):
        held = bool(found.get("ok", True))
        _say(f"record ({lane}): {'holds' if held else 'IS BROKEN'} "
             f"— {found.get('checked', 0)} entries, {found.get('scope', 'whole')}")
        if not held:
            trouble.append(f"the {lane} chain does not verify: {found.get('reason', '')}")

    # Intention: IS THE CODE THAT IS RUNNING THE CODE THAT IS WRITTEN. Asked
    # before anything else is believed, because every other reading below is
    # produced BY this process — if a stale cache is being served, the doctor
    # is reporting on a version of the warp that nobody has on disk.
    cache = bytecode.standing(root)
    seen = cache["folders"] if cache["counted_them_all"] else f"{cache['folders']}+"
    _say(f"bytecode: {'what runs is what is written' if cache['trustworthy'] else 'NOT TRUSTWORTHY'}"
         f" — {seen} cache folder(s) in the tree")
    if not cache["trustworthy"]:
        for name in cache["modules"]:
            _say(f"  served from a cache beside its source: {name}")
        trouble.append(cache["why"])

    store = machine.store.verify()
    held = bool(store.get("ok", True))
    _say(f"store: {'holds' if held else 'IS BROKEN'} — {store.get('checked', 0)} facts")
    if not held:
        trouble.append(f"the fact lane does not verify: {store.get('reason', '')}")

    interrupted = machine.pathway.receipts.unconfirmed()
    unconfirmed = sources.unconfirmed_effects(machine.pathway.receipts)
    unfinished = machine.writes.unfinished()
    _say(f"half-done: {len(unconfirmed)} step(s) with no receipt, "
         f"{len(unfinished)} write(s) with no receipt")
    retryable = len(interrupted) - len(unconfirmed)
    if retryable:
        _say(f"interrupted: {retryable} retryable loop attempt(s); no durable effect to confirm")
    if unconfirmed or unfinished:
        trouble.append("something was begun and never confirmed")

    health = machine.gate.health() if machine.gate else {}
    if health:
        _say(f"gate: {health['judged']} judged, {health['accepted']} accepted")
        for name, why in (("unpassable", "nothing has ever passed it"),
                          ("inert", "nothing has ever failed it"),
                          ("unactionable", "it complains and is never fixed")):
            for clause in health.get(name, ()):
                _say(f"  DEFECT IN THE GATE: {clause} — {why}")
                trouble.append(f"clause {clause}: {why}")

    held = machine.questions.open_questions()
    blocking = [row for row in held if row.get("kind") in ("user_question", "required_need") or not row.get("kind")]
    advisory = [row for row in held if row.get("kind") == "to_ask"]
    if blocking:
        for row in blocking:
            _say(f"held: {row['about']} — {row['text']}")
        trouble.append(f"{len(blocking)} thing(s) are held by an open question")
    if advisory:
        _say(f"advisory: {len(advisory)} unstated intention note(s) for Andrew — work continues on best practice")

    asked = machine.needs.standing()
    if asked["asked"]:
        _say(f"research: {asked['asked']} asked, {asked['answered']} answered, "
             f"{asked['open']} open ({asked['share_answered']:.0%})")

    for row in sittings(machine.pathway, limit=3):
        _say(f"sitting: {row['role']} {row['opened'][:19]} -> "
             f"{row['closed'][:19]} · {row['passes']} pass(es), "
             f"{row['actions']} action(s), ended because {row['ended_because']}"
             # Intention: a forced stop also says its proven cause (Muse 534).
             + (f" (cause: {row['stop_cause']})" if row.get("stop_cause") else ""))

    running = Processes().snapshot()
    if running:
        for row in running:
            _say(f"process: {row['role']} (pid {row['pid']}) — {row['state']}")
        if any(row["state"] == "not_ours" for row in running):
            trouble.append("a registered pid now belongs to something else")

    models = machine.fleet.names() if machine.fleet else []
    _say(f"models: {', '.join(models) if models else 'none on this machine'}")
    if not models:
        trouble.append("there are no models, so nothing can do the work")

    swept = machine.tidy()
    _say(f"locks: {swept['looked']} file(s) in {swept['home']}, "
         f"{swept['removed']} swept, {swept['held']} held")

    ledger = machine.queue.ledger()
    _say(f"work: {ledger['done']} done, {ledger['open']} open, "
         f"{ledger['sunk']} set down")
    if ledger.get("over_capacity"):
        _say(f"  queue is preserving {ledger['over_capacity']} already-admitted "
             "item(s) above the newly-derived bound; no work was discarded")
    for kind in sorted(ledger.get("open_by_kind", {})):
        _say(f"    {kind}: {ledger['open_by_kind'][kind]} open of "
             f"{ledger['capacity_by_kind'][kind]}")

    _say("")
    _say("nothing is wrong that this can see." if not trouble
         else f"{len(trouble)} thing(s) wrong:")
    for item in trouble:
        _say(f"  - {item}")
    return 1 if trouble else 0


def gate(root: Path, state: Path, words=()) -> int:
    """Every clause's standing, worst first.

        gate                     what each clause has done
        gate recount <clause...> start a clause's counters again, saying why

    Intention: WARP's acceptance rate fell from 42% to 6% over eleven days and
    nothing reported it. This is the report that did not exist.
    """
    machine = build(root, state, run_id="gate")
    if words and words[0] == "recount":
        wanted = [name for name in words[1:] if not name.startswith("-")]
        if not wanted:
            _say("recount which clauses? name them.")
            return 2
        why = ("counted under the old rule, before a complaint no work could "
               "answer was separated from a complaint the work failed")
        done = machine.pathway.act(
            "recount_clauses", machine.gate.scoreboard.recount,
            kwargs={"names": wanted, "why": why},
            target="gate:clauses", mutating=True, score=int(SCORE_DERIVE),
            basis="unmeasured", produced=("store:facts",), isolate=False)
        value = done.get("value") or {}
        _say(f"counting again from {value.get('from', '')}: "
             f"{', '.join(value.get('recounted', []))}")
        _say(f"why: {why}")
        return 0
    health = machine.gate.health() if machine.gate else {}
    if not health:
        _say("no gate.")
        return 1
    _say(f"{health['judged']} judged, {health['accepted']} accepted, "
         f"{health['refused']} refused")
    if health.get("blocking"):
        _say("REFUSING UNITS NO WORK COULD ANSWER: "
             + ", ".join(health["blocking"])
             + ". That is sourcing raising work nobody can do, not a bad clause.")
    rows = sorted(health["clauses"], key=lambda row: (-row["fired"], row["clause"]))
    for row in rows:
        rate = "—" if row["repair_rate"] is None else f"{row['repair_rate']:.0%}"
        since = f"  since {row['counted_from'][:10]}" if row.get("counted_from") else ""
        blocked = f"  blocked {row['blocked']:3d}" if row.get("blocked") else ""
        _say(f"  {row['clause']:26s} fired {row['fired']:4d}  passed {row['passed']:4d}"
             f"  fixed next try {rate}{blocked}{since}")
    return 0


def models(root: Path, state: Path, words=(), take: bool = False) -> int:
    """The fleet's standing, per kind of work — or a look for what is here.

        models              what is enlisted and how each has done
        models find [--yes] ask this machine what runners it has
    """
    if words and words[0] == "find":
        from warp2.models.roster import find
        report = find(root, write=take)
        if not report["found"]:
            _say("nothing answered on the usual local addresses "
                 "(11434 Ollama, 8080 llama.cpp, 1234 LM Studio, 8000 vLLM).")
            _say("start your runner, or write models.json by hand.")
            return 1
        for entry in report["found"]:
            _say(f"  {entry['name']:34s} {entry['url']}")
        if report["written"]:
            _say(f"wrote {report['written']}")
        else:
            _say("")
            _say(f"{len(report['found'])} model(s) answering. nothing was written.")
            _say("add --yes to write them into models.json.")
        return 0
    machine = build(root, state, run_id="models")
    if not machine.fleet or not machine.fleet.names():
        _say(f"no models. write a roster to {root / 'models.json'}.")
        return 1
    for kind in ("build", "test", "revise", "connect", "describe"):
        rows = machine.fleet.standing(kind)
        if not rows:
            continue
        _say(f"{kind}:")
        for row in rows:
            _say(f"  {row['model']:28s} weight {row['weight']:4d}  "
                 f"trials {row['trials']:4d}")
    return 0


def analysis(root: Path, state: Path, words=()) -> int:
    """Print model competence cards, fingerprints, and remediation paths.

        analysis              show competence table, flaw signatures, and training paths
        analysis eval         run an active evaluation pass across the fleet
    """
    from warp2.ask.model_learning import ModelLearning
    learner = ModelLearning(root, state)
    if words and words[0] in ("eval", "run", "test", "pass"):
        if len(words) > 1 and words[1] in ("all", "fleet", "every"):
            _say("Running benchmark trials across ALL enabled fleet models...")
            results = learner.evaluate_all_models()
            _say(f"\nCompleted {len(results)} trial(s) across all models.")
            for r in results:
                err = f" (Flaw: {r['failure_type']})" if r.get("failure_type") else ""
                _say(f"  * {r['model']:<32} | {r['task']:<28} | {r['outcome'].upper():<8} ({r['execution_time_ms']}ms){err}")
            return 0
        res = learner.evaluate_pass()
        _say(f"Evaluated {res['model']} on {res['task']}: {res['outcome'].upper()} ({res['execution_time_ms']}ms)")
        _say(f"Standing: {res['summary']}")
        if res.get("failure_type"):
            _say(f"Flaw: {res['failure_type']}")
        return 0
    elif words and words[0] in ("all", "fleet", "every"):
        _say("Running benchmark trials across ALL enabled fleet models...")
        results = learner.evaluate_all_models()
        _say(f"\nCompleted {len(results)} trial(s) across all models.")
        for r in results:
            err = f" (Flaw: {r['failure_type']})" if r.get("failure_type") else ""
            _say(f"  * {r['model']:<32} | {r['task']:<28} | {r['outcome'].upper():<8} ({r['execution_time_ms']}ms){err}")
        return 0

    from warp2.models.analysis import ModelAnalyzer
    analyzer = ModelAnalyzer(store=learner.store)
    models = learner.get_roster_models()
    if not models:
        _say("No enabled models in models.json.")
        return 1

    _say("WARP3 Model Analysis & Fleet Competence:")
    _say(f"{'Model':<34} {'Trials':<8} {'Success':<10} {'Syntax':<10} {'Gate':<10} {'Signature Flaws'}")
    _say("-" * 92)
    for m in models:
        m_name = m.get("name", "")
        fp = analyzer.fingerprint(m_name)
        flaws = ", ".join(fp.signature_flaws) or "none observed"
        _say(f"{m_name:<34} {fp.total_trials:<8} {fp.success_rate:<10.1%} {fp.syntax_rate:<10.1%} {fp.gate_pass_rate:<10.1%} {flaws}")

        prescriptions = analyzer.prescribe_remediation(m_name, fingerprint=fp)
        for p in prescriptions:
            if p.get("flaw") != "none":
                _say(f"   -> Remediation: {p['prescribed_batch']} ({p['focus']})")
        # Intention: WHEN IT CHANGED, AND WHAT TRAINING WAS NEAR IT. Wired
        # 2026-09-18: a sudden jump or drop in a model's pass rate, from the
        # same trial records the card above is made of.
        for turn in analyzer.detect_inflections(m_name, _trial_records(learner.store, m_name)):
            _say(f"   -> Changed at {str(turn.timestamp)[:19]}: "
                 f"{turn.before_rate:.0%} -> {turn.after_rate:.0%}")
    return 0


# Intention: the trial records a model's card is made of, read the same way
# ModelAnalyzer.fingerprint reads them, for the inflection check.
def _trial_records(store, model: str) -> list:
    import json
    rows = []
    for fact in (store.current(subject=f"eval:{model}") if store is not None else []):
        value = fact.get("value")
        try:
            value = json.loads(value) if isinstance(value, str) else value
        except ValueError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def problems(root: Path, state: Path, words=()) -> int:
    """Show Problem Web hierarchy, recurring hotspots, or diagnose code/errors.

        problems                      show top hotspots and full taxonomy tree summary
        problems check <text>         diagnose code snippet or error string down to finest leaf
        problems tree                 display full problem taxonomy tree
    """
    from warp2.store.problem_web import ProblemWeb
    from warp2.store.store import Store
    store = Store(state / "knowledge" / "facts.jsonl") if (state / "knowledge").exists() else None
    pweb = ProblemWeb(store=store, state_dir=state)

    if words and words[0] in ("check", "test", "scan", "diagnose"):
        text = " ".join(words[1:]).strip()
        if not text:
            _say("check what? give it a code snippet or error string to diagnose.")
            return 2
        findings = pweb.diagnose_code(text)
        # If code diagnosis only yielded a generic SyntaxError, check if text was an error message
        direct_class = pweb.classify(text)
        if direct_class["node_id"] != "problem:syntax:grammar:invalid_syntax_generic" and (
            len(findings) == 1 and findings[0]["node_id"] == "problem:syntax:grammar:invalid_syntax_generic"
        ):
            findings = [direct_class]

        _say(f"Diagnostic Scan Results for input ({len(text)} chars):")
        for f in findings:
            _say(f"  * Category: {f['path']}")
            _say(f"    Name:     {f['name']} ({f['tier']})")
            _say(f"    Severity: {f.get('severity', 'none').upper()}")
            _say(f"    Details:  {f.get('description', '')}")
            if f.get("remediation_batch") and f["remediation_batch"] != "none":
                _say(f"    Fix:      {f['remediation_batch']}")
        return 0

    if words and words[0] in ("tree", "all", "taxonomy"):
        tree = pweb.get_tree()
        _say("WARP3 Problem Web Taxonomy:")
        def _print_node(node, indent=0):
            """Intention: print one problem-tree node with its incident count, then its children indented."""
            prefix = "  " * indent + "|- " if indent > 0 else ""
            counts = f" [{node.get('occurrences', 0)} incidents]" if node.get("occurrences", 0) > 0 else ""
            _say(f"{prefix}{node['name']} ({node['tier']}){counts}")
            for ch in node.get("children", []):
                _print_node(ch, indent + 1)
        if tree.get("root"):
            _print_node(tree["root"])
        else:
            for p in tree.get("pillars", []):
                _print_node(p)
        return 0

    # Default view: Hotspots and summary
    hotspots = pweb.get_hotspots(limit=8)
    tree = pweb.get_tree()
    _say(f"WARP3 Problem Web (Total Recorded Incidents: {tree['total_incidents']})")
    _say("-" * 75)
    if not hotspots:
        _say("No recurring problem hotspots recorded yet.")
    else:
        _say(f"{'Problem Category':<38} {'Tier':<10} {'Hits':<6} {'Targeted Remediation'}")
        _say("-" * 75)
        for h in hotspots:
            _say(f"{h['name']:<38} {h['tier']:<10} {h['occurrences']:<6} {h['remediation_batch']}")

    _say("")
    _say("Problem Web Categories:")
    for p in tree.get("pillars", []):
        count_str = f"{p.get('occurrences', 0)} incidents" if p.get("occurrences", 0) > 0 else "clean"
        _say(f"  * {p['name']:<30} : {count_str} ({len(p.get('children', []))} subcategories)")

    _say("")
    _say("Tip: Use 'problems check <code>' to classify an error or diagnose code.")
    _say("     Use 'problems tree' to see the full category tree.")
    return 0


def merge(root: Path, state: Path, words=(), take: bool = False) -> int:
    """Preview or merge a signed WARP3/THE_LOOM graph contribution.

        merge <path>          validate and show what would be stated
        merge <path> --yes    state it through the guarded pathway

    Intention: restore THE_LOOM's canonical `kg_tool.py merge` function without
    restoring its mutable `graph.json`. WARP3's append-only fact lane is both
    the change history and the recovery source; the action record binds the
    merge to the exact contribution digest.
    """
    from warp2.store.contributions import ContributionError, inspect, merge as apply

    if not words:
        _say("merge what? give it a signed JSON or JSONL contribution.")
        return 2
    machine = build(root, state, run_id="merge")
    path = Path(words[0]).resolve()
    try:
        report = inspect(machine.store, path)
    except ContributionError as exc:
        _say(f"cannot merge: {exc}")
        return 2
    _say(f"{report['shape']} contribution by {report['source_agent'] or 'nobody named'}")
    _say(f"  {report['facts']} fact(s): {report['new']} new, {report['existing']} already present")
    if report["errors"]:
        for error in report["errors"]:
            _say(f"  REFUSED: {error}")
        return 1
    if not take:
        _say("nothing was written. add --yes to merge it.")
        return 0
    outcome = machine.pathway.act(
        "merge_contribution", apply, target=str(path),
        args=(machine.store, path), mutating=True, score=1000,
        basis="a person approved this exact contribution with --yes",
        isolate=False, consumed=(f"sha256:{report['digest']}",),
        produced=("store:facts",))
    if outcome["outcome"] != "ok":
        _say(f"merge {outcome['outcome']}: {outcome['error']}")
        return 1
    applied = outcome.get("value") or {}
    _say(f"merged {applied.get('stated', 0)} new fact(s); "
         f"{applied.get('existing', 0)} were already present.")
    return 0


def projects(root: Path, state: Path, words, take: bool = False) -> int:
    """List the projects, or open one, or add an area to one.

        projects
        projects open <name> [what it is for]
        projects area <project> <area> <what it is for>
        projects hold <project> <why>
        projects carry <path-to-old-WARP>
        projects propose <project> <document> [--yes]

    Intention: this is where a person tells the system what to build. Without
    it the loop derives work about its own tree forever — a system that
    improves its own scaffolding and never leaves the workshop.
    """
    machine = build(root, state, run_id="projects")
    board = machine.projects
    if words and words[0] == "open" and len(words) >= 2:
        made = board.open(words[1], intention=" ".join(words[2:]))
        _say(f"opened {words[1]} at {made['home']}")
        return 0
    if words and words[0] == "propose" and len(words) >= 3:
        # Intention: THIS PROPOSES, IT DOES NOT WRITE, unless a person says so
        # in the same breath. What a project's areas are is Andrew's to say,
        # and a carry that quietly invented seven of them would be WARP's
        # 198,047 model-written tags all over again.
        from warp2.store.carry import read_unbuilt
        candidates = read_unbuilt(Path(words[2]))
        if not candidates:
            _say(f"nothing in {words[2]} says what is still to be built.")
            return 1
        for row in candidates:
            _say(f"  {row['name']:34s} {row['intention']}")
        if not take:
            _say("")
            _say(f"{len(candidates)} candidate area(s), read out of that document. "
                 f"nothing was written.")
            _say("add --yes to accept them, or add the ones you want by hand.")
            return 0
        for row in candidates:
            made = board.add_area(words[1], row["name"], row["intention"])
            _say(f"added {row['name']} -> {made['artifact']}")
        return 0
    if words and words[0] == "carry" and len(words) >= 2:
        from warp2.store.carry import carry_projects
        report = carry_projects(board, Path(words[1]))
        for made in report["opened"]:
            _say(f"opened {made['project']} at {made['home']}")
        for known in report["already"]:
            _say(f"{known} was already here")
        for missed in report["skipped"]:
            _say(f"skipped {missed['what']}: {missed['why']}")
        return 0
    if words and words[0] == "hold" and len(words) >= 3:
        board.hold(words[1], " ".join(words[2:]))
        _say(f"{words[1]} is held: {' '.join(words[2:])}")
        return 0
    if words and words[0] == "area" and len(words) >= 4:
        made = board.add_area(words[1], words[2], " ".join(words[3:]))
        _say(f"added {words[2]} to {words[1]}; its artifact is {made['artifact']}")
        return 0
    names = board.names()
    if not names:
        _say("no projects. try: projects open <name> <what it is for>")
        return 1
    for name in names:
        standing = board.state(name)
        _say(f"{name}: {standing['built']}/{standing['areas']} areas built "
             f"({standing['share_built']:.0%}), {standing['state']}")
        if standing["intention"]:
            _say(f"    for: {standing['intention']}")
        for area in board.areas(name):
            _say(f"    [{'x' if area['built'] else ' '}] {area['name']}: "
                 f"{area['intention']}")
        # Intention: AND WHAT IT HAS ACTUALLY DONE. A project's areas say what
        # it is meant to be; its runs say what happened when somebody ran it,
        # and until 2026-09-07 there was nowhere in this tree that answered the
        # second question — four runs of CENTERING_IMAGE had come and gone,
        # one of them dead for thirteen hours while still reporting `running`,
        # and the only way to see it was to open a JSON file by hand.
        for run in machine.runs.of(f"project:{board.home(name).name}"):
            measured = ", ".join(f"{key} {value}" for key, value
                                 in sorted(run.get("measured", {}).items()))
            _say(f"    ({run.get('status') or 'unknown'}) "
                 f"{run.get('run_id') or run['run']}"
                 f"{' after ' + str(run['attempts']) + ' attempts' if run.get('attempts') else ''}"
                 f"{' — ' + measured if measured else ''}")
            if run.get("note"):
                _say(f"        last said: {run['note']}")
    return 0


def inherit(root: Path, state: Path, words=(), take: bool = False) -> int:
    """Bring the whole old WARP graph across, useful part first.

        inherit                          how much has come across
        inherit prepare <graph.json>     read the old graph into ranked batches
        inherit take [--yes]             merge the next batch, or all of them

    Intention: THIS IS THE INSTRUCTION THAT CHANGED. On 2026-08-27 Andrew said
    "your intentions and what's proven, nothing else", and warp2/store/carry.py
    did exactly that — 107 nodes of 78,883, and no edges. On 2026-09-07: "the
    new should have all the information from the old in the first place." So
    everything comes, with its provenance, and nothing is promoted to his voice:
    30.6% of that graph is signed Local-Qwen14B and 67.8% is signed by nobody.
    """
    from warp2.store.inherit import Inheritance

    machine = build(root, state, run_id="inherit")
    carry = Inheritance(machine.store, state)

    if words and words[0] == "prepare" and len(words) >= 2:
        graph = Path(words[1])
        if not graph.is_file():
            _say(f"there is no graph at {graph}")
            return 2
        # Intention: EACH BITE IS ITS OWN ACTION, so a 650 MB read cannot be one
        # step nobody can interrupt and a cancelled bite costs a bite. The loop
        # is here, in the command, rather than inside the action.
        #
        # AND EACH BITE IS A NEW ATTEMPT. Without the occurrence, every bite
        # shares one verb and one target, the resume hands back the FIRST
        # bite's answer — `done` false — and this loop never ends. The same
        # defect the 2026-08-31 run found in the loop, made twice in one file
        # because `take` was written with the guard and `prepare` was not.
        # DEFECT 31: a COUNTER IS NOT AN OCCURRENCE. The first version numbered
        # the bites from one on every invocation, so running the command a
        # second time asked for bite "1" again, the resume handed back the FIRST
        # invocation's answer, and the command reported reading a file it never
        # opened. What makes a bite this bite is WHERE IT STARTS, which is
        # unique across invocations by construction and means something to a
        # person reading the record.
        was_at = -1
        while True:
            seen = machine.pathway.act(
                "prepare_inheritance", carry.prepare, target=str(graph),
                args=(graph,), mutating=True, score=int(SCORE_DERIVE),
                basis="unmeasured", isolate=False, occurrence=str(was_at),
                produced=("state:inherit",))
            report = seen.get("value") or {}
            if seen.get("outcome") not in ("ok", "already_done"):
                _say(f"prepare {seen.get('outcome')}: {seen.get('error')}")
                return 1
            _say(f"  read {report.get('read', 0)} item(s), "
                 f"{len(report.get('written') or [])} batch(es) written")
            if report.get("done"):
                break
            # Intention: A BITE THAT DID NOT MOVE IS A STALL, NOT A REASON TO GO
            # ROUND AGAIN. Whatever the cause — a refusal, a halt, a file that
            # stopped giving bytes — repeating a read from the same offset is
            # the shape of a loop that never ends, and this is the one place
            # that can tell.
            if report.get("offset", -1) == was_at:
                _say(f"  stopped: the read is not advancing past {was_at}.")
                return 1
            was_at = report.get("offset", -1)
        standing = carry.standing()
        _say(f"prepared: {standing['batches']} batch(es) waiting. "
             f"take them with: inherit take --yes")
        return 0

    if words and words[0] == "take":
        while True:
            # Intention: WHICH BATCH IS THE OCCURRENCE — the resume memoises a
            # mutating step by its verb, target and occurrence, and every batch
            # shares the first two. A counter would repeat across invocations
            # and hand the second run the first run's answers; the batch name
            # is unique, stable, and makes "already done" mean the true thing:
            # this exact batch has been taken. Asked BEFORE the action, because
            # the action is what chooses it.
            waiting = carry.pending()
            if not waiting:
                _say("nothing waiting.")
                break
            done = machine.pathway.act(
                "take_inheritance_batch", carry.take_one, target="store:facts",
                mutating=True, score=int(SCORE_DERIVE), basis="unmeasured",
                isolate=False, occurrence=waiting[0], produced=("store:facts",))
            report = done.get("value") or {}
            if done.get("outcome") not in ("ok", "already_done"):
                _say(f"take {done.get('outcome')}: {done.get('error')}")
                return 1
            _say(f"  {report.get('batch') or waiting[0]}: "
                 f"stated {report.get('stated', 0)} fact(s), "
                 f"{report.get('remaining', 0)} batch(es) left")
            if report.get("error"):
                _say(f"    REFUSED: {report['error']}")
            if report.get("done") or not take:
                break
        left = carry.standing()
        if left["refused"]:
            _say(f"{len(left['refused'])} batch(es) were refused and not carried. "
                 f"see: inherit")
            return 1
        return 0

    standing = carry.standing()
    if not standing["batches"]:
        _say("nothing prepared. try: inherit prepare <path to WARP/state/graph.json>")
        return 1
    _say(f"{standing['merged']}/{standing['batches']} batch(es) merged, "
         f"{standing['stated']} fact(s) stated, {standing['waiting']} waiting.")
    # Intention: A CARRY THAT STOPPED CARRYING PART OF ITSELF MUST NOT READ AS
    # FINISHED. The refusals are counted in the standing and were not being
    # shown, so "0 waiting" would have meant "everything came across" when it
    # meant "everything that could". Named out loud, with the batches, because
    # a refusal is the one outcome somebody has to do something about.
    if standing["refused"]:
        _say(f"  {len(standing['refused'])} batch(es) REFUSED and not carried:")
        for name in standing["refused"][:10]:
            why = machine.store.current(subject=f"inherit:batch:{name}", attr="why")
            _say(f"    {name}: {why[0]['value'] if why else 'no reason recorded'}")
        return 1
    return 0


def reset(root: Path, state: Path, words=(), take: bool = False) -> int:
    """Put the machine back to a clean start, in named parts.

        reset                  what a full reset would take — changes nothing
        reset facts training   what those two would take
        reset --yes            take it
        reset images --yes     take one system

    Intention: Andrew, 2026-09-12 — "you need to be able to reset all of the
    systems." Every reading the machine makes about itself is shaped by what it
    has already done, and after a run of behaviour that turned out to be wrong,
    those readings are wrong too. Fixing the code does not change what is
    already written down.

    Preview by default, and NOTHING IS DELETED — everything goes into one dated
    folder under the state directory, so a reset can be undone by hand.
    """
    from warp2.record.reset import EVERYTHING, PARTS, Reset

    putting = Reset(state)
    plan = putting.would(words)
    for name in plan["unknown"]:
        _say(f"there is no system called {name!r}.")
    if plan["unknown"]:
        _say(f"the systems are: {', '.join(EVERYTHING)}")
        return 2
    if not plan["items"]:
        _say("there is nothing to reset — none of those systems have written anything.")
        return 0
    for item in plan["items"]:
        _say(f"  {item['part']:9} {item['name']:20} {item['bytes']:>12,} bytes  ({item['kind']})")
    _say(f"{len(plan['items'])} item(s), {plan['bytes']:,} bytes in total.")
    if not take:
        _say("")
        _say("nothing has changed. `--yes` moves these aside; they are kept, not deleted.")
        _say(f"they would go under {plan['kept_under']}")
        return 0
    if machine_is_running(state):
        _say("WARP3 is running for this workspace — stop it first, or the reset "
             "will take state out from under it.")
        return 2
    done = putting.take(words, why=" ".join(str(one) for one in words) or "asked for")
    _say(f"moved {len(done['moved'])} item(s) into {done['into']}")
    for item in done["refused"]:
        _say(f"  could not move {item['name']}: {item['why']}")
    return 1 if done["refused"] else 0


def machine_is_running(state: Path) -> bool:
    """Whether a runner already owns this workspace.

    Intention: the runner takes an ownership lock for exactly as long as it is
    working, so asking whether that lock is free is asking whether anybody is
    here — and resetting state under a live run is the one way this command
    could do real harm.
    """
    from warp2.record.locks import Held, Lock
    try:
        with Lock(Path(state).resolve() / "runner", seconds=0):
            return False
    except Held:
        return True


def keep(root: Path, state: Path, words=(), take: bool = False) -> int:
    """What the record weighs, and what condensing it would reclaim.

        keep            what each lane weighs
        keep plan       what condensing would reclaim — changes nothing
        keep --apply    condense, and re-link the chain over what changed

    Intention: Andrew, 2026-08-08 — "keep out bloat and recurrence to where it
    keeps the needed memory and gets rid of repetitive logs." Preview by
    default, because a tool that is only safe in an emergency is only ever run
    in one.
    """
    from warp2.record import retention
    machine = build(root, state, run_id="keep")
    lanes = {"actions": machine.pathway.journal,
             "receipts": machine.pathway.receipts.journal,
             "facts": machine.store.lane,
             "writes": machine.writes.lane}
    for name, lane in lanes.items():
        weight = retention.weigh(lane)
        _say(f"{name}: {weight['bytes']:,} bytes over {weight['lines']:,} "
             f"entr{'y' if weight['lines'] == 1 else 'ies'} "
             f"({weight['per_line']:.0f} bytes each, {len(weight['files'])} file(s))")
    if not words and not take:
        _say("")
        _say("`keep plan` says what condensing would reclaim; `--apply` does it.")
        return 0
    for name, lane in lanes.items():
        report = retention.apply(lane) if take else retention.plan(lane)
        _say(f"{name}: {report['says']}"
             + (" — APPLIED" if report["applied"] else ""))
    return 0


def window(root: Path, state: Path) -> int:
    """Write the one page that says where everything stands.

    Intention: Andrew — "we need to see what is working and what does not." A
    number nobody looks at is a number nobody has, and a page that opens from a
    folder is easier to look at than eight commands.
    """
    from warp2 import observer
    machine = build(root, state, run_id="window")
    where = observer.write(machine)
    _say(f"wrote {where}")
    return 0


def question(root: Path, state: Path, words=()) -> int:
    """What a person is holding, and the two words that hold and release it.

        question                          what is held, and by what
        question ask <thing> <question>   hold that thing until you answer
        question answer <id> <answer>     lift the hold, keeping what you said
        question drop <id> [why]          withdraw it without deciding

    Intention: a refusal is a user-set hard limit — the only kind this tree
    allows. This is the surface where Andrew sets one, on one thing, in his own
    words, and every altering action aimed at that thing is refused until he
    answers, including the ones nobody has written yet.
    """
    machine = build(root, state, run_id="question")
    asking = machine.questions
    if words and words[0] == "ask" and len(words) >= 3:
        made = asking.ask(words[1], " ".join(words[2:]))
        _say(f"held {made['about']} until answered — {made['question']}")
        return 0
    if words and words[0] == "answer" and len(words) >= 3:
        try:
            done = asking.answer(words[1], " ".join(words[2:]))
        except (KeyError, ValueError) as refusal:
            _say(str(refusal))
            return 2
        _say(f"answered: {done['answer']}")
        return 0
    if words and words[0] == "drop" and len(words) >= 2:
        asking.withdraw(words[1], " ".join(words[2:]))
        _say(f"withdrew {words[1]} — nothing was decided")
        return 0
    standing = asking.standing()
    _say(f"{standing['asked']} asked · {standing['open']} open · "
         f"{standing['answered']} answered · {standing['withdrawn']} withdrawn")
    from warp2.store.questions import TO_ASK
    for row in asking.open_questions():
        if row.get("kind") == TO_ASK:
            continue
        _say(f"  {row['question']}")
        _say(f"      holds {row['about']}: {row['text']}")
    # Intention: AND THE ONES THE MACHINE PUT ON THE LIST FOR HIM. These hold
    # nothing — the work went ahead on the best known practice — so they are
    # shown apart from the holds, and shown at all, because a note to ask that
    # nobody can see is not a note to ask. Andrew, 2026-09-07: "when user
    # intention is not known it needs to make a note to ask."
    waiting = machine.unstated.waiting()
    if waiting:
        _say("")
        _say(f"{len(waiting)} thing(s) the machine had to work on without being "
             f"told what for — these hold nothing:")
        for row in waiting:
            _say(f"  {row['question']}")
            _say(f"      {row['about']}: {row['text']}")
        _say("")
        _say("answer one the same way: question answer <id> <what it is for>")
    return 0


def needs(root: Path, state: Path, words=()) -> int:
    """What the system does not know, and what looking has found.

        needs                        how research is doing, and what is open
        needs ask <thing> <question> raise one against a stated intention

    Intention: WARP kept 469 of these in a 3 MB file and its 7.2% answer rate
    was in there where nobody read it. This is the same number in the place the
    ledger and the gate's scoreboard already are.
    """
    machine = build(root, state, run_id="needs")
    if words and words[0] == "ask" and len(words) >= 3:
        from warp2.research.need import NotAQuestion
        try:
            made = machine.needs.raise_need(words[1], " ".join(words[2:]))
        except NotAQuestion as refusal:
            _say(str(refusal))
            return 2
        _say(f"raised {made['need']}: {made['question']}")
        return 0
    standing = machine.needs.standing()
    _say(f"{standing['asked']} asked · {standing['answered']} answered · "
         f"{standing['open']} open · {standing['set_down']} set down "
         f"({standing['share_answered']:.0%} answered)")
    for row in machine.needs.open_needs():
        _say(f"  [{row['attempts']}] {row['question']}")
        _say(f"      about {row['about']}")
    found = machine.look.findings()
    if found:
        _say("found:")
        for row in found:
            _say(f"  {row['question']}")
            for source in row["sources"]:
                _say(f"      {source}")
    return 0


def terms(root: Path, state: Path) -> int:
    """The tag network read as a picture, and the readings that search it.

    Intention: Andrew's overgraph — "a dataoverview… that could be used with a
    pure logical overview". This is that overview, printed.
    """
    machine = build(root, state, run_id="terms")
    for row in machine.overgraph.overview(limit=25):
        _say(f"  {row}")
    _say("readings:")
    for config in machine.tagnet.configurations():
        _say(f"  {config.name:16s} weight "
             f"{machine.tagnet.weight(config.name, 'context'):4d}  {config.knobs}")
    best = machine.tagnet.best("context")
    _say(f"best for context: {best.name if best else 'nothing measured yet'}")
    return 0


def look(root: Path, state: Path, subject: str, when: str = "") -> int:
    """What is known about one thing — now, or as of a moment.

    Intention: "why did it decide that" is a question about a past state, and
    the store can answer it because nothing is ever edited in place. Asking is
    one command rather than a program somebody has to write.
    """
    machine = build(root, state, run_id="look")
    facts = (machine.store.as_of(when, subject=subject) if when
             else machine.store.current(subject=subject))
    if not facts:
        _say(f"nothing is known about {subject}"
             f"{' as of ' + when if when else ''}.")
        return 1
    for fact in facts:
        if fact.get("attr"):
            _say(f"  {fact['attr']} = {fact['value']}")
        else:
            _say(f"  {fact['relation']} {fact['object']}")
    return 0


def did(root: Path, state: Path, words=()) -> int:
    """What the record says happened, and what about it is out of line.

        did                what has been done, and what is stalling
        did <verb>         the last things one verb did
        did rebuild        throw the view away and read the lanes again

    Intention: WARP3's record was honest, append-only, and there was no way to
    ask it a question. WARP's projection could be asked, and what it answered
    was that `source_work` stalled 79.2% of the time and `execute_work` 89.3%,
    with a stack naming the exact function — and the tree ran on for five more
    weeks. The projection did its job; nothing read it. This is the reading.
    """
    machine_ = build(root, state, run_id="did")
    if words and words[0] == "rebuild":
        # Intention: THE TEST OF WHETHER IT IS A PROJECTION. If throwing it
        # away lost anything, it was a second record — so the way to prove it
        # is not a comment, it is a command anybody can run.
        machine_.activity.forget()
        _say(f"threw the view away; read it back: {machine_.remembered()}")
        return 0
    machine_.remembered()
    if words:
        rows = machine_.activity.recent(20, verb=words[0])
        if not rows:
            _say(f"nothing in the record did {words[0]!r}.")
            return 1
        for row in rows:
            _say(f"  {row['ts'][:19]}  {row['outcome']:8s} {row['target'][:40]:40s} "
                 f"{row['said'][:40]}")
        return 0

    report = machine_.activity.report()
    _say(report["says"])
    for outcome, count in sorted(report["outcomes"].items(), key=lambda one: -one[1]):
        _say(f"  {outcome:10s} {count}")
    for row in report["out_of_line"]:
        _say(f"  OUT OF LINE: {row['verb']} stalled {row['stall_rate']:.1%} "
             f"of {row['total']} — the average was hiding this")
    scores = report["scores"]
    _say(f"scores: {scores['says']}")
    return 1 if report["out_of_line"] or scores["a_formality"] else 0


def vault(root: Path, state: Path, words=(), take: bool = False) -> int:
    """Keep a whole tree, and say later what has changed since.

        vault capture <folder> [name]   take a tree into the vault
        vault drift <name>              what has changed since it was taken
        vault recover <root> <folder> <project> [--yes]
                                        bring a packed project's source back

    Intention: WARP's capture worked perfectly — 691,585 entries, 90 GB stored
    as 24.7 GB, zero errors — ON ONE AFTERNOON, and was never compared to
    anything again. A capture nobody compares against the source is a claim
    that ages silently.
    """
    from warp2.vault.capture import capture, drifted
    from warp2.vault.reader import Vault, VaultError
    where = Path(state) / "vault"
    if words and words[0] == "capture" and len(words) >= 2:
        try:
            made = capture(where, Path(words[1]),
                           name=words[2] if len(words) > 2 else "")
        except VaultError as refused:
            _say(str(refused))
            return 2
        _say(f"{made['root']}: {made['says']}")
        _say(f"  {made['ratio']}:1 stored, fingerprint {made['fingerprint'][:16]}")
        for problem in made["errors"][:10]:
            _say(f"  COULD NOT READ {problem['path']}: {problem['said']}")
        return 1 if made["errors"] else 0
    if words and words[0] == "recover" and len(words) >= 4:
        # Intention: BRING A PACKED PROJECT BACK. Andrew, 2026-09-07: "we need
        # to get all of that in the new warp." Four projects were captured on
        # 2026-07-17, their folders deleted, and nobody took them back out — so
        # they sat in the store as names with no code behind them. Shows the
        # list first and writes nothing without --yes, the same as every other
        # command here that changes the tree.
        from warp2.vault.recover import Recovery
        machine = build(root, state, run_id="recover")
        try:
            reading = Vault(where)
        except VaultError as refused:
            _say(str(refused))
            return 2
        bringing = Recovery(reading, root)
        found = bringing.look(words[1], words[2])
        _say(f"{found['count']} source file(s), {found['bytes'] / 1e3:.0f} KB — "
             f"leaving {found['leaving']} behind (weights, images, caches)")
        for row in found["take"][:12]:
            _say(f"  {row['size']:>9,}  {row['path']}")
        if found["count"] > 12:
            _say(f"  ... and {found['count'] - 12} more")
        if not take:
            _say("")
            _say("nothing was written. add --yes to bring them into "
                 f"projects/{words[3]}/")
            reading.close()
            return 0
        done = machine.pathway.act(
            "recover_project", bringing.take, target=f"project:{words[3]}",
            args=(words[1], words[2], words[3]), mutating=True, score=1000,
            basis="a person approved this recovery with --yes",
            isolate=False, produced=(f"projects/{words[3]}",))
        reading.close()
        got = done.get("value") or {}
        if done.get("outcome") not in ("ok", "already_done"):
            _say(f"recover {done.get('outcome')}: {done.get('error')}")
            return 1
        _say(f"wrote {got.get('wrote', 0)} file(s) into {got.get('home')}, "
             f"{got.get('already', 0)} were already there")
        for bad in (got.get("failed") or [])[:5]:
            _say(f"  COULD NOT GET {bad['path']}: {bad['why']}")
        return 1 if got.get("failed") else 0

    if words and words[0] == "drift" and len(words) >= 2:
        try:
            moved = drifted(where, words[1])
        except VaultError as refused:
            _say(str(refused))
            return 2
        _say(moved["says"])
        for kind in ("new", "changed", "gone"):
            for path in (moved.get(kind) or [])[:20]:
                _say(f"  {kind:8s} {path}")
        return 1 if moved.get("moved") else 0
    if not (where / "index.sqlite3").exists():
        _say("nothing is vaulted yet — vault capture <folder> [name]")
        return 1
    held = Vault(where)
    try:
        for one in held.roots():
            _say(f"  {one['name']:20s} {one['entries']} entries, "
                 f"{one['files']} files, taken {str(one['completed_at'])[:19]}")
        _say(f"{held.counts()}")
    finally:
        held.close()
    return 0


def agree(root: Path, state: Path, words=()) -> int:
    """Do the things judging this tree agree with each other.

        agree              the standing, and who is an outlier
        agree <thing>      every judgement of one thing

    Intention: WARP's scorers, looking at the IDENTICAL bytes, were **815
    points apart out of 1000 on the median subject** they shared — 500 or more
    apart on 20 of 34 — and `refute` appears 0 times in 52,412 recorded events.
    It had 506 lines of refutation and 216 of conformance, and the
    disagreement sat in a SQLite file, complete and unread, for the whole life
    of the tree. This is the reading of it.
    """
    machine = build(root, state, run_id="agree")
    if words:
        found = machine.agreement.spread(words[0])
        _say(found["says"])
        for one in machine.agreement.on(words[0]):
            _say(f"  {one['by']:16s} {one['score']:4d}  saw {one['saw'][:12]}"
                 f"{'  (corrected)' if one['corrected'] else ''}"
                 f"  {one['why'][:50]}")
        return 0 if found.get("agree") is not False else 1

    report = machine.agreement.report()
    _say(report["says"])
    if report["with_more_than_one"]:
        _say(f"middle spread: {report['middle_spread']} out of 1000")
    for one in report["worst"]:
        if one["agree"] is False:
            _say(f"  {one['about'][:44]:44s} {one['spread']:4d} apart "
                 f"({one['judges']} judges)")
    for row in report["judges"]:
        if row["an_outlier"]:
            _say(f"  OUTLIER: {row['judge']} is usually "
                 f"{row['usually_off_by']} from the middle over "
                 f"{row['readings']} readings")
    return 1 if report["disagreeing"] else 0


def harvest(root: Path, state: Path) -> int:
    """Is there enough proven work here to teach a model anything.

    Intention: THE ANSWER IS CURRENTLY NO, AND SAYING SO IS THE POINT. WARP
    trained 2.0 GB of adapters — up to epoch 107, one preserved as
    `build.diverged_20260814` — on 402 rows that were 82% examples of failing,
    with 20 of them bound to a verified artifact, while its own harvest
    recorded 132 failed and 1 passed and marked four skills "ready". A harvest
    that cannot refuse is one that will always say yes.
    """
    from warp2.models.harvest import Harvest
    built = build(root, state, run_id="harvest")
    reaping = Harvest(built.store)
    weighed = reaping.weigh()
    _say(f"{weighed['proven']} proven, {weighed['attempted']} attempted "
         f"({weighed['share_proven']:.1%} of it passed)")
    sizes = weighed["sizes"]
    if sizes["examples"]:
        _say(f"examples average {sizes['harvested']} characters; "
             f"the loop serves {sizes['served']} — {sizes['gap']}x apart")
    _say(weighed["says"])
    for why in weighed["because"]:
        _say(f"  - {why}")
    if not weighed["enough"]:
        _say("row 7.8 (training) stays open until this stops refusing.")
        return 1
    # Intention: the set is only ever built on the far side of the verdict, so
    # a caller cannot get one by not reading it. WARP's harvest wrote its
    # train.jsonl regardless and let a downstream run decide, and the
    # downstream run always decided yes.
    made = reaping.dataset()
    _say(f"{len(made['rows'])} example(s): "
         f"{sum(1 for row in made['rows'] if row['weight'] > 0)} of work that "
         f"passed, {sum(1 for row in made['rows'] if row['weight'] < 0)} of work "
         f"that did not.")
    _say("there is still no trainer here — see docs/research/12_TEACHING_IT.md.")
    return 0


def machine(root: Path, state: Path, words=(), free_mb: str = "",
            allow_cpu: bool = False) -> int:
    """What this machine has, and who is holding it.

    Intention: the one question a lease exists to answer, which WARP's
    786-line device and lease layer could not answer about itself at any point
    in its life — it never wrote its phase file, never took a lease and
    recorded no device decision in 1,517,274 records.
    """
    if words and words[0] == "probe":
        from warp2.models.sizing import probe_cuda
        found = probe_cuda()
        _say(f"CUDA: {found['status']}")
        if found.get("device"):
            _say(f"  {found['device']}: {found['free_vram_mb']} MB free of "
                 f"{found['total_vram_mb']} MB")
        if found.get("reason"):
            _say(f"  {found['reason']}")
        return 0 if found["usable"] else 1
    if words and words[0] == "size" and len(words) >= 2:
        from warp2.models.sizing import plan
        try:
            tokens = int(words[2]) if len(words) >= 3 else 4096
            reported = int(free_mb) if free_mb else None
        except ValueError:
            _say("tokens and --free-mb must be whole megabyte/token counts.")
            return 2
        found = plan(Path(words[1]), tokens, free_vram_mb=reported,
                     allow_cpu=allow_cpu)
        _say(f"weights: {found['weights_mb']} MB; sequence: {found['tokens']} tokens")
        _say(f"  activation: {found['activation_mb']} MB; "
             f"KV cache within it: {found['kv_cache_mb']} MB")
        _say(f"required: {found['required_vram_mb']} MB; free: {found['free_vram_mb']} MB")
        if found["fits"]:
            _say(f"{found['device'].upper()}: {found['reason']}"
                 f"{' (DEGRADED)' if found['degraded'] else ''}")
            return 0
        _say(f"REFUSED: {found['reason']}")
        if found["affordable_tokens"]:
            _say(f"  at most {found['affordable_tokens']} tokens fit in the reported VRAM")
        return 1
    from warp2.models.machine import describe
    built = build(root, state, run_id="machine")
    _say(describe()["says"])
    report = built.leases.report()
    _say(report["says"])
    free = report["free_mb"]
    _say(f"free: {free} MB" if free is not None
         else "free: this machine does not say, so a lease is bounded by its own size")
    for one in report["held"]:
        mark = "  DEGRADED" if one["degraded"] else ""
        _say(f"  {one['resource']:24s} {one['holder']:16s} "
             f"{one['megabytes']:6d} MB of {one['asked']} until {one['until'][:19]}{mark}")
    return 1 if report["degraded"] else 0


def who(root: Path, state: Path, words=()) -> int:
    """Who may work here, who is here now, and who has never been used.

        who                                    the standing
        who enrol <name> <secret> [kinds...]   let something outside work here
        who sign <name> <secret> <n> <verb> <target>   make one envelope
        who requests [name]                    what has been submitted, and how it went

    Intention: WARP's registry only ever set active true, so a participant
    quiet for ten days read the same as one working — and one of its three was
    enrolled and never once given work with nothing saying so.
    """
    built = build(root, state, run_id="who")
    if words and words[0] == "enrol" and len(words) >= 3:
        made = built.participants.enrol(words[1], words[2], can_do=tuple(words[3:]))
        _say(f"{made['participant']} may work here"
             f"{': ' + ', '.join(made['can_do']) if made['can_do'] else ''}")
        _say("keep that secret — it is held here and must never travel in an "
             "envelope; the signature is what proves it is held.")
        return 0
    if words and words[0] == "sign" and len(words) >= 6:
        import json as _json
        try:
            envelope = sign(words[2], words[1], int(words[3]),
                            {"verb": words[4], "target": words[5]})
        except (NotSigned, ValueError) as refused:
            _say(str(refused))
            return 2
        _say(_json.dumps(envelope, indent=2))
        return 0
    if words and words[0] == "requests":
        found = built.participants.requests(words[1] if len(words) > 1 else "")
        if not found:
            _say("nothing has been submitted.")
            return 1
        for one in found:
            _say(f"  {one['participant']:16s} seq {one['sequence']:3d}  "
                 f"{one['state']:10s} {one['says'][:70]}")
        return 0
    report = built.participants.report()
    _say(report["says"])
    if report["away"]:
        _say(f"gone quiet: {', '.join(report['away'])}")
    if report["never_used"]:
        _say(f"never given work: {', '.join(report['never_used'])}")
    for row in report["rows"]:
        _say(f"  {row['participant']:20s} {'here' if row['present'] else 'away':5s} "
             f"{row['worked']:4d} done, up to sequence {row['sequence']}"
             f"   {', '.join(row['can_do']) or 'nothing stated'}")
    return 0 if report["rows"] else 1


def do(root: Path, state: Path, path: str) -> int:
    """Take one signed directive from outside and put it in the queue.

    Intention: THIS IS HOW CLAUDE ENTERS AS A WORKER, and what it enters as is
    an ASK, not an action. The directive becomes an offered unit that the next
    pass may take — so an outsider can never run anything itself, and NO
    DAEMONS holds on the far side of the door as well as on this one. It meets
    the same guards a part of the tree meets: WARP's three production failures
    were all its own open-user-question hold firing on an outside participant,
    and that is the whole case for having the door at all.
    """
    import json as _json
    machine = build(root, state, run_id="do")
    try:
        envelope = _json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        _say(f"cannot read an envelope from {path}: {problem}")
        return 2

    def offer(directive: dict) -> dict:
        """Intention: put one directive in the queue as an offered unit of work, and say what was offered."""
        target = str(directive.get("target") or "")
        kind = str(directive.get("verb") or "describe")
        made = machine.queue.offer(
            f"work:{envelope['request']}", kind, target,
            verification=str(directive.get("checked_by")
                             or f"the loop's own check for {kind} work"))
        return {"offered": made.get("item", ""), "kind": kind, "target": target}

    try:
        said = machine.participants.submit(envelope, do=offer)
    except Refused as full:
        _say(f"the queue would not take it: {full}")
        return 2
    # Intention: the state is not repeated when the reason already opens with
    # it. "refused: refused: ..." reads like two refusals and is one.
    body = str(said.get("says") or said.get("result") or "")
    _say(body if body.startswith(said["state"]) else f"{said['state']}: {body}")
    return 0 if said["state"] in ("processed", "accepted") else 1


def recipes(root: Path, state: Path) -> int:
    """The code the tree knows works — and whether anything ever used it.

    Intention: WARP's cookbook held 15 proven recipes with 0 uses for five
    weeks, and the zero was visible in its graph the whole time with no surface
    saying it. This is that surface. The take-up line comes first because it is
    the finding, not the list.
    """
    machine = build(root, state, run_id="recipes")
    book = machine.cookbook.report()
    _say(book["says"])
    if book["unused"]:
        _say("NOTHING HAS EVER USED ONE. A store of proven code nothing "
             "reaches for is dead weight, not an asset.")
    if book["drifted"]:
        _say(f"{len(book['drifted'])} no longer match what they were promoted "
             f"from, so they are not offered.")
    for row in machine.cookbook.rows():
        _say(f"  {row['recipe']}  {row['state']:8s} "
             f"{row['bytes']:5d} B  from {row['from']}")
        _say(f"      offered {row['offered']}, used {row['used']}, "
             f"helped {row['served']}, take-up {row['take_up']}"
             f"{'  ' + row['summary'] if row['summary'] else ''}")
    return 0 if book["recipes"] and not book["unused"] else 1


def procedural(root: Path, state: Path, words=()) -> int:
    """Action memory: the small graphs, what they share, and what is on trial.

    Intention: Andrew's shape — a lot of small graphs for actions, pulled
    together through the tag network rather than through a link table of their
    own. Named alone, one action shows the step at its entry, what may follow,
    and what it has in common with the others. Named with nothing, the list
    shows every action, the motifs they share, and what the sharing saved.
    """
    machine = build(root, state, run_id="procedural")
    memory = machine.procedural
    graphs = memory.all_graphs()
    target = words[0] if words else ""

    if target:
        graph = memory.get(target)
        if not graph:
            _say(f"no action graph found for {target!r}")
            return 1
        _say(memory.guidance.at(graph, graph.entry_node, graphs=graphs)["rendered"])
        workflow = memory.get_workflow(graph.name)
        if workflow:
            _say("\nJoined to:")
            for step in workflow:
                _say(f"  {step['from']} --({step['relation']})--> {step['to']}"
                     f"{'  ' + step['reason'] if step.get('reason') else ''}")
        trials = memory.gate.pending(graph.name)
        if trials:
            _say("\nOn trial:")
            for trial in trials:
                seen = trial.to_dict()
                _say(f"  [{seen['node']}] {seen['why']} — judged over {seen['needed']} more outcomes")
        return 0

    _say(f"{len(graphs)} action graphs:")
    for graph in graphs:
        passed, failed = graph.record()
        _say(f"  {graph.name:22s} steps:{len(graph.nodes):3d} transitions:{len(graph.edges):3d}"
             f"  {passed}W/{failed}L  settle {graph.settle_rate():.2f}")
        if graph.summary:
            _say(f"      {graph.summary}")
        if graph.tags:
            _say(f"      about: {', '.join(graph.tags)}")

    common = memory.separation.common(graphs)
    if common:
        _say(f"\nShared by most actions ({len(common)}):")
        _say("  " + ", ".join(a.split("=", 1)[-1] for a in common))
    particular = memory.separation.particular(graphs)
    if particular:
        _say(f"\nWhat tells one action from another ({len(particular)}):")
        _say("  " + ", ".join(a.split("=", 1)[-1] for a in particular))

    if memory.motifs.motifs:
        _say(f"\n{len(memory.motifs.motifs)} shared runs:")
        for motif in memory.motifs.motifs.values():
            where = ", ".join(sorted({o["graph"] for o in motif.occurrences}))
            _say(f"  {motif.id}  {motif.length} steps across {motif.support}: {where}")
            if motif.guidance:
                _say(f"      {motif.guidance}")
    ratio = memory.motifs.ratio(graphs)
    _say(f"\nStored {ratio['stored_chars']} chars for {ratio['expanded_chars']} read"
         f"  ({ratio['ratio']}x)")

    pending = memory.gate.pending()
    if pending:
        _say(f"\n{len(pending)} changes on trial:")
        for trial in pending:
            seen = trial.to_dict()
            _say(f"  {seen['graph']} [{seen['node']}] — {seen['why']}")
    return 0


def skills(root: Path, state: Path, words=()) -> int:
    """The skill bible: what each skill is, how it is decided, how it stands.

    Intention: THE SAME SURFACE THE GATE HAS FOR ITS CLAUSES. WARP scored
    models on `patch` 33 times and `breakdown` 39 times, every one a failure,
    with nothing anywhere describing either — and nothing could show that,
    because there was no place to look. The gap line comes first, because the
    gap is the finding.
    """
    from warp2.train import bible
    from warp2.train.proving import Proving

    machine = build(root, state, run_id="skills")
    proving = Proving(machine.store)
    # Intention: ASKING FOR THE BIBLE PUTS IT ON THE RECORD. The loop states it
    # on the pass that re-reads the tree, but a person who has not run the loop
    # yet should still find `skill:syntax` in the graph after looking at it
    # once. Only changed lines are written, so a second look writes nothing.
    stated = machine.pathway.act(
        "state_the_skill_bible", proving.state_bible,
        target="store:skills", mutating=True, score=int(SCORE_DERIVE),
        basis="unmeasured", produced=("store:facts",))
    fresh = (stated.get("value") or {}).get("stated", [])
    if fresh:
        _say(f"stated in the record: {', '.join(fresh)}")
    health = proving.health()
    learner = words[0] if words else ""

    _say(f"{len(bible.every())} skills described, "
         f"{len([s for s in bible.every() if s.decided_by == bible.BY_EXAMPLES])} "
         f"decided by worked examples and the rest by the gate's own contracts.")
    if health["undescribed"]:
        _say("SCORED ON NAMES NOTHING DESCRIBES: "
             + ", ".join(health["undescribed"])
             + ". A score against a name with no entry measures nothing.")
    if health["unshowable"]:
        _say("NOTHING HAS EVER SHOWN: " + ", ".join(health["unshowable"])
             + ". That is a bar nobody can clear, not a standard.")
    if health["inert"]:
        _say("NOTHING HAS EVER BEEN REFUSED BY: " + ", ".join(health["inert"])
             + ". That is a bar on the floor.")

    standing = {row["skill"]: row for row in health["skills"]}
    for skill in bible.every():
        seen = standing.get(skill.name, {})
        after = (" after " + ", ".join(skill.after)) if skill.after else ""
        _say(f"  {skill.name:16s} {skill.line()}")
        _say(f"      {skill.decided_by:12s} attempted {seen.get('attempted', 0)}, "
             f"shown {seen.get('shown', 0)}, refused {seen.get('refused', 0)}{after}")
        if learner:
            mine = proving.standing(learner, skill.name)
            _say(f"      {learner}: {mine['level']} {mine['score']:.2f}, "
                 f"{mine['in_a_row']} in a row of {mine['attempts']} tries, "
                 f"{int(mine['review_rate'] * 100)}% still checked")
    if learner:
        # Intention: read out of the f-string on purpose. A call that only ever
        # appears inside a string is invisible to the tree's own audit of what
        # nothing calls, and that audit is worth more than the saved line.
        practise = proving.next_to_practise(learner) or "nothing open"
        _say(f"{learner} may work on: "
             + (", ".join(proving.proven(learner)) or "nothing yet")
             + f"; practise next: {practise}")
    # Intention (Andrew, 2026-11-14): WHAT EACH MODEL IS GIVEN WITH ITS WORK,
    # AND WHY (warp2/given/) - each skill part at each sub-task, how often it
    # was tried given and held, both pass rates, its state, how often it is
    # held now.
    from warp2.given.giver import Giver
    given = [row for row in Giver(state).says() if not learner or row["model"] == learner]
    if given:
        _say("skill parts given with the work (tries given/held, pass rate with/without, state, held now):")
    for row in given:
        _say(f"  {row['key']:20s} {row['part']:15s} {row['model']:22s} "
             f"{row['given']:6.1f}/{row['held']:<6.1f} {row['with']:.2f}/{row['without']:.2f} "
             f"{row['state']:12s} held {int(round(row['hold'] * 100))} in 100")
    return 0 if not health["undescribed"] else 1


def learned(root: Path, state: Path, model: str = "") -> int:
    """What each model has learned each tag, faded by how long ago it was tested.

    Intention: two numbers, kept apart — what the last test said, and what it is
    still worth today. WARP declared a decay rate and never read it, so every
    learned score was a claim about the day it was tested wearing today's date.
    """
    machine = build(root, state, run_id="learned")
    found = machine.learned.report(model)
    _say(found["says"])
    if found["rows"] and found["tags"] == 1:
        _say("ONLY ONE TAG HAS EVER BEEN TESTED. A per-tag measure exercised "
             "on one tag has not been exercised.")
    if found["stale"]:
        _say(f"{found['stale']} have faded far enough to be a question rather "
             f"than an answer — retest, do not re-teach.")
    for row in found["rows"][:40]:
        mark = "mastered" if row["mastered"] else ("stale" if row["stale"] else "")
        _say(f"  {row['model']:20s} {row['tag'][:36]:36s} "
             f"{row['score']:4d} (measured {row['measured']:4d}, "
             f"streak {row['streak']}, {row['tests']} tests) {mark}")
    return 0 if found["rows"] else 1


def why(root: Path, state: Path, thing: str) -> int:
    """Why is this thing weak, and what would settle each guess.

    Intention: THE PROBE A PERSON CAN RUN. WARP's self-analysis only ever
    spoke to the loop, so a weakness it found sat in a report nobody opened.
    This reads a file's own body when the name is a file, and the thing's
    recorded complaints when it is not, and changes nothing either way.
    """
    machine = build(root, state, run_id="why")
    path = (root / thing).resolve()
    text = ""
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as problem:
            _say(f"cannot read {thing}: {problem}")
            return 2
    subject = _relative(root, path) if path.is_file() else thing

    failures = _complaints(machine.store, subject)
    if not text and not machine.store.history(subject):
        _say(f"nothing is known about {subject}, and it is not a file here.")
        return 1

    found = probe(text or subject, text=text, failures=failures)
    _say(f"{subject}")
    _say(f"  weakness    : {found['weakness']}")
    _say(f"  risk        : {found['risk']}  "
         f"(complexity {found['complexity']} x unsureness)")
    _say(f"  confidence  : {found['confidence']}")
    _say(f"  complaints  : {found['failures']}")
    for caught in found["caught"]:
        _say(f"  caught      : {caught}")
    _say_its_story(state, subject)
    if not found["guesses"]:
        _say(f"  {found['says']}")
        return 0
    for number_of, guess in enumerate(found["guesses"], start=1):
        _say("")
        _say(f"  {number_of}. {guess['guess']}")
        _say(f"     because   : {guess['because']}")
        _say(f"     settled by: {guess['settled_by']}")
    return 0


# Intention: WHAT TOUCHED IT, AND WHAT LED TO ITS LAST FAILURE. The action lane
# records what each step consumed and produced so a failure can be traced back
# to where it started (warp2/record/slice.py) — and until 2026-09-18 nothing a
# person could run ever asked it. Read from the live lane, not from this
# command's own journal, which only holds the `why` itself.
def _say_its_story(state: Path, subject: str) -> None:
    from warp2.record import slice as slice_mod
    from warp2.record.journal import Journal
    candidates = []
    for name in ("continuous.jsonl", "run.jsonl"):
        p = Path(state) / "journals" / name
        if p.is_file():
            try:
                candidates.append((p.stat().st_mtime, p))
            except OSError:
                pass
    candidates.sort(reverse=True)
    live = candidates[0][1] if candidates else (Path(state) / "journals" / "continuous.jsonl")
    lane = list(Journal(live).entries()) if live.is_file() else []
    touched = slice_mod.history(lane, subject)
    for entry in touched[-5:]:
        _say(f"  touched     : {str(entry.get('ts', ''))[:19]} {entry.get('verb')} -> {entry.get('outcome')}")
    failed = slice_mod.why(lane, lambda e: e.get("target") == subject
                           and e.get("outcome") in ("error", "cancelled", "refused"))
    for entry in failed[-6:]:
        _say(f"  led to fail : {entry.get('verb')} ({entry.get('outcome')}) "
             f"{' '.join(str(entry.get('error') or '').split())[:90]}")


# Intention: WHAT THIS THING HAS BEEN COMPLAINED ABOUT, from the record rather
# than from a counter somebody keeps.
#
# Found by writing the same complaint three times and being told there was one:
# the store supersedes an identical fact instead of adding a row, which is
# right for what is TRUE and wrong for how often something HAPPENED. So a
# failure is counted as a sinking — every time the state became `sunk` — and
# the note in force at that moment is what the sinking is called. A thing that
# sank three times for one reason therefore reads as one reason, three times,
# which is exactly the pattern the probe is looking for.
def _complaints(store, subject: str) -> list:
    said, note, sunk = [], "", False
    for fact in store.history(subject):
        if fact.get("attr") == "outcome_note" and fact.get("value"):
            note = str(fact["value"])
            # A fresh note with no state written after it is still a complaint.
            if sunk and said:
                said[-1]["why"] = note
        elif fact.get("attr") == "state":
            state = str(fact.get("value") or "")
            if state == "sunk":
                said.append({"why": note or "it sank"})
                sunk = True
            else:
                sunk = False
    # Intention: a thing that was never a work unit has no states at all, and
    # its notes are the only trace it left. Counting them is better than
    # reporting nothing about a thing somebody wrote a complaint on.
    if not said and note:
        said = [{"why": note}]
    return said


# Intention: the name the store knows a file by is its path from the root, so
# `why warp2/run.py` and `why ./warp2/run.py` ask about the same thing.
def _relative(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def legacy(root: Path, state: Path, words=()) -> int:
    """Legacy ledger index inspection and seek lookup.

        legacy find <sha256>   seek a specific record by hash in O(1)
        legacy sync            sync and report offset cache stats
    """
    from warp2.vault.legacy_ledger import LedgerOffsetIndex
    ledger_path = state / "archive" / "dehydrated_ledger.jsonl"
    index = LedgerOffsetIndex(ledger_path)
    if words and words[0] == "find" and len(words) >= 2:
        rec = index.record_for(words[1])
        if not rec:
            _say(f"hash {words[1]} not found in legacy ledger.")
            return 1
        _say(f"found: {rec.get('sha256')} (bytes: {len(str(rec))})")
        return 0
    res = index.sync()
    _say(f"legacy index: state={res['state']}, indexed_bytes={res['indexed_bytes']}, added={res['added']}")
    return 0


def causal(root: Path, state: Path, words=()) -> int:
    """Causal discovery and do-calculus evaluation over regimes.

        causal discover <json_data_path>   run CGES discovery + j-stability veto
    """
    import json as _json
    from warp2.causal import build_quarantined_payload, cges_discovery, j_stability_veto
    if not words or words[0] != "discover" or len(words) < 2:
        _say("usage: causal discover <json_data_path>")
        return 2
    try:
        data = _json.loads(Path(words[1]).read_text(encoding="utf-8"))
    except Exception as e:
        _say(f"cannot read causal data: {e}")
        return 2
    vars_list = list(next(iter(data.values())).keys()) if data else []
    disc = cges_discovery(data, vars_list)
    vetoed = j_stability_veto(disc, data)
    payload = build_quarantined_payload(vetoed)
    _say(f"discovered {len(payload['edges'])} edges across {len(payload['cover'])} regimes (vetoed {len(payload['vetoed'])})")
    for e in payload['edges']:
        _say(f"  {e['from']} -> {e['to']} (obstruction: {e['obstruction']:.2f})")
    return 0


def wheel(root: Path, state: Path, words=()) -> int:
    """Model wheel baseline, benchmarking, and cold lifecycle management.

        wheel status                  report active baseline and diversity log
        wheel eval <id> <score> [held-out-score]  evaluate candidate with promotion gate
        wheel baseline <id> <score>   record a model's baseline score
        wheel cold <id> <folder>      move a model's folder into cold storage
        wheel warm <id> <folder>      copy a cold model back out, to test it

    Intention: COLD AND WARM ARE RUN BY A PERSON, NEVER BY THE LOOP. They move
    model folders, and on this machine models live on local disk behind
    junctions because OneDrive corrupts new model folders. Wired here on
    2026-09-18 so the wheel's own lifecycle can actually be used.
    """
    from warp2.models.wheel import ModelWheel
    mw = ModelWheel(state)
    if words and words[0] == "eval" and len(words) >= 3:
        held_out = float(words[3]) if len(words) >= 4 else None
        res = mw.promote_candidate(words[1], float(words[2]), held_out)
        held_text = "missing" if held_out is None else f"{held_out:.1f}"
        _say(f"candidate {res['candidate_id']}: benchmark {res['benchmark_score']:.1f}, held-out {held_text} vs baseline {res['min_passing_score']} -> {res['decision']}")
        return 0
    if words and words[0] == "baseline" and len(words) >= 3:
        mw.update_baseline(words[1], float(words[2]), {"set_by": "a person"})
        _say(f"baseline for {words[1]} is now {float(words[2]):.1f}")
        return 0
    if words and words[0] in ("cold", "warm") and len(words) >= 3:
        res = (mw.dehydrate_to_cold(words[1], words[2]) if words[0] == "cold"
               else mw.rehydrate_from_cold(words[1], words[2]))
        _say(f"{words[1]}: {res['status']}")
        return 0 if res["status"] in ("dehydrated", "rehydrated") else 1
    base = mw.get_baseline()
    _say(f"baseline min score: {base.get('min_passing_score', 750)}, models tracked: {len(base.get('models', {}))}")
    for m, d in base.get("models", {}).items():
        _say(f"  {m:20s} score {d.get('score', 0):.1f} (updated {str(d.get('updated_at', ''))[:19]})")
    return 0


def train(root: Path, state: Path, words=()) -> int:
    """Gated training runner respecting the harvest gate, evaluation, and fine-tuning.

        train eval [model|all]        run benchmark scorecard evaluating gate pass rate
        train dataset                 extract supervised training dataset from proven codebase
        train finetune [model] [skill] execute LoRA fine-tuning run on dataset
        train plan <skill>            inspect training execution plan and harvest gate
        train run <skill> [--force]   execute training pass if harvest gate passes
        train create <name> <base>    create and register a new candidate model in fleet
        train practice                generate practice projects and prepare skill datasets
        train status                  report checkpoints, harvest readiness, and candidates
    """
    from warp2.train import (
        BenchmarkEvaluator,
        GroundTruthSynthesizer,
        TrainingRunner,
        cookbook_skill_spec,
        generate_project_from_failure,
        net_token_skill_spec,
        register_candidate_model,
    )
    if words and words[0] == "eval":
        built = build(root, state, run_id="eval")
        evaluator = BenchmarkEvaluator(fleet=built.fleet, gate=built.gate, state_dir=state)
        # Intention: `train eval all` puts every model through the same jobs
        # (evaluate_fleet, wired 2026-09-18), one line each.
        if len(words) > 1 and words[1] in ("all", "fleet"):
            every = evaluator.evaluate_fleet()
            if every.get("error"):
                _say(every["error"])
                return 1
            for name, card in every["scorecards"].items():
                _say(f"  {name:32s} pass rate {card.get('pass_rate', 0.0):.1%} "
                     f"({card.get('passed_tasks', 0)}/{card.get('total_tasks', 0)})")
            return 0
        target_model = words[1] if len(words) > 1 else (built.fleet.names()[0] if built.fleet and built.fleet.names() else "qwen3-1.7b")
        scorecard = evaluator.evaluate_model(target_model)
        _say(f"benchmark evaluation for '{scorecard['model']}':")
        _say(f"  pass rate         : {scorecard.get('pass_rate', 0.0):.1%} ({scorecard.get('passed_tasks', 0)}/{scorecard.get('total_tasks', 0)} passed)")
        _say(f"  syntax valid rate : {scorecard.get('syntax_valid_rate', 0.0):.1%}")
        _say(f"  avg duration      : {scorecard.get('avg_seconds_per_task', 0.0)}s/task")
        for res in scorecard.get("results", []):
            _say(f"  [{res['kind']}] {res['task_id']} -> gate_passed={res['gate_passed']} ({res['seconds']}s)")
            if res.get("issues"):
                for iss in res["issues"][:2]:
                    _say(f"      - {iss}")
        return 0 if scorecard.get("pass_rate", 0) > 0 else 1

    if words and words[0] == "dataset":
        built = build(root, state, run_id="dataset")
        synth = GroundTruthSynthesizer(root, state_dir=state, store=built.store)
        res = synth.build_datasets()
        _say("dataset from current hash-bound prompt/proof pairs:")
        _say(f"  total examples : {res['total_extracted']}")
        _say(f"  output dir     : {res['output_dir']}")
        _say(f"  train samples  : {res['manifest']['train_count']}")
        _say(f"  test samples   : {res['manifest']['test_count']}")
        return 0

    if words and words[0] == "finetune":
        model_name = words[1] if len(words) > 1 else "qwen3-1.7b"
        skill = words[2] if len(words) > 2 else "gate_compliance"
        built = build(root, state, run_id="train")
        runner = TrainingRunner(state, store=built.store)
        res = runner.run_training(skill, base_model=model_name, dataset_dir=state / "datasets" / skill)
        _say(f"fine-tuning status: {res['status']}")
        if res.get("reason"):
            _say(f"  {res['reason']}")
        if res.get("metrics"):
            m = res["metrics"]
            _say(f"  model           : {m['model_name']}")
            _say(f"  epochs          : {m['epochs']}")
            _say(f"  final train loss: {m['final_train_loss']}")
            _say(f"  final eval loss : {m['final_eval_loss']}")
            _say(f"  checkpoint path : {res.get('checkpoint', {}).get('path', '')}")
        return 0 if res["status"] == "completed" else 1

    if words and words[0] == "create" and len(words) >= 3:
        entry = register_candidate_model(root, words[1], words[2])
        _say(f"created model candidate '{entry['name']}' based on '{entry['base_model']}':")
        _say(f"  path: {entry['path']}")
        _say(f"  role: {entry['role']}")
        return 0

    if words and words[0] == "practice":
        spec1 = net_token_skill_spec()
        spec2 = cookbook_skill_spec()
        proj = generate_project_from_failure("cycle_detection", "maximum recursion depth exceeded")
        _say(f"prepared skill datasets and practice project:")
        _say(f"  skill: {spec1['skill_name']} - {spec1['description']}")
        _say(f"  skill: {spec2['skill_name']} - {spec2['description']}")
        _say(f"  practice: {proj['name']} -> {proj['objective']}")
        return 0

    if words and words[0] == "status":
        ckpts_dir = state / "checkpoints"
        n_ckpts = len(list(ckpts_dir.glob("*/*"))) if ckpts_dir.is_dir() else 0
        built = build(root, state, run_id="train-status")
        runner = TrainingRunner(state, store=built.store)
        gate = runner.check_gate()
        _say(f"training engine status:")
        _say(f"  harvest readiness: {gate['says']}")
        _say(f"  checkpoint entries (not proof of trained weights): {n_ckpts}")
        _say(f"  training readiness: {runner.plan_training('gate_compliance')['execution_blocker'] or 'ready'}")
        _say(f"  negative loss ceiling: 4.0")
        return 0

    built = build(root, state, run_id="train")
    runner = TrainingRunner(state, store=built.store)

    if words and words[0] == "run" and len(words) >= 2:
        force = "--force" in words
        res = runner.run_training(words[1], force_unverified=force)
        _say(f"training status: {res['status']}")
        if res.get("reason"):
            _say(f"  {res['reason']}")
        if res.get("checkpoint_path"):
            _say(f"  checkpoint: {res['checkpoint_path']}")
        return 0 if res["status"] == "completed" else 1

    skill = words[1] if (words and len(words) >= 2 and words[0] == "plan") else (words[0] if words else "net_tokens")
    plan = runner.plan_training(skill)
    _say(f"training plan for '{plan['skill_name']}':")
    _say(f"  gate passed: {plan['gate_passed']}")
    _say(f"  verdict    : {plan['gate_verdict']}")
    _say(f"  execution  : {plan['execution_blocker']}")
    return 0 if plan["gate_passed"] else 1


def ask(root: Path, state: Path, words=()) -> int:
    """The user action centre — ask for things, and see what became of them.

        ask                      open the window
        ask check                say whether it can open, without opening it
        ask list                 what has been asked for, and what became of it
        ask image <what>         ask for a picture, from here
        ask project <name>       start one, from here
        ask comment <thing> <what to change>

    Intention: Andrew, 2026-09-07 — "the user action centre, where I can ask for
    an image to be made or a project to be started or comment on one and have
    changes made." The old cockpit stays exactly as it is and keeps showing what
    the machine is DOING; this is the other half, and the only place a person
    tells it what to do. The typed forms are here as well as the window because
    a front door that only exists behind a screen cannot be used over a
    connection, cannot be scripted, and cannot be tested.
    """
    from warp2.ask.inbox import COMMENT, IMAGE, PROJECT, Inbox
    from warp2.ask.window import open_the_action_centre

    box = Inbox(state)
    if words and words[0] == "list":
        rows = box.recent()
        if not rows:
            _say("nothing asked for yet.")
            return 0
        for row in rows:
            answer = row.get("answer") or {}
            _say(f"  [{answer.get('how') or 'waiting'}] {row['kind']}: "
                 f"{row.get('said') or row.get('name') or ''}")
        return 0
    if words and words[0] in (IMAGE, PROJECT, COMMENT) and len(words) >= 2:
        kind = words[0]
        if kind == COMMENT and len(words) >= 3:
            made = box.put(kind, said=" ".join(words[2:]), about=words[1])
        else:
            made = box.put(kind, said=" ".join(words[1:]))
        _say(f"kept it — the warp picks it up on its next pass ({made['id']})")
        return 0
    if words and words[0] == "check":
        # Intention: ONE COMMAND THAT SAYS WHY. "No window appeared" is the
        # least useful bug report there is, and the launcher opens the window
        # with `start`, whose console dies with the process — so the reason had
        # nowhere to go. This walks the same three steps the window walks and
        # reports each one, in a console that stays.
        try:
            made = open_the_action_centre(state, root=_no_screen(), root_dir=root)
        except Exception as exc:
            _say(f"the window could not be built: {type(exc).__name__}: {exc}")
            import traceback
            traceback.print_exc()
            return 1
        if made is None:
            _say("no screen here (tkinter not found)")
            return 1
        _say("the window builds.")
        trouble = made.wake(root, state)
        if trouble:
            _say(f"but it cannot reach what it knows: {trouble}")
            return 1
        knows = made.talk.knowing.overview() if made.talk else {}
        _say(f"it can reach the store: {len(knows.get('projects') or ())} project(s), "
             f"{knows.get('open_work', 0)} open unit(s) of work")
        _say("a model is running and it can use it."
             if made.talk and made.talk.ask else
             "no model answered, so it will talk from the store alone.")
        return 0
    if open_the_action_centre(state, root_dir=root) is None:
        _say("no screen here (tkinter not found). "
             "try: ask image <what>, ask project <name>, ask list")
        return 1
    import tkinter as tk
    tk.mainloop()
    return 0


# Intention: a window built and never shown, so `ask check` proves the thing can
# be built rather than proving that a test is running. The same lesson as the
# cockpit's PYTEST_CURRENT_TEST branch, which is why this asks the machine.
def _no_screen():
    try:
        import tkinter as tk
    except ImportError:
        return None
    try:
        made = tk.Tk()
    except Exception:
        return None
    made.withdraw()
    return made


def one_window(root: Path, state: Path, words=()) -> int:
    """Open the one window (warp2/app), or answer `check`.

    Intention (Andrew, 2026-09-24): "remake the gui parts into one window and
    upgrade to the best looking set up". `check` says whether its parts are
    installed without opening it, so the launcher can pick the old windows
    when they are not.
    """
    try:
        import PySide6, qfluentwidgets, pyqtgraph  # noqa: F401
    except Exception as missing:
        _say(f"The one window cannot open yet: {missing}. Run setup.ps1 (it installs what the window needs).")
        return 1
    if words and words[0] == "check":
        _say("The one window can open.")
        return 0
    from warp2.app.main import launch
    return launch(str(root), str(state))


def cockpit(root: Path, state: Path, words=()) -> int:
    """Launch the standalone Desktop GUI Cockpit window, or answer `check`.

    Intention: DEFECT 40 — A PRODUCTION BRANCH THAT EXISTED TO MAKE A TEST
    GREEN. It read PYTEST_CURRENT_TEST and answered "available" without looking
    at anything, so the one command in the suite that covers this never touched
    the code it was covering: the GUI could have been broken for weeks and the
    test would have passed. `check` stays, because asking whether the cockpit
    can open without opening it is a real question a person asks. Knowing
    whether it can is now an answer about the machine rather than about who is
    calling.
    """
    from warp2.ui import launch_cockpit as _available
    if words and words[0] == "check":
        _say("GUI Cockpit available." if _available is not None
             else "GUI is not available (tkinter not found or headless environment).")
        return 0
    from warp2.ui import launch_cockpit
    if launch_cockpit is None:
        _say("GUI is not available (tkinter not found or headless environment).")
        return 1
    launch_cockpit(root, state)
    return 0


def raptor_map(root: Path, state: Path, words=()) -> int:
    """Launch the standalone RAPTOR Flowchart Environment window, or answer `check` or `web`."""
    if words and words[0] == "check":
        try:
            import tkinter
            _say("RAPTOR Flowchart Environment available.")
            return 0
        except Exception:
            _say("GUI is not available (tkinter not found or headless environment).")
            return 1
    if words and words[0] in ("web", "html", "browser"):
        import webbrowser
        html_file = root / "projects" / "warp_overview_maps" / "raptor_interactive_map.html"
        if html_file.is_file():
            webbrowser.open(html_file.resolve().as_uri())
            _say(f"Opened RAPTOR Interactive Map in browser: {html_file.resolve()}")
            return 0
        _say(f"Interactive map file not found: {html_file}")
        return 1
    try:
        import tkinter as tk
        from projects.warp_overview_maps.raptor_workspace import RAPTORWorkspace
        root_win = tk.Tk()
        root_win.title("RAPTOR - [WARP3 Algorithmic Flowchart Environment]")
        root_win.geometry("1100x750")
        workspace = RAPTORWorkspace(root_win, root_dir=root, state_dir=state)
        workspace.pack(fill=tk.BOTH, expand=True)
        root_win.mainloop()
        return 0
    except Exception as exc:
        _say(f"Could not launch RAPTOR workspace: {exc}")
        return 1


def karma(root: Path, state: Path, words=()) -> int:
    """Inspect the Karma Web: universal connection and mutual pull equilibrium.

    Intention: displays active tension threads, net strain across the graph,
    equilibrium ratio, and allows appealing a negative stamp via `karma appeal`.
    """
    from warp2.store.store import Store, store_home
    from warp2.store.karma import KarmaWeb

    sh = store_home(state)
    store = Store(sh) if sh.is_dir() else None
    kw = KarmaWeb(store=store)

    args = [w for w in words]
    if len(args) >= 2 and args[0] == "appeal":
        target = args[1]
        stamper = args[2] if len(args) >= 3 else ""
        verdict = kw.mistakes.appeal(
            target, passed=True, by="run:karma_appeal", stamper=stamper
        )
        stamper_id = verdict.get("stamper", "") or "gate:unspecified"
        bad_count = kw.mistakes.bad_stamps(stamper_id)
        _say(
            f"Appealed {target}: overturned={verdict.get('overturned')} "
            f"problem={verdict.get('problem_node') or '-'} "
            f"stamper_bad_stamps={bad_count}"
        )
        return 0

    strain = kw.net_strain()
    ratio = kw.equilibrium_ratio()
    active = kw.active_tensions()
    balanced = kw.balanced_tensions()

    from warp2.train.outputs import Outputs
    near = Outputs.for_state(state).near_misses()

    _say("Karma Web (Universal Connection & Mutual Pull):")
    _say(f"  net strain       : {strain:.2f}")
    _say(f"  equilibrium ratio: {ratio:.1%} balanced")
    _say(f"  active threads   : {len(active)} strained")
    _say(f"  balanced threads : {len(balanced)} settled")
    _say(f"  boundary near-misses: {len(near)}")

    if active:
        _say("\nActive tensions pulling on the system:")
        for t in active[:10]:
            _say(f"  [{t.tension:.2f}] {t.source} (refused {t.total}x, this reason {t.repeats}x)")
            _say(f"         counter-force: {(t.counter_force.splitlines() or [''])[0][:80]}")
            _say(f"         appeal-check : {t.appeal_check[:80]}")
    else:
        _say("\nThe web is in complete equilibrium. No threads under strain.")
    return 0


def decisions(root: Path, state: Path, words=()) -> int:
    """Every decision model: how often it was right, against the rule it shadows.

        decisions            one line per decision point
        decisions <point>    that point, with its reliability table

    Intention: a model that decides things for the machine has to be readable
    by a person — how many decisions, its score against the rule's (lower is
    better), whether it has graduated, and what its probabilities have meant.
    """
    from warp2.decide import Decisions
    from warp2.decide.gate_features import CHOICES, POINT
    known = Decisions(state)
    names = [w for w in words] or known.known() or [POINT]
    for name in names:
        choices = CHOICES if name == POINT else None
        if choices is None:
            _say(f"{name}: its choices are only known to the part that asks it")
            continue
        said = known.get(name, choices).says()
        _say(f"{name}: {said.get('decisions', 0)} decisions, model {said.get('model_brier', '-')} "
             f"vs rule {said.get('rule_brier', '-')} (lower is better), "
             f"{'GRADUATED - in use' if said.get('graduated') else 'shadowing'}")
        if words:
            for row in said["calibration"][choices[0]]:
                if row["said"]:
                    _say(f"  said {row['band']}: {row['said']:4d} times, came true {row['came_true']:.0%}")
    return 0


def carry(root: Path, state: Path, words=()) -> int:
    """Bring across from the old WARP what is worth carrying — by hand.

        carry outcomes <graph.json> [offset]   what WARP built, proved or failed at
        carry intentions <old-tree>            Andrew's user-intention header lines

    Intention: `store/carry.py` was written as "the one-time carry, run by
    hand", and no command could run it (found 2026-09-18). Both are safe to
    run again: the same fact stated twice is one fact. The outcomes carry
    reads a large file in bites and says where it got to, so an interrupted
    carry resumes from its offset instead of starting over.
    """
    from warp2.store.carry import carry_header_intentions, carry_outcomes
    from warp2.store.store import Store, store_home
    if len(words) < 2 or words[0] not in ("outcomes", "intentions"):
        _say("usage: carry outcomes <graph.json> [offset] | carry intentions <old-tree>")
        return 2
    where = Path(words[1])
    if not where.exists():
        _say(f"{where} is not there")
        return 1
    store = Store(store_home(state), run="carry")
    if words[0] == "intentions":
        got = carry_header_intentions(store, where)
        _say(f"{got['files']} files read, {got['with_intention']} with an intention, "
             f"{got['stated']} stated, {got['already_stated']} already known")
        return 0
    offset = int(words[2]) if len(words) > 2 and words[2].isdigit() else 0
    while True:
        got = carry_outcomes(store, where, offset=offset)
        _say(f"  scanned {got['scanned']}, carried {got['carried']}, stated {got['stated']} "
             f"— at byte {got['offset']}")
        if got["done"] or got["offset"] <= offset:
            break
        offset = got["offset"]
    _say("done" if got["done"] else f"stopped at byte {got['offset']}; run again with that offset")
    return 0 if got["done"] else 1


def proven(root: Path, state: Path, words=()) -> int:
    """Grant a research subject as generally proven — Andrew's call, by hand.

        proven <subject> [why]

    Intention: `ResearchGovernor.grant_proven` was declared "a reviewed human
    verb, like restore and remove", and no command reached it, so no person
    could make the decision it exists for (found 2026-09-18). Granting closes
    the open needs about the subject and turns research to what is near it.
    """
    if not words:
        _say("say which subject: proven <subject> [why]")
        return 2
    from warp2.research.governor import ResearchGovernor
    from warp2.store.store import Store, store_home
    home = store_home(state)
    if not home.is_dir():
        _say("no store yet — there is nothing to grant")
        return 1
    got = ResearchGovernor(Store(home, run="proven")).grant_proven(
        words[0], " ".join(words[1:]))
    _say(f"{got['subject']}: {got['status']}"
         + (f", {got['closed_needs']} open needs closed" if "closed_needs" in got else ""))
    return 0 if got["status"] == "generally_proven" else 1


def helped(root: Path, state: Path, words=()) -> int:
    """Whether each tag helped the work it was used for.

        helped            every tag with a record, most helpful first
        helped <kind>     only that kind of work (build, test, ...)

    Intention: Andrew, 2026-09-18 — a record of how much, or whether,
    something in the tag system helped when it was used. Lift is how much
    better that kind of work went with the tag than it goes on the whole,
    pulled toward 0 while there is little use behind it.
    """
    from warp2.store.helped import Helped
    from warp2.store.store import Store, store_home
    home = store_home(state)
    if not home.is_dir():
        _say("no store yet — nothing has been used, so nothing has helped")
        return 1
    rows = Helped(Store(home, run="helped")).report(words[0] if words else "")
    if not rows:
        _say("no tag has a record yet — it starts filling as work is settled")
        return 1
    for row in rows[:40]:
        _say(f"  {row['thing'][:40]:40s} {row['kind']:10s} lift {row['lift']:+5d} "
             f"(went well {row['outcome'] / 10:.0f}% of {row['uses']} uses)")
    if len(rows) > 40:
        _say(f"  ... and {len(rows) - 40} more")
    return 0


def assist(root: Path, state: Path, words=()) -> int:
    """Connect higher-tier model/assistant to waiting or escalated work.

    Intention: allows an outside reasoning model (like Antigravity) to inspect
    jobs waiting in the external mailbox or review difficult/sunk tasks that
    smaller local models failed to close.
    """
    import time
    from warp2.models.exchange import Exchange
    from warp2.store.store import Store, store_home

    exchange = Exchange(state, "antigravity")
    poll_result = exchange.jobs()
    waiting_jobs = poll_result.get("jobs", [])

    _say("Antigravity Bridge (Higher Model Interface):")
    if waiting_jobs:
        _say(f"  {len(waiting_jobs)} job(s) waiting in the external mailbox:")
        for j in waiting_jobs:
            _say(f"\n  --- Job ID: {j['id']} (expires in {int(j['expires'] - time.time())}s) ---")
            _say(f"  Digest: {j['digest']}")
            _say("  Prompt preview:")
            for line in j['prompt'].splitlines()[:15]:
                _say(f"    {line}")
        return 0

    _say("  No jobs waiting in the external mailbox.")

    sh = store_home(state)
    if not sh.is_dir():
        return 0

    store = Store(sh)
    open_facts = store.current(relation="has", attr="state")
    sunk = [f for f in open_facts if f.get("value") == "sunk"]

    _say(f"\n  Reviewing escalated/sunk tasks ({len(sunk)} total):")
    for s in sunk[:8]:
        subj = s.get("subject", "")
        why_facts = store.current(subject=subj, relation="has", attr="why")
        why_text = why_facts[-1].get("value") if why_facts else "no reason recorded"
        _say(f"  - {subj}")
        _say(f"      reason: {why_text}")

    _say("\n  To submit an answer to an external job:")
    _say("    python -m warp2.external submit --participant antigravity --json '{\"job\": \"<id>\", \"digest\": \"<hash>\", \"answer\": \"...\"}'")
    return 0


def game(root: Path, state: Path, words=()) -> int:
    """The coded games: what has been found, coded, and learned.

        game                 every coded game, whether it can be played, and how the player is doing
        game play [game]     one turn of learning (the one with most to learn, or the one named)
        game find <name>     look the game up online and put it in the work to be coded

    Intention: Andrew, 2026-09-18 — "make it actually able to code games";
    "the game maker program should code up games it finds a copy of or a
    description of and the player should learn to play them." A copy of a
    game can also be dropped into projects/game_builder/found/. (The old
    template arena this replaced is in archive/2026-09-18_template_games/.)
    """
    import sys as _sys
    _sys.path.insert(0, str(root))
    sub = words[0].lower() if words else "list"
    if sub == "find" and len(words) >= 2:
        from projects.game_builder.cards import CardShelf, card_from_search
        from projects.game_builder.commission import Commission
        card = card_from_search(CardShelf(state), " ".join(words[1:]))
        if card is None:
            _say(f"found no description of {' '.join(words[1:])!r}")
            return 1
        machine = build(root, state, run_id="game")
        try:
            made = Commission(machine.projects).ensure(card)
        finally:
            machine.close()
        _say(f"{card.name}: {card.description[:160]}")
        _say(f"  to be coded at {made['artifact']}" + ("" if made["made"] else " (already in the work)"))
        return 0
    if sub in ("play", "run"):
        from projects.game_player.coded_arena import turn
        said = turn(root, state, 10.0, words[1] if len(words) > 1 else "")
        if said.get("status") != "played":
            _say(said.get("status", "nothing played"))
            return 1
        _say(f"{said['game']}: won {said['won']} of {said['episodes']} this turn")
        _say(f"  {said['learned']}")
        for line in str(said.get("last_frame", "")).splitlines():
            _say(f"  {line}")
        return 0
    from projects.game_builder.library import Library
    from projects.game_player.learner import Learner
    shelf = Library(root).shelf()
    if not shelf:
        _say("no game has been coded yet — they are in the work as projects/game_builder/games/*.py")
        return 1
    for name, row in shelf.items():
        if row["problems"]:
            _say(f"  {name:20s} cannot be played: {'; '.join(row['problems'][:2])}")
        else:
            said = Learner(state / "games", name).says()
            _say(f"  {name:20s} {said['episodes']} games, {round(100 * said['win_rate'])}% won lately, "
                 f"{said['resources'].get('seconds_per_step', 0):.5f} s a move")
    return 0


def seed(root: Path, state: Path, words=()) -> int:
    """Pack, verify, bloom, recommend, or spawn the Warp Seed (`muse-70` & `muse-85`).

    Intention: hardware check first (CPU, GPU, RAM, disk, OS), fit to tier
    (`nexus`, `light` phone warp, or `relay_failsafe`), give device
    recommendations, spawn a Nexus/Golem instance, export the ~67 MB Light Eye
    slice, or pack/verify a thin `warp_seed.zip`.
    """
    from warp2.seed import bloom

    args = [w for w in words]
    if args and args[0] == "pack":
        out_zip = Path(args[1]) if len(args) >= 2 else (state / "seed" / "warp_seed.zip")
        res = bloom.pack_thin_seed(root, out_zip)
        _say(f"Packed thin seed: {res['zip_path']} ({res['file_count']} files, {res['size_bytes']} bytes)")
        return 0
    if args and args[0] == "bloom" and len(args) >= 2:
        seed_zip = Path(args[1])
        target = Path(args[2]) if len(args) >= 3 else root
        relay = Path(args[3]) if len(args) >= 4 else None
        res = bloom.verify_and_bloom(seed_zip, target, state_dir=state, relay_dir=relay)
        _say(
            f"Seed bloom: bloomed={res['bloomed']} quarantined={res['quarantined']} "
            f"tier={res.get('tier', '-')} spawned={len((res.get('spawned') or {}).get('spawned_instances') or ())}"
        )
        return 0 if res.get("bloomed") else 1
    if args and args[0] == "slice":
        src_pt = Path(args[1]) if len(args) >= 2 else (state / "models" / "eye" / "eye.pt")
        out_pt = Path(args[2]) if len(args) >= 3 else (state / "seed" / "light_eye.pt")
        res = bloom.export_light_eye_slice(src_pt, out_pt)
        _say(f"Light Eye slice: exported={res.get('exported')} path={res.get('path', '-')} size={res.get('size_bytes', 0)}")
        return 0 if res.get("exported") else 1

    prof = bloom.probe_hardware(root)
    plan = bloom.fit_hardware(prof)
    rec = bloom.recommend_for_device(prof, plan)
    receipt = bloom.record_bloom(state, prof, plan)
    spawned = bloom.spawn_instance(root, state, prof, plan)
    _say(
        f"Hardware bloom [{prof['machine_id']}]: tier={plan['tier']} "
        f"role={rec['recommended_role']} model_tier={rec['recommended_model_tier']} "
        f"eye_mode={plan['eye_mode']} ram={prof['ram_total_mb']}MB "
        f"budget={plan['memory_budget_mb']}MB spawned={len(spawned.get('spawned_instances') or ())} "
        f"temp={receipt.get('temperature')}"
    )
    for note_line in rec.get("notes") or ():
        _say(f"  - {note_line}")
    return 0


def golem(root: Path, state: Path, words=()) -> int:
    """Inspect or drive the Surface Golem (`Seraph Golem`, `muse-84`, `muse-85` & `muse-87`).

    Intention: capability acquisition (`observe -> dehydrate -> repeat`),
    surface self-reformation toward user intention (`golem_wild` vs
    `nexus_contained`), user-rejection negative-stamp propagation, project
    capability acceptance (`accept <project>`), progression self-exam
    (`progress <capability>`), and two-way Nexus/Golem communication (`sync <relay_dir>`).
    """
    from warp2.golem import surface

    sg = surface.SurfaceGolem(state)
    args = [w for w in words]
    if len(args) >= 3 and args[0] == "reform":
        intention = args[1]
        key_val = args[2].split("=", 1)
        changes = {key_val[0]: key_val[1] if len(key_val) > 1 else "true"}
        res = sg.reform(intention, changes)
        _say(f"Golem reform: applied={res.get('applied')} id={res.get('reformation_id', '-')}")
        return 0
    if len(args) >= 2 and args[0] == "reject":
        res = sg.reject_reformation(args[1], reason=" ".join(args[2:]) or "user rejected")
        _say(f"Golem reject: reverted={res.get('reverted')} target={res.get('target', '-')}")
        return 0
    if len(args) >= 5 and args[0] == "observe":
        tags = surface.dehydrate_trace_tags(args[2], args[3], args[4])
        rec = sg.observe_capability(args[1], args[2], args[3], args[4])
        _say(f"Golem observed {rec['name']}: tags={','.join(tags)}")
        return 0
    if len(args) >= 3 and args[0] == "repeat":
        temp = float(args[3]) if len(args) >= 4 else None
        res = sg.repeat_capability(args[1], args[2], temperature=temp)
        prog = sg.check_progression_signal(args[1])
        _say(
            f"Golem repeat {args[1]}: repeated={res.get('repeated')} delta={res.get('delta')} "
            f"slope={res.get('slope')} signal={prog.get('signal')}"
        )
        return 0
    if len(args) >= 2 and args[0] == "accept":
        res = sg.accept_project_capability(args[1], root)
        _say(f"Golem accept project {args[1]}: accepted={res.get('accepted')} capability={res.get('capability', '-')}")
        return 0 if res.get("accepted") else 1
    if len(args) >= 2 and args[0] == "sync":
        res = sg.sync_communications(Path(args[1]))
        _say(
            f"Golem sync [{res['channel']}]: sent={res['sent_events']} "
            f"received_caps={res['received_capabilities']} received_flags={res['received_flags']}"
        )
        return 0

    cur = sg.surface_state()
    flags = sg.pending_nexus_flags()
    _say(
        f"Surface Golem [{cur.get('instance_id')}] regime={cur.get('regime')} "
        f"reformations={len(cur.get('reformations') or ())} pending_nexus_flags={len(flags)}"
    )
    return 0


# Intention: every word the entry surface says goes out through here, flushed
# at once, so a person watching a long command sees each line as it happens.
def _say(line: str) -> None:
    print(line, flush=True)


# Intention: argument reading with no library, because the entry surface must
# not be the thing that fails to start. Unknown words are reported rather than
# ignored — a command that quietly does something other than what was typed is
# worse than one that refuses.
def main(argv=None) -> int:
    words = list(argv if argv is not None else sys.argv[1:])
    command = words[0] if words else "doctor"
    rest = words[1:]
    root = Path(_option(rest, "--root", ".")).resolve()
    state = Path(_option(rest, "--state", str(root / STATE)))
    continuous = "--continuous" in rest or ("--repeat" in rest and _option(rest, "--repeat", "1") == "0")
    passes = 0 if continuous else int(_option(rest, "--passes", "1") or 1)
    plain = _plain(rest)

    if command in ("go", "run"):
        return go(root, state, passes=passes)
    if command == "sweep":
        return sweep(root, state, dry="--dry" in rest)
    if command == "assemble_webs":
        return assemble_webs(root, state)
    if command == "eat_old_webs":
        return eat_old_webs(root, state)
    if command == "eat_kg_into_tags":
        return eat_kg_into_tags(root, state)
    if command == "tag_types":
        return tag_types(root, state)
    if command == "web":
        from warp2.work.web_lane import run as run_web
        return run_web(root, state)
    if command in ("stop", "halt"):
        return stop(state, " ".join(plain))
    if command in ("clear", "resume", "unstop"):
        return clear(state)
    if command in ("reload", "refresh"):
        return reload_runner(state)
    if command == "doctor":
        return doctor(root, state)
    if command == "gate":
        return gate(root, state, plain)
    if command == "models":
        return models(root, state, plain, take="--yes" in rest)
    if command == "merge":
        return merge(root, state, plain, take="--yes" in rest)
    if command == "inherit":
        return inherit(root, state, plain, take="--yes" in rest)
    if command == "terms":
        return terms(root, state)
    if command == "window":
        return window(root, state)
    if command == "reset":
        return reset(root, state, plain, take="--yes" in rest)
    if command == "keep":
        return keep(root, state, plain, take="--apply" in rest)
    if command == "needs":
        return needs(root, state, plain)
    if command == "question":
        return question(root, state, plain)
    if command == "projects":
        return projects(root, state, plain, take="--yes" in rest)
    if command == "do":
        if not plain:
            _say("do what? give it the path of a signed envelope.")
            return 2
        return do(root, state, plain[0])
    if command == "agree":
        return agree(root, state, plain)
    if command == "harvest":
        return harvest(root, state)
    if command == "did":
        return did(root, state, plain)
    if command == "vault":
        return vault(root, state, plain, take="--yes" in rest)
    if command == "ask":
        return ask(root, state, plain)
    if command == "machine":
        return machine(root, state, plain, free_mb=_option(rest, "--free-mb", ""),
                       allow_cpu="--allow-cpu" in rest)
    if command == "who":
        return who(root, state, plain)
    if command == "recipes":
        return recipes(root, state)
    if command in ("procedural", "proc", "procedures"):
        return procedural(root, state, plain)
    if command == "learned":
        return learned(root, state, plain[0] if plain else "")
    if command in ("skills", "bible"):
        return skills(root, state, plain)
    if command == "why":
        if not plain:
            _say("why what? give it a file, or the name of a thing.")
            return 2
        return why(root, state, plain[0])
    if command == "look":
        if not plain:
            _say("look what? give it the name of a thing.")
            return 2
        return look(root, state, plain[0], when=_option(rest, "--when", ""))
    if command == "legacy":
        return legacy(root, state, plain)
    if command == "causal":
        return causal(root, state, plain)
    if command == "wheel":
        return wheel(root, state, plain)
    if command == "train":
        return train(root, state, plain)
    if command in ("app", "one_window"):
        return one_window(root, state, plain)
    if command in ("cockpit", "ui", "gui", "observer"):
        return cockpit(root, state, plain)
    if command in ("map", "raptor", "flowchart"):
        return raptor_map(root, state, plain)
    if command == "karma":
        return karma(root, state, plain)
    if command in ("seed", "bloom"):
        return seed(root, state, plain)
    if command in ("golem", "seraph"):
        return golem(root, state, plain)
    if command in ("decisions", "decide"):
        return decisions(root, state, plain)
    if command == "carry":
        return carry(root, state, plain)
    if command in ("proven", "grant-proven"):
        return proven(root, state, plain)
    if command in ("helped", "help-record"):
        return helped(root, state, plain)
    if command in ("assist", "bridge"):
        return assist(root, state, plain)
    if command in ("slop", "slop-detector", "audit"):
        from warp2.gate.slop_detector import run_slop_check
        return run_slop_check(root, plain or None)
    if command in ("game", "arena", "play"):
        return game(root, state, plain)
    if command in ("analysis", "model-analysis", "competence"):
        return analysis(root, state, plain)
    if command in ("problems", "problem", "taxonomy", "defects"):
        return problems(root, state, plain)
    _say(f"no command called {command!r}. try: "
         f"go, stop, clear, doctor, window, keep, gate, models, projects, "
         f"needs, question, terms, look, why, recipes, learned, "
         f"machine, who, do, did, ask, vault, harvest, agree, merge, inherit, legacy, causal, wheel, train, skills, procedural, cockpit, karma, seed, golem, decisions, helped, proven, carry, assist, slop, game, analysis, problems")
    return 2


# Intention: THE WORDS THAT ARE NOT OPTIONS, INCLUDING NOT AN OPTION'S VALUE.
# Found by running `projects area MiniAPEX "Shrink Guard" hold the number at
# one --root /tmp --state /tmp/state`: the paths were swallowed into the
# intention, and the card came out reading "hold the number at one /tmp
# /tmp/state". A person's sentence must not be able to absorb their flags.
# The options that are followed by a value. Everything else beginning with
# `--` is a plain switch and swallows nothing.
#
# Intention: FOUND BY THE RESET, 2026-09-12. `_plain` skipped the word after
# EVERY `--flag`, so in `reset timing --yes --state <dir>` the switch `--yes`
# ate `--state` and the directory arrived as if it were the name of a system to
# reset — "there is no system called '/tmp/...'". It is not only this command:
# any switch followed by an option did it, and `go --continuous --state <dir>`
# has been quietly handing the loop a stray word for as long as both existed.
TAKES_A_VALUE = ("--root", "--state", "--passes", "--repeat")


def _plain(words) -> list:
    """Intention: the command words without their --options (and the values those options take)."""
    out, skip = [], False
    for word in words:
        if skip:
            skip = False
            continue
        if word.startswith("--"):
            skip = word in TAKES_A_VALUE and "=" not in word
            continue
        out.append(word)
    return out


# Intention: `--name value` and `--name=value` both, because a person types
# whichever one they are used to and being told off for it teaches nothing.
def _option(words, name: str, default: str) -> str:
    if name in words:
        index = words.index(name)
        if index + 1 < len(words):
            return words[index + 1]
    for word in words:
        if word.startswith(name + "="):
            return word.split("=", 1)[1]
    return default


if __name__ == "__main__":
    raise SystemExit(main())
