# WARP3/warp2/work/sources.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/sources.py
#  Used by   : the loop, which derives work and offers it to the queue.
#  Uses      : warp2/store/store.py (every gap is a question the store answers),
#              warp2/store/index.py (what defines and calls what),
#              warp2/store/overgraph.py (what is described and what is not),
#              warp2/store/projects.py (artifact_for — the ONE owner of "is
#              there anything here a test could be written against", read here
#              and by the loop's obligations so the two cannot disagree),
#              warp2/work/queue.py (which refuses when it is full),
#              warp2/research/weak_spots.py (boost — a weak spot lifts its research),
#              warp2/work/settled.py (whether a gap that was set down may be
#              raised again yet), warp2/work/governed.py (whether the run may
#              change the target at all), and the receipt lane (which distinguishes an
#              unknown effect from a retryable loop attempt), warp2/work/research_lift.py
#              (research ranked up by its own backlog), warp2/work/prove_next.py
#              (owed — the proofs of accepted builds still to ask for),
#              warp2/improve/route.py (a change to the warp becomes improve work).
#  Description:
#    Where work comes from. Each detector asks the store one measurable
#    question, and every item it raises must say how it will be known to be
#    done. Offering stops the moment the queue says no.
#  User intention (Andrew):
#    "The loop must never sit idle" — but WARP took that as licence to derive
#    30,446 items and finish 185. Never idle and never bounded are different
#    rules, and only the first one was written down. Here sourcing runs until
#    the queue refuses it, which is the same sentence read the other way: the
#    loop is never idle WHILE there is room, and never fills the room it does
#    not have.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store.overgraph import is_term
from warp2.store.projects import artifact_for, artifact_available
from warp2.work import settled
from warp2.work.governed import governed
from warp2.work.queue import Refused

# What a kind of work is worth before anything is known about it. These are
# starting points on a 0..1 scale, not a priority scheme: the moment outcomes
# exist, movement decides the order and these only break ties among the untried.
BASE_RANK = {
    "build": 0.80,       # an area of a project has nothing realising it
    "confirm": 0.70,     # a step was started and never confirmed
    "test": 0.60,        # something is built and nothing checks it
    "connect": 0.55,     # something is built and nothing calls it
    "practice": 0.50,    # train on open curriculum skills to expand capabilities
    "research": 0.45,    # research to fill out the KG and gain functional knowledge
    "describe": 0.30,    # something exists that the tag network cannot find
    # Intention: REFINING WHAT EXISTS COMES BEFORE BUILDING MORE (Andrew,
    # 2026-09-24: "The system is designed to be slow and to refine thousands of
    # times more than it builds. The directions of everything should reflect
    # that."). A file that owes a rule, and a part too big to be proven, start
    # above a new build; a new build starts when there is nothing of these.
    "update": 0.90,      # a file owes a rule it was made before (grandfathered)
    "update_test": 0.88,  # a test owes a rule it was made before
    "split": 0.85,       # a part bigger than any model has proven it can write
}


# Intention: the workspace root, asked of the store once per detector rather
# than once per candidate. `artifact_available` used to read it back out of the
# store on every one of its 5,495 calls in a single derivation.
def _text_of(store, subject: str, attr: str) -> str:
    found = store.current(subject=subject, attr=attr)
    return str(found[0]["value"]) if found else ""


def untested_intentions(store, limit: int = 50) -> list:
    """Things with a stated intention and nothing that checks them.

    Intention: WARP's own numbers make this the first detector — 20,474 `part`
    tags against 84 `part_test` tags. Something the user said should exist,
    which nothing verifies, is the most valuable gap in the store.
    """
    out = []
    # Intention: READ ONCE, ASKED MANY TIMES. `artifact_for` scans every
    # `defines` fact, and this loop asks it per project — measured on the live
    # store 2026-09-11, eighteen projects meant eighteen full scans of the same
    # table inside one derivation. The same rows answer all of them.
    defines = store.pairs("defines")
    root = _text_of(store, "warp2:root", "path")
    base = Path(root).resolve() if root else None
    for fact in store.current(attr="user_intention", limit=limit * 4):
        subject = fact["subject"]
        target = subject
        linked = (store.current(subject=target, attr="artifact")
                  if str(target).startswith("area:") else
                  store.current(subject=target, attr="verified_artifact"))
        if not linked and str(target).startswith("project:"):
            art = artifact_for(store, target, defines=defines)
            if art:
                linked = [{"value": art}]
        if linked:
            target = str(linked[0]["value"])
        if ((not str(subject).startswith("area:") and
             store.current(subject=subject, attr="verified_by")) or
                store.current(subject=target, attr="verified_by")):
            continue
        # Intention: A THING THAT CANNOT BE TESTED IS NOT UNTESTED — IT IS
        # UNBUILT, and raising a test for it is work nobody can do. Measured
        # 2026-08-31: four of six projects held a stated intention and not one
        # module, so this detector raised a test unit for each of them, the
        # obligations named no artifact, and the model invented one — 44 of 60
        # attempts on a single empty project, 12.6 hours, nothing closed. The
        # queue already refuses work that cannot say how it will be known to be
        # finished; this is the same rule one step earlier, where it costs a
        # skipped row instead of a model call. Asked of the same owner the
        # obligation reads, so the source and the gate cannot disagree.
        if str(subject).startswith("project:") and not artifact_for(store, subject, defines=defines):
            continue
        # Intention: old file intentions remain history, not fresh model work.
        # Current area artifacts still produce their own canonical test item.
        if not artifact_available(store, target, base=base):
            continue
        out.append({
            "id": f"test:{subject}",
            "kind": "test",
            "target": subject,
            "verification": f"a test exists for {subject} and passes",
            "why": "it has a stated intention and nothing checks it",
        })
        if len(out) >= limit:
            break
    return out


def unproven_runtime_components(store, limit: int = 50) -> list:
    """Raise proof work for indexed runtime modules that have a real test file.

    The existing project detector proves project artifacts, but core WARP3
    modules with matching tests were only indexed and never entered the proof
    queue. This detector supplies candidates; the normal shadow/proof path
    remains the only authority that can close them.
    """
    root_fact = store.current(subject="warp2:root", attr="path")
    if not root_fact:
        return []
    root = Path(str(root_fact[0]["value"]))
    out = []
    for path in sorted(root.joinpath("warp2").rglob("*.py")):
        if "tests" in path.parts or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(root).as_posix()
        if not store.current(subject=rel, attr="content_digest"):
            continue
        if store.current(subject=rel, attr="verified_by"):
            continue
        candidates = sorted(root.joinpath("warp2").rglob(f"test_{path.stem}.py"))
        if not candidates:
            continue
        test = candidates[0].relative_to(root).as_posix()
        out.append({"id": f"test:{rel}", "kind": "test", "target": rel,
                    "verification": f"{test} passes against {rel}",
                    "why": "runtime component is indexed and has no hash-bound proof"})
        if len(out) >= limit:
            break
    return out


def nothing_to_test(store, limit: int = 50) -> list:
    """Projects with a stated intention and no module a test could reach.

    Intention: THE SKIP IS A READING, NOT A SILENCE. A detector that quietly
    drops a gap leaves a person looking at a loop that has stopped mentioning
    four of their projects and no way to find out why. This asks the same
    question the skip above asks and reports the answer, so "these projects
    need something built before anything can be tested" arrives in the record
    on the pass it was true rather than in somebody's memory of it. It raises
    NO work: what should be built, and into which area, is Andrew's to say.
    """
    out = []
    defines = store.pairs("defines")
    for fact in store.current(attr="user_intention"):
        subject = str(fact["subject"])
        if not subject.startswith("project:"):
            continue
        if store.current(subject=subject, attr="verified_by"):
            continue
        if artifact_for(store, subject, defines=defines):
            continue
        out.append(subject)
        if len(out) >= limit:
            break
    return sorted(out)


def unreachable_symbols(store, limit: int = 50) -> list:
    """Public symbols nothing calls — the audit's first rule, as work.

    Intention: 164 of these in WARP, and every structural check of the day
    passed straight over them. The index writes `defines` and `depends_on`, so
    "defined and never depended on" is one query, and each answer is either a
    caller to write or a part to delete.
    """
    defined = store.current(relation="defines")[:limit * 8]
    out = []
    for fact in defined:
        symbol = fact["object"]
        if not connection_required(symbol):
            continue
        if store.current(relation="depends_on", obj=symbol):
            continue
        out.append({
            "id": f"connect:{symbol}",
            "kind": "connect",
            "target": symbol,
            "verification": f"something depends_on {symbol}, or it is removed",
            "why": "it is defined and nothing calls it",
        })
        if len(out) >= limit:
            break
    return out


def connection_required(symbol: str) -> bool:
    """Whether the structural index can honestly judge this symbol's use.

    Intention: the detector promises PUBLIC PRODUCTION SYMBOLS. Private names,
    test helpers, and methods are outside that promise: method calls cannot be
    resolved without type inference, and guessing made live work for every
    `__init__`, `_tree`, and common `.health()` method in the gate. Top-level
    public functions and classes are the boundary the stdlib AST index can
    actually check; the tree-discipline test remains the check over methods.
    """
    text = str(symbol or "")
    if "::" not in text:
        return False
    path, qualname = text.rsplit("::", 1)
    parts = path.replace("\\", "/").lower().split("/")
    filename = parts[-1] if parts else ""
    if "tests" in parts or filename in ("conftest.py", "run.py", "__main__.py") or filename.startswith("test_"):
        return False
    if "." in qualname or not qualname or qualname.startswith("_"):
        return False
    return True


# The loop's own steps. THE FIRST REAL RUN FOUND THIS: a pass writes an intent
# receipt for `derive_work` before deriving, so sourcing saw its own in-flight
# step and raised work to go and confirm it — work that then closed by itself
# the moment the pass finished. A loop that manufactures its own scoreboard is
# the 0.9% defect wearing a different hat, so its own machinery is excluded by
# name rather than by luck.
OWN_STEPS = {"index_tree", "derive_work", "settle_ready", "build_context",
             "do_work", "settle_work"}


def unconfirmed_effects(receipts) -> list:
    """Interrupted steps whose effect must be inspected before more work.

    Intention: a loop step and an outside effect do not leave the same debt.
    Indexing, deriving, slicing, asking a model, and settling are designed to
    be repeated; an interrupted file/store action may have landed and must be
    confirmed. Keeping this distinction beside the detector prevents the
    doctor, session health, observer, and work source from disagreeing about
    whether the machine is safe to resume.

    Intention: AN ACTION STILL RUNNING IS NOT AN INTERRUPTED EFFECT.
    An intent held by a live process with a matching start time is actively
    working toward its receipt — raising confirm work or doctor defects for it
    is the same false work as raising confirm work for an in-flight loop step.
    Only dead/abandoned processes leave unconfirmed effects behind.
    """
    from warp2.record.pathway import _still_running
    seen: dict = {}
    return [entry for entry in receipts.unconfirmed()
            if entry.get("verb") not in OWN_STEPS and not _still_running(entry, seen)]


def unconfirmed_steps(receipts, limit: int = 50) -> list:
    """Work that was begun and never confirmed.

    Intention: the checkpoint illusion, turned into work. A step with an intent
    and no receipt is an effect that may or may not have landed, and the only
    safe reading is "unknown" — which is a thing to go and find out, not a
    thing to file away.
    """
    out = []
    for entry in unconfirmed_effects(receipts)[:limit]:
        target = entry.get("target") or entry.get("verb") or "unknown"
        out.append({
            "id": f"confirm:{entry.get('key')}",
            "kind": "confirm",
            "target": str(target),
            "verification": f"the effect on {target} is confirmed present or absent",
            "why": "an earlier run started this and never said what happened",
        })
        if len(out) >= limit:
            break
    return out


def unbuilt_areas(projects, limit: int = 50) -> list:
    """An area of a project with nothing realising it yet.

    Intention: THE DETECTOR THAT POINTS THE LOOP OUTWARD. Every other detector
    here asks a question about the system's own tree, and a loop with only
    those improves its own scaffolding forever. An area is a stated intention
    with a home, and an area nothing realises is the first real reason to build
    anything — which is why it ranks above everything else.

    IT READS `realised`, NOT `built`, AND THAT IS THE WHOLE OF A DEFECT THAT
    COST THIS LOOP THIRTEEN DAYS. `built` is a question about the disk: is
    there a file at this path. Reading it here meant the detector stopped
    raising an area the instant ANY bytes appeared at the artifact's path —
    a test stub, a placeholder, a partial write — and `truth.py` closed the
    unit for the same reason. MEASURED over 2026-08-29..09-11: 60 build units
    offered, NOT ONE ever dispatched, every one closed by the readiness sweep
    saying "<path> exists". `realised` is the question this detector means to
    ask and it is defined once, in `warp2/store/projects.py`, so the raising
    side and the closing side cannot drift apart again.
    """
    if projects is None:
        return []
    out = []
    for name in projects.names():
        for area in projects.areas(name):
            # Intention: a RETIRED area was taken out on purpose; building it
            # again would undo a person's decision. See warp2/projects/retired.py.
            if area["realised"] or not area["artifact"] or area["state"] == "retired":
                continue
            out.append({
                "id": f"build:{area['artifact']}",
                "kind": "build",
                "target": area["artifact"],
                "verification": f"{area['artifact']} exists and realises: "
                                f"{area['intention']}",
                "why": f"the area {area['name']} has nothing realising it",
            })
            if len(out) >= limit:
                return out
    return out


def unanswered_needs(needs, limit: int = 50, store=None, projects=None, parts: dict | None = None) -> list:
    """Questions raised against an intention or knowledge frontier that nobody has looked into.

    Intention: Andrew: "it should be allowed to and want to do research that just
    fills out the kg in a significant way that gains knowledge and therefore adds
    some function to the warp."
    When open needs are low, proactively wonder about the knowledge frontier of
    projects and domain concepts so research is actively pursued.
    """
    if needs is None:
        return []
    out = []
    store = store or getattr(needs, "store", None)
    # Intention (2026-12-07, BUILD_LOG 2784, Muse 3324/3325): THE NEEDS DETECTOR IS TIMED BY ITS PARTS when a `parts`
    # dict is given: open_list (reading the open needs), need_reads (each need's research_status read), boost (the
    # weak-spot lift), and the counts read / kept / skipped. Measuring only: what is read and returned is unchanged.
    clock = _NeedClock(parts)

    # Intention (2026-11-22): the open needs are read one at a time and the reading stops at the limit (each_open_need),
    # where every open need's facts used to be read first. A stand-in without it gives its list.
    each = getattr(needs, "each_open_need", None)
    rows = iter(clock.timed("open_list", lambda: each() if callable(each) else needs.open_needs()))
    while True:
        row = clock.timed("open_list", lambda: next(rows, None))
        if row is None:
            break
        if len(out) >= limit:
            break
        clock.count("read")
        about = str(row.get("about") or "")
        # Intention (2026-10-09, fix 5.4, check D6): a question about a need or
        # a finding is a real question — it is what a review raises about the
        # finding under review — and is queued; only internal tickets are not.
        # They were all skipped, so the review waited for research nobody did.
        if about.startswith(("work:", "receipt:")):
            clock.count("skipped")
            continue
        if store is not None and about:
            if clock.timed("need_reads", lambda: any(f.get("value") == "generally_proven"
                           for f in store.current(subject=about, attr="research_status"))):
                clock.count("skipped")
                continue
        # Intention: A WEAK SPOT'S QUESTION IS LIFTED BY ITS WEAKNESS
        # (warp2/research/weak_spots.py) — 1 for an ordinary question, up to 2
        # for a rule that refuses everything.
        from warp2.research.weak_spots import boost
        weight = clock.timed("boost", lambda: boost(store, row["need"]))
        clock.count("kept")
        out.append({
            "id": f"research:{row['need'].split(':', 1)[-1]}",
            "kind": "research",
            "target": row["need"],
            "verification": f"the need is answered or set down: {row['question']}",
            "why": "research to gain knowledge and expand the knowledge graph",
            "weight": weight,
        })
    clock.close()
    return out


class _NeedClock:
    """Intention: add up the seconds and counts of unanswered_needs' parts into the caller's dict; with no dict it
    does nothing but run the part (BUILD_LOG 2784)."""

    PARTS = ("open_list", "need_reads", "boost")
    COUNTS = ("read", "kept", "skipped")

    def __init__(self, parts):
        """Intention: start every part at 0 in the given dict, so a part that never ran still reads 0."""
        self.parts = parts
        if parts is not None:
            for name in self.PARTS + self.COUNTS:
                parts.setdefault(name, 0)

    def timed(self, name, ask):
        """Intention: run one part and add its seconds under its name."""
        import time
        began = time.perf_counter()
        got = ask()
        if self.parts is not None:
            self.parts[name] = self.parts[name] + (time.perf_counter() - began)
        return got

    def count(self, name):
        """Intention: add one to a count."""
        if self.parts is not None:
            self.parts[name] = self.parts[name] + 1

    def close(self):
        """Intention: round the seconds for the journal."""
        if self.parts is not None:
            for name in self.PARTS:
                self.parts[name] = round(self.parts[name], 3)


def unfinished_writes(gateway, limit: int = 50) -> list:
    """Files that were begun and never confirmed.

    Intention: the same gap as an unconfirmed step, one layer down. A write
    with an intent and no receipt is a file that may or may not have moved, and
    the only safe reading is "unknown" — which is a thing to go and look at,
    not a thing to file away. It is raised as `confirm` work because that is
    what it is: go and find out what happened.
    """
    if gateway is None:
        return []
    out = []
    for entry in gateway.unfinished()[:limit]:
        path = str(entry.get("path") or "unknown")
        out.append({
            "id": f"confirm:{entry.get('transaction')}",
            "kind": "confirm",
            "target": path,
            "verification": f"the bytes at {path} are confirmed present or absent",
            "why": "a write was begun and never confirmed",
        })
    return out


def undescribed_things(store, overgraph, limit: int = 50) -> list:
    """Things the tag network cannot find.

    Intention: the overgraph's own coverage gap. Something nobody can search
    for is something the loop will never pick up again, so closing the gap is
    cheap work that makes every later search better.
    """
    if overgraph is None:
        return []
    out = []
    seen = set()
    # Intention: EVERY SUBJECT, NOT ONLY ONES WITH A STATUS. The first version
    # read `attr="status"` only — and the store distils an attribute into the
    # tag network the moment it is written, so every subject it could see was
    # already described and this detector could never fire. What it misses that
    # way is exactly the class that needs it: things that arrived through a
    # RELATION, like every symbol the index writes, which carry no attribute to
    # distil and are therefore invisible to search.
    # Intention: ONE QUESTION OF THE NETWORK, NOT ONE PER SUBJECT. This asked
    # `terms_of` for every candidate — a two-hop walk each — and asked the store
    # for EVERY live fact before slicing a thousand off the front. Measured on
    # the live store 2026-09-11: 2.4 s of every derivation, and 1.35 million
    # dictionaries built to look at a thousand.
    findable = overgraph.covered_things()
    for fact in store.current(limit=limit * 20):
        subject = fact["subject"]
        # Intention: A TAG IS NOT A THING, AND THERE IS ALREADY ONE TEST FOR
        # THAT. The list here named `point:` and `phrase:` but not `tag:`, so
        # the third kind of address — `tag:work_kind=connect`, `tag:state=open`
        # — was a subject like any other, and the loop raised work to make the
        # tag network findable BY the tag network. It only stayed hidden
        # because a term happens to reach a tag, so the old coverage question
        # answered "described" by accident. `is_term` is the boundary the
        # overgraph states for itself: "one test, used everywhere, so a tag can
        # never be mistaken for a thing and distilled into more tags."
        if subject in seen or is_term(subject) or subject.startswith(
                ("work:", "config:", "clause:", "watch:",
                 "project:", "area:", "procedural:", "node:")):
            continue
        seen.add(subject)
        if subject in findable:
            continue
        out.append({
            "id": f"describe:{subject}",
            "kind": "describe",
            "target": subject,
            "verification": f"{subject} is reachable by a search of its own words",
            "why": "the tag network cannot find it",
        })
        if len(out) >= limit:
            break
    return out


def unproven_skills(store, proving=None, fleet=None, limit: int = 25) -> list:
    """Curriculum skills that models have not yet proven.

    Intention: UNTRAINED SKILLS ARE GAPS IN SYSTEM CAPABILITY. Just as unbuilt
    code or untested functions generate work, skills in the curriculum (both
    canonical and dynamically discovered from concepts, recipes, or failures)
    that have unproven or probationary standing must be actively scheduled
    for practice so the system continuously trains and expands its abilities.
    """
    from warp2.train import bible

    if proving is None:
        if not store.current(attr="learner") and not store.current(attr="standing"):
            return []
        from warp2.train.proving import Proving
        proving = Proving(store)

    out = []
    learners = []
    if fleet is not None and hasattr(fleet, "names") and fleet.names():
        learners = list(fleet.names())
    elif isinstance(fleet, (list, tuple, set)) and fleet:
        learners = list(fleet)
    else:
        found_learners = {str(f["value"]) for f in store.current(attr="learner") if f.get("value")}
        learners = sorted(found_learners)

    if not learners:
        return []

    for learner in learners:
        open_skills = bible.open_to(proving.proven(learner))
        for skill in open_skills:
            standing = proving.standing(learner, skill.name)
            if standing["level"] in ("unproven", "probation") or standing["attempts"] == 0:
                out.append({
                    "id": f"practice:{learner}:{skill.name}",
                    "kind": "practice",
                    "target": f"skill:{skill.name}",
                    "verification": f"{learner} passes practice verification for {skill.name}",
                    "why": f"{learner} is {standing['level']} at {skill.name} ({standing['attempts']} attempts)",
                })
                if len(out) >= limit:
                    return out
    return out


def parts_to_split(store, fleet=None, limit: int = 50) -> list:
    """Parts bigger than the best model has proven it can write: each is a split for a model to make.

    Intention: NO SIZE LIMIT — THE SYSTEM GROWS TO ITS NEED (Andrew,
    2026-09-23). The size that counts is the largest any model in the fleet
    has PROVEN (warp2/parts/reliable_size.py); as models get better it grows
    and fewer parts need splitting. The sizes are the ones warp2/parts/
    patterns.py states in the KG. Bigger first, weighted smoothly: a part
    just over is worth a little more than its base, one many times over
    nearly twice as much.
    """
    if fleet is None:
        return []
    from warp2.parts.patterns import PART_SIZE
    from warp2.parts.reliable_size import ReliableSize
    # Intention: the store lives in state/store; the journals the sizes are
    # measured from live beside it in state/.
    home = Path(store.state)
    sizes = ReliableSize(home.parent if home.name == "store" else home, fleet)
    best = max([sizes.chars(name) for name in fleet.names("revise")] or [0])
    if best <= 0:
        return []
    big = sorted(((int(value), str(subject)) for subject, value in store.attributed(PART_SIZE)
                  if int(value or 0) > best), reverse=True)
    out = []
    for size, subject in big[:limit]:
        ratio = size / best
        out.append({"id": f"split:{best}:{subject}", "kind": "split", "target": subject.split("::", 1)[0],
                    "verification": f"{subject} is {best} characters or less",
                    "why": f"{subject} is {size} characters; the best model has proven {best}",
                    "weight": 1.0 + (1.0 - 1.0 / ratio)})
    return out


def owed_updates(store, limit: int = 50) -> list:
    """Files that owe a rule they were made before: each one is an update to make.

    Intention: THE OTHER HALF OF GRANDFATHERING (Andrew, 2026-09-23). A file is
    let through for a rule it already broke (warp2/gate/grandfather.py), and
    the debt is kept as `owes:<clause>` on the file (warp2/gate/owed.py). Here
    each debt becomes work, at the lowest starting rank, so the tree is brought
    up to its rules in turn without holding up anything new.
    """
    from warp2.gate.owed import OWES, update_kind
    out = []
    for subject, attr in store.attributed_like(OWES):
        clause = str(attr)[len(OWES):]
        kind = update_kind(str(subject))
        out.append({"id": f"{kind}:{clause}:{subject}", "kind": kind, "target": str(subject),
                    "verification": f"{subject} meets {clause}",
                    "why": f"{subject} was made before the rule {clause}"})
        if len(out) >= limit:
            break
    return out


# Intention: ONE KIND MAY NOT FILL THE QUEUE. Found by running forty passes on
# a machine with no models: sourcing offered strictly in base-rank order, so
# the twelve slots went to `confirm`, `test` and `connect` — all of which need
# a model — and `describe`, which code can do without one, never got a slot.
# The loop then sat for thirty-nine passes doing nothing, with work it could
# have finished sitting behind a bound full of work it could not.
#
# The bound is about how much is in flight, not about which kind is worth most.
# Kinds take turns; within a kind the order is still worth.
def _taking_turns(found: list) -> list:
    by_kind: dict = {}
    for item in found:
        by_kind.setdefault(item["kind"], []).append(item)
    for kind, items in by_kind.items():
        items.sort(key=lambda i: -BASE_RANK.get(i["kind"], 0.4))
    order = sorted(by_kind, key=lambda kind: -BASE_RANK.get(kind, 0.4))
    out, round_number = [], 0
    while any(by_kind[kind] for kind in order):
        for kind in order:
            if by_kind[kind]:
                out.append(by_kind[kind].pop(0))
        round_number += 1
    return out


def progress(queue, kind: str, window: int = 12) -> float:
    """How much this kind of work is MOVING, not how well it is doing.

    Intention: MAGELLAN's finding, at the scale this store is at. What deserves
    attention is where competence is changing — up or down — because a kind that
    always succeeds teaches nothing and a kind that always fails is not being
    learned either. It is the SIZE of the change that ranks, which is why the
    absolute value is taken.

    Measured from the queue's own closed items, so nothing extra is recorded to
    make it true.
    """
    kinds = {f["subject"]: f.get("value") for f in queue.store.current(attr="work_kind")}
    closed = [f for f in queue.store.current(attr="state")
              if f.get("value") in ("done", "sunk")
              and str(f.get("subject", "")).startswith("work:")
              and kinds.get(f.get("subject")) == kind]
    if len(closed) < 4:
        return 0.0
    closed.sort(key=lambda f: f["valid_from"])
    half = len(closed) // 2
    rate = lambda rows: sum(1 for f in rows if f["value"] == "done") / float(len(rows) or 1)
    return abs(rate(closed[half:]) - rate(closed[:half]))


def rank_of(queue, item: dict) -> float:
    """A starting worth, lifted by how much that kind of work is moving.

    Intention: with no outcomes yet every kind sits at its base, so the order
    among the untried is stated rather than accidental. Once outcomes exist,
    the kind that is changing gets the lift.
    """
    # Intention: an item may carry its own `weight` (1 when it does not): how
    # much more this one is worth than others of its kind — a split of a part
    # many times too big over one just past, measured, not listed.
    base = BASE_RANK.get(item["kind"], 0.4) * float(item.get("weight", 1.0))
    return round(min(1.0, base * (1.0 + progress(queue, item["kind"]))), 6)


def _kg_catch_up(store, timed) -> int:
    """Intention (BUILD_LOG 2785): the store's KG brought up to the record, timed as "kg_catch_up"; how many record
    entries it read. A store with no KG of its own (a test's stand-in) is not timed and reads none."""
    catch_up = getattr(getattr(store, "kg", None), "catch_up", None)
    if not callable(catch_up):
        return 0
    return int(timed("kg_catch_up", catch_up))


def _last_kg_read(store) -> dict:
    """Intention (BUILD_LOG 2788): the parts of the store KG's last attribute read (small_kg KG.last_read) - read
    right after research_lift, whose time is one such read - so the receipt says where that time goes. A store
    with no KG of its own (a test's stand-in) says nothing."""
    return dict(getattr(getattr(store, "kg", None), "last_read", None) or {})


def derive(store, queue, overgraph=None, receipts=None, gateway=None,
           projects=None, needs=None, proving=None, fleet=None, per_detector: int = 25,
           wanted=None) -> dict:
    """Find work, offer it, and stop the moment the queue refuses.

    Intention: THIS IS DEFECT 1 CLOSED, END TO END. Sourcing does not ask how
    much room there is and it does not decide when to stop — it offers, and the
    queue's refusal is what stops it. The refusal is returned rather than
    swallowed, so a loop that keeps finding work it cannot take can say so.
    """
    report = {"found": 0, "offered": 0, "refused": 0, "by_kind": {}, "stopped": "",
              "nothing_to_test": [], "held_down": 0, "held_down_why": [],
              "governed": 0}
    found: list = []
    # Intention: EACH DETECTOR IS TIMED, EVERY PASS. derive_work costs about
    # 15 s a pass on the live store (measured 2026-09-23) — as much as a small
    # model's whole answer — and nothing said which of the nine questions that
    # time goes to. The seconds go into the report, so the journal answers it.
    import time
    seconds: dict = {}

    def timed(name, ask):
        """Intention: run one detector and note how many seconds it took in the report."""
        began = time.perf_counter()
        got = ask()
        seconds[name] = round(time.perf_counter() - began, 3)
        return got

    # Intention: A DETECTOR WHOSE KINDS HAVE NO ROOM IS NOT ASKED (Andrew,
    # 2026-09-23: only call things when needed). Measured over two days: 150
    # derivations found 17,235 items and offered 102 — every pass re-found
    # about a hundred items already open, for kinds whose queue was full. The
    # queue would refuse all of them, so asking costs time and finds nothing.
    # The same room test the queue applies, read once before asking.
    from collections import Counter
    from warp2.work.queue import MAX_CAPACITY
    # Intention: RESEARCH RISES WITH ITS BACKLOG (warp2/work/research_lift.py):
    # the open research items are re-ranked before anything is asked, and so
    # is every one raised below.
    from warp2.work.research_lift import lift, rerank, waiting_on
    # Intention (2026-11-22, measured on the PC: a derive_work pass took 41 s while its timed detectors added up to
    # 0.09 s): the reads before the detectors are timed too, so the receipt names where a pass's time goes.
    # Intention (BUILD_LOG 2785, measured 2026-12-07: research_lift took 7-68 s a pass while the same "state" read a
    # moment later, in unanswered_needs, took 0.05-1.3 s): the first store read of a pass pays the KG catching up on
    # everything written since the last pass. It is done here first, on its own clock, with how many record entries
    # it read - the same catch-up the first read would do anyway - so the receipt says whether research costs the
    # time or the catching up does.
    report["kg_catch_up_entries"] = _kg_catch_up(store, timed)
    research_weight = timed("research_lift", lambda: lift(needs))
    report["research_lift_read"] = _last_kg_read(store)
    # Intention (Andrew, 2026-10-08: "More research turns"): questions the
    # make cycle's jobs are blocked on go first, by how many jobs wait.
    waiting = (timed("waiting_on", lambda: waiting_on(Path(store.state).parent))
               if getattr(store, "state", None) is not None else {})
    # Intention: `wanted(kind)` says which kinds THIS PROCESS may take
    # (warp2/work/lanes.py); a detector for kinds another lane owns is not
    # asked here — that lane asks it. None means every kind, as before.
    takes = wanted or (lambda kind: True)
    report["research_reranked"] = (timed("rerank", lambda: rerank(store, queue, research_weight, waiting))
                                   if needs is not None and takes("research") else 0)
    # Intention: THE PROOFS STILL OWED come first — an accepted build's proof
    # is the one step between it and closing (warp2/work/prove_next.py).
    if takes("test"):
        from warp2.work.prove_next import owed
        report["proofs_owed"] = timed("proofs_owed", lambda: owed(store, queue))
    open_by = timed("open_items", lambda: Counter(item["kind"] for item in queue.open_items()))
    report["skipped"] = []

    def room(*kinds) -> bool:
        """Intention: true when the queue has room overall and for at least one of these kinds."""
        if sum(open_by.values()) >= int(MAX_CAPACITY):
            return False
        return any(open_by.get(kind, 0) < int(queue.capacity(kind)["items"]) for kind in kinds)

    def ask(name, kinds, detector):
        """Intention: run a detector only when its kinds are taken here and have room; otherwise note
        it as skipped.
        """
        if any(takes(kind) for kind in kinds) and room(*kinds):
            return timed(name, detector)
        report["skipped"].append(name)
        return []

    found += ask("unbuilt_areas", ("build",), lambda: unbuilt_areas(projects, per_detector))
    found += ask("unproven_runtime_components", ("test",), lambda: unproven_runtime_components(store, per_detector))
    found += ask("untested_intentions", ("test",), lambda: untested_intentions(store, per_detector))
    found += ask("unreachable_symbols", ("connect",), lambda: unreachable_symbols(store, per_detector))
    if receipts is not None:
        found += ask("unconfirmed_steps", ("confirm",), lambda: unconfirmed_steps(receipts, per_detector))
    found += ask("unfinished_writes", ("confirm",), lambda: unfinished_writes(gateway, per_detector))
    found += [dict(one, weight=research_weight * float(one.get("weight", 1.0))
                   * (1.0 + float(waiting.get(str(one.get("target") or ""), 0)))) for one in
              ask("unanswered_needs", ("research",),
                  lambda: unanswered_needs(needs, per_detector, store=store, projects=projects,
                                           parts=report.setdefault("unanswered_needs_seconds", {})))]
    found += ask("undescribed_things", ("describe",), lambda: undescribed_things(store, overgraph, per_detector))
    found += ask("unproven_skills", ("practice",),
                 lambda: unproven_skills(store, proving=proving, fleet=fleet, limit=per_detector))
    found += ask("owed_updates", ("update", "update_test"), lambda: owed_updates(store, per_detector))
    found += ask("parts_to_split", ("split",), lambda: parts_to_split(store, fleet, per_detector))
    report["found"] = len(found)
    # Intention: named, every pass, because a gap that is skipped in silence is
    # a gap nobody will close. These are projects nothing can be tested against
    # until something is built in them.
    report["nothing_to_test"] = (timed("nothing_to_test", lambda: nothing_to_test(store, per_detector))
                                 if takes("test") else [])
    report["seconds"] = seconds

    offering_began = time.perf_counter()
    # Intention (2026-12-07, BUILD_LOG 2778): THE OFFERING IS TIMED BY ITS PARTS. Live, derive_work's offering ran
    # 1,149 s, 1,349 s and 1,783 s for 6 offers, 5-11 holds and 1 refusal, and one number could not say which part
    # paid it. Each part's seconds go into report["offering_seconds"]; report["seconds"]["offering"] stays the whole.
    parts: dict = {"open_now": 0.0, "held_down": 0.0, "offer": 0.0, "requested_by": 0.0, "refused": 0.0}

    def clock(part, began):
        """Intention: add the seconds since `began` to this part of the offering."""
        parts[part] = parts[part] + (time.perf_counter() - began)

    began = time.perf_counter()
    open_now = {item["item"] for item in queue.open_items()}
    clock("open_now", began)
    # Intention: A REFUSAL STOPS THAT KIND, NOT THE PASS. The bound is per kind
    # now, so a full `describe` queue says nothing about whether there is room
    # for a `build` — and stopping everything on the first refusal would starve
    # every kind behind the first one to fill up. Sourcing still does not decide
    # when to stop: it stops when every kind has said no.
    full: set = set()
    from warp2.improve.route import IMPROVE, rerouted
    for item in _taking_turns(found):
        # Intention (Andrew, 2026-09-25): A CHANGE TO THE WARP ITSELF IS
        # IMPROVE WORK — proven in a copy of the warp and swapped in at the
        # next start (warp2/improve/). Until now a governed target was dropped
        # here and a warp part outside the few folders revise may write was
        # refused at the door.
        item = rerouted(item)
        if item["kind"] in full:
            continue
        subject = item["id"] if item["id"].startswith("work:") else f"work:{item['id']}"
        if subject in open_now:
            continue
        # Intention: WHAT WAS SET DOWN STAYS DOWN UNTIL SOMETHING CHANGES.
        # Skipping only what is OPEN was the whole of it: an item sank, this
        # detector found the same gap on the very next pass and offered it
        # again, and the loop paid a model to re-learn what it had just
        # written down. Measured on the 2026-08-29..09-04 run — one item, set
        # down and raised twenty times, 45 model calls, about 7.5 of the run's
        # 17.5 hours, every settlement saying the same sentence. The hold is
        # not a timer and not a blacklist: `settled` compares the target's
        # evidence NOW against what it was then, so building the thing, or
        # anything else the record notices, lifts it on the next pass.
        # Intention: WORK THE GUARD WILL ALWAYS REFUSE IS NOT WORK. A change
        # to the parts that govern change is refused from inside any run, so
        # a unit aimed at one can never close. Measured 2026-09-23: 44 such
        # refusals, one test unit per file of warp2/record/ in turn. Counted,
        # not offered — and not a queue refusal, which would stop the kind.
        if item["kind"] != IMPROVE and governed(item.get("target")):
            report["governed"] += 1
            continue
        began = time.perf_counter()
        held = settled.held_down(store, subject)
        clock("held_down", began)
        if held:
            report["held_down"] += 1
            if len(report["held_down_why"]) < 5:
                report["held_down_why"].append(held)
            continue
        began = time.perf_counter()
        try:
            queue.offer(item["id"], item["kind"], item["target"],
                        verification=item["verification"], rank=rank_of(queue, item))
            clock("offer", began)
            began = time.perf_counter()
            req_by_facts = store.current(subject=item.get("target"), attr="requested_by")
            if req_by_facts:
                val = str(req_by_facts[-1].get("value") or "warp").lower()
                store.assert_fact(subject, "has", attr="requested_by", value="user" if val == "user" else "warp")
                intent = store.current(subject=item.get("target"), attr="user_intention")
                if intent:
                    store.assert_fact(subject, "has", attr="user_intention", value=intent[-1]["value"])
                store.assert_fact(subject, "has", attr="until_it_passes", value="true")
            clock("requested_by", began)
        except Refused as refusal:
            clock("refused", began)
            report["refused"] += 1
            report["stopped"] = str(refusal)
            full.add(item["kind"])
            if "ceiling" in str(refusal):
                break
            continue
        report["offered"] += 1
        report["by_kind"][item["kind"]] = report["by_kind"].get(item["kind"], 0) + 1
    seconds["offering"] = round(time.perf_counter() - offering_began, 3)
    report["offering_seconds"] = {part: round(spent, 3) for part, spent in parts.items()}
    return report
