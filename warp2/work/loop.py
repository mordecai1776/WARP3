# WARP3/warp2/work/loop.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/loop.py
#  Used by   : the launcher (piece 8); the tests, which run real passes;
#              warp2/work/side/turns.py (take_what_was_asked, between the steps of a training round).
#  Uses      : warp2/record/pathway.py (every step goes through the one door),
#              warp2/control/terminal_packet.py (the runner files its own do_work end packet),
#              warp2/store/dashboard.py (the board a work item's model is placed on),
#              warp2/train/outputs.py (a write's verdict grades the answers
#              that made it, through the fleet's `outputs`),
#              warp2/improve/ (the models improving the warp itself: proven in a
#              copy of the warp, kept in the self project, swapped in at start),
#              warp2/store/{store,overgraph,tagnet,context,index,procedural}.py,
#              warp2/work/{sources,queue,truth,reopen,usefulness,prove_next,gpu_cache}.py, warp2/settings.py,
#              warp2/work/side/ (the side steps Loop.run gives turns to),
#              warp2/webs/{use_links,reader,home}.py (the use webs, fed from tags_helped),
#              warp2/tags/{apply,types,lookups}.py (tag types and delivery observations),
#              warp2/decide/ (action models; gate_accepts also ranks who writes),
#              warp2/given/giver.py (what each model is given with its work, part
#              by part - handed to the worker at use, learned through decide/),
#              warp2/gate/{mend,import_table}.py (mechanical mends, learned imports),
#              warp2/store/helped.py (whether each tag in a context helped),
#              warp2/store/parts_sent.py (whether each KG part in a context was given before and helped),
#              warp2/projects/retired.py (areas taken out on purpose stay out),
#              warp2/work/lanes.py (Lane — what this process may do: the card
#              lane, or the web lane beside it),
#              warp2/research/weak_spots.py (what the warp is bad at, asked first).
#  Description:
#    The loop. One pass is: see the tree, derive work, take the best open item,
#    build its context, do it, and settle it against its own check. Every one
#    of those steps is an action through the pathway, so a pass leaves a
#    complete record of itself whether it worked or not.
#    (2026-11-03, BUILD_LOG 1119) A build the make cycle has started is
#    carried on while it can move (carried_on), and the cycle takes a
#    node's whole stage a turn, so builds can finish.
#  User intention (Andrew):
#    NO DAEMONS, as amended: nothing runs outside the one guarded pathway, and
#    an action's body runs supervised with a deadline the caller did not have
#    to choose. The loop is not an exception to that law — it is the first
#    thing that has to obey it, because it is the thing that runs everything
#    else. And it stops for stated reasons, not because someone was watching.
# ============================================================================
from __future__ import annotations

import ast
import re
import sys
import time
from pathlib import Path

from warp2.gate.contracts import contract_for, obligations
from warp2.gate.guard import Gate
from warp2.gate.proof import Proof
from warp2.integrity.agree import Agreement, Disputed
from warp2.integrity.deepen import probe
from warp2.integrity.twin import look
from warp2.models.roster import assemble
from warp2.record.cascade import Cascade
from warp2.record.guards import Guards, chain
from warp2.record.locks import close_handles, sweep
from warp2.record.processes import Processes
from warp2.record.pathway import Pathway
from warp2.record.writes import Writes
from warp2.research.governor import ResearchGovernor
from warp2.research.look import Look
from warp2.research.need import Needs
from warp2.ask.taking import Taking
from warp2.research.wonder import Wonder
from warp2.settings import fraction, number
from warp2.models.leases import Leases
from warp2.record.activity import Activity
from warp2.record.journal import Journal
from warp2.store.context import Context
from warp2.store.cookbook import Cookbook, NotProven
from warp2.store.formed import of_slice
from warp2.store.learned import Learned
from warp2.work.participants import Participants
from warp2.store.index import Indexer
from warp2.store.overgraph import Overgraph
from warp2.projects.adopt import Adopt
from warp2.projects.ingest import Ingest
from warp2.projects.runs import Runs
from warp2.store.projects import Projects, artifact_for
from warp2.store.questions import Questions
from warp2.store.unstated import Unstated
from warp2.train.proving import Proving
from warp2.store.store import Store, store_home
from warp2.work.cadence import Cadence
from warp2.work.reopen import reopen_false_builds
from warp2.store.procedural import ProceduralMemory
from warp2.store.tagnet import TagNet
from warp2.work import sources, truth
from warp2.work.hands import Hands
from warp2.util import canonical, sha256_hex
from warp2.work.queue import WorkQueue
from warp2.record.swallowed import noted

# Intention (BUILD_LOG 2910; Muse 3683, Codex 902): when this module - and so the do_work end-packet hook in it -
# was imported in THIS process. The packet's coverage line starts its interval only where this shows the hook
# was in place; without it coverage is filed as unknown.
HOOK_LOADED_AT = time.time()

# How many passes may go by with nothing closed and nothing raised before the
# loop stops. This is no-progress detection: a loop that is running and
# achieving nothing is worse than a stopped one, because it looks like work.
IDLE_PASSES = number("WARP3_LOOP_IDLE_PASSES", 2, minimum=1)

# The largest number of passes one call may take. A ceiling that is stated is
# a ceiling that can be argued with; an absent one is a promise nobody made.
MAX_PASSES = number("WARP3_LOOP_MAX_PASSES", 100, minimum=1)

# What a step of the loop is worth on the pathway's 1..1000 scale. Deriving
# work is cheap and reversible; doing the work is the expensive one, and
# settling is the only step that ends anything.
SCORE_DERIVE = number("WARP3_LOOP_SCORE_DERIVE", 200, minimum=1)

# How many CHANGED files one index pass may write. Sized from the measurement
# that prompted it: 118 changed files cost 1,092 s in one action, so 40 is
# about a six-minute pass on the slowest lane latency this tree has shown, and
# a tree that has barely moved still finishes in one. Walking the tree is not
# bounded — that was measured at 4.4 s for 416 files, and stopping the walk
# early is what stopped the index ever finishing.
INDEX_PER_PASS = number("WARP3_INDEX_PER_PASS", 40, minimum=1)
SCORE_DO = number("WARP3_LOOP_SCORE_DO", 600, minimum=1)
SCORE_SETTLE = number("WARP3_LOOP_SCORE_SETTLE", 400, minimum=1)

# What closing one unit is worth as a reason for more to follow. It buys the
# refinement, the proof recheck and the rerank; a pass that settled nothing
# buys none of them, which is exactly what should happen.
CLOSE_ENERGY = fraction("WARP3_LOOP_CLOSE_ENERGY", 1.0, minimum=0.001)

# How many of a thing's tags one unit of work counts as a test of. A bound,
# because a file described by forty words would otherwise move forty learned
# scores off one piece of evidence — which is how a measure comes to look
# well-supported while resting on nothing.
LEARNED_TAGS = number("WARP3_LOOP_LEARNED_TAGS", 3, minimum=1)


def round_ran_its_course(done) -> bool:
    """Whether a training act ended with the round's own answer — completed, skipped or refused — rather than a crash.

    Intention: only such a round has used its learner's turn on the corpus.
    """
    if not isinstance(done, dict) or done.get("outcome") != "ok":
        return False
    value = done.get("value")
    return isinstance(value, dict) and value.get("status") in ("completed", "skipped", "refused")


def round_gain(value: dict) -> tuple:
    """(gain, failures) of one training round, from what the round handed back.

    Intention: the gain is the checked pass rate minus the bar it had to beat
    (the base's or the carried adapter's), never below 0; a round whose
    status is not "completed" counts as one failure and gains nothing.
    """
    if not isinstance(value, dict) or value.get("status") != "completed":
        return 0.0, 1
    card = ((value.get("shown") or {}).get("scorecard") or {})
    rate, bar = card.get("pass_rate"), card.get("against")
    if not isinstance(rate, (int, float)) or not isinstance(bar, (int, float)):
        return 0.0, 0
    return max(0.0, float(rate) - float(bar)), 0


def take_what_was_asked(loop, occurrence: str) -> dict:
    """What a person asked for, taken through the one door: the requests, the spoken turns and the research inbox.

    Intention (BUILD_LOG 1614c): one place for the step every caller takes the same way - each pass, each phase, and
    between the steps of a training round (warp2/work/side/turns.py) - so its door, its score and what it produces are
    said once. A function of the loop, not a method, so a stand-in loop with the same parts takes it the same way.
    """
    return loop.pathway.act(
        "take_what_was_asked_for", loop.taking.take,
        target="asked:inbox", mutating=True, score=int(SCORE_DERIVE),
        basis="a person asked for it", occurrence=occurrence,
        isolate=loop.OWN_STEP, produced=("store:facts", "work:queue"))


class Loop:
    """Everything the loop needs, assembled once, and one pass at a time.

    Intention: one object owns the store, the tag network, the queue and the
    pathway, so nothing downstream has to know how they fit together — and so
    there is exactly one place where a step could escape the door, which makes
    it possible to prove that none does.
    """

    def __init__(self, root, state, run_id: str = "loop", guard=None,
                 worker=None, resume: bool = True, fetch=None, lane=None) -> None:
        """Intention: open and wire together everything the loop uses (store, gate, guards, lanes,
        budgets) once, in a set order.
        """
        self.root = Path(root)
        # Intention: the store is opened BEFORE the pathway, because the gate
        # keeps its scoreboard in the store and the pathway needs the gate. The
        # order is stated here so nobody has to rediscover it.
        state = Path(state)
        self.state = state
        from warp2.work.budgets import AdaptiveBudget
        self.training_budget = AdaptiveBudget()
        self.research_budget = AdaptiveBudget()
        # Intention: WHICH LANE THIS PROCESS IS (warp2/work/lanes.py). The card
        # lane unless told otherwise, so every caller that has never heard of
        # lanes gets the loop it always had.
        from warp2.work.lanes import Lane
        self.lane = lane if lane is not None else Lane("card", state)
        self.store = Store(store_home(state), run=run_id)
        # Intention: THE GATE IS THE DEFAULT GUARD, not an option a caller
        # remembers to pass. A gate that has to be asked for is a gate that is
        # missing wherever somebody forgot — the same shape as every other
        # default in this tree. Passing `guard=False` turns it off, and that is
        # a deliberate act with a name.
        self.gate = Gate(self.store) if guard is None else None
        # Intention: ONE GUARD IS PLUGGED INTO THE DOOR, and it is a chain built
        # here. The preflight refusals come first because they are cheap and
        # because some of them are about the door itself — a change to what
        # governs the action must be refused before anything else looks at it.
        self.guards = Guards(self.store, root=self.root)
        self.pathway = Pathway(self.root, state, run_id,
                               guard=chain(self.guards, self.gate) if self.gate
                               else (guard or None),
                               resume=resume)
        self.store.evidence = self.pathway.evidence
        self.overgraph = Overgraph(self.store)
        # Intention: THE TAG TYPES ARE APPLIED BY CODE (warp2/tags/apply.py,
        # Andrew 2026-09-24: "their application should be automatic"). The
        # book of types lives in the tag system's own lane, apart from the KG.
        from warp2.tags.apply import Applier
        from warp2.tags.types import TypeBook
        self.tag_types = TypeBook(self.store.state)
        self.store.applier = Applier(self.store, self.tag_types)
        self.store.distiller = self.overgraph
        self.tagnet = TagNet(self.store)
        # Intention: proven code, promoted from what the gate already verified
        # and offered with the context rather than searched for. WARP's
        # cookbook was complete, correct, and never once reached for.
        self.cookbook = Cookbook(self.store, evidence=self.pathway.evidence,
                                 root=self.root)
        self.learned = Learned(self.store)
        # Intention: THE NAMED HALF OF WHAT A MODEL KNOWS. `learned`
        # scores a model on the distilled terms of the thing it worked
        # on, which is a fine measure and an unreadable one — WARP's
        # ended up holding rows keyed on `phrase:00-169028`. A skill is
        # a name a person can say, described in the bible, with a check
        # that decides it. Both are kept; they answer different
        # questions.
        self.proving = Proving(self.store)
        # Intention: who is holding this machine, and who outside the tree may
        # work in it. Both are here rather than in their own runner because
        # NO DAEMONS: a lease and a participant are things the loop asks about,
        # never things that run.
        self.leases = Leases(self.store)
        # Intention: judgements about the same bytes, kept together. WARP's
        # scorers were 815 points apart out of 1000 on the median subject they
        # shared, and nothing ever read it.
        self.agreement = Agreement(self.store)
        self.activity = Activity(state)
        self.participants = Participants(self.store, guards=self.guards,
                                         leases=self.leases)
        # Intention: PROCEDURAL ACTION MEMORY IN THE LOOP.
        # Andrew: 'a lot of small ones for actions not just one big one and we
        # will pull the small ones together with the kg'.
        # Intention: THE OVERGRAPH GOES IN, because there is one tag network
        # and action memory hangs off it rather than beside it. Andrew,
        # 2026-08-27: "The overgraph SHOULD BE THE TAG NETWORK."
        self.procedural = ProceduralMemory(self.store, evidence=self.pathway.evidence,
                                           root=self.root, overgraph=self.overgraph)
        self.procedural.seed_defaults()
        # Intention: WHETHER A TAG HELPED (Andrew, 2026-09-18) — recorded on
        # the tag after every unit, and read back when the next context is
        # built. See warp2/store/helped.py.
        from warp2.store.helped import Helped
        self.helped = Helped(self.store)
        from warp2.webs.reader import WebReader
        self.context = Context(self.store, self.overgraph, cookbook=self.cookbook,
                               procedural=self.procedural, helped=self.helped,
                               webs=WebReader(self.state))
        # Intention: the queue reads the same measured costs the supervisor
        # and the cadence read, so "what is worth doing next" and "what may
        # fire now" are answered from one record rather than two.
        self.queue = WorkQueue(self.store, deadlines=self.pathway.deadlines)
        self.indexer = Indexer(self.store, self.root)
        # Intention: what is being built and what for. Without it the loop
        # derives work about its own tree forever, which is a system that
        # improves its own scaffolding and never leaves the workshop.
        self.projects = Projects(self.store, self.root)
        # Intention: THE OTHER HALF OF A PROJECT — not what it is, which the
        # board above owns, but what happens to it. Adoption so that a folder
        # in the tree cannot be a project the store has never heard of; runs
        # and ingest so that what a project DOES lands in the store instead of
        # only in its own files. Built here, beside the board, because all
        # three answer questions about the same thing and splitting them across
        # two owners is how a project ends up half-known.
        self.runs = Runs(self.store)
        self.adopt = Adopt(self.projects, self.root)
        self.ingest = Ingest(self.runs, self.projects, state)
        # Intention: WHERE THE TREE IS, STATED ONCE, IN THE STORE. A check that
        # has to guess the root will guess differently from the thing that
        # wrote the file, and the two will disagree about whether the work is
        # done.
        self.store.assert_fact("warp2:root", "has", attr="path", value=str(self.root))
        # Intention: the running half of the gate. The gate reads an artifact;
        # this one runs its test and binds the result to the exact bytes. A
        # `test` unit is closed by it and by nothing else — which is what stops
        # a worker from closing its own work by asserting that it is done.
        self.proof = Proof(self.store, self.root, gate=self.gate,
                           stop=self.pathway.stop)
        # Intention: THE WORKER DOES NOT TOUCH DISK. It returns what it wants
        # written and the loop puts it down through the one gateway — which is
        # also the only arrangement that works at all, because the worker's
        # body runs in a supervised child and a child's writes to this
        # process's record did not happen here. Where a kind may write comes
        # from the gate, passed in rather than imported.
        self.writes = Writes(self.root, Path(state) / "writes",
                             evidence=self.pathway.evidence,
                             permits=self.gate.permits if self.gate else None,
                             store=self.store)
        # Intention: CELLULAR SELF-HEALING RECONSTITUTION.
        # Tracks the Last Known Good (LKG) proven state of every artifact and test.
        # If an experiment or modification fails, restores the component to its LKG
        # or removes the unproven draft, so the continuous runner stays going and the
        # live tree is never left in a broken state.
        from warp2.record.sandbox import Reconstitution
        self.reconstitution = Reconstitution(self.store, self.writes)
        # Intention: WHAT IT GOT WRONG, AND WHAT IS BEING DONE ABOUT IT.
        # Andrew, 2026-09-11: "when a mistake is made it should be added to the
        # training weighted to where it needs to be and then that training
        # should be done and then the task should be done again and that should
        # repeat until a set amount of times has been met and it changes models
        # or it makes something useable."
        #
        # `Mistakes` reads refusals out of the record that was already keeping
        # them and nobody was reading; `Repair` counts the rounds one model
        # gets on one unit before the work changes hands. Neither writes
        # anything the loop was not already in a position to write.
        from warp2.train.mistakes import Mistakes
        from warp2.train.repair import Repair
        self.mistakes = Mistakes(self.store)
        self.repair = Repair(self.store)
        # Intention: the work that code can do. WARP recorded which kinds were
        # decidable without a model and then had nothing that decided them, so
        # those units could only ever be attempted and set down — the 0.9%
        # defect coming back through a different door.
        # Intention: what is not known, and the going and looking. The fetcher
        # is left unset here — a machine with no network is the ordinary case
        # for this tree, and a caller that has one plugs it in.
        self.needs = Needs(self.store)
        # Intention: what a person is holding. An open question refuses every
        # altering action aimed at its thing, including the ones nobody has
        # written yet.
        self.questions = Questions(self.store)
        # Intention: what to do when nobody said what a thing is for. Built
        # here because it needs all three doors — the questions to note it, the
        # needs to look it up, and the store to answer with what is known.
        self.unstated = Unstated(self.store, self.questions, self.needs)
        # Intention: two reasons to go and read — stuck, and free. Andrew,
        # 2026-09-07: "it should be able to do research about anything it is
        # stuck on or has the free time to do."
        self.governor = ResearchGovernor(self.store, overgraph=self.overgraph)
        self.wonder = Wonder(self.store, self.needs, self.queue, governor=self.governor)
        # Intention: the front door. Andrew, 2026-09-07 — the action centre puts
        # a small file in a folder and the loop turns it into what the warp
        # knows, so the window is never a second writer to the fact lane.
        self.taking = Taking(self.store, self.projects, self.questions,
                             self.queue, state)
        # Intention: WHAT FOLLOWS WHAT IS DECLARED ON THE THING, not driven by
        # this file. Closing a unit is an event; the tag network tidying itself
        # and the locks being swept are things hung on that event. Energy is
        # what makes the chain terminate — a bigger reason buys more work, and
        # having nothing to do is a valid outcome.
        self.cascade = Cascade(stop=self.pathway.stop)
        self.cascade.on("on_close", "refine", lambda **k: self.refine(k.get("occurrence", "")))
        self.cascade.on("on_close", "recheck_proofs", lambda **k: self.recheck_proofs())
        self.cascade.on("on_close", "rerank", lambda **k: self.rerank())
        self.cascade.on("on_close", "refine_procedural", lambda **k: self.refine_procedural(k.get("occurrence", "")))
        self.cascade.on("on_seal", "tidy", lambda **k: self.tidy())
        self.look = Look(self.store, evidence=self.pathway.evidence, fetch=fetch,
                         governor=self.governor)
        self.hands = Hands(self.store, overgraph=self.overgraph,
                           receipts=self.pathway.receipts, writes=self.writes,
                           root=self.root, look=self.look)
        # Intention: the worker is injected, or assembled from what this
        # machine actually has. A caller may pass anything that takes a unit of
        # work and a context; when it passes nothing, the roster file decides —
        # and on a machine with no models there is simply no worker, which is a
        # state the loop already knows how to be in.
        self.fleet = None
        if worker is None:
            built = assemble(self.root, self.tagnet,
                             deadlines=self.pathway.deadlines, gate=self.gate,
                             stop=self.pathway.stop, proving=self.proving, state=state)
            self.fleet = built["fleet"]
            worker = built["worker"]
            self.roster_skipped = built["skipped"]
        else:
            self.roster_skipped = []
        self.worker = worker
        from warp2.record.components import Components
        self.components = Components(self, state)
        self._roster_mtime = 0.0
        roster_path = self.root / "models.json"
        if roster_path.is_file():
            try:
                self._roster_mtime = roster_path.stat().st_mtime
            except OSError:
                pass
        # Intention: how many passes this loop has taken, which is what makes
        # each pass's steps distinguishable in the receipt lane.
        self.passes_taken = 0
        # Intention (2026-10-09, check A1): THIS RUN'S OWN NAME, carried in
        # every pass's occurrence. The pass count starts at 0 in every run, so
        # pass N of a new run had the same receipt key as pass N of the last
        # one and was handed the old answer without running ("already done",
        # 100 times for the asked picture in one live journal). A new run is
        # a new epoch — the fencing-token idea — so its passes are its own.
        import uuid
        self.run_epoch = uuid.uuid4().hex[:12]
        # Intention: the readings the loop may use, declared once at boot. Two
        # is the smallest number that is a choice — near, which trusts the
        # thing's own neighbourhood, and wide, which trusts the tag network.
        # Which one is used is decided by their weights, and their weights are
        # decided by whether the work they informed actually closed.
        # Intention: THE DECISION MODELS — action models that never use text,
        # one per choice WARP makes from a fixed list, made the first time the
        # choice is asked about. Andrew, 2026-09-18. See warp2/decide/.
        from warp2.decide import Decisions
        self.decisions = Decisions(state)
        from warp2.gate.import_table import ImportTable
        self.imports_seen = ImportTable(state)
        self.tagnet.register("near", hops=1, terms=0.35, depth=1)
        self.tagnet.register("wide", hops=2, terms=0.90, depth=3, expand=1)
        # Intention: THE LENS, FOLDED IN (Andrew, 2026-09-18). Which reading
        # builds a unit's context is learned overall, per kind, and per model,
        # and only ever answered by one of the two readings above — never by a
        # model's name. See warp2/store/context_reading.py.
        from warp2.store.context_reading import ContextReading
        self.context_reading = ContextReading(self.tagnet, ("near", "wide"),
                                              fleet_of=lambda: self.fleet)

    def refresh_fleet(self) -> dict:
        """Replace the model component through the same tested reset controller."""
        return self.components.replace("models", "model roster or promoted checkpoint changed")

    # -- one pass ------------------------------------------------------------

    # THE LOOP'S OWN STEPS RUN INLINE, AND THIS IS NOT AN OPTIMISATION.
    # Intention: a supervised child gets a COPY of this process. A step whose
    # whole effect is the record — indexing, deriving, settling — writes to
    # caches, indexes and open handles that live here, and a child's memory is
    # not the record. What survives the child is only what reached the disk,
    # which is a different and smaller thing than what the step did. Isolation
    # exists for a body that might hang or run away; that body is the WORKER,
    # and it is the one step below that keeps its deadline and its child.
    OWN_STEP = False

    @property
    def usefulness(self):
        """Intention: one record of how useful each sweep has been, kept for the life of this loop (warp2/work/usefulness.py)."""
        if getattr(self, "_usefulness", None) is None:
            from warp2.work.usefulness import Usefulness
            self._usefulness = Usefulness(self.state)
        return self._usefulness

    def this_pass(self) -> str:
        """Intention: the occurrence of the pass being taken — this run's epoch and its pass count — so no two runs share one."""
        return f"{self.run_epoch}:{self.passes_taken}"

    def pass_once(self, index: bool = False, occurrence: str = "") -> dict:
        """See, derive, take, contextualise, do, settle — once.

        Intention: a pass is small on purpose. Everything that could take
        unbounded time is one action with its own deadline, so a pass that goes
        wrong loses one step rather than a run, and the record says which step.
        """
        # Intention: every pass is its own occurrence. The steps below read a
        # world that moves between passes, so remembering the last answer would
        # be remembering the last world.
        occurrence = str(occurrence or self.this_pass())
        self.passes_taken += 1
        report = {"indexed": 0, "derived": {}, "reconciled": {},
                  "item": "", "did": "", "settled": {},
                  "focus": "",
                  "reading": "", "coverage": {}, "refined": {}, "gate": {},
                  "proved": {}, "rechecked": {}, "wrote": [], "fired": {},
                  "looked": {},
                  "stopped": "", "ledger": {}}

        if self.pathway.stop.raised():
            report["stopped"] = "ALL_STOP is raised"
            report["ledger"] = self.queue.ledger()
            return report

        # Intention: THE WEB LANE SEES NOTHING BUT ITS OWN WORK. Components,
        # guidance, the roster, the index and what was asked are the card
        # lane's; doing them twice would be two writers for one job.
        web = self.lane.web
        report["components"] = {} if web else self.components.process()
        from warp2.models.exchange import take_guidance
        if not web and any((self.state / "external").glob("*/guidance/*.json")):
            report["guidance"] = self.pathway.act(
                "take_external_guidance", take_guidance, target="external:guidance",
                args=(self, self.state), mutating=True, score=200,
                basis="attributed advisory input", occurrence=occurrence,
                isolate=False, produced=("store:guidance",))
        roster_path = self.root / "models.json"
        if not web and roster_path.is_file():
            try:
                mtime = roster_path.stat().st_mtime
                if getattr(self, "_roster_mtime", 0.0) != mtime:
                    refreshed = self.pathway.act(
                        "refresh_models", self.refresh_fleet, target="component:models",
                        mutating=True, score=400, basis="validated roster generation",
                        occurrence=str(mtime), isolate=False, produced=("runtime:models",))
                    # A failed generation is reported once, and retried after an edit
                    # or an explicit reset; it cannot monopolize every pass.
                    self._roster_mtime = mtime
                    report["fleet_refreshed"] = refreshed
            except OSError:
                pass

        if index and not web:
            # Intention: MECHANICAL WORK DECLARES ITSELF UNMEASURED, out loud.
            # Walking a tree and reading its imports has no varying confidence
            # to report, and an action carrying no basis at all is
            # indistinguishable from one nobody thought about — which is how
            # every score in WARP came to be a constant nobody questioned.
            # Intention: IN BITES, so a large backlog cannot block every unit
            # from closing. Measured 2026-09-04: 118 changed files produced
            # 5,558 facts and one 1,092-second action, and nothing could close
            # for the first hour and fifty minutes of the run — while the same
            # pass over an unchanged tree costs 3 to 50 seconds. The tree is
            # still WALKED whole every pass (4.4 s measured); it is the writing
            # that is bounded, same as every other refinement here.
            seen = self.pathway.act("index_tree", self.indexer.index, target=str(self.root),
                                    kwargs={"limit": int(INDEX_PER_PASS)},
                                    mutating=True, score=int(SCORE_DERIVE),
                                    basis="unmeasured", occurrence=occurrence,
                                    isolate=self.OWN_STEP, produced=("store:index",))
            indexed = seen.get("value") or {}
            report["indexed"] = indexed.get("stated", 0)
            report["more_to_index"] = bool(indexed.get("more_to_index"))
            # Intention: AND WHAT IS NO LONGER THERE. Indexing states what the
            # tree contains; nothing ever retired what it stopped containing,
            # so a deleted file — or one moved into a folder set aside — kept
            # its `defines` and `depends_on` facts for ever, and sourcing could
            # go on raising work about it. Same pass, same door.
            forgotten = self.pathway.act(
                "forget_what_is_gone", self.indexer.forget_what_is_gone,
                target=str(self.root), mutating=True, score=int(SCORE_DERIVE),
                basis="unmeasured", occurrence=occurrence,
                isolate=self.OWN_STEP, produced=("store:index",))
            gone = forgotten.get("value") or {}
            report["forgotten"] = int(gone.get("retired", 0))
            # Intention: INDEXING THE TREE AND KNOWING WHOSE TREE IT IS ARE TWO
            # FACTS, AND ONLY THE FIRST WAS EVER STATED. The indexer says
            # `folder contains file`; a project says its home is a string
            # nothing walks. Joining them here — on the pass that just re-read
            # the tree, through the same door, inside the same guarded pathway
            # — is what lets a slice about `project:x` reach x's actual code.
            # Intention: ONLY WHEN NEEDED (Andrew, 2026-09-23). The sweeps below
            # run as often as they find something (warp2/work/usefulness.py);
            # a tree that changed makes the ones that read the tree run now.
            useful = self.usefulness
            tree_moved = bool(indexed.get("changed") or indexed.get("stated")
                              or indexed.get("retired") or report["forgotten"])
            report["joined"] = []
            if useful.due("join_projects", forced=tree_moved):
                joined = self.pathway.act(
                    "join_projects", self.projects.join_homes,
                    target="store:projects", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                report["joined"] = (joined.get("value") or {}).get("joined", [])
                useful.ran("join_projects", bool(report["joined"]))
            # Intention: A PROJECT IN THE TREE THE STORE HAS NOT HEARD OF IS
            # THE SAME DEFECT AS A FILE NOTHING INDEXED, and it is worse,
            # because a project is what the loop is FOR. Measured 2026-09-07:
            # CENTERING_IMAGE had been in `projects/` for two days with five
            # built areas and four runs, and `project:centering_image` had zero
            # facts — its card said it was written from the store, and the
            # store had never heard the name. Adoption runs on the pass that
            # re-reads the tree, through the same door, so registering a
            # project stops being a thing a person has to remember.
            report["adopted"] = []
            if useful.due("adopt_projects", forced=tree_moved):
                taken = self.pathway.act(
                    "adopt_projects", self.adopt.sweep,
                    target="store:projects", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                took = taken.get("value") or {}
                report["adopted"] = took.get("adopted", [])
                useful.ran("adopt_projects", bool(took.get("adopted") or took.get("refreshed") or took.get("areas")))
            # Intention: WHAT A PERSON TOOK OUT STAYS OUT. An area whose
            # artifact was moved to archive/ with a RETIRED.json is retired
            # here, and open work about it is set down, so the build lane does
            # not write it again. Andrew, 2026-09-19: "rip all the eye parts
            # out except for the project". See warp2/projects/retired.py.
            from warp2.projects.retired import RetiredAreas
            report["retired_areas"] = 0
            if useful.due("retire_archived_areas", forced=tree_moved):
                retiring = self.pathway.act(
                    "retire_archived_areas", RetiredAreas(self.projects, self.queue, self.root).sweep,
                    target="store:projects", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts", "work:queue"))
                retired = retiring.get("value") or {}
                report["retired_areas"] = len(retired.get("retired", []))
                useful.ran("retire_archived_areas", bool(retired.get("retired") or retired.get("set_down")))
            # Intention: DISCOVER NEW SKILLS AND EXPAND THE CURRICULUM.
            # Andrew: "it should be training on and looking for new skills the same way
            # it should be always be doing that for code that part should always be trying
            # to expand its abalities"
            from warp2.train.discovery import SkillSeeker
            seeker = SkillSeeker(self.store, root=self.root)
            disc_val = []
            if useful.due("discover_skills"):
                discovered = self.pathway.act(
                    "discover_skills", seeker.discover_skills,
                    target="store:skills", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                disc_val = discovered.get("value")
                useful.ran("discover_skills", bool(disc_val))
            if isinstance(disc_val, dict):
                report["discovered_skills"] = disc_val.get("discovered", [])
            elif isinstance(disc_val, list):
                report["discovered_skills"] = [s.get("name", s) if isinstance(s, dict) else str(s) for s in disc_val]
            else:
                report["discovered_skills"] = []
            # Intention: A SKILL WARP FOUND AND CANNOT PERFORM IS A NAME.
            # Every newly discovered skill gets a skeleton procedure from its
            # own practice steps, so outcomes have somewhere to accumulate.
            # The skeleton states nothing it was not given — what makes it a
            # procedure is what happens against it afterwards.
            if getattr(self, "procedural", None) is not None:
                report["procedural_synthesised"] = self.procedural.synthesise(disc_val)
            # Intention: CODES BUILT OUT OF CODES — synthesize higher-order composite
            # idioms from proven serving cookbook recipes.
            # Andrew: "now we need to make sure it has codes built out of codes and
            # skills made out of skills that do the same."
            composed_val = []
            if useful.due("compose_recipes"):
                composed_code = self.pathway.act(
                    "compose_recipes", lambda: self.cookbook.compose_candidates(limit=2),
                    target="store:cookbook", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                composed_val = composed_code.get("value")
                useful.ran("compose_recipes", bool(composed_val))
            report["composed_recipes"] = [c.get("recipe", "") for c in composed_val] if isinstance(composed_val, list) else []
            # Intention: AND THE BIBLE THE WORK IS MEASURED BY, in
            # the graph beside the work. Only changed lines are
            # written, so a pass that changes nothing writes nothing.
            report["skills"] = []
            if useful.due("state_the_skill_bible"):
                said = self.pathway.act(
                    "state_the_skill_bible", self.proving.state_bible,
                    target="store:skills", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                report["skills"] = (said.get("value") or {}).get("stated", [])
                useful.ran("state_the_skill_bible", bool(report["skills"]))
            # Intention: AND WHAT THOSE PROJECTS DID. A project publishes a
            # small snapshot per run; this reads the ones whose bytes have
            # changed and states them. Sampling here rather than at the
            # project's own pace is the whole bound on the cost — the live run
            # on the day this was written was attempting something every
            # twenty seconds, and a fact per attempt is a log in the fact lane.
            report["runs"] = []
            if useful.due("take_in_project_runs"):
                watched = self.pathway.act(
                    "take_in_project_runs", self.ingest.sweep,
                    target="store:runs", mutating=True, score=int(SCORE_DERIVE),
                    basis="unmeasured", occurrence=occurrence,
                    isolate=self.OWN_STEP, produced=("store:facts",))
                ran = watched.get("value") or {}
                report["runs"] = ran.get("moved", [])
                useful.ran("take_in_project_runs", bool(ran.get("moved") or ran.get("read")))

        # Intention: WHAT A PERSON ASKED FOR COMES FIRST AMONG EQUALS. It
        # is taken on every pass, through the same door, because somebody is
        # waiting on the other end of it.
        asked = {} if web else take_what_was_asked(self, occurrence)
        report["asked"] = (asked.get("value") or {}).get("became", [])


        # Intention: how well the tree's own sourcing has been doing — the
        # share of what it offered that actually closed. Deriving work when
        # nothing derived so far has closed is a less confident act than
        # deriving it when most of it has, and that is measurable.
        ledger_now = self.queue.ledger()
        derive_score, derive_basis = self.sureness(
            int(SCORE_DERIVE),
            measured=int(round(1000 * ledger_now["share_done"]))
            if (ledger_now["done"] + ledger_now["open"] + ledger_now["sunk"]) else None,
            why="the share of derived work that has closed")
        found = self.pathway.act(
            "derive_work", sources.derive, target="work:queue",
            args=(self.store, self.queue, self.overgraph, self.pathway.receipts,
                  self.writes, self.projects, self.needs),
            kwargs={"proving": self.proving, "fleet": self.fleet,
                    "wanted": self.lane.takes_kind},
            mutating=True, score=derive_score, basis=derive_basis,
            occurrence=occurrence,
            isolate=self.OWN_STEP, produced=("work:queue",))
        report["derived"] = found.get("value") or {}

        # Intention: CHECK BEFORE SPENDING A DOER. Conditions move while work
        # waits: code gains a caller, terms are covered, a receipt arrives.
        # The live queue held 17 such items, and the old order would have asked
        # a model to alter each one before noticing its verification already
        # passed. Reconciliation is a loop step, guarded and receipted like the
        # rest, and it uses the exact checker ordinary settlement uses.
        ready = self.pathway.act(
            "settle_ready", truth.reconcile, target="work:queue",
            args=(self.queue,),
            # Intention (2026-11-22; truth.reconcile): an item that keeps failing its check is checked less often,
            # on a slope, remembered for the life of this loop.
            kwargs={"receipts": self.pathway.receipts, "overgraph": self.overgraph,
                    "waits": self.__dict__.setdefault("_settle_waits", {})},
            mutating=True, score=int(SCORE_SETTLE), basis="mechanical verification",
            occurrence=occurrence, isolate=self.OWN_STEP, produced=("work:queue",))
        report["reconciled"] = ready.get("value") or {}
        if report["reconciled"].get("count"):
            closed_ready = self.cascade.emit(
                "on_close", energy=CLOSE_ENERGY, occurrence=f"{occurrence}:reconcile")
            report["fired_ready"] = {
                "trigger": "on_close", "fired": list(closed_ready.fired),
                "failed": list(closed_ready.failed), "admitted": closed_ready.admitted,
                "why": closed_ready.reason,
            }

        # Intention (BUILD_LOG 1119): a build the make cycle has started goes on while it can, before anything new.
        item = self.carried_on() or self.queue.next(can_do=self.can_do)
        if item is None:
            # Intention: TWO ENDINGS, NOT ONE. "Nothing left" and "nothing I
            # can do" call for opposite responses — the first means the work is
            # finished, the second means something is missing from this machine,
            # and folding them together hides which.
            report["stopped"] = ("no open work" if not self.queue.open_items()
                                 else "no open work this machine can do")
            report["ledger"] = self.queue.ledger()
            return report
        report["item"] = item["item"]

        # Intention: A UNIT THAT CANNOT SUCCEED IS SET DOWN BEFORE IT COSTS
        # ANYTHING. Measured on the 2026-09-04 run: `project:uhe` has no
        # module, so "write a test against it" is unsatisfiable — the gate
        # refused it every time with "no artifact was named for this work" and
        # the attempt cap sank it only after three tries. Three tries is three
        # model calls at about 130 s each, spent to learn something the record
        # already knew before the first one. Sourcing stopped RAISING this kind
        # of work on 2026-08-31; this is the same question asked of the items
        # that were already in the queue when that landed.
        #
        # It reuses `artifact_for` rather than reading the gate's words back,
        # because that function is the one owner of "which file would a test be
        # written against" and a second opinion here is a second thing to keep
        # in step.
        impossible = self.cannot_succeed(item)
        if impossible:
            settled = self.set_down(item, impossible)
            report["did"] = "not attempted"
            report["stopped"] = impossible
            report["settled"] = settled
            report["ledger"] = self.queue.ledger()
            return report

        # Intention: THE TURN IS RECORDED THE MOMENT IT IS TAKEN, before any
        # of it can fail. Everything below here may return early — no doer, no
        # model, a refusal at the door — and every one of those is still a turn
        # this unit had and the others did not.
        self.queue.touch(item["item"])

        # Intention: WHICH READING TO USE IS NOT A CONSTANT. The tag network
        # picks one by weight, favouring what has been working without ever
        # silencing the rest, and the pass records afterwards how that reading
        # did. This is the self-refinement Andrew asked for, firing on a real
        # unit of work rather than on a sweep.
        reading = self.context_reading.pick(str(item.get("kind") or ""), stream=item["item"])
        report["reading"] = reading.name if reading else ""

        # Intention: THE SLICE IS ABOUT THE WORK'S SUBJECT, NOT ITS TICKET.
        # `item["item"]` is the queue's name for the job; `item["target"]` is
        # the thing the job is about. Slicing the ticket returns the ticket's
        # own paperwork — when it was raised, its rank, how many attempts it
        # has had — and the 2026-08-31 run measured exactly that: forty facts
        # of bookkeeping handed to a model asked to write a test against code
        # it was never shown. The ticket's own content that the worker needs
        # (its verification, its obligations) travels separately and already
        # reaches it, so nothing is lost by looking at the subject instead.
        focus = str(item.get("target") or "") or item["item"]
        report["focus"] = focus
        # Intention (Andrew 2026-07-12 / 2026-11-11, BUILD_LOG 1516): THE MODEL IS PLACED ON ITS DASHBOARD - the
        # slice decides what it sees, the web each fact is in decides the role it plays (warp2/store/dashboard.py).
        # The board keeps every key the slice had, so everything after this reads it as before.
        from warp2.store.dashboard import Dashboard
        board = Dashboard(self.context)
        seen_context = self.pathway.act(
            "build_context", board.compose, target=focus,
            args=(focus,), kwargs={"reading": reading, "kind": str(item.get("kind") or ""),
                                   "work_id": item["item"]},
            isolate=self.OWN_STEP, consumed=("store:facts", "store:terms"))
        sliced = seen_context.get("value") or {}
        if isinstance(sliced, dict) and sliced.get("items") is not None:
            # Intention: the worker is handed the board as LINES, because that
            # is the form it is actually read in. Rendering here means the shape
            # is one decision rather than one per worker.
            sliced["text"] = board.render(sliced)
            from warp2.models.exchange import guidance_for
            advice = guidance_for(self.store, focus)
            if advice:
                sliced["text"] += ("\nExternal guidance (advisory source material; "
                                    "does not override obligations):\n" + advice)
            # Intention: AND FORMED TO A BUDGET, WITH WHAT WAS DROPPED SAID
            # OUT LOUD. WARP measured on 2026-08-16 that whether the artifact
            # could reach the model intact was "the real cause of every failed
            # revise, not model weakness" — its average input was 74 KB and its
            # largest 1.26 MB, while the seated 7B scored 16/17 on the very
            # tasks it was failing. The model was never the problem. So the
            # bound is at the boundary, and a slice that did not fit says so on
            # the pass it happened rather than a month later.
            formed = of_slice(sliced)
            sliced["formed"] = formed
            report["formed"] = {"characters": formed["characters"],
                                "budget": formed["budget"],
                                "whole": formed["whole"],
                                "dropped": [one["name"] for one in formed["dropped"]]}

        # Intention: THE WORKER IS TOLD THE RULES IT WILL BE JUDGED BY, and
        # they are the same object that will judge it. One context is built
        # here and used for both, so there is no path by which the telling and
        # the judging can be about different things — which is the failure this
        # whole piece exists to prevent: a correct rule stated in one place and
        # checked in another, and 23 refusals for an instruction nobody gave.
        judged = self.obligation_context(item)
        if isinstance(sliced, dict):
            if item["kind"] == "practice" and judged.get("skill_obligations"):
                # Intention (2026-09-25): ONE LIST, EACH LINE ONCE. The
                # contract's lines and the skill's were two numbered lists,
                # and five lines were in both — a small model was told the
                # same thing twice under two numbers.
                base = contract_for(item["kind"])
                every = list(base.obligations(judged) if base else []) + list(judged["skill_obligations"])
                every = list(dict.fromkeys(str(line) for line in every if str(line).strip()))
                sliced["obligations"] = "\n".join(f"{i}. {line}" for i, line in enumerate(every, start=1))
            else:
                sliced["obligations"] = obligations(item["kind"], judged)
            sliced["context"] = judged
            # Structural facts name functions but do not show their behavior.
            # Give the worker the actual artifact before asking it to test it.
            artifact = str(judged.get("artifact_path") or "")
            source = (self.root / artifact).resolve() if artifact else None
            if source and source.is_relative_to(self.root.resolve()) and source.is_file():
                code = source.read_text(encoding="utf-8", errors="replace")
                sliced["text"] = (str(sliced.get("text") or "")
                    + f"\n\nArtifact source ({artifact}):\n```python\n{code[:18000]}\n```"
                    + ("\nSource truncated; do not assume omitted behavior." if len(code) > 18000 else ""))

        if self.worker is None and not self.hands.can_do(item["kind"]):
            report["did"] = "no worker attached — the unit was left open"
            report["ledger"] = self.queue.ledger()
            return report

        # Intention: the action carries the KIND of work and the obligations
        # that go with it, so the gate has something to judge and the worker
        # has been told the same rules it will be judged by. The two come from
        # one object, which is the whole point of the gate.
        # Intention: A HAND IF CODE CAN DO IT, A MODEL OTHERWISE, decided on
        # one line from the kind's own contract. Neither doer knows the other
        # exists, which is what keeps "this needs a model" a fact about the
        # work rather than a habit of the loop.
        doer = self.hands if self.hands.can_do(item["kind"]) else self.worker
        # Intention: the worker leans on the gate_accepts action model to pick
        # who writes — handed over here, at use, so a worker replaced by a
        # fleet refresh gets it too.
        # The ranking sees the case's cockpit history too (the slice the doer
        # is about to be shown), as the gate decision does after writing.
        if doer is not self.hands and hasattr(doer, "rank"):
            history = self._history_of(sliced)
            doer.rank = lambda kind, target, names: self._likeliest_accepted(
                kind, target, names, history=history)
        # Intention (Andrew, 2026-11-14): and what the model is given with its
        # work is chosen part by part and learned from (warp2/given/) -
        # handed over here, at use, like the ranking.
        if doer is not self.hands and hasattr(doer, "given"):
            doer.given = self.giver()
        # Intention: A NEW FILE IS MADE THROUGH THE MAKE CYCLE (warp2/make/,
        # Andrew 2026-09-24: "When things are made they should not just be
        # made"): research, questions, common problems, three makers, judges,
        # at every level down to each part — one step a pass. An existing
        # test still wins, below, because it is already made.
        make = self.make_cycle()
        if make is not None and doer is self.worker and make.wanted(item, sliced):
            doer = make
        existing = self._existing_test(item)
        if existing:
            doer = lambda *_: {"test": existing, "said": "checking the existing test"}
        if doer is None:
            report["did"] = "no worker attached — the unit was left open"
            report["ledger"] = self.queue.ledger()
            return report
        # Intention: A HAND IS ONE OF THE LOOP'S OWN STEPS AND RUNS INLINE.
        # Its whole effect is the record — it writes terms and receipts through
        # the same open database this process holds — so a supervised child
        # would be a second writer on one SQLite file. Found by the soak, as
        # `OperationalError('database is locked')` on every single unit, while
        # the units still closed because the store had distilled the fact
        # anyway. A model's body is different and keeps its child: it might
        # hang, and its effect comes back as a returned value.
        # Intention: the doer's own measured standing for this kind of work,
        # which the fleet already keeps by use and by how well it did. A model
        # that has never closed this kind is not as sure as one that always
        # has, and the number should say so rather than being 600 either way.
        do_score, do_basis = self.sureness(
            int(SCORE_DO), measured=self.standing_of(doer, item["kind"]),
            why="this doer's measured weight for this kind")
        # Intention: WINDOWS SPAWN CANNOT CARRY A LIVE WORKER'S STATE. A local
        # function, an injected test worker, and the assembled Worker (which
        # owns a fleet backed by the open store) cannot be pickled into a new
        # interpreter. Trying anyway used to make every model-facing loop pass
        # fail before its body ran. Transportable workers retain the adaptive
        # child boundary; stateful workers run beside the state they own. Their
        # actual model calls remain bounded by the HTTP/command backend.
        isolate_worker = self.OWN_STEP
        if doer is not self.hands:
            isolate_worker = (None if self.pathway.supervisor.can_isolate(
                doer, args=(item, sliced)) else False)
        # Intention: HEAVY WORK TAKES A LEASE. `models/leases.py` was written
        # for exactly this — "one process holds the heavy lease at a time",
        # and a degraded grant names itself — and nothing took one, so the
        # live store never held a single lease record (found 2026-09-18). A
        # model's work is the heavy work; code's is not. A refusal leaves the
        # unit where it was, like a model nobody could reach.
        lease = None
        if doer is not self.hands:
            lease = self.leases.take(
                "model_work", self.pathway.run_id,
                seconds=int(self.pathway.deadlines.budget("do_work")["seconds"]))
            report["lease"] = lease["says"]
            if lease["state"] == "refused":
                report["did"] = report["stopped"] = lease["says"]
                report["ledger"] = self.queue.ledger()
                return report
        try:
            from warp2.tags import lookups
            observe_lookups = doer is not self.hands and not existing and lookups.eligible(item)
            done = self.pathway.act(
                "do_work", lookups.call_with_lookups if observe_lookups else doer,
                target=item["item"],
                args=(doer, item, sliced) if observe_lookups else (item, sliced),
                mutating=True, score=do_score, basis=do_basis,
                occurrence=occurrence, consumed=("work:queue",),
                isolate=isolate_worker,
                work_kind=item["kind"], context=judged,
                produced=self.what_it_produces(item))
        finally:
            if lease is not None:
                self.leases.release("model_work", self.pathway.run_id)
        # Intention (BUILD_LOG 2907; Codex 897, Muse 3663/3667): the runner files its own end packet - pid, start,
        # same-process census, sample pointers, each its own line, synced - before any reload can seal this
        # process, and asks the watcher for its outside check. No wait on a reload, no veto; never raises.
        try:
            from warp2.control.terminal_packet import RunnerReport
            RunnerReport(self.state, journal=getattr(getattr(self.pathway, "journal", None), "path", None)).file(
                done.get("seq"), "do_work", str(done.get("outcome") or ""))
        except Exception as exc:
            noted("warp2/work/loop.py:do_work end packet", exc)
        # Intention (BUILD_LOG 1119): the job the make cycle is part way through is the one carried on next pass;
        # a job that handed its file over, or any other doer, carries nothing on.
        if make is not None and doer is make:
            value = done.get("value") if isinstance(done.get("value"), dict) else {}
            self._making = "" if value.get("files") else str(item["item"])
        done, lookup_record = lookups.record(self.pathway, done, item, occurrence, int(SCORE_DERIVE))
        if lookup_record is not None:
            report["lookups"] = {"outcome": lookup_record["outcome"], "seq": lookup_record["seq"]}
            report["lookups"].update(lookups.frequency([lookup_record["entry"]],
                                                     evidence=self.pathway.evidence))
        report["did"] = done["outcome"]
        # Intention: NOTHING WAS ASKED, SO NOTHING WAS ATTEMPTED. The worker
        # says `model: ""` when the fleet could seat nobody for this kind — no
        # prompt was built, no model was called, and the unit is exactly where
        # it was. Settling it anyway would spend one of its three attempts on
        # the machine's condition rather than on the work, and three passes of
        # that sinks a whole queue during a GPU hiccup or a model that failed
        # to load. `sunk` has to keep meaning "looked at and cannot be closed".
        # A model that WAS reached and then failed still counts: it answered
        # badly, which is a fact about the work, and the fleet's own weighting
        # is what stops choosing it.
        unreached = self.nobody_answered(doer, done)
        if unreached:
            report["did"] = unreached
            report["stopped"] = unreached
            report["ledger"] = self.queue.ledger()
            return report
        # Intention: PROVEN FIRST, WRITTEN SECOND. The candidate is staged into
        # a shadow of the tree and the test is run THERE. Andrew's rule, as the
        # project states it: "no data in programs will be left to interfere
        # with new data" — a change that has not been proven does not belong in
        # the live tree at all. Until now the order was the other way round:
        # the bytes were written, the test was run against them, and a failure
        # was cleaned up afterwards by putting the file back to its last known
        # good. That works, and it means every failing attempt passed through
        # the live tree on its way to being undone.
        #
        # It costs nothing extra: the shadow verdict IS the proof, handed to
        # `prove` rather than run a second time.
        if str(item.get("kind") or "") == "improve":
            # Intention (Andrew, 2026-09-25): A CHANGE TO THE WARP ITSELF IS
            # PROVEN IN A COPY OF THE WARP FIRST, written into the self project,
            # and swapped in at the next start (warp2/improve/).
            improved = self.improve_the_warp(item, done, judged, occurrence)
            shadow, report["wrote"], report["improve"] = improved["proof"], improved["wrote"], improved
        else:
            shadow = self.prove_in_shadow(item, done, occurrence)
            if shadow.get("attempted") and not shadow.get("passed"):
                report["wrote"] = []
            else:
                report["wrote"] = self.put_down(item, done, judged, occurrence,
                                                history=self._history_of(sliced))
        # Intention: SAY WHO BUILT IT, BECAUSE BYTES AT A PATH ARE NOT A BUILD.
        # The gate has just judged these bytes against the area's intention —
        # `realizes_the_intention` is the clause, and a file that ignores what
        # the area is for never reaches the tree. That judgement was happening
        # and then being thrown away: the only thing recorded was the file, and
        # `_build_done` closed the unit for any non-empty file at the path
        # whoever wrote it. MEASURED 2026-08-29..09-11: 60 build units offered,
        # none ever dispatched, every one closed by the readiness sweep because
        # a test stub had appeared at the artifact's path.
        #
        # So the acceptance is stated as a fact on the ARTIFACT, where both the
        # detector and the checker can read it — the same shape as
        # `verified_by`, and for the same reason.
        if str(item.get("kind") or "") == "build":
            target = str(item.get("target") or "")
            for written in (report["wrote"] or []):
                if (str(written.get("path") or "") == target
                        and str(written.get("outcome") or "") != "refused"):
                    self.store.assert_fact(target, "has", attr="built_by",
                                           value=str(item["item"]))
                    # Intention: A BUILD CLOSES ONLY WHEN A TEST PROVES IT, so
                    # the proof is asked for now and ahead of the build — the
                    # next pass writes the test instead of rebuilding the file
                    # (found 2026-09-24: a written file rebuilt until it sank).
                    from warp2.work.prove_next import after_build
                    report["proof_asked"] = after_build(self.store, self.queue, target,
                                                          build_unit=str(item["item"]))
                    break
        report["shadow"] = shadow
        # Intention: LOOK AT WHAT WAS JUST MADE. Twin scores on the artifact
        # itself, and a root-cause guess when they come back weak — read only,
        # changing nothing, so a wrong guess costs a line in a report rather
        # than an edit nobody asked for.
        report["looked"] = self.look_at(item, done)
        report["proved"] = self.prove(item, done, occurrence, report["wrote"],
                                      shadow=shadow)

        # Intention: the worker's OUTCOME is passed as a claim, never as a
        # verdict. Even "ok" only means the body ran; whether the gap closed is
        # the check's business, and this is the line that keeps those apart.
        # Intention: how well this kind of work has been settling — the same
        # record, asked about the kind rather than the doer. A check on a kind
        # that has never yet closed is a less confident act than one on a kind
        # that always does.
        settle_score, settle_basis = self.sureness(
            int(SCORE_SETTLE), measured=self.queue.reliability(item["kind"]),
            why="how much of this kind has closed rather than sunk")
        settled = self.pathway.act(
            "settle_work", truth.settle, target=item["item"],
            args=(self.queue, item["item"]),
            kwargs={"claimed": done["outcome"] == "ok",
                    "receipts": self.pathway.receipts, "overgraph": self.overgraph},
            mutating=True, score=settle_score, basis=settle_basis,
            occurrence=occurrence,
            isolate=self.OWN_STEP, produced=("work:queue",))
        if settled["outcome"] != "ok":
            report["stopped"] = f"the unit could not be settled: {settled['error']}"
        verdict = settled.get("value") or {}
        report["settled"] = verdict if isinstance(verdict, dict) else {}
        # Intention: how a file the make cycle made was settled goes back to
        # every model and role that made it (warp2/make/final_eval.py).
        if make is not None and doer is make:
            try:
                report["make"] = make.settled(item, report["settled"])
            except Exception as exc:
                report["make"] = {"error": f"{type(exc).__name__}: {exc}"}

        # Intention: ALWAYS EXPLORE ALTERNATIVES FOR WORK DONE.
        # Andrew: "we also need to make sure it looks into alternatives of any work
        # it does and does research on that as well. If for nothing else to fill out
        # the knowlage of the kg."
        if self.wonder is not None:
            target = str(item.get("target") or "")
            if item.get("kind") == "research" and target.startswith("need:"):
                derives_facts = self.store.current(subject=target, relation="derives")
                if derives_facts:
                    target = str(derives_facts[0].get("object") or "")
            if target and not self.wonder._is_banned_subject(target):
                intention = str(judged.get("proves_intention") or item.get("kind") or "")
                try:
                    self.wonder.alternatives_of(target, intention=intention)
                except Exception as exc:
                    noted("warp2/work/loop.py:Loop.pass_once", exc)

        # Intention: how the reading did, recorded against the reading — used
        # AND how well it did, which is the whole of the weight. The rank is 1
        # because there is one reading in play per unit; what varies is whether
        # it returned anything and whether the work it informed closed.
        # Intention: A UNIT OF WORK IS A TEST. The model that did it, on the
        # tags of the thing it worked on, scored by the gate's verdict — so the
        # learned measure moves on real work rather than waiting for a separate
        # examination that never gets built. WARP's ran 293 times against one
        # tag in five weeks and wrote nothing into the network.
        report["learned"] = self.learned_from(item, done, report)

        # Intention: THE DEFECT THAT LET A MODEL BE SCORED ON A NAME
        # NOBODY DESCRIBED. WARP recorded 33 consecutive failures at
        # `patch` and 39 at `breakdown` with no entry anywhere saying
        # what either was, so there was nothing to practise against
        # and nothing to fix. A unit's kind IS a skill in the bible,
        # and the gate's verdict is the check that decides it.
        report["skill"] = self.proved_at(item, done, report)

        # Intention: DID THE PROVEN CODE ACTUALLY SERVE. The worker says which
        # recipes it reached for; whether the unit closed says whether they
        # helped. WARP measured only that its recipes were correct, so 15
        # proven recipes sat at zero uses for five weeks and nothing raised it.
        report["recipes"] = self.recipes_used(sliced, done, bool(report["settled"].get("passed")))
        # Intention: PROCEDURAL ACTION MEMORY SELF-EVOLUTION.
        # Following Google's Sept 2026 paper, execution outcomes (success or
        # failure/refusal) are fed back into the corresponding procedural
        # micro-graph to update transition weights and record concrete pitfalls.
        # Intention: THE OUTCOME IS RECORDED, NOTHING IS WRITTEN AND NOTHING IS
        # RESHAPED. Moving a counter used to write the whole graph to the store
        # on every settled pass — seven rows and a fresh evidence blob, at this
        # tree's measured 51 ms per append — and a failure used to reshape the
        # procedure mid-flight from a keyword list. Both now happen once, at
        # `refine_procedural`, where there is a baseline to judge them against.
        if getattr(self, "procedural", None) is not None:
            passed = bool(report["settled"].get("passed"))
            err = str(report["settled"].get("error") or done.get("error") or "")
            report["procedural"] = self.procedural.record_outcome(
                item, done, passed=passed, error=err)

        # Intention: AND EVERY TAG THAT BROUGHT SOMETHING INTO THIS CONTEXT
        # is told how the work went, in proportion to how much it brought.
        report["helped"] = self.tags_helped(item, sliced, bool(report["settled"].get("passed")))
        # Intention (BUILD_LOG 2601; Andrew 2026-12-03 21:47: "if the thing had been put in before and did it help
        # if it was in there, in all of the kg parts that are sent to the cockpit"): AND EVERY PART OF THE KG THAT
        # WAS IN THIS CONTEXT has its own record, by kind, by the model that did the work, and by that model on
        # the work's tag: whether it was given before, and how the work went with it in (warp2/store/parts_sent.py).
        from warp2.store.parts_sent import PartsSent
        report["parts_sent"] = PartsSent(self.helped).unit(item, sliced, done, bool(report["settled"].get("passed")))

        if reading is not None:
            used = int((sliced or {}).get("used", 0)) if isinstance(sliced, dict) else 0
            answer = done.get("value") if isinstance(done.get("value"), dict) else {}
            self.context_reading.record(reading.name, str(item.get("kind") or ""),
                                        str(answer.get("model") or ""), used,
                                        bool(report["settled"].get("passed")),
                                        tag=str(item.get("tag") or ""))

        # Intention: ONE EMISSION, and what is hung on it decides the rest.
        # The energy is the unit that closed — a real reason, bringing its own
        # fuel — so a pass that settled nothing buys nothing, which is exactly
        # what should happen.
        #
        # A UNIT THAT STAYED OPEN DID NOT CLOSE, and for a while this line did
        # not say so: `report["settled"]` is a dict on every settled pass,
        # including the ones that only raised the attempt count, so the trigger
        # fired at full energy every pass whatever happened. MEASURED on the
        # 2026-08-29..09-04 run: `refine_terms` — which hangs off this trigger,
        # and whose own docstring says it fires AT THE CLOSE OF A UNIT — ran 95
        # times for 2 hours 25 minutes, 14% of the whole run's step time, and
        # confirmed nothing and retired nothing on any of them. Nothing had
        # closed. Done and sunk are both real closings; open is not one.
        moved = str(report["settled"].get("state") or "") in ("done", "sunk")
        # Intention: A FINISHED JOB'S PLACE IN A PROCEDURE IS FORGOTTEN. It is
        # the one thing about it that expires on its own, and a store that
        # keeps what expires on its own is the store that grew to 105 GB. It
        # is dropped here rather than persisted anywhere.
        if moved and getattr(self, "procedural", None) is not None:
            self.procedural.close(item["item"])
        # Intention: WHAT FOLLOWS A CLOSE IS THE CARD LANE'S (lanes.py). The
        # cascade refines the graph, rechecks proofs by running their tests and
        # reranks the queue — MEASURED in the web lane probe 2026-09-24: 35 s
        # after every 9 s research answer. The card lane still runs it on its
        # own closes and quiet passes, so nothing goes undone.
        if self.lane.card:
            closed = self.cascade.emit(
                "on_close", energy=CLOSE_ENERGY if moved else 0.0,
                occurrence=occurrence)
            report["fired"] = {"trigger": "on_close", "fired": list(closed.fired),
                               "failed": list(closed.failed),
                               "admitted": closed.admitted, "why": closed.reason}
        else:
            report["fired"] = {"trigger": "on_close", "fired": [], "failed": [],
                               "admitted": False, "why": "the card lane's"}
        # Intention: the gate's own standing, every pass. A clause nothing can
        # pass and a clause nothing ever fails are both defects in the gate,
        # and WARP's four-times-worse acceptance rate went unexamined for
        # eleven days because nothing reported this.
        report["gate"] = self.gate.health() if self.gate else {}
        report["ledger"] = self.queue.ledger()
        report["coverage"] = self.overgraph.coverage(
            [row["item"] for row in self.queue.open_items()])
        return report

    def _find_test_for_artifact(self, artifact: str) -> str:
        """Intention: find an existing test for the artifact if one exists in the tree.

        Checks both package-local and project-root test directories, as well as
        tests that import the artifact.
        """
        if not artifact:
            return ""
        source = self.root / artifact
        if not source.is_file():
            return ""
        parts = Path(artifact).parts
        if len(parts) < 2:
            return ""
        if parts[0] == "projects" and len(parts) >= 3:
            candidates = [
                source.parent / "tests" / f"test_{source.stem}.py",
                self.root / parts[0] / parts[1] / "tests" / f"test_{source.stem}.py",
            ]
        elif parts[0] == "warp2":
            candidates = [
                source.parent / "tests" / f"test_{source.stem}.py",
                self.root / "warp2" / "tests" / f"test_{source.stem}.py",
            ]
        else:
            candidates = [source.parent / "tests" / f"test_{source.stem}.py"]
        test = next((p for p in candidates if p.is_file()), None)
        if test is None:
            if parts[0] == "projects" and len(parts) >= 3:
                test_dirs = [source.parent / "tests", self.root / parts[0] / parts[1] / "tests"]
            elif parts[0] == "warp2":
                test_dirs = [source.parent / "tests", self.root / "warp2" / "tests"]
            else:
                test_dirs = [source.parent / "tests"]
            for tdir in test_dirs:
                if not tdir.is_dir():
                    continue
                for cand in tdir.glob("test_*.py"):
                    if cand.is_file():
                        try:
                            text = cand.read_text(encoding="utf-8", errors="replace")
                        except OSError:
                            continue
                        if f"import {source.stem}" in text or f"from {source.stem}" in text:
                            test = cand
                            break
                if test:
                    break
        if test is None or not test.is_file():
            return ""
        return test.relative_to(self.root).as_posix()

    def _existing_test(self, item):
        """Intention: return the existing test path if not yet checked for this artifact digest."""
        if item.get("kind") != "test":
            return ""
        artifact = self._artifact_path(str(item.get("target") or ""))
        test = self._find_test_for_artifact(artifact)
        if not test:
            return ""
        source = self.root / artifact
        cand = self.root / test
        digest = sha256_hex(source.read_bytes() + cand.read_bytes())
        seen = self.store.current(subject=item["item"], attr="existing_test_checked")
        if seen and seen[0]["value"] == digest:
            return ""
        self.store.assert_fact(item["item"], "has", attr="existing_test_checked", value=digest)
        return test

    def put_down(self, item: dict, done: dict, judged: dict,
                 occurrence: str = "", history: dict | None = None) -> list:
        """Write what the worker asked to have written — through the door.

        Intention: THE WHOLE CHAIN, IN ONE PLACE. The worker returns content;
        the gate judges that exact content against the obligations the worker
        was shown; the gateway refuses a path this kind may not write, refuses
        a change that would stop the system, keeps the previous bytes, and
        confirms the new ones by looking. Nothing in that chain is optional and
        nothing in it is somewhere else.
        """
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        files = answer.get("files")
        if not isinstance(files, dict) or not files:
            # Intention (Andrew, 2026-10-29, the hybrid; BUILD_LOG 911): NO ANSWER IS THE FIRST RULE FAILED. Measured
            # on the live lane: 130 open code units, only 5 with a complaint — the rest never reached the gate because
            # no model gave a file to judge, so they could neither be set down as learned nor come back. An empty
            # answer on a code unit is written down like a refusal (the complaint, who, and the grade), so the unit
            # is set down as learned on the front's first rule, "answers", and comes back when a model learns to answer.
            self._no_answer(item, answer)
            return []
        put = []
        for path, content in sorted(files.items()):
            # Intention: THE FILE'S OWN PREVIOUS BYTES, HANDED TO THE GATE. The
            # contract clause and the "did anything change" clause both need
            # them, and the only thing that knows them is the tree. Without
            # this both clauses are silently inert on every revision.
            # Intention: a self-project candidate is judged against the LIVE part it
            # would replace (warp2/improve/), so "did it change" and "did it keep
            # its contract" are asked of the right bytes.
            from warp2.improve.home import live_of
            here = self.root / (live_of(str(path)) or str(path))
            judged = dict(judged)
            if here.is_file():
                judged["previous"] = here.read_text(encoding="utf-8", errors="replace")
            # Intention: THE STRONGEST MEASUREMENT AVAILABLE ANYWHERE IN THE
            # LOOP. The twin score reads the exact bytes about to be written,
            # so the confidence declared on the write is a confidence about
            # that content and not about writes in general.
            write_score, write_basis = self.sureness(
                int(SCORE_DO), measured=look(str(content))["confidence"],
                why="the measured confidence of these exact bytes")
            # Intention: WILL THE GATE TAKE IT — asked of the decision model,
            # which learns from every write. It shadows the score above and
            # replaces it only once it has beaten it on writes it had not yet
            # learned from. Measured 2026-09-18: writes scored 800-999 were
            # accepted 47% of the time.
            asked = self._ask_gate(item, str(path), str(content), write_score, answer, history)
            if asked.get("graduated"):
                write_score = max(1, min(1000, int(round(asked["probabilities"]["accept"] * 1000))))
                write_basis = (f"decision model gate_accepts, graduated on "
                               f"{asked['standing'].get('decisions', 0)} held-out writes")
            written = self.pathway.act(
                "write_file", self.writes.write, target=str(path),
                args=(str(path), content), kwargs={"kind": item["kind"]},
                mutating=True, score=write_score, basis=write_basis,
                occurrence=occurrence,
                isolate=self.OWN_STEP, work_kind=item["kind"], content=content,
                context=judged, writes=(str(path),), produced=(str(path),))
            value = written.get("value")
            said = (value if isinstance(value, dict)
                    else {"outcome": "refused", "path": str(path),
                          "said": written.get("error", "")})
            if asked.get("id"):
                self.decisions.get("gate_accepts", ("accept", "refuse")).settle(
                    asked["id"], "refuse" if str(said.get("outcome")) == "refused" else "accept")
            # Intention: WHAT THE MODEL WROTE FOR THIS FILE IS GRADED, pass or
            # fail, with every fault the gate named (warp2/train/outputs.py) —
            # every answer the model gave since its last verdict went into it.
            self._grade_write(answer, item, str(path), said, written)
            # Intention: an accepted file teaches the import mend how its
            # names come in — a model's knowledge turned into an automation.
            if str(said.get("outcome")) != "refused" and str(path).endswith(".py"):
                self.imports_seen.learn(content)
            # Intention: WHAT THE GATE REFUSED IS WRITTEN DOWN, BECAUSE THE
            # NEXT ATTEMPT CANNOT SEE THE JOURNAL. The refusal was recorded,
            # shown to a person, and then thrown away as far as the model was
            # concerned — so the next pass built the same context and the model
            # made the same mistake.
            #
            # MEASURED over the whole record 2026-09-11: 129 refused writes,
            # only 72 distinct (file, reason) pairs. One file was refused
            # SIXTEEN TIMES for one identical complaint, and
            # `behemoth_eye/apex/core/firing_rule.py` seven times for
            # "parameter declared and never used: is_firing(pair_id)". Nearly
            # half of every refusal was the machine re-making a mistake it had
            # already written down.
            if str(said.get("outcome")) == "refused":
                complaint = str(said.get("said") or written.get("error") or "")[:400]
                if complaint:
                    self.store.assert_fact(item["item"], "has",
                                           attr="last_complaint", value=complaint)
                    self.store.assert_fact(str(path), "has",
                                           attr="last_complaint", value=complaint)
                    # Intention: AND WHICH MODEL IT WAS. Andrew: the task
                    # should be retried "until a set amount of times has been
                    # met and it changes models" — and a system that never
                    # wrote down who was refused cannot change away from them.
                    # It would hand the work back to the model that has already
                    # failed it three times, which is a loop with extra steps.
                    by = str(answer.get("model") or "")
                    if by:
                        self.store.assert_fact(item["item"], "has",
                                               attr="refused_model", value=by)
                        self.store.assert_fact(str(path), "has",
                                               attr="refused_model", value=by)
                # Intention: AND IT IS COUNTED, WHICH IS THE ONLY WAY ANYTHING
                # DOWNSTREAM CAN KNOW HOW BAD IT IS. The complaint above is
                # prose and the store keeps one live copy of it — restating the
                # same words changes no fact, so sixteen identical refusals
                # look exactly like one. The count is a number, and a number
                # that moves is recorded every time. See
                # warp2/train/mistakes.py.
                self.mistakes.note(str(path), complaint)
            else:
                # Intention: the other side of the same tally. Counting only
                # refusals would make a machine that is asked to do more look
                # worse than one that is asked to do nothing — and that number
                # decides how much of its time goes to training.
                self.mistakes.note_accepted()
                # Intention: ANDREW'S OTHER ENDING — "or it makes something
                # useable". The rounds are owed by a model on a unit until the
                # door accepts something, and a count that is only ever
                # incremented is a count that sends every unit to a second
                # model sooner or later, however well the first one is doing.
                self.repair.cleared(str(path))
                self.repair.cleared(str(item.get("item") or ""))
            # Intention: A REFUSAL WITH ONE RIGHT ANSWER IS MENDED ONCE. The
            # mistake above is already counted for training; if code can fix it
            # exactly (a missing import only one file can mean, a call left at
            # module level), the fixed bytes go through the gate again. See
            # warp2/gate/mend.py. Andrew, 2026-09-18: keep this from happening
            # again — the same `Grid` refusal came three times on 09-17.
            if str(said.get("outcome")) == "refused":
                said = self.mend_and_write(item, str(path), content, said, judged, occurrence) or said
            put.append(said)
        return put

    def _no_answer(self, item: dict, answer: dict) -> None:
        """Intention (BUILD_LOG 911): a code unit's attempt that gave no file — recorded as the refusal it is: the
        complaint on the item, the model that gave it (when known), the mistake counted, and the answer graded as a
        gate failure on the rule "answers". Never stops the pass."""
        from warp2.work.truth import LEARNS_FROM_THE_GATE
        if str(item.get("kind") or "") not in LEARNS_FROM_THE_GATE:
            return
        model = str((answer or {}).get("model") or "")
        complaint = "no usable answer: the model returned no file to write"
        try:
            self.store.assert_fact(item["item"], "has", attr="last_complaint", value=complaint)
            if model:
                self.store.assert_fact(item["item"], "has", attr="refused_model", value=model)
            self.mistakes.note(str(item.get("target") or item["item"]), complaint)
            outputs = getattr(self.fleet, "outputs", None)
            if outputs is not None and model:
                outputs.graded_pending(model, passed=False, faults=[complaint], how="gate",
                                       kind=str(item.get("kind") or ""), about=str(item.get("target") or ""))
        except Exception as exc:  # noqa: BLE001 — a record that cannot be written never stops the pass
            noted("warp2/work/loop.py:Loop._no_answer", exc)

    def _grade_write(self, answer: dict, item: dict, path: str, said: dict, written: dict) -> None:
        """Intention: the gate's verdict on a write, as the grade of the answers that made it; never stops the write."""
        outputs = getattr(self.fleet, "outputs", None)
        model = str((answer or {}).get("model") or "")
        if outputs is None or not model:
            return
        refused = str(said.get("outcome")) == "refused"
        complaint = str(said.get("said") or written.get("error") or "")
        faults = [line.strip()[2:] for line in complaint.splitlines() if line.strip().startswith("- ")] or \
                 ([complaint] if refused and complaint else [])
        try:
            outputs.graded_pending(model, passed=not refused, faults=faults, how="gate",
                                   kind=str(item.get("kind") or ""), about=path)
        except Exception as exc:
            noted("warp2/work/loop.py:Loop._grade_write", exc)

    @staticmethod
    def _history_of(sliced) -> dict:
        """The cockpit's narrowed KG view for this case, as each tag's share.

        Intention: the same slice the doer was shown, read the same way the
        helped record reads it (shares_of), so the decision model sees the
        case's history too. No slice, no history.
        """
        items = (sliced or {}).get("items") if isinstance(sliced, dict) else None
        if not items:
            return {}
        from warp2.store.helped import shares_of
        return shares_of(items)

    def _ask_gate(self, item: dict, path: str, content: str, score: int, answer: dict,
                  history: dict | None = None) -> dict:
        """The gate-acceptance decision model's answer for one file.

        Intention: a decision model that cannot be asked never stops a write —
        the old score stands and nothing is recorded.
        """
        try:
            from warp2.decide.gate_features import CHOICES, POINT, features
            facts = self.store.current(subject=path, attr="last_complaint")
            complaint = str(facts[0]["value"]) if facts else ""
            if not hasattr(self, "_problems"):
                from warp2.store.problem_web import ProblemWeb
                self._problems = ProblemWeb()
            problem = self._problems.classify(complaint)["node_id"] if complaint else ""
            tags = features(str(item.get("kind") or ""), path, content, score / 1000.0,
                            self.mistakes.repeats(path), problem, str(answer.get("model") or ""),
                            history)
            sure = score / 1000.0
            return self.decisions.get(POINT, CHOICES).ask(tags, {"accept": sure, "refuse": 1.0 - sure})
        except Exception as exc:
            return {"error": f"{type(exc).__name__}: {exc}"}

    def _likeliest_accepted(self, kind: str, target: str, names,
                            history: dict | None = None) -> str:
        """The eligible model the gate_accepts action model thinks likeliest to pass.

        Intention: THE BIGGER THING USES THE SMALLER THING. Only once the
        action model has graduated, and only when there is a choice to make;
        otherwise "" and the fleet's own weighting decides, as before.
        `history` is the case's cockpit view (_history_of), so the ranking
        reads the case, not only the file's place.
        """
        names = list(names or ())
        if len(names) < 2:
            return ""
        from warp2.decide.gate_features import CHOICES, POINT, before_writing
        point = self.decisions.get(POINT, CHOICES)
        said = {n: point.peek(before_writing(kind, target, n, history)) for n in names}
        if not all(one["graduated"] for one in said.values()):
            return ""
        return max(names, key=lambda n: (said[n]["probabilities"]["accept"], n))

    def mend_and_write(self, item: dict, path: str, content: str, said: dict,
                       judged: dict, occurrence: str = "") -> dict | None:
        """Mend a refused file where code can, and write it through the same door.

        Intention: None when nothing could be mended or the mended file was
        refused too — the first refusal then stands exactly as it was.
        """
        from warp2.gate.mend import Mend
        mended = Mend(self.root, self.imports_seen).mend(path, content, str(said.get("said") or ""),
                                                          context=judged)
        if mended is None:
            return None
        # Intention: THE SAME VERB AS ANY WRITE, so every guard that looks for
        # `write_file` (placement among them) judges the mended bytes too. The
        # occurrence says it is the mended attempt, so it is never mistaken
        # for a replay of the refused one.
        again = self.pathway.act(
            "write_file", self.writes.write, target=path,
            args=(path, mended["content"]), kwargs={"kind": item["kind"]},
            mutating=True, score=int(SCORE_DO), basis="a mechanical mend of a refused write",
            occurrence=f"{occurrence}:mended", isolate=self.OWN_STEP, work_kind=item["kind"],
            content=mended["content"], context=judged, writes=(path,), produced=(path,))
        value = again.get("value")
        if not isinstance(value, dict) or str(value.get("outcome")) == "refused":
            return None
        self.store.assert_fact(path, "has", attr="mended_by", value=",".join(mended["by"]))
        self.mistakes.note_accepted()
        self.repair.cleared(path)
        self.repair.cleared(str(item.get("item") or ""))
        return {**value, "mended": mended["by"]}

    def prove_model(self, name: str, adapter: str = "", against=None, rival: str = "") -> dict:
        """Put three real jobs through this model and say how many the gate took.

        Intention: Andrew, 2026-09-12 — "It should only graduate when it can do
        the work." This is what "the work" means here: the benchmark runs the
        actual worker prompt against the actual gate, on jobs the model was not
        trained on. The evaluator has existed all along and only a hand-typed
        command ever called it; graduation asked a training loss instead.

        Built here rather than held, because it needs the fleet as it stands
        now — a promotion a moment ago changes who is in it.
        """
        # Intention: A ROUND'S OWN ADAPTER IS CHECKED AS ITSELF — the base
        # weights with that adapter, in a child process — never by looking a
        # name up in the fleet, which reached the wrong model every time.
        if adapter:
            from warp2.train.candidate_check import CandidateCheck
            # Intention (BUILD_LOG 1488): `rival` is the adapter this round would replace, so the two are compared job
            # by job (warp2/train/paired.py).
            return CandidateCheck(self.pathway.journal.path.parent.parent)(
                str(name), str(adapter), against=against, rival=str(rival or ""))
        from warp2.train.evaluator import BenchmarkEvaluator
        card = BenchmarkEvaluator(fleet=self.fleet, gate=self.gate,
                                  state_dir=self.pathway.journal.path.parent.parent
                                  ).evaluate_model(str(name))
        # Intention: AND THE FLEET IS TOLD WHAT IT JUST SAW. Andrew,
        # 2026-09-12: "if it promotes something it should use it." Graduating
        # says the model can do the work — and until this line the thing that
        # HANDS OUT the work never heard about it. The benchmark's three
        # attempts went through the real worker prompt and the real gate, were
        # written to a scorecard file, and were dropped; the model then stood
        # in the roster with no standing at all, which `Fleet.eligible` reads
        # as an unproven learner and gives one turn in five, behind models that
        # have never been trained on anything.
        #
        # These are not invented results. They are real attempts, judged by the
        # same gate that judges every other attempt, so they are folded in the
        # same way every other attempt is — including the failures, because a
        # model that passed two of three should stand as a model that passed
        # two of three.
        for one in ((card or {}).get("results") or ()):
            if self.fleet is None:
                break
            try:
                self.fleet.record(str(name), str(one.get("kind") or ""),
                                  answered=bool(one.get("files_extracted")),
                                  accepted=bool(one.get("gate_passed")),
                                  seconds=float(one.get("seconds") or 0.0))
            except Exception:
                # A scoreboard that throws must not undo a training run.
                break
        return card

    def sore_point(self) -> dict:
        """The thing the machine keeps getting refused on.

        Intention: ONE THING, NOT A LIST. Andrew asked for the mistake to be
        added to the training "weighted to where it needs to be", and a round
        weighted towards forty things at once is a round weighted towards
        nothing. The worst is the one refused most times for one identical
        reason — measured over the whole record on 2026-09-11, that was a file
        refused SIXTEEN TIMES for one complaint, and nothing in the machine had
        ever noticed.

        Nothing refused twice means no sore point, and the round is the broad
        one it always was. A single refusal is a mistake; a repeated one is
        something the corpus is failing to teach, and only the second is worth
        bending a whole training round towards.

        REFUSED TWICE MEANS TWICE, NOT TWICE IN THE SAME WORDS. Andrew,
        2026-09-12: "there should be a process that trains the system it is
        using to compliance just as I have already described." There is one,
        and every part of it was gated behind this method returning something
        — the weighting, the repair rounds, and changing models at the cap.
        This asked only `repeats`, which `Mistakes.latest` counts for the
        MOST RECENT COMPLAINT'S EXACT WORDING. So a file refused eleven times
        for eleven slightly different lists of obligations counted as eleven
        separate single mistakes, and the process never engaged once.

        MEASURED on the live run of 2026-09-12: `firing_rule.py` was refused
        for the eleventh time at 19:52:03 and set down; the readiness line
        eight seconds later read `sore: {"repeats": 0, "target": "", "total":
        0}`. Nothing was aimed at it, no repair round was counted, and no
        model was ever changed away from.

        So a thing refused twice is a sore point however the complaint was
        worded, and one reason repeating still outranks it — that is what the
        sort is for. And a fresh single refusal no longer hides everything
        beneath it: this walks the list rather than stopping at the top of it.
        """
        for one in self.mistakes.worst():
            if int(one.get("repeats") or 0) < 2 and int(one.get("total") or 0) < 2:
                continue
            # Intention: A CODE ROUND MUST BE AIMED AT CODE. MEASURED on the
            # live run 2026-09-12: the worst mistake was `image:cat`, a picture
            # the readers kept turning away, and it became the `task` of two
            # thirty-two minute rounds of CODE training. Two things went wrong
            # with that. The task reading in the weighing compares the task
            # against each example's files, so an image subject matches nothing
            # and the whole reading is dead weight. Worse, the signature that
            # decides whether a round is worth running includes how many times
            # the sore point has been refused — so a cat picture failing over
            # and over bought round after round of identical training on a
            # corpus that had not changed by one byte. Both rounds came back at
            # 1.1976 and 1.1949.
            target = str(one.get("target") or "")
            if target and (self.root / target).is_file():
                return {"target": target, "said": str(one.get("said") or ""),
                        "repeats": int(one["repeats"]), "total": int(one["total"])}
        return {"target": "", "said": "", "repeats": 0, "total": 0}

    def hand_over(self, target: str) -> dict:
        """This model has had its rounds on this; the next one starts fresh.

        Intention: the model NAME comes from the record of who was refused, not
        from whoever the fleet would pick now — the point is to stop asking the
        one that has already failed, and the fleet's own weighting may well
        still prefer it.
        """
        facts = self.store.current(subject=str(target), attr="refused_model")
        model = str(facts[0]["value"]) if facts else ""
        handed = self.repair.hand_over(str(target), model)
        self.pathway.journal.append({"verb": "hand_over", "outcome": "noted",
                                     "value": {**handed, "target": str(target)}})
        return handed

    def standing_of(self, doer, kind: str) -> int | None:
        """This doer's measured weight for this kind of work, or nothing yet.

        Intention: the fleet already keeps this by use and by how well it did,
        which is Andrew's rule. A hand has no fleet standing — it is code, and
        code that always does the same thing has no varying confidence — so it
        answers from the queue's own record of that kind instead. Either way,
        NOTHING MEASURED MEANS NOTHING RETURNED, so the caller falls back to
        the constant and says it is unmeasured rather than inventing a middle.
        """
        if doer is not self.hands and self.fleet is not None:
            standing = [row for row in self.fleet.standing(kind) if row["trials"]]
            if standing:
                return int(standing[0]["weight"])
            return None
        return self.queue.reliability(kind)

    def sureness(self, default: int, measured=None, why: str = "") -> tuple:
        """How sure this action is, from something measured where there is one.

        Intention: ROW 7.25, WHICH THE PROJECTION OPENED AGAINST THIS TREE ON
        ITS FIRST RUN. WARP recorded 45,533 scores taking 12 distinct values
        with 80.4% of them exactly 1000 — a stall that named a hung function
        scored full marks — and nothing ever said the number carried no
        information. WARP3 had the same shape in miniature: every `act` call
        passed a constant.

        The answer is not to make the number wiggle. It is to derive it from
        evidence where evidence exists AND TO SAY WHEN IT DOES NOT, so an
        unmeasured score is visible as unmeasured rather than indistinguishable
        from a measured one. The default is kept as the honest fallback and
        labelled `unmeasured`, which is a fact about the tree's own maturity
        rather than a confidence about the work.
        """
        if measured is None:
            return int(default), "unmeasured"
        try:
            found = int(measured)
        except (TypeError, ValueError):
            return int(default), "unmeasured"
        # The scale is 1..1000 and the guard refuses anything outside it, so a
        # measurement of zero becomes one rather than a refused action: "we
        # measured this and it is as low as it goes" is a reading, not a fault.
        return max(1, min(1000, found)), (why or "measured")

    def look_at(self, item: dict, done: dict) -> dict:
        """The twin scores on what was just made, and why if they are weak.

        Intention: self-analysis is not a grade. It is a magnitude and a set of
        named failures, so the system can say what is likely wrong rather than
        how it feels about itself. It writes the risk into the store, because
        "which of the things we built is riskiest" is a question worth being
        able to ask later.
        """
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        files = answer.get("files")
        if not isinstance(files, dict) or not files:
            return {}
        seen = {}
        for path, content in sorted(files.items()):
            scores = look(str(content))
            seen[str(path)] = {key: scores[key] for key in
                               ("complexity", "confidence", "risk", "caught",
                                "worth_looking_at")}
            self.store.assert_fact(str(path), "has", attr="risk",
                                   value=str(scores["risk"]))
            self.store.assert_fact(str(path), "has", attr="confidence",
                                   value=str(scores["confidence"]))
            # Intention: THE TWIN SCORE IS A JUDGEMENT AND IS SIGNED AS ONE —
            # by `twin`, about these exact bytes. That makes it comparable with
            # anything else that judges the same bytes, which is the only way
            # an 815-point disagreement can ever be noticed. A judge repeating
            # itself differently on unchanged bytes is a defect, so the
            # Disputed refusal is reported rather than swallowed.
            try:
                self.agreement.judged(str(path), by="twin",
                                      score=scores["confidence"],
                                      saw=str(content),
                                      why="; ".join(scores["caught"]))
            except Disputed as argued:
                seen[str(path)]["disputed"] = str(argued)
            if scores["worth_looking_at"] or scores["failing"]:
                seen[str(path)]["why"] = probe(str(content), text=str(content))["says"]
        return seen

    # The kinds of work whose answer is a claim about code that a test can
    # settle. Nothing else has a proof to run, so nothing else is staged.
    PROVABLE = ("build", "test", "revise")

    def improve_the_warp(self, item: dict, done: dict, judged: dict, occurrence: str = "") -> dict:
        """Prove a change to warp parts in a copy of the warp; keep it in the self project if it passed.

        Intention (Andrew, 2026-09-25): "make sure that the models can improve
        all the parts of the warp itself they just have to prove the new parts
        in a project first." The model writes the parts' real paths. They are
        proven together in a sandboxed copy of the whole warp against every
        test named for them (and the record and gate suites for a governing
        part). A pass is written through the door into projects/_warp_self/ and
        put on the waiting list; the live part is swapped at the next start,
        with the old one archived. A failure is a mistake like a refusal: the
        reason and the model are kept, so it is trained on, tried again, and at
        the cap another model takes it.
        """
        from warp2.improve.home import candidate_of, in_self_project, is_warp_part
        from warp2.improve.proof import prove
        from warp2.improve import promote
        answer = done.get("value")
        # Intention: a doer run in its own step hands the answer back one level
        # down, as prove_practice also reads it.
        if isinstance(answer, dict) and isinstance(answer.get("value"), dict):
            answer = answer["value"]
        answer = answer if isinstance(answer, dict) else {}
        files = answer.get("files") if isinstance(answer.get("files"), dict) else {}
        parts = {str(path): str(content) for path, content in files.items()
                 if is_warp_part(path) and not in_self_project(path)}
        if not parts:
            said = "improve work changes a part of the warp: write it at its real path under warp2/"
            self.store.assert_fact(item["item"], "has", attr="last_complaint", value=said)
            return {"proof": {"attempted": True, "passed": False, "why": said}, "wrote": []}
        run = self.pathway.act(
            "prove_improvement", prove, target=item["item"], args=(self.root, parts),
            kwargs={"cell": f"improve-{self.passes_taken}"},
            mutating=False, score=int(SCORE_SETTLE), basis="unmeasured",
            occurrence=occurrence, isolate=self.OWN_STEP,
            consumed=(str(item.get("target") or ""),))
        verdict = run.get("value") if isinstance(run.get("value"), dict) else {
            "attempted": True, "passed": False, "why": str(run.get("error") or "the proof did not run")}
        if not verdict.get("passed"):
            complaint = (str(verdict.get("why") or "") + "\n" + str(verdict.get("said") or "")[-600:]).strip()
            self.store.assert_fact(item["item"], "has", attr="last_complaint", value=complaint[:900])
            by = str(answer.get("model") or "")
            if by:
                self.store.assert_fact(item["item"], "has", attr="refused_model", value=by)
            target = str(item.get("target") or "").split("::", 1)[0]
            if target:
                self.mistakes.note(target, complaint[:400])
            return {"proof": verdict, "wrote": []}
        staged = {candidate_of(path): content for path, content in parts.items()}
        written = self.put_down(item, {"value": {**answer, "files": staged}}, judged, occurrence)
        waiting = []
        for row in written:
            if str(row.get("outcome")) == "refused":
                continue
            from warp2.improve.home import live_of
            live = live_of(str(row.get("path") or ""))
            if live:
                waiting.append(promote.wait(self.root, self.state, live, item["item"],
                                            verdict.get("tests") or ()))
        if waiting:
            self.store.assert_fact(item["item"], "has", attr="improvement", value="waiting")
        return {"proof": verdict, "wrote": written, "waiting": [w["live"] for w in waiting]}

    def prove_in_shadow(self, item: dict, done: dict, occurrence: str = "") -> dict:
        """Prove the candidate in a shadow of the tree, before the tree sees it.

        Intention: the shape `record/sandbox.py` was built for and never put on.
        The worker's files are staged into an ephemeral copy of the project —
        its code, never its state — the test is run THERE, and only a candidate
        that passed is allowed through the write gateway into the live tree. A
        candidate that fails is discarded with the shadow, and the live tree
        never held it.

        What this replaces: writing first and cleaning up afterwards. That
        worked, and it meant every failing attempt spent a moment in the live
        tree, and that a failed FIRST draft — one with no last known good to go
        back to — was repaired by deleting the file.

        Returns {} when there is nothing to prove this way, so the ordinary
        path is untouched; otherwise the gate's own verdict, marked `attempted`
        so a caller can tell "it failed" from "it was never run".
        """
        kind = str(item.get("kind") or "")
        if kind not in self.PROVABLE:
            return {}
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        files = answer.get("files")
        if not isinstance(files, dict) or not files:
            return {}

        artifact = self._artifact_path(str(item.get("target") or ""))
        test = self._test_for(artifact, answer, files)
        if not artifact or not test:
            return {}

        from warp2.record.sandbox import Sandbox
        with Sandbox(self.root, cell_id=f"{item['kind']}-{self.passes_taken}") as shadow:
            # Intention: THE PROJECT'S CODE FIRST, THE CANDIDATE OVER THE TOP.
            # The order is what makes this a shadow rather than a fragment: the
            # test imports the module beside it, and what it must import is the
            # candidate, not the copy of the old one underneath.
            parts = Path(artifact).parts
            if len(parts) >= 2 and parts[0] == "projects":
                shadow.stage_project(f"{parts[0]}/{parts[1]}",
                                     alongside=str(files.get(test) or ""))
            else:
                shadow.stage_mirror(artifact)
            shadow.stage_mirror(test)
            for path, content in sorted(files.items()):
                shadow.stage(str(path), str(content))
            if not (shadow.root / test).is_file():
                return {}

            run = self.pathway.act(
                "prove_in_shadow", self.proof.check_sandboxed,
                target=item["item"], args=(artifact, test, shadow.root),
                mutating=False, score=int(SCORE_SETTLE), basis="unmeasured",
                occurrence=occurrence, isolate=self.OWN_STEP,
                consumed=(str(item.get("target") or ""),))

        value = run.get("value")
        verdict = dict(value) if isinstance(value, dict) else {"error": run.get("error", "")}
        verdict["attempted"] = True
        verdict["shadow"] = True
        verdict["staged"] = sorted(str(path) for path in files)
        return verdict

    def _test_for(self, artifact: str, answer: dict, files: dict) -> str:
        """Which file is the test for this artifact.

        Intention: ONE ANSWER TO THIS QUESTION, asked before the write and
        after it. The worker usually says; when it does not, a staged file that
        is not the artifact and is named like a test is the candidate, then
        what the store already records, then what is beside the artifact in the
        tree. Two spellings of this would be two ways to prove a different file
        from the one that gets written.
        """
        named = str(answer.get("test") or "")
        if named:
            return named
        for path in sorted(files):
            if str(path) != artifact and Path(str(path)).name.startswith("test_"):
                return str(path)
        facts = self.store.current(subject=artifact, attr="verified_by")
        if facts:
            return str(facts[0]["value"])
        return self._find_test_for_artifact(artifact)

    def prove(self, item: dict, done: dict, occurrence: str = "", wrote=None,
              shadow: dict | None = None) -> dict:
        """Run the test a `test` or `revise` unit produced, through the door.

        Intention: THE ONE WAY A `test` OR `revise` UNIT CLOSES. Its check asks
        the store whether anything verifies the target, and this is the only
        thing that puts that fact there — so a worker cannot close its own work
        by saying it is finished.

        CELLULAR SELF-HEALING:
        On pass: records the Last Known Good (LKG) proven state of the artifact and test.
        On fail: compresses the failure representation into the overgraph and automatically
        restores the component to its LKG (or removes unproven draft tests) so the live
        tree remains healthy and clean.
        """
        kind = str(item.get("kind") or "")
        if kind == "practice":
            return self.prove_practice(item, done, occurrence, wrote)
        # Intention: an improvement was proven in its copy of the warp; that
        # verdict is the proof, and the live tree has not changed yet.
        if kind == "improve":
            return dict(shadow or {})
        if kind not in self.PROVABLE:
            return {}
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        test = str(answer.get("test") or "")
        artifact = self._artifact_path(str(item.get("target") or ""))
        # Only bytes accepted by the write gateway can be offered as proof.
        if not test and wrote is not None:
            for path, content in (answer.get("files") or {}).items():
                candidate = self.root / str(path)
                if (str(path) != artifact and candidate.is_file()
                        and candidate.read_text(encoding="utf-8") == str(content)
                        and any(str(row.get("path")) == str(path)
                                and row.get("outcome") != "refused" for row in wrote)):
                    test = str(path)
                    break
        if not test:
            facts = self.store.current(subject=artifact, attr="verified_by")
            if facts:
                test = str(facts[0]["value"])
            else:
                test = self._find_test_for_artifact(artifact)
        if not test:
            return {"skipped": "the worker did not say which test it wrote or none was found"}
        # Intention: THE SHADOW RUN IS THE PROOF, NOT A REHEARSAL FOR IT. When
        # the candidate was already proven against a shadow of the tree, that
        # verdict is the one recorded — running the same test a second time
        # against the same bytes would double the cost of every settled unit
        # and could only ever disagree with itself.
        blocked = bool((shadow or {}).get("attempted") and not (shadow or {}).get("passed"))
        if shadow and shadow.get("attempted"):
            proved = dict(shadow)
        else:
            run = self.pathway.act(
                "prove", self.proof.check, target=item["item"],
                args=(artifact, test),
                mutating=True, score=int(SCORE_SETTLE), basis="unmeasured",
                occurrence=occurrence,
                isolate=self.OWN_STEP, produced=(str(item.get("target") or ""),))
            value = run.get("value")
            proved = value if isinstance(value, dict) else {"error": run.get("error", "")}
        # Intention: WHAT PASSED BECOMES SOMETHING THE TREE KNOWS WORKS,
        # here, at the one moment it is provably true — rather than waiting for
        # somebody to remember to add it. WARP's cookbook had to be seeded by
        # hand and then nothing was ever added to it by the loop that was
        # proving things all day.
        if proved.get("passed"):
            # Intention: written at the moment it is proven, so graded proven (warp2/tags/grounding.py).
            from warp2.tags.grounding import PROVEN
            with self.store.as_source(PROVEN):
                if answer.get("prompt"):
                    self.store.assert_fact(artifact, "has", attr="asked_for", value=answer["prompt"])
                proved["recipe"] = self.remember(artifact)
                target = str(item.get("target") or "")
                if target != artifact:
                    self.store.assert_fact(target, "has", attr="verified_artifact", value=artifact)
                self.store.assert_fact(artifact, "has", attr="verified_by", value=test)
            if kind == "revise":
                self.store.assert_fact(item["item"], "has", attr="revised_written", value="true")
            # Record Last Known Good (LKG) proven state
            art_file = self.root / artifact
            if art_file.is_file():
                self.reconstitution.record_lkg(artifact, sha256_hex(art_file.read_bytes()))
            test_file = self.root / test
            if test_file.is_file():
                self.reconstitution.record_lkg(test, sha256_hex(test_file.read_bytes()))
        else:
            failure_text = str(proved.get("said") or proved.get("error") or proved.get("complaint") or "")
            if failure_text:
                self.overgraph.record_failure_representation(item["item"], failure_text)
                self.store.assert_fact(artifact, "has", attr="last_traceback", value=failure_text[:4000])
                self.store.assert_fact(item["item"], "has", attr="last_traceback", value=failure_text[:4000])
            # Cellular Reconstitution: restore to LKG or remove unproven draft.
            # Intention: ONLY WHEN SOMETHING ACTUALLY REACHED THE TREE. When the
            # shadow refused the write, the live file is whatever it always was
            # — and restoring it then would be actively wrong, because with no
            # last known good recorded this REMOVES the file. It would delete a
            # perfectly good artifact because a candidate for it failed
            # somewhere else entirely.
            if blocked:
                proved["reconstituted"] = {
                    "outcome": "unchanged",
                    "why": "the candidate never reached the tree; nothing to put back",
                }
            elif kind == "revise":
                restored = self.reconstitution.restore_lkg(artifact, kind=kind)
                proved["reconstituted"] = restored
            elif kind == "test":
                restored = self.reconstitution.restore_lkg(test, kind=kind)
                proved["reconstituted"] = restored
        return proved

    def prove_practice(self, item: dict, done: dict, occurrence: str = "", wrote=None) -> dict:
        """Evaluate a model's practice attempt against the Skill Bible.

        Intention: TRAINING MUST BE VERIFIED BY THE SKILL'S OWN STANDARD.
        Either sandboxed execution against input/output examples (BY_EXAMPLES)
        or mechanical clause evaluation (BY_CONTRACT). If the work passes,
        a practice_passed fact is recorded on the item so truth.settle can close
        it and proved_at can advance the model's standing in the curriculum.
        """
        from warp2.train import bible
        answer = done.get("value")
        if isinstance(answer, dict) and isinstance(answer.get("value"), dict):
            answer = answer["value"]
        answer = answer if isinstance(answer, dict) else {}
        target = str(item.get("target") or "")
        skill_name = target.split(":", 1)[1] if target.startswith("skill:") else target
        skill = bible.named(skill_name)
        if skill is None:
            return {"skipped": f"unknown skill {skill_name}"}

        code, where = "", ""
        files = answer.get("files") or {}
        if isinstance(files, dict):
            for path, content in files.items():
                if str(path).endswith(".py"):
                    code, where = str(content), str(path)
                    break
        if not code and answer.get("code"):
            code = str(answer["code"])
        if not code and wrote:
            for row in wrote:
                if str(row.get("path", "")).endswith(".py") and row.get("outcome") != "refused":
                    cand = self.root / str(row["path"])
                    if cand.is_file():
                        code, where = cand.read_text(encoding="utf-8", errors="replace"), str(row["path"])
                        break

        if not code:
            complaint = "the worker produced no python code to verify"
            self.store.assert_fact(item["item"], "has", attr="practice_passed", value="false")
            self.store.assert_fact(item["item"], "has", attr="last_complaint", value=complaint)
            return {"passed": False, "skill": skill_name, "complaint": complaint}

        judged = self.obligation_context(item)
        complaint = skill.failure(code, context=judged)
        passed = not bool(complaint)

        self.store.assert_fact(item["item"], "has", attr="practice_passed",
                               value="true" if passed else "false")
        if where:
            self.store.assert_fact(item["item"], "has", attr="practice_path", value=where)
        if passed:
            self.store.assert_fact(item["item"], "has", attr="verified_skill", value=skill_name)
            # Intention: "or it makes something useable" — nothing is owed now.
            self.repair.cleared(str(item["item"]))
            if where:
                self.repair.cleared(where)
            return {"passed": True, "skill": skill_name}
        else:
            self.store.assert_fact(item["item"], "has", attr="last_complaint", value=str(complaint)[:400])
            self.overgraph.record_failure_representation(item["item"], str(complaint))
            # Intention (Andrew, 2026-09-25): "it should just follow the train
            # try again switch models." A failed practice is a mistake like a
            # refusal: counted against the file, with the model that made it,
            # so the training round aims at it, the unit is tried again, and
            # at the cap it changes models (warp2/train/repair.py). Until now
            # only a gate refusal entered that cycle, and practice sank after
            # three tries by one model with nothing trained in between.
            self._practice_mistake(item, where, str(answer.get("model") or ""), str(complaint))
            return {"passed": False, "skill": skill_name, "complaint": str(complaint)}

    def _practice_mistake(self, item: dict, where: str, model: str, complaint: str) -> None:
        """Intention: the failed practice written down the way a refusal is — the complaint, who made it, and the count."""
        if model:
            self.store.assert_fact(item["item"], "has", attr="refused_model", value=model)
        if not where:
            return
        self.store.assert_fact(where, "has", attr="last_complaint", value=complaint[:400])
        if model:
            self.store.assert_fact(where, "has", attr="refused_model", value=model)
        self.mistakes.note(where, complaint[:400])

    def learned_from(self, item: dict, done: dict, report: dict) -> dict:
        """Fold this unit into what the model that did it knows about these tags.

        Intention: the model is the one the answer names, the tags are the
        thing's own terms, and the score is what the gate said — not a
        self-report. A hand is not scored: code that always does the same thing
        has nothing to learn, and averaging it in would drown the models.
        """
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        model = str(answer.get("model") or "")
        target = str(item.get("target") or item.get("item") or "")
        if not model or not target:
            return {}
        passed = bool(report.get("settled", {}).get("passed"))
        # Intention: TWO GRADES, NOT ONE BINARY. A unit that closed scores
        # full; one that did not scores what the thing it made actually
        # measures, so a near miss and a disaster are not the same result.
        looked = (report.get("looked") or {})
        measured = [one.get("confidence", 0) for one in looked.values()
                    if isinstance(one, dict)]
        score = 1000 if passed else (min(measured) if measured else 0)
        tags = [term for term in self.overgraph.terms_of(target)
                if term.startswith("phrase:")][:LEARNED_TAGS]
        return {"model": model, "tags": tags, "score": score,
                "was": [self.learned.tested(model, tag, score, passed=passed)
                        for tag in tags]}

    def proved_at(self, item: dict, done: dict, report: dict) -> dict:
        """Fold this unit into what its model has shown at the skill it names.

        Intention: A UNIT OF WORK IS THE EXAMINATION, and the kind of work is
        the skill. Nothing separate has to be scheduled, which is what stopped
        the old curriculum ever running: mastery was measured only by practice
        projects that were generated from failures nobody had described.

        THREE OUTCOMES, NOT TWO. Work that closed passed; work the gate refused
        failed; work that could not be judged at all failed badly and costs
        more, because a model that produces something unjudgeable has shown
        less than one that produced something wrong.
        """
        answer = done.get("value")
        if isinstance(answer, dict) and isinstance(answer.get("value"), dict):
            answer = answer["value"]
        answer = answer if isinstance(answer, dict) else {}
        model = str(answer.get("model") or "")
        kind = str(item.get("kind") or "")
        if not kind:
            return {}
        skill_target = (str(item.get("target") or "").split(":", 1)[1]
                        if kind == "practice" and str(item.get("target", "")).startswith("skill:")
                        else kind)
        passed = bool(report.get("settled", {}).get("passed"))
        badly = str(done.get("outcome") or "") != "ok"
        said = str(report.get("stopped") or "")
        self.proving.saw(skill_target, passed)
        if not model:
            return {"model": "", "skill": skill_target, "passed": passed}
        standing = self.proving.record(model, skill_target, passed=passed,
                                       badly=badly, said=said)
        return {"model": model, "skill": skill_target, "level": standing["level"],
                "score": standing["score"], "in_a_row": standing["in_a_row"],
                "described": standing["described"]}

    def tags_helped(self, item: dict, sliced, passed: bool) -> dict:
        """Fold this unit's outcome into the record of every tag in its context.

        Intention: only work a doer actually attempted with that context —
        a unit set down before any context was built taught nothing.
        """
        from warp2.store.helped import shares_of
        items = (sliced or {}).get("items") if isinstance(sliced, dict) else None
        if items is None:
            return {}
        from warp2.webs.home import is_web
        shares = shares_of(items)
        # Intention: a web's name is not a tag of the base, so it is never
        # given a helped record there; the webs keep their own (warp2/webs/order.py).
        folded = self.helped.unit(str(item.get("kind") or ""), passed,
                                  {t: s for t, s in shares.items() if not is_web(t)})
        # Intention: THE SAME OUTCOME BUILDS THE USE WEBS (Andrew, 2026-09-24:
        # webs "that continually self assemble from use"). Each pair of tags
        # that brought this context moves toward how the work went. The webs
        # sit above the base, so if they cannot be written the work still
        # counts, and why is said in the report instead of being lost.
        from warp2.webs import use_links
        try:
            webs = use_links.record(self.state, str(item.get("kind") or ""), shares, passed)
        except Exception as exc:
            webs = {"error": f"{type(exc).__name__}: {exc}"}
        # Intention (Andrew, 2026-11-02: the best practice for a code part made obvious to models; BUILD_LOG 1076):
        # the same outcome is shared over the practices that were in this slice, so each keeps its own record.
        from warp2.webs.practice import PracticeUse
        try:
            webs["practices"] = PracticeUse(self.state).credit(items, passed)
        except Exception as exc:
            webs["practices"] = {"error": f"{type(exc).__name__}: {exc}"}
        # Intention: THE USE AND CHECK FAMILIES APPLY to what the work was
        # about, by code, now that it has settled.
        applier = getattr(self.store, "applier", None)
        if applier is not None:
            event = {"subject": str(item.get("target") or item.get("item") or ""),
                     "kind": str(item.get("kind") or ""), "passed": bool(passed)}
            webs["tagged"] = applier.on("use", event) + applier.on("check", event)
        return {"tags": len(folded), "passed": passed, "webs": webs}

    def recipes_used(self, sliced: dict, done: dict, worked: bool) -> dict:
        """Count what the worker reached for, out of what it was offered.

        Intention: a recipe only counts as used when the worker SAYS it used
        one. Counting an offer as a use would make the take-up rate a measure
        of how often the cookbook spoke, which is the number that already
        looked healthy while nothing was being reached for.
        """
        offered = [one["recipe"] for one in (sliced or {}).get("recipes") or []]
        answer = done.get("value")
        answer = answer if isinstance(answer, dict) else {}
        reached = [str(one) for one in (answer.get("used_recipes") or [])
                   if str(one) in offered]
        # Intention: A MODEL NEVER SAYS WHICH RECIPE IT USED, so the record
        # read "offered 73, used 0" (measured on the live store 2026-09-18)
        # whatever happened. Whether a recipe was used is read from what was
        # written: its names, or most of its lines, are in the files.
        if not reached:
            written = "\n".join(str(body) for body in (answer.get("files") or {}).values())
            reached = [name for name in offered if self._recipe_in(name, written)]
        for name in reached:
            self.cookbook.used(name, worked=worked)
        return {"offered": offered, "used": reached}

    def _recipe_in(self, recipe: str, written: str) -> bool:
        """Whether a recipe's own code shows up in what was written.

        Intention: a name it defines appears, or at least half of its
        non-blank lines appear as they are. Either one is the recipe used.
        """
        body = self.cookbook.body(recipe)
        if not body or not written:
            return False
        text = body.decode("utf-8", errors="replace")
        try:
            names = [n.name for n in ast.parse(text).body
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        except SyntaxError:
            names = []
        if any(re.search(rf"\b{re.escape(n)}\b", written) for n in names):
            return True
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        present = {line.strip() for line in written.splitlines()}
        return bool(lines) and sum(line in present for line in lines) * 2 >= len(lines)

    def remember(self, artifact: str) -> dict:
        """Keep what just passed, if it is small enough to be an idiom.

        Intention: it refuses far more often than it accepts, and that is
        right — most proven files are files. A refusal is reported rather than
        swallowed, because a cookbook that silently never grows is exactly the
        failure this row exists to answer.
        """
        if not artifact:
            return {}
        try:
            return self.cookbook.promote(artifact)
        except NotProven as said:
            return {"not_kept": str(said)}

    def recheck_proofs(self, limit: int = 20) -> dict:
        """Ask every recorded proof whether it is still about the bytes that are there.

        Intention: a proof that has stopped being true must say so. WARP bound
        its receipts to hashes and then never looked at them again, so a file
        edited after it was verified still read as verified — and the loop
        would never raise work for it, because as far as the store was
        concerned it was covered.
        """
        counts = {"checked": 0, "still_true": 0, "dropped": 0}
        for fact in self.store.current(attr="verified_bytes")[:limit]:
            verdict = self.proof.restate(fact["subject"])
            counts["checked"] += 1
            if verdict["state"] == "still true":
                counts["still_true"] += 1
            else:
                counts["dropped"] += 1
        return counts

    def can_do(self, item: dict) -> bool:
        """Is there anything here that could do this unit?

        Intention: a hand for the kinds code can decide, a model for the rest.
        Asked before the unit is taken rather than after, because a unit taken
        and not attempted costs a pass and teaches nothing.
        """
        # Intention: A KIND ANOTHER LANE OWNS IS NOT THIS PROCESS'S TO TAKE —
        # research belongs to the web lane while it is alive (lanes.py).
        if not self.lane.takes_kind(item.get("kind", "")):
            return False
        # Intention: a job waiting on research or training is passed over, so
        # the queue gives this pass to work that can move (warp2/make/cycle.py).
        make = self.make_cycle()
        if make is not None and not make.can_take(item):
            return False
        return bool(self.hands.can_do(item.get("kind", "")) or self.worker)

    def giver(self):
        """The one Giver of this machine (warp2/given/giver.py), made the first time.

        Intention (Andrew, 2026-11-14): skill parts of a prompt are given
        only while they help the model; it learns through this loop's own
        decision points, so its action pairs sit with every other decision.
        """
        held = getattr(self, "_giver", None)
        if held is None:
            from warp2.given.giver import Giver
            held = self._giver = Giver(self.state, self.decisions)
        return held

    def make_cycle(self):
        """The make cycle over this loop's current fleet and worker, or None.

        Intention: made again whenever the fleet or worker is replaced (a
        roster change), and held until then; its jobs, library and ledger
        live on disk, so nothing is lost by making it again. None
        where there is no fleet (a test's hand-made worker) — the old way.
        """
        if self.fleet is None or self.worker is None or not getattr(self.worker, "parts", None):
            return None
        held = getattr(self, "_make_held", None)
        if held is None or held.fleet is not self.fleet or held.worker is not self.worker:
            from warp2.make.cycle import MakeCycle
            held = self._make_held = MakeCycle(self.root, self.state, self.store, self.fleet,
                                               self.worker, self.needs)
            # Intention (BUILD_LOG 1119): the loop's cycle takes a node's whole stage a turn, and stops on the stop.
            held.whole_stage, held.stop = True, self.pathway.stop
        return held

    def carried_on(self) -> dict | None:
        """The open unit whose build the make cycle is part way through, when it can go on now; else None.

        Intention (BUILD_LOG 1119): FINISH WHAT WAS STARTED. The queue hands
        each turn to a unit that did not have the last one, which keeps any
        kind from starving — and, with ~60 builds and tests open and a turn
        about every two hours, it meant no build ever got far enough to
        finish (measured 2026-11-03: q_bert's job still on its first node
        after a week; no skill module written since September). A job that
        can move goes on until it must wait for research or training, ends,
        or hands its file over; then the queue chooses as it always has.
        """
        last = str(getattr(self, "_making", "") or "")
        if not last:
            return None
        try:
            item = next((row for row in self.queue.open_items() if row.get("item") == last), None)
            make = self.make_cycle()
            job = make.book.get(last) if make is not None else None
            if (item is None or job is None or job.row.get("state") != "making" or job.movable() is None
                    or not self.can_do(item)):
                self._making = ""
                return None
            return item
        except Exception as exc:  # noqa: BLE001 — carrying on is a preference; the queue still chooses
            noted("warp2/work/loop.py:Loop.carried_on", exc)
            self._making = ""
            return None

    # Intention: was a doer actually reached. Only the worker can fail this
    # way — a hand is code and always runs — and the signal is the worker's
    # own: it returns an empty `model` when the fleet could seat nobody. Read
    # from the returned value rather than from the "said" text, because a
    # sentence is for a person and a field is for a program.
    def nobody_answered(self, doer, done: dict) -> str:
        if doer is self.hands:
            return ""
        value = done.get("value")
        # Intention: ONLY A DOER THAT REPORTS A MODEL CAN BE SAID NOT TO HAVE
        # REACHED ONE. An injected worker may return anything at all, and
        # reading the absence of a field as "nobody was asked" made ten tests
        # settle nothing — silence is not a report. The key has to be there
        # and empty, which is the worker's own way of saying it seated nobody.
        if not isinstance(value, dict) or "model" not in value:
            return ""
        # Intention: AND A MODEL WHOSE SERVER WAS NOT THERE WAS NOT ASKED
        # EITHER. The worker names the model it tried, so the check above let
        # a refused connection count as an attempt; MEASURED on a dry run
        # 2026-09-18 with Ollama down, two build units sank in two passes.
        # The backend says `reached: False` only for a server that is not
        # running — a model that was there and timed out still counts.
        if value.get("files"):
            return ""
        if str(value.get("model") or "") and value.get("reached") is not False:
            return ""
        said = str(value.get("said") or "no model could be seated for this kind")
        return f"{said} — the unit was left open, and no attempt was counted"

    # Intention: WHAT THIS ACTION ACTUALLY PRODUCES, WHICH THE CONTRACT ALREADY
    # SAYS. `do_work` declared the unit's target as the thing it produced, for
    # every kind — so a `describe` unit about `warp2/record/locks.py` claimed
    # to produce that file, and the governed-path guard refused the action.
    # MEASURED on the 2026-09-05 live run: eight refusals in five minutes, and
    # the tag network could never reach the record's own code.
    #
    # Describing a file does not produce it. The contract says so already —
    # `describe` produces `terms` and may write only into `state/**` — so the
    # claim is read from there rather than assumed. This is not a hole in the
    # guard: a kind that DOES write an artifact still names it here, and the
    # `write_file` that actually writes still names it in `writes`, which is
    # what the hard limit has always read. Checked by a test that a build unit
    # aimed at a governed path is still refused.
    def what_it_produces(self, item: dict) -> tuple:
        """Intention: the paths this unit really produces, read from its kind's contract, so a describe
        unit does not claim a file.
        """
        contract = contract_for(str(item.get("kind") or ""))
        makes_a_file = bool(contract and any(
            not str(where).startswith("state/") for where in contract.may_write))
        if makes_a_file and item.get("target"):
            return (str(item["target"]),)
        return (str(item.get("item") or item.get("target") or ""),)

    # Intention: WHICH PROJECT THIS UNIT BELONGS TO, which is the anchor for
    # both halves of an unstated intention — a person's words about the whole
    # to inherit, and something actually stated for the research need to hang
    # on. A target may BE a project, or be the artifact of one of its areas.
    def _project_of(self, item: dict) -> str:
        target = str(item.get("target") or "")
        if target.startswith("project:"):
            return target
        for fact in self.store.current(subject=target, attr="for_area"):
            area = str(fact["value"])
            for held in self.store.current(relation="contains", obj=area):
                if str(held["subject"]).startswith("project:"):
                    return str(held["subject"])
        return ""

    # Intention: the other artifacts of this unit's project, by the digest of
    # what is on disk right now — not by the store's `content_digest`, which is
    # only as fresh as the last index pass and would let a copy through the
    # moment somebody built two things between passes.
    def _other_parts(self, item: dict) -> dict:
        project = self._project_of(item)
        if not project:
            return {}
        mine = str(item.get("target") or "")
        found = {}
        for fact in self.store.current(subject=project, relation="contains"):
            area = str(fact["object"] or "")
            if not area.startswith("area:"):
                continue
            for said in self.store.current(subject=area, attr="artifact"):
                where = str(said["value"] or "")
                if not where or where == mine:
                    continue
                path = self.root / where
                try:
                    found[sha256_hex(path.read_bytes())] = where
                except OSError:
                    continue
        return found

    def obligation_context(self, item: dict) -> dict:
        """What the gate needs to state its obligations concretely for this unit.

        Intention: a clause that names a specific thing must CARRY that thing,
        and the thing has to come from somewhere. It comes from the store, on
        the item's own target, because that is where the intention Andrew wrote
        already lives. Measured cost of not doing this in WARP: 30% of every
        complaint ever recorded named names that were known at judging time and
        never once shown.
        """
        target = str(item.get("target") or "")
        context = {"target": target}
        if item.get("kind") == "practice":
            from warp2.train import bible
            skill_name = target.split(":", 1)[1] if target.startswith("skill:") else target
            skill = bible.named(skill_name)
            if skill:
                context["skill_name"] = skill_name
                context["proves_intention"] = skill.intention
                context["entrypoint"] = skill.entrypoint
                for k, v in (skill.context or {}).items():
                    if k not in context:
                        context[k] = v
                context["skill_obligations"] = list(skill.obligations(context))
            # Intention: AND WHO HAS HAD THEIR ROUNDS ON IT, so a switch of
            # model reaches practice too — by the unit, or by the file its
            # attempts were written to (the training round counts that one).
            practiced = self.store.current(subject=str(item.get("item") or ""), attr="practice_path")
            spent = (self.repair.instead_of(str(item.get("item") or ""))
                     or (self.repair.instead_of(str(practiced[0]["value"])) if practiced else ""))
            if spent:
                context["instead_of"] = str(spent)
            # Intention: AND WHY THE LAST TRY FAILED — trying again means
            # knowing what went wrong.
            told = self.store.current(subject=str(item.get("item") or ""), attr="last_complaint")
            if told:
                context["last_complaint"] = str(told[0]["value"])
            return context
        # Intention: NOBODY SAID IS NOT NOTHING TO SAY. Andrew, 2026-09-07:
        # "when user intention is not known it needs to make a note to ask and
        # use the best known practice for the situation", and "it should also
        # do research online for the best known practice at that point".
        # Measured hole: with nothing stated, this set no `proves_intention`,
        # the gate's `realizes_the_intention` clause therefore SPOKE NOTHING to
        # the work and then PASSED it — its coverage reads (0, 0), no opinion —
        # so a file could be built for no stated reason, accepted, and nobody
        # ever asked. That is the first file WARP ever built, re-opened from
        # behind. Now the absence raises a note for him and research for the
        # world, and the work is told the best this tree currently knows,
        # carried with where it came from.
        known = self.unstated.working_intention(
            target, kind=str(item.get("kind") or ""),
            project=self._project_of(item))
        if known["text"]:
            context["proves_intention"] = known["text"]
            context["intention_source"] = known["source"]
        else:
            # Intention (Andrew, 2026-09-27): ALWAYS DO WORK WITHOUT HIS INPUT,
            # BUT TAKE HIS INPUT AND MAKE IT BETTER IF IT HAS IT. Work proceeds
            # under an autonomous domain goal rather than stalling the gate.
            context["proves_intention"] = f"Implement, verify, and maintain domain functionality and integrity for {target}"
            context["intention_source"] = "autonomous"
        # Intention: WHAT THIS PART SITS NEXT TO. A clause can only ask whether
        # a file is a copy of another one if it is given the other ones.
        # Measured: five areas built with one identical file, all five closed,
        # because every clause judged each file on its own and a build closes
        # when the file exists.
        context["other_artifacts"] = self._other_parts(item)
        module = self._artifact_path(target)
        # Intention: A UNIT OF WORK ABOUT A PROJECT IS STILL ABOUT A FILE.
        # Measured on the 2026-08-31 run: every test unit was raised against
        # `project:x`, which is not a module, so this method set no
        # artifact_module, so `imports_artifact` spoke nothing, so the work was
        # told "write the test that shows the artifact works" with no artifact
        # named — and 60 attempts in a row imported a class called `Artifact`
        # that has never existed anywhere in this tree. The gate's own most
        # expensive lesson, repeated: an obligation that names a thing must
        # carry the thing, and the thing was knowable the whole time.
        if not module.endswith(".py") and module.startswith("project:"):
            chosen = self.artifact_of(module)
            if chosen:
                module = chosen
                context["artifact_path"] = chosen
        if module.endswith(".py"):
            context["artifact_module"] = module[:-3].replace("/", ".").split(".")[-1]
            context["artifact_path"] = module
            # Intention: WHETHER THIS FILE LIVES IN A PACKAGE IS A FACT ABOUT
            # THE TREE, so it is read here where the tree is, and handed to the
            # gate as a plain answer. A check that went looking at the disk
            # itself would be a second thing that has to agree with this one
            # about where the project is.
            context["in_package"] = (self.root / module).parent.joinpath(
                "__init__.py").is_file()
        required = [fact["object"] for fact in
                    self.store.current(subject=module, relation="defines")]
        if required:
            # Intention: A LIST, AND THE TUPLE HERE ENDED A WHOLE RUN. This
            # context is handed to the pathway as evidence, and evidence goes
            # through `encode_exact`, which refuses a tuple rather than let it
            # come back a list — the store's exactness promise, working as
            # designed. So the run of 2026-09-05 got eight passes in and died
            # with "preserving that would not be exact at $.required_names" the
            # first time a unit's module had a `defines` fact, which is to say
            # the first time this line did its job. A context is a body that
            # will be preserved; it is JSON-native or it is a time bomb.
            context["required_names"] = sorted(
                {str(name).split("::")[-1].split(".")[0] for name in required})
        where = self.root / module if module.endswith(".py") else None
        if where and where.is_file():
            try:
                context["previous"] = where.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
        tb_facts = (self.store.current(subject=module, attr="last_traceback") or
                    self.store.current(subject=target, attr="last_traceback") or
                    self.store.current(subject=str(item.get("item") or ""), attr="last_traceback"))
        if tb_facts:
            context["last_traceback"] = str(tb_facts[0]["value"])
        # Intention: AND WHY THE LAST ONE WAS TURNED AWAY. Read the same three
        # ways the traceback is read, because a complaint may be recorded
        # against the unit or against the file it was trying to write.
        complaints = (self.store.current(subject=str(item.get("item") or ""), attr="last_complaint")
                      or self.store.current(subject=module, attr="last_complaint")
                      or self.store.current(subject=target, attr="last_complaint"))
        if complaints:
            context["last_complaint"] = str(complaints[0]["value"])
        # Intention: AND WHO HAS ALREADY HAD THEIR ROUNDS ON THIS. When the
        # repair count is spent, the work changes hands — and the only way the
        # worker can know that is for the unit to carry the name of the model
        # that is not to be asked again. Read the same three ways as everything
        # else here, because a unit and the file it writes are both subjects.
        spent = (self.repair.instead_of(str(item.get("item") or ""))
                 or self.repair.instead_of(module)
                 or self.repair.instead_of(target))
        if spent:
            context["instead_of"] = str(spent)
        # Intention: AN UPDATE PAYS ONE OWED RULE (warp2/gate/owed.py). The
        # rule is named so the gate does not grandfather it for this work, and
        # its complaint is carried so the model is told what it owes.
        # Intention: A SPLIT NAMES THE PART AND HOW SMALL (warp2/work/sources.py
        # `parts_to_split`), from the unit's own id: split:<size>:<file>::<place>.
        if item.get("kind") == "split":
            size, _, subject = str(item.get("item") or "").split("split:", 1)[-1].partition(":")
            context["split_part"] = subject.partition("::")[2]
            context["split_to"] = int(size) if size.isdigit() else 0
        if item.get("kind") in ("update", "update_test"):
            clause = str(item.get("item") or "").split(f"{item['kind']}:", 1)[-1].split(":", 1)[0]
            if clause:
                from warp2.gate.owed import OWES
                context["owed"] = [clause]
                said = self.store.current(subject=target, attr=OWES + clause)
                if said:
                    context["owed_said"] = str(said[0]["value"])
        return context

    def _artifact_path(self, target):
        """Intention: turn a work target (project:, area: or file::part) into the file path it is
        about; "" when unknown.
        """
        if target.startswith("project:"):
            return self.artifact_of(target)
        if target.startswith("area:"):
            rows = self.store.current(subject=target, attr="artifact")
            return str(rows[0]["value"]) if rows else ""
        return target.split("::", 1)[0]

    def artifact_of(self, project: str) -> str:
        """The one file in a project a test should be written against.

        Intention: the rule itself lives in the projects module, because the
        SOURCING needs the same answer — "is there anything here to test" and
        "what should the obligation name" are one question, and a detector that
        raises work the gate will refuse is exactly the 2026-08-31 defect. One
        owner, two readers, nothing to drift.
        """
        return artifact_for(self.store, project)

    # Intention: THE ONE QUESTION ASKED BEFORE A MODEL IS PAID. It answers only
    # for the case the disk can settle on its own — a test whose resolved
    # artifact is missing or outside the tree — because a
    # guess here costs real work that would have closed. Deliberately NOT a
    # general "will this succeed" oracle: that is the gate's job, after the
    # attempt, on the actual bytes.
    def cannot_succeed(self, item: dict) -> str:
        # Intention: A UNIT ON A GOVERNED PART IS SET DOWN, NOT ATTEMPTED. The
        # guard refuses every change to it from inside a run, so a model call
        # on it is paid for nothing. See warp2/work/governed.py.
        from warp2.work.governed import governed
        mark = governed(item.get("target"))
        # Intention (2026-09-25): improve work on a governing part IS attempted —
        # it is written into the self project, proven there, and swapped in at
        # the next start (warp2/improve/), so nothing governing changes mid-run.
        if mark and str(item.get("kind")) != "improve":
            return (f"{item.get('target')} is part of what governs change (it matched {mark!r}); "
                    f"only a person changes it, with the system stopped — set down without attempting")
        if str(item.get("kind")) != "test":
            return ""
        target = str(item.get("target") or "")
        artifact = self._artifact_path(target)
        where = (self.root / artifact).resolve() if artifact else None
        if where is not None and where.is_relative_to(self.root.resolve()) and where.is_file():
            return ""
        return (f"{target} has no module on disk inside the project tree, so there is nothing here to write a "
                f"test against — set down without attempting")

    # Intention: sunk, not done, and with the reason kept on the item. Sunk is
    # a real result in this system rather than a failure to hide: it says the
    # unit was looked at and cannot be closed, which is what a person reading
    # the ledger needs to know.
    def set_down(self, item: dict, why: str) -> dict:
        closed = self.queue.finish(item["item"], worked=False, note=why)
        subject = closed["item"]
        self.store.assert_fact(subject, "has", attr="closed_by",
                               value="cannot succeed")
        # Intention: SETTING A THING DOWN IS THE MOMENT TO GO AND READ. Until
        # now the reason was written on the item and that was the end of it —
        # the loop could fail at the same thing five times and never once find
        # out how it is normally done.
        # Intention: missing local files are settled by disk inspection, not
        # online research. Otherwise retiring stale work creates another loop.
        # Intention: nor is there anything to read up on for a governed part —
        # the answer is "a person does this", and the record already says so.
        from warp2.work.governed import governed
        if not ((str(item.get("kind")) == "test" and self.cannot_succeed(item))
                or governed(item.get("target"))):
            self.wonder.stuck(str(item.get("target") or subject), why)
        return {"item": closed["item"], "state": closed["state"], "why": why}

    # -- refinement ----------------------------------------------------------

    def tidy(self) -> dict:
        """Sweep lock files nothing holds — WARP's live machine had 37,983.

        Intention: WARP hung this on a trigger rather than on a daemon, and so
        does this: it runs at the end of a pass, bounded, and it removes a file
        only after taking its lock without waiting. Deleting a lock somebody
        holds is not untidiness, it is a correctness break.
        """
        # Intention: dead process records beside dead lock files. A record for a
        # process that has exited is a process a later halt will try to kill,
        # and a halt that reports on something that was never there is the
        # noise that hides the one that matters.
        # Intention: the record made answerable, brought up to date at the end
        # of a pass rather than by anything running on its own. It is a
        # projection: if this never ran, nothing would be lost — which is the
        # test of whether it deserves to be here at all.
        return {**sweep(), "processes_pruned": Processes().prune(),
                "projected": self.remembered()}

    def remembered(self) -> dict:
        """Bring the queryable view of the record up to date.

        Intention: WARP's projection is the best-evidenced thing in the old
        tree — 259 MB of journal made answerable in 89 MB, zero errors — and
        what it showed was that the two verbs doing the actual work stalled
        79.2% and 89.3% of the time, with a stack naming the function. WARP3's
        record was honest, append-only, and unanswerable.
        """
        # Intention: the receipts' own journal rather than the Receipts object
        # around it — the projection reads lanes, and a wrapper that happens to
        # hold one is not a lane. Found by handing it the wrapper and being
        # told it has no entries.
        #
        # AND EVERY ACTION LANE, NOT THIS RUN'S. The action journal is named
        # after the run, so projecting `self.pathway.journal` alone projected
        # only the run doing the projecting — and `did rebuild` came back with
        # 0 actions over a tree that had run twice. The same mistake
        # `sittings()` made and for the same reason: a per-run file is not the
        # record, the directory of them is.
        added = {}
        receipts = getattr(self.pathway.receipts, "journal", None)
        if receipts is not None:
            added["receipts"] = self.activity.take_in(receipts, "receipts")["added"]
        added["actions"] = 0
        for lane in self.every_action_lane():
            added["actions"] += self.activity.take_in(lane, lane.path.stem)["added"]
        return added

    def every_action_lane(self) -> list:
        """Each run's action journal, this one included.

        Intention: one place the set of lanes is decided, so the projection and
        the session's own reading of the sittings can never disagree about what
        the record consists of.
        """
        where = self.pathway.journal.path.parent
        return [Journal(path, self.pathway.evidence)
                for path in sorted(where.glob("*.jsonl"))]

    def close(self) -> int:
        """Shut this machine down: the store and the activity view.

        Intention: A MACHINE CLOSES WHAT IT OWNS AND NOTHING ELSE. Two things
        were wrong here and they compounded.

        First, sealing a sitting called this, so the store went down with the
        sitting and a machine could host exactly one session ever — the second
        one died inside its own health check at
        `questions.open_questions()` with "Cannot operate on a closed
        database". A sitting is a boundary in the record, not a shutdown.

        Second, this used to end with `close_handles()`, which is PROCESS-wide:
        it closes every cached lock handle, including ones this machine never
        took. `go()` holds the workspace ownership lock around the whole run,
        so closing the machine tore that handle out from under it and the
        release on the way out failed with "seek of closed file" — eight times
        in the full-tree run, and it was there before this was looked at.
        Handles are process-scoped, so they are let go at process scope: by
        `go()` once its ownership lock is out of the way, and by the suite's own
        per-test fixture. Returns 0 so the old "how many did you close" caller
        still reads something true.
        """
        self.store.close()
        self.activity.view.close()
        return 0

    def refine(self, occurrence: str = "") -> dict:
        """The tag network tidying itself, fired at the close of a unit.

        Intention: Andrew — "the kg should be designed to selfrefine with use of
        the tag system". Refinement is a TRIGGER, never a sweep: a term only
        becomes empty when something was invalidated, and two terms only become
        identical when something changed what they cover. A unit closing is
        exactly when both of those may have just happened, so that is when this
        runs — and it runs through the door like everything else.
        """
        done = self.pathway.act(
            "refine_terms", _refine, target="store:terms",
            args=(self.overgraph,), mutating=True, score=int(SCORE_DERIVE),
            basis="unmeasured",
            occurrence=occurrence, isolate=self.OWN_STEP, produced=("store:terms",))
        value = done.get("value") or {}
        return value if isinstance(value, dict) else {}

    def refine_procedural(self, occurrence: str = "") -> dict:
        """Refine and consolidate procedural action micro-graphs in the Knowledge Graph.

        Intention: clean, compact action memory. Prunes dead weights, cleans stale
        failure pitfalls, induces intermediate verification sub-steps where
        failures have clustered, and synchronizes common web tags with the Knowledge Graph.
        """
        if getattr(self, "procedural", None) is None:
            return {"status": "no_procedural_memory"}
        done = self.pathway.act(
            "refine_procedural", self.procedural.refine, target="store:procedural",
            args=(), mutating=True, score=int(SCORE_DERIVE),
            basis="unmeasured",
            occurrence=occurrence, isolate=self.OWN_STEP, produced=("store:facts",))
        value = done.get("value") or {}
        return value if isinstance(value, dict) else {}

    # -- many passes ---------------------------------------------------------

    def rerank(self) -> int:
        """Move the ranks of open work to match what is now known.

        Intention: ranks move when the evidence moves, not on a timer. A kind
        of work whose done-rate has just changed is a kind worth more or less
        attention, and the items already waiting should feel that without being
        raised again.
        """
        moved = 0
        cache = {}
        for row in self.queue.open_items():
            kind = row.get("kind")
            if kind not in cache:
                cache[kind] = sources.rank_of(self.queue, {"kind": kind})
            fresh = cache[kind]
            if abs(fresh - row["rank"]) > 1e-6:
                self.queue.rerank(row["item"], fresh, why="the kind's progress moved")
                moved += 1
        return moved

    def take_a_phase(self, phase: str, side, cadence, training, competence) -> dict:
        """One pass of a phase of the action cycle that is not the queued work.

        Intention: what a person asked for first, on every pass; then the
        phase: random research reviewed as an action task, the KG wired (a
        plan every model judges and tags), a round of general
        training (every due side step, the Eye's make lessons among them,
        and the models' training round when due), or looking for a way to
        improve itself and making a project of it (warp2/work/phases.py).
        """
        from warp2.work.phases import IMPROVE, RESEARCH, TRAINING, WIRING
        occurrence = self.this_pass()
        self.passes_taken += 1
        report = {"phase": phase, "moved": False, "settled": {}, "stopped": ""}
        if self.pathway.stop.raised():
            report["stopped"] = "ALL_STOP is raised"
            return report
        asked = take_what_was_asked(self, occurrence)
        report["asked"] = (asked.get("value") or {}).get("became", [])
        # Every action-cycle phase gives the side-step scheduler a normal turn.
        # Previously only the training phase called the ordinary scheduler;
        # research, wiring, and self-improvement called `take_urgent`, which
        # meant non-urgent parts could be starved until training happened to be
        # selected.  Cadence still spaces expensive steps, so this guarantees
        # coverage without allowing a side step to monopolise the loop.
        report["side"] = (side.take(cadence, occurrence=occurrence)
                          if phase != TRAINING else
                          side.take_urgent(cadence, occurrence=occurrence))
        # Intention (Andrew, 2026-10-03: "Cat waits less"; 2026-09-12: "it is
        # fine if it spends the entire process if it is a user need"). Measured
        # 2026-10-02/03: between two rounds of a person's picture, a phase's
        # own work (a training turn, the weigher, research) ran for up to an
        # hour while the request sat open. While a person's request is still
        # open and its step has just gone well, this phase's own work waits
        # and the request goes again next pass. A step that failed does not
        # hold anything up — the phase's work goes on, so a broken request
        # cannot stop the machine. The work phase is not touched.
        # Intention (Andrew, 2026-10-05: "make sure that it is working on the
        # projects and the rest of the warp things and not just the cat image"):
        # The phase's own work must not be starved by an open asked request.
        # Once a phase has waited its fair turn, it runs its own work.
        phase_name = f"phase:{phase}"
        if (str((report["side"] or {}).get("outcome") or "") in ("ok", "already_done")
                and side.someone_asked()
                and not side.fair_for(phase_name, cadence)):
            report["did"] = "a person's request is still open; it goes again before this phase's own work"
            report["moved"] = True
            report["ended"] = False
            return report
        side.book.ran(phase_name)
        if phase == TRAINING:
            # Intention: the round starts with what needs training most
            # (warp2/make/training_needs.py, Andrew 2026-09-24).
            first, ranked = [], []
            if self.fleet is not None:
                try:
                    from warp2.make.ledger import make_ledger
                    from warp2.make.training_needs import needs, steps_first
                    ranked = needs(self.state, self.store, self.fleet, make_ledger(self.state))
                    report["needs"] = ranked[:5]
                    first = steps_first(ranked)
                except Exception as exc:
                    report["needs_error"] = f"{type(exc).__name__}: {exc}"
            # Intention (BUILD_LOG 2720): the ranked needs go in as well, so each step's need counts them.
            report["round"] = side.take_round(cadence, occurrence=occurrence, first=first, needs=ranked)
            # Intention (BUILD_LOG 2537): a round that ended early to make way for a reload is not followed by the
            # long training turn - the reload is taken first, at the boundary, and training comes on the new code.
            if getattr(side, "made_way_for_reload", False):
                report["made_way_for_reload"] = True
            elif cadence.due("train"):
                self._training_turn(report, training, competence, cadence)
            report["moved"] = bool(report["round"]) or "training_run" in report
            report["idle"] = not report["moved"]
            return report
        if self.fleet is None or not self.fleet.names():
            report["did"] = "no fleet — this phase needs models"
            report["idle"] = True
            return report
        if phase == RESEARCH:
            from warp2.make.research_review import step as review
            done = self.pathway.act(
                "review_research", review, target="research:needs",
                args=(self.root, self.state, self.store, self.fleet, self.worker, self.needs,
                      self.passes_taken),
                mutating=True, score=int(SCORE_DERIVE), basis="random research, as an action task",
                occurrence=occurrence, isolate=False, produced=("store:facts", "research:needs"))
        elif phase == WIRING:
            from warp2.make.kg_wiring import step as wire
            done = self.pathway.act(
                "wire_the_kg", wire, target="store:facts",
                args=(self.root, self.state, self.store, self.fleet, self.worker, self.needs),
                mutating=True, score=int(SCORE_DERIVE), basis="a KG wiring plan, judged by every model",
                occurrence=occurrence, isolate=False, produced=("store:facts",))
        elif phase == IMPROVE:
            from warp2.make.self_improve import step as improve
            done = self.pathway.act(
                "improve_itself", improve, target="store:projects",
                args=(self.root, self.state, self.store, self.fleet, self.worker, self.needs,
                      self.projects),
                mutating=True, score=int(SCORE_DERIVE), basis="a way to improve, as an action task",
                occurrence=occurrence, isolate=False, produced=("store:facts", "store:projects"))
        else:
            return report
        value = done.get("value") if isinstance(done.get("value"), dict) else {}
        report[phase] = value
        did = str(value.get("did") or "nothing")
        report["idle"] = did in ("nothing", "skipped")
        # Intention: only an ending says how a phase is going — a finding that
        # passed its review, a concept wired, a project opened, or one that
        # did not. A step along the way ("going") says neither.
        report["moved"] = did in ("passed", "wired", "project opened")
        report["ended"] = did not in ("nothing", "skipped", "going")
        return report

    def _training_turn(self, result: dict, training, competence, cadence) -> None:
        """One turn of training on the models, when its share of the machine is due.

        Intention: lifted out of Loop.run whole, so the action cycle's training
        phase and the old every-pass turn run the same code. Nothing in it
        changed.
        """
        # Intention (BUILD_LOG 2627): WHILE ANDREW HAS TEXT-MODEL TRAINING PAUSED, IT IS NOT PLANNED EITHER. The
        # plan's harvest gate reads every outcome note and state in the KG (warp2/models/harvest.py gather) - seen in
        # the live stack on 2026-12-04, about 200 seconds between side steps, a fifth of the warp's time - and then
        # run_training answered "paused" anyway (warp2/train/runner.py). The pause lives in the focus file; lifting
        # it there brings the whole turn back unchanged.
        from warp2.train.focus import external_paused
        if external_paused(self.state):
            result["training"] = {"paused": True, "execution_ready": False,
                                  "why": "Andrew paused external/specialization training (state/control/"
                                         "training_focus.json); the gate is not read while it is paused"}
            result["cadence"] = {"train": cadence.says("train"), "index_tree": cadence.says("index_tree")}
            return
        # Intention: A TURN THAT DID NOTHING MUST NOT SPEND THE WAIT.
        # The clock was marked here, on merely CONSIDERING the step —
        # and the wait is what training costs divided by its share, so
        # at 0.8 that is about twenty-nine minutes. MEASURED on the
        # live run of 2026-09-12: the first consideration ran no round,
        # marked the clock anyway, and the machine then would not so
        # much as look at training again for twenty-nine minutes while
        # its competence reading sat at zero. The mark now goes where
        # the round actually starts, further down.
        # Intention: WHAT THIS ROUND IS FOR. The thing the machine
        # keeps getting refused on is the thing the weighting should
        # lean towards, and until now no round had any idea what it was
        # being run about. See `sore_point` below.
        sore = self.sore_point()
        result["training_budget"] = self.training_budget.snapshot()
        result["research_budget"] = self.research_budget.snapshot()
        readiness = training.plan_training("gate_compliance")
        result["training"] = readiness
        result["sore"] = sore
        result["competence"] = competence.says()
        # Intention: AND THE NUMBERS THAT DECIDED IT ARE WRITTEN DOWN.
        # How competent the machine judged itself and what it judged
        # the sore point to be are what now settle how much of its time
        # goes to training and what that training leans towards — and
        # both were computed, used, and then thrown away, leaving the
        # record with no way to answer "why was it training so much".
        # Intention: A RECORD OF WHAT CHANGED, NOT OF WHAT WAS SAID
        # AGAIN — the same rule the fact lane already lives by. When
        # the gate refuses, this step costs nothing, so it is due again
        # on the very next pass, and it wrote the identical verdict
        # every time. MEASURED in a twelve minute soak: 260 entries,
        # all saying "only 0 proven examples". Over a few hours that is
        # tens of thousands of restatements in the lane that gets read
        # whole at seal time and rotated at fifty megabytes.
        # Intention: ANDREW, 2026-09-12 — "we need to get this cycle
        # continual." Where the cycle stands goes into the same line
        # the readiness does, because a cycle that quietly stops
        # training looks identical from outside to one that never
        # started. See warp2/train/cycle.py.
        from warp2.train.cycle import Cycle
        said = {**readiness, "competence": competence.share(),
                "sore": sore, "share": cadence.says("train"),
                "cycle": Cycle(self.store).says("gate_compliance")}
        mattered = canonical({k: said[k] for k in
                              ("dataset_fingerprint", "execution_ready",
                               "execution_blocker", "verified_examples")
                              if k in said} | {"sore": sore})
        if mattered != getattr(self, "_last_readiness", None):
            self._last_readiness = mattered
            self.pathway.journal.append({"verb": "training_readiness",
                                         "outcome": "noted", "value": said})
        # Intention: A NEW MISTAKE BUYS A ROUND, NOT ONLY NEW DATA.
        # This was the fingerprint of the verified corpus alone — and
        # the corpus does not change when the machine gets something
        # wrong, because the corpus is verified examples only. So a
        # refusal could never buy a training round, and Andrew's
        # "The retraining should be taking care of that but it is not"
        # is exactly this line. The mistake is now part of what makes a
        # round different from the last one.
        signature = (f"{readiness.get('dataset_fingerprint', '')}:"
                     f"{sore['target']}:{sore['repeats']}")
        # Intention: ANDREW, 2026-09-12 — "it is fine if it spends the
        # entire process if it is a user need just not if it is on its
        # own work." Only the second half of that was ever built. He
        # then asked for a picture of a cat fourteen minutes into a
        # LoRA round, the vision reader timed out on the same busy
        # machine, and he got back an unjudged picture. Training is the
        # machine's own work; while somebody is waiting it does not
        # start another round. A round already running is left alone —
        # stopping it would throw away minutes and help nobody. See
        # warp2/ask/waiting.py.
        from warp2.ask.waiting import Waiting
        standing_down = Waiting(self.state).says()
        if standing_down:
            result["training_stood_down"] = standing_down
        # Intention: WHICH MODEL TRAINS THIS ROUND (Andrew, 2026-10-08: one
        # more trainable model). Learners take turns, longest waiting first,
        # each only once per corpus; the default base keeps the skill's own
        # name, so its record is exactly as it was (warp2/train/learners.py).
        from warp2.train.learners import Learners
        learners = Learners(self.root, self.state, self.store)
        base_model, skill_key = learners.next("gate_compliance", signature)
        result["learner"] = base_model
        if (readiness["execution_ready"] and not standing_down and base_model):
            # Intention: counted BEFORE the round, because a round that
            # crashes still spent the model's chance at this unit.
            if sore["target"]:
                result["repair"] = self.repair.took_a_round(sore["target"], sore["said"])
            cadence.took_its_turn("train")
            result["training_run"] = self.pathway.act("train", training.run_training,
                target=f"training:{skill_key}", args=(skill_key,),
                kwargs={"task": sore["target"], "prove": self.prove_model, "base_model": base_model},
                mutating=True, isolate=False, score=200, basis="verified dataset gate",
                occurrence=self.this_pass(), produced=("state:checkpoints",))
            # Intention (2026-10-09, check A3): A CRASHED ROUND IS TRIED AGAIN.
            # The learner was marked as having trained on this corpus whatever
            # happened, so one crash (the round of Oct 3 died with no receipt)
            # shelved the corpus for that learner until the data changed. Only
            # a round that ran its course marks the turn; a crash is retried
            # when training is next due, and the cycle's own count of rounds
            # per corpus (warp2/train/cycle.py `note`) still bounds the retries.
            if round_ran_its_course(result.get("training_run")):
                learners.took_turn(skill_key, signature)
            # Intention: "...and it changes models". Trained and tried
            # again three times on one unit is where arXiv 2604.10508
            # says the gains have already been had; past that the
            # honest move is a different model, not a fourth round.
            if sore["target"] and self.repair.spent(sore["target"]):
                result["handed_over"] = self.hand_over(sore["target"])
            train_val = result.get("training_run", {}).get("value")
            if isinstance(train_val, dict):
                # Intention (2026-10-09, check A13): THE ROUND'S REAL GAIN.
                # This read `net_gain`/`gain`/`outcome`, which the training
                # round never returns, so the budget was fed 0 gain and 0
                # failures every time. The gain is the held-out pass rate over
                # the bar it had to beat; a round that did not complete is a
                # failure.
                gain, failed = round_gain(train_val)
                self.training_budget.update(gain, failures=failed)
                result["training_budget"] = self.training_budget.snapshot()
            if isinstance(train_val, dict) and train_val.get("promotion") == "promoted":
                refreshed = self.pathway.act(
                    "refresh_models", self.refresh_fleet, target="component:models",
                    mutating=True, score=400, basis="promoted checkpoint",
                    occurrence=self.this_pass(), isolate=False,
                    produced=("runtime:models",))
                result["fleet_refreshed"] = refreshed
        # Intention: AND WHAT THAT TURN COST. Until the timing record
        # has seen training three times it answers nothing, and without
        # this the step would be free again on the very next pass — the
        # step that most needs spacing out being the one that has never
        # once finished, and so has never once been measured.
        # Intention: and only a turn that was TAKEN has a cost. A
        # step that decided there was nothing to do measures nothing.
        if "training_run" in result:
            cadence.that_took("train")
        result["cadence"] = {"train": cadence.says("train"),
                             "index_tree": cadence.says("index_tree")}

    def _research_turn(self) -> None:
        """Intention (Andrew 2026-11-21 18:24, "do it all" - Claude's list, "Research gets its own turns"): the research
        reads of one pass - open work nothing has looked anything up about, else the frontier. Taken BEFORE the side
        step of the pass, so a side step that runs for hours (refine_datasets measured to 2.2 h) no longer holds the
        research back for as long as it runs; the reads are short (measured medians 0.3 s and 4.6 s)."""
        quiet = self.pathway.act(
            "read_while_quiet", self.wonder.spare_time,
            target="research:needs", mutating=True,
            score=int(SCORE_DERIVE), basis="unmeasured",
            occurrence=self.this_pass(), isolate=False,
            produced=("research:needs",))
        # Intention: AND WHEN THERE IS NOTHING OPEN TO READ ABOUT, READ
        # THE FRONTIER. `spare_time` looks at OPEN WORK, so a machine
        # with a quiet queue asked nothing at all and simply idled.
        # Andrew: "it should be allowed to and want to do research that
        # just fills out the kg in a significant way that gains
        # knowledge and therefore adds some function to the warp" —
        # research is not only for when things break or when waiting.
        # It is reached for only when the nearer source came up empty,
        # so a busy machine is never pulled off its own work.
        asked = (quiet.get("value") or {}) if isinstance(quiet.get("value"), dict) else {}
        if not int(asked.get("count") or 0):
            from warp2.research.weak_spots import WeakSpots
            self.pathway.act(
                "read_the_frontier", self.wonder.frontier_wonder,
                target="research:needs", mutating=True,
                kwargs={"projects": self.projects,
                        "weak": WeakSpots(self.store, self.state)},
                score=int(SCORE_DERIVE), basis="unmeasured",
                occurrence=self.this_pass(), isolate=False,
                produced=("research:needs",))

    def _ask_fresh_start(self) -> None:
        """Intention (BUILD_LOG 2300): the runner asks for its own fresh start through the reload door (the flag the
        boundary reads, warp2/run.py _Reload) - used when the memory the machine is short of is the runner's own
        (warp2/work/memory_gate.py)."""
        # Intention: the door is the runner's. The web lane has no door of its own (the runner keeps it); it waits.
        if getattr(getattr(self, "lane", None), "web", False):
            raise RuntimeError("only the runner starts itself fresh")
        flag = Path(self.state) / "locks" / "reload.flag"
        flag.parent.mkdir(parents=True, exist_ok=True)
        flag.write_text("fresh start asked by the runner: its own memory is what is short\n", encoding="utf-8")

    def run(self, passes: int = 1, index_first: bool = True, boundary=None) -> dict:
        """Take passes until a stated reason to stop.

        Intention: layered exits, in order — the human stop, the ceiling on
        passes, no work left, and no progress. When passes <= 0, runs continuously
        until ALL_STOP is raised or interrupted.

        `boundary` is asked before every pass. It returns "" to go on, or the
        reason to end here. The runner uses it for the clean reload: source
        edits are only taken up between whole passes. Added 2026-09-18 when
        `go` was pointed back at this method.
        """
        import time as _time
        continuous = (passes <= 0)
        wanted = sys.maxsize if continuous else min(int(passes), int(MAX_PASSES))
        taken, idle, reason = 0, 0, ""
        # Intention: the web lane's wait when it has nothing — doubling while
        # there is nothing, back to none the moment there is (lanes.py).
        web_wait = 0.0
        # Intention: ASK THE CURRENT QUESTION OF EVERY OLD ANSWER, BEFORE THE
        # LEDGER IS READ. The old build check closed a unit for any non-empty
        # file at the artifact's path, and `settled.held_down` will not raise a
        # `done` unit while nothing about its target has changed — so sixty
        # units closed on bytes would have stayed closed for ever, including
        # every missing part of the eye. Correcting the checker alone changes
        # nothing that is already wrong.
        #
        # Andrew, 2026-09-11: "fold it into the loop instead." It runs before
        # `ledger()` so the numbers a person is shown at the end of the run are
        # counted against the corrected queue and not the one it started with.
        # Nothing remembers that it has run, because the question cannot match
        # a unit it has already reopened — see warp2/work/reopen.py.
        # The card lane's job only: builds are not the web lane's.
        if self.lane.card:
            self.pathway.act(
                "reopen_false_builds", reopen_false_builds, target="work:queue",
                args=(self.queue,), mutating=True, isolate=False,
                score=int(SCORE_SETTLE),
                basis="every settled build unit, asked the current question",
                occurrence=self.this_pass(),
                produced=("work:queue", "store:facts"))
            # Intention (Andrew, 2026-10-29, the hybrid; BUILD_LOG 911): a unit set down as learned comes back when a
            # model's level on the rules it failed has risen (warp2/work/reopen.py reopen_learned).
            from warp2.work.reopen import reopen_learned
            self.pathway.act(
                "reopen_learned", reopen_learned, target="work:queue",
                args=(self.queue,), mutating=True, isolate=False,
                score=int(SCORE_SETTLE),
                basis="every learned unit, against the models' level on the rules it failed now",
                occurrence=self.this_pass(),
                produced=("work:queue", "store:facts"))
        before = self.queue.ledger()
        from warp2.train.runner import TrainingRunner
        training = TrainingRunner(self.pathway.journal.path.parent.parent,
                                  store=self.store,
                                  deadlines=self.pathway.deadlines)
        # Intention: one keeper of when each repeating step last had a turn,
        # reading the same measured costs everything else reads.
        #
        # AND TRAINING'S SHARE IS NOT A SETTING. Andrew, 2026-09-11: "Most of
        # what it does should be training until it becomes more competent", and
        # asked how big the share should be: "it should be a training amount
        # that is connected to how much it is able to do when it is asked to do
        # somthing. So it will be a lot at first and then go down as it makes
        # less mistakes." So it is one minus how much of its work the door is
        # accepting — 80% of the machine while nothing lands, a twentieth once
        # everything does, and nothing to decide in between. See
        # warp2/train/competence.py.
        from warp2.train.competence import Competence
        competence = Competence(mistakes=self.mistakes)
        share_of_time = lambda: competence.share()["share"]
        # Intention: THE SIDE STEPS TAKE THEIR TURNS HERE, through the same
        # door and the same cadence as everything else. Andrew, 2026-09-18:
        # "make sure all of the parts are hooked up inside of it." They had
        # been running in a hand-made loop in run.py that bypassed this whole
        # method. See warp2/work/side/.
        from warp2.work.side import SideTurns
        side = SideTurns(self, score=int(SCORE_DERIVE))
        cadence = Cadence(self.pathway.deadlines,
                          shares={"train": share_of_time,
                                  **side.shares(share_of_time)})
        passes_report = []
        # Intention: THE ACTION CYCLE (warp2/work/phases.py, Andrew
        # 2026-09-24) for the card lane when it runs for good: one phase a
        # pass — queued work, random research, general training, then
        # self-improvement — with what was asked for looked at every pass.
        # A run of a set number of passes (a test, a probe) is the old
        # every-pass loop, unchanged.
        from warp2.work.phases import ORDER as phases_order, Phases, WORK
        phases = Phases(self.state) if (continuous and self.lane.card) else None
        idle_phases = 0
        more_to_index = index_first

        for number_of in range(wanted):
            if self.pathway.stop.raised():
                reason = "ALL_STOP is raised"
                break

            # Intention (2026-10-03): the GPU memory the last pass cached but
            # no longer uses is given back first (warp2/work/gpu_cache.py), so
            # the card is not run past its size into shared system memory.
            from warp2.work.gpu_cache import release
            release()
            # Intention: THE CLEAN RELOAD. Asked before the pass starts, so a
            # changed source is only taken up between whole passes.
            ending = boundary() if boundary else ""
            if ending:
                reason = ending
                break
            # Intention (Andrew, 2026-11-29 19:00: "it should adapt to what is there with what it is doing";
            # BUILD_LOG 2439): A SHORT ROOM NARROWS THE WORK, IT DOES NOT STOP IT. Between passes the process
            # gives back its own unused memory and, if what is short is its own grown memory, asks for a fresh
            # start - and then the pass goes on, taking the steps that size their own work to the room there is
            # (warp2/work/side/turns.py:_fits_the_room). It no longer sleeps until another program gives memory
            # back, which it could wait for for ever. What comes back here is only an ending (a reload asked for
            # mid-pass, or ALL_STOP). See memory_gate.py and warp2/room/tight.py.
            from warp2.work.memory_gate import fit_to_the_room
            room_said = fit_to_the_room(self.pathway.stop, boundary=boundary, start_fresh=self._ask_fresh_start)
            if room_said:
                reason = room_said
                break
            # Intention: WHAT FIRES IS DECIDED BY WHAT IT COSTS. Both of these
            # were `number_of % 20` — the same counter for two steps that cost
            # nothing like each other. `index_tree` is about 20 s and training
            # is ten minutes, so one ran far too rarely and the other took half
            # the machine and finished nothing. A pass is not a unit of time,
            # and time is what was being shared out. See warp2/work/cadence.py.
            # Intention (Andrew, 2026-11-10 21:27: "The first for now" - the warp runs with every other step paused, so
            # only the steps that build the knowledge graph run; BUILD_LOG 1505): while the focus file says
            # "only_side_steps" (warp2/train/focus.py), a pass is one side turn and nothing else.
            from warp2.train.focus import only_side_steps
            if only_side_steps(self.state):
                result = {"only_side_steps": True, "side": side.take(cadence, occurrence=self.this_pass())}
                taken += 1
                passes_report.append(result)
                if len(passes_report) > int(MAX_PASSES):
                    del passes_report[0]
                if not result["side"]:
                    _time.sleep(1.0)
                continue
            phase = phases.next(share_of_time()) if phases is not None else WORK
            if phase != WORK:
                result = self.take_a_phase(phase, side, cadence, training, competence)
                # Intention: A PHASE WITH NOTHING TO DO IS NEITHER GOOD NOR BAD.
                # It is not counted for or against the phase, and it costs no
                # wait — the next phase comes at once. Only a whole round of
                # phases with nothing to do waits (MEASURED in a smoke run
                # 2026-09-24: empty phases each slept a second).
                if result.get("idle"):
                    idle_phases += 1
                    if idle_phases >= len(phases_order):
                        idle_phases = 0
                        _time.sleep(1.0)
                else:
                    idle_phases = 0
                    if result.get("ended", True):
                        phases.went(phase, bool(result.get("moved")))
                taken += 1
                passes_report.append(result)
                if len(passes_report) > int(MAX_PASSES):
                    del passes_report[0]
                continue
            indexing = self.lane.card and (more_to_index or (continuous and cadence.due("index_tree")))
            if indexing:
                cadence.took_its_turn("index_tree")
            result = self.pass_once(index=indexing)
            if indexing:
                cadence.that_took("index_tree")
            more_to_index = bool(result.get("more_to_index"))
            taken += 1
            # Intention (2026-11-21, "Research gets its own turns"): when nothing closed this pass, the research reads
            # come first - before the side step - so a long side step never holds them back (_research_turn).
            early = result["settled"] if isinstance(result.get("settled"), dict) else {}
            if early.get("state") not in ("done", "sunk") and self.lane.takes_step("read_while_quiet"):
                self._research_turn()
            # Intention: what the gate said about this pass's writes becomes
            # training data, then one side step takes its turn if one is due.
            if self.lane.card:
                side.after_pass(result, occurrence=self.this_pass())
            result["side"] = (side.take(cadence, occurrence=self.this_pass()) if phases is None
                              else side.take_urgent(cadence, occurrence=self.this_pass()))
            if phases is not None and result.get("item"):
                # Intention: the work phase is counted only when it had work —
                # done is how it is going; sunk, or left open, is not.
                settled_now = result["settled"] if isinstance(result.get("settled"), dict) else {}
                if settled_now.get("state") in ("done", "sunk"):
                    phases.went(WORK, settled_now.get("state") == "done")
            # Intention: training is the card's; the web lane never touches it.
            if self.lane.card and phases is None and cadence.due("train"):
                self._training_turn(result, training, competence, cadence)
            passes_report.append(result)
            if continuous and len(passes_report) > int(MAX_PASSES):
                del passes_report[0]
            stopped_msg = str(result.get("stopped") or "")
            if stopped_msg and not continuous:
                reason = stopped_msg
                break
            # Intention: PROGRESS IS SOMETHING CLOSING. Raising more work is not
            # progress — it is the 0.9% defect itself, and counting it here
            # would let a loop declare itself busy forever by deriving. Done
            # counts; sunk counts too, because setting a thing down for a
            # stated reason is a real result.
            settled = result["settled"] if isinstance(result["settled"], dict) else {}
            moved = settled.get("state") in ("done", "sunk")
            # Intention: A QUIET PASS IS TIME TO READ. It used to sleep a second
            # or stop. Now it spends the pass on open work nothing has looked
            # anything up about — a few at a time, through the one door like
            # everything else, so a loop with nothing to close is still
            # learning rather than waiting.
            if not moved and self.lane.card:
                # Intention (2026-11-21, "the mine moves in quiet stretches too"): a pass that closed nothing runs a
                # few rows of the vault's mine, as a save does (warp2/vault/mined/touch.py quiet).
                from warp2.vault.mined.touch import quiet as mine_quietly
                self.pathway.act(
                    "mine_while_quiet", mine_quietly, args=(self.state,), target="vault:mined", mutating=True,
                    score=int(SCORE_DERIVE), basis="unmeasured", occurrence=self.this_pass(), isolate=False,
                    produced=("vault:mined",))
            if not moved and self.lane.takes_step("read_while_quiet"):
                # Intention: when nothing closed, continuously improve what it has:
                # recheck recorded proofs to ensure existing components remain verified,
                # and self-refine the knowledge graph and procedural action memory.
                if self.lane.card and getattr(self, "proof", None) is not None:
                    try:
                        self.recheck_proofs(limit=5)
                    except Exception as exc:
                        noted("warp2/work/loop.py:Loop.run", exc)
                try:
                    if self.lane.card:
                        self.refine(occurrence=self.this_pass())
                        self.refine_procedural(occurrence=self.this_pass())
                except Exception as exc:
                    noted("warp2/work/loop.py:Loop.run", exc)
            idle = 0 if moved else idle + 1
            # Intention: THE WEB LANE WAITS BY DOUBLING, not by a fixed second:
            # from one beat up to the silence bound while nothing comes, and
            # back to none the moment something moves. A wait, never a limit.
            if self.lane.web and continuous:
                from warp2.record.heartbeat import BEAT_SECONDS, SILENT_SECONDS
                web_wait = 0.0 if moved else min(float(SILENT_SECONDS),
                                                 max(float(BEAT_SECONDS), 2.0 * web_wait))
                ends = _time.monotonic() + web_wait
                while _time.monotonic() < ends and not self.pathway.stop.raised():
                    _time.sleep(min(float(BEAT_SECONDS), max(0.0, ends - _time.monotonic())))
                continue
            if idle >= int(IDLE_PASSES):
                if continuous:
                    _time.sleep(1.0)
                    continue
                reason = f"no progress in {idle} passes"
                break
            elif not moved and continuous:
                _time.sleep(1.0)
        else:
            reason = f"took the {taken} passes it was asked for"

        after = self.queue.ledger()
        return {"passes": taken, "reason": reason, "before": before, "after": after,
                "closed": after["done"] - before["done"],
                "sunk": after["sunk"] - before["sunk"],
                "detail": passes_report}


# Intention: one callable the pathway can run, holding the three refinements
# that belong together. They are one action because they are one event — a unit
# closed — and splitting them would put three entries in the record for one
# thing that happened.
# Intention: the three refinements the layer can do with no model and no
# opinion, plus the one that carries a changed rule back over what the old rule
# wrote. `unspeakable` is counted separately from `retired` because they answer
# different questions — a term that covers nothing versus a term that should
# never have existed — and one number would have hidden which was happening.
# Intention: EACH REFINEMENT IS BOUNDED AND SAYS WHETHER IT FINISHED. Hitting
# the bound is not a failure — it is a backlog being taken in bites — but a
# caller that cannot tell "nothing left to do" from "stopped at the line" will
# read a steady trickle as a healthy system rather than as one that never
# catches up. `more` names the ones that stopped early.
def _refine(overgraph) -> dict:
    from warp2.store.overgraph import REFINE_PER_PASS, RETIRE_PER_PASS

    # Intention: WHAT EVERY TERM COVERS, WORKED OUT ONCE FOR THE WHOLE
    # REFINEMENT. Both retirement and merging ask the same question of the same
    # network, and it is only a different question if something between them
    # invalidated an edge — so it is asked again exactly when that happened and
    # not otherwise. MEASURED on the live store, 2026-09-10: 44,271 terms,
    # `things_of` 0.34 ms each, so the two sweeps cost 30 SECONDS per closed
    # unit and 53% of the whole run. One pass over the derivations answers it
    # for every term at once.
    # Intention: and WHICH THINGS ARE TERMS is asked once too. All three
    # sweeps walked the same 45,000 rows of `kind` separately, each building a
    # dict per row on the way past.
    covered = overgraph.extents()
    kinds = overgraph.store.attributed("kind")
    retired = overgraph.retire_empty(extents=covered, kinds=kinds)
    unspeakable = overgraph.retire_unspeakable(kinds=kinds)
    if retired or unspeakable:
        covered = overgraph.extents()
        kinds = overgraph.store.attributed("kind")
    done = {
        "retired": retired,
        "unspeakable": unspeakable,
        "merged": len(overgraph.merge_identical(extents=covered, kinds=kinds)),
        "confirmed": len(overgraph.confirm_candidates()),
    }
    at_the_line = {"retired": REFINE_PER_PASS, "unspeakable": RETIRE_PER_PASS,
                   "merged": REFINE_PER_PASS, "confirmed": REFINE_PER_PASS}
    # Intention: A LIST, NOT A TUPLE, and the record is why. This value is
    # preserved through the pathway, and the exactness law refuses anything
    # that would not come back the way it went in — a tuple returns as a list,
    # so storing one is a silent change of type. Caught by the door on the
    # first run of this, which is what the door is for.
    done["more"] = [name for name, count in done.items()
                    if isinstance(count, int) and count >= at_the_line.get(name, 0)]
    return done
