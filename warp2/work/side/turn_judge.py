# WARP3/warp2/work/side/turn_judge.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/turn_judge.py
#  Used by   : warp2/work/side/turns.py (ORDER); tests.
#  Uses      : warp2/work/side/step.py (Step); warp2/publish/sent_builds.py (SentBuilds - what was sent to
#              GitHub, build by build); warp2/chat_learning/cuts.py (CutRecord, line_for - the history cuts of
#              conversations, BUILD_LOG 2718); warp2/train/outputs.py (Outputs - each model's record: what it
#              gave, and how it was graded); warp2/record/kept_file.py; (stdlib) json, math, re, pathlib.
#  Description:
#    THE JUDGE OF EVERYTHING NEW THE WARP DOES. A warp step of its own. Each turn it reads what has been written to
#    the journal since it last looked - every finished turn of every step - and puts it, a numbered line a turn,
#    before ONE model as the judge. The models take the judge's seat in turn. For each line the judge says one of:
#      IMPROVED       - the turn made something better, or something new that is of use;
#      BEST POSSIBLE  - the turn shows proof this is the best that can be done on this machine;
#      FAILED         - anything else. A turn that ran and gave nothing, was skipped, asked for nothing, or was
#                       turned down is a failure, the same as one that broke.
#    The verdict goes on the record of the model that did the turn (warp2/train/outputs.py - the record the models
#    are graded and trained from, and the Eye is taught from), with the judge named and its reason. A turn no model
#    did goes on the warp's own record. A judge never judges a turn it did itself: that line is held for the next
#    judge, and so is a line the judge gave no verdict for. The judging's own turns are not judged by it.
#    A zero-verdict receipt names the house request, when known, and the evidence root and digest of the exact
#    answer, so silence can be distinguished from unread text without changing how a verdict is read.
#    ANYTHING NEW TO THE MODEL IN USE IS JUDGED TOO (BUILD_LOG 2610): a part of the KG a model was given for the
#    first time is a line of its own - the thing, what the store says of it, the work it was given for and how
#    that went. The judge's word on it is written on the thing in the KG (`judged_new_to:<model>`).
#    A FAILURE IS ACTED ON (BUILD_LOG 2614): it is kept by the step's name (judged_failures.py) and at the step's
#    next turn the side lane treats it as a step that broke - spaced out, and a fix for its file offered. A step a
#    restart cut (the supervisor's for a stuck step) is failed here from the record of what restarts lost, with
#    no model asked.
#    ALL THE WRONG IS TRAINING (BUILD_LOG 2615): every verdict here - a failed turn, a cut step, a step the
#    supervisor calls slow or stuck, a thing that did not help the model it was new to - goes on the record the
#    models' own training and the Eye's lessons are made from (warp2/train/outputs.py; outputs_rows.py: a wrong
#    is taught as judging it, weighted by how far it fell short, never as an answer to copy).
#    TAG REPAIR FOR THE NEWEST (BUILD_LOG 2613): as each line is judged, the things it was about have their tags
#    repaired (warp2/tags/repair.py) and the verdict is given to the check family of tag types. Older things are
#    gone over in depth by a step of their own (warp2/work/side/tag_repair.py).
#    WHAT IS SENT TO GITHUB IS JUDGED TOO (BUILD_LOG 2663): every build a sent record carried is a line of its
#    own - the build, who built it, and what its build-log entry says it changed and proved
#    (warp2/publish/sent_builds.py). The verdict goes on the builder's own record, like any doer's.
#    A CONVERSATION'S HISTORY CUTS ARE JUDGED TOO (BUILD_LOG 2718): every cut a response was given as its history
#    (warp2/chat_learning/cuts.py) is a line - what was kept, what was left out, the response; the word is kept
#    beside the cuts and goes on the Eye's record.
#    How many lines a judge is given is the whole root of the room its prompt has, each line cut to the same;
#    nothing is set here. A judge is never again handed as many lines as its answer broke on: at most half of that
#    count (BUILD_LOG 2745).
#  User intention (Andrew, 2026-12-04 00:46): "We simply set these kind of results as failures and tack them on
#    the models recorded and we will have each model take turns playing the role of judged of this kind of
#    failures. The pass conditions should be improvement or proof best possible on current machine." "We should
#    make the judge a new warp step that goes over anything new". BUILD_LOG 2609.
#    (2026-12-04 22:56): "The judge should do the things sent to GitHub as well." BUILD_LOG 2663.
# ============================================================================
"""The warp step that has one model at a time judge every new turn: improved, best possible, or failed."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from warp2.work.side.step import Step

KEPT = ("work", "turn_judge.json")
IMPROVED, BEST, FAILED = "IMPROVED", "BEST POSSIBLE", "FAILED"
THE_WARP = "the warp"
# Intention (BUILD_LOG 2718): who a history cut's verdict goes on - the Eye made the cut.
EYE_DOER = "the eye"
# Intention (BUILD_LOG 2610; Andrew 2026-12-04 00:49: "in that step they should judge anything new to the model in
# use"): beside the new turns, every part of the KG a model was given for the first time (marked by
# warp2/store/parts_sent.py) is a line for the judge - whether being given it made that model's work better.
NEW_VERB = "new to the model"
# Intention (BUILD_LOG 2663; Andrew 2026-12-04 22:56: "The judge should do the things sent to GitHub as well."):
# every build a record sent to GitHub carried is a line for the judge - whether what it changed is an improvement.
SENT_VERB = "sent to github"
# Intention (BUILD_LOG 2718; Andrew 2026-12-05 22:54: "The history should be a cut of the conversation and that should
# be something that is judged later"): every cut of a conversation given to a response as its history is a line for
# the judge (warp2/chat_learning/cuts.py) - whether it kept what the response needed and left out what it did not.
CUT_VERB = "conversation cut"
ASKING = """You are the judge of what the warp has just done. Each numbered line is one finished turn: what was done, on what, how it ended, and what came of it.
For each line give its number and ONE of these, in capitals:
IMPROVED - the turn made something better, or made something new that is of use.
BEST POSSIBLE - the turn itself shows proof that this is the best that can be done on this machine.
FAILED - anything else: it ran and nothing came of it, it was skipped, it asked for nothing, it was turned down, or it broke.
A line that begins NEW TO is a thing one model was given for the first time, and how the work went with it: judge whether being given it made that model's work better.
A line that begins HISTORY CUT is the part of a conversation a response was given as its history, what was left out, and the response: judge whether the cut kept what the response needed and left out only what it did not need (IMPROVED), or not (FAILED).
A line that begins SENT TO GITHUB is a build of the warp's own code that was sent out, with what its builder says it changed and what tests prove it: judge whether that is an improvement, by what the line itself shows.
Then a dash and your reason in a few words. One line for each numbered line. Say nothing else.

%s"""
VERDICT = re.compile(r"^\W*(\d+)\W+(IMPROVED|BEST POSSIBLE|FAILED)\b\W*(.*)$", re.IGNORECASE)


def line_of(entry: dict, room: int) -> str:
    """Intention: one finished turn as the line a judge reads, no longer than the room a line has."""
    came = json.dumps(entry.get("value"), sort_keys=True, default=str)
    said = f"{entry.get('verb')} on {entry.get('target', '')} -> {entry.get('outcome')}"
    if entry.get("error"):
        said += f" (error: {entry.get('error')})"
    return " ".join(f"{said}: {came}".split())[:max(1, int(room))]


# Intention: where a finished turn names the things it was about - its target, and these words in what came of it.
NAMED_IN = ("about", "artifact", "need", "target", "subject", "note", "a_note", "thing")


def things_of(entry: dict) -> list:
    """Intention (BUILD_LOG 2613): the names a finished turn says it was about, each once - what the judge repairs
    the tags of. Whether the KG holds anything of a name is asked when it is repaired, not here."""
    found = [str(entry.get("target") or "")]
    value = entry.get("value")
    if isinstance(value, dict):
        found += [str(value[key]) for key in NAMED_IN if isinstance(value.get(key), str)]
    return [name for name in dict.fromkeys(found) if name]


def doer_of(entry: dict, names: list) -> str:
    """Intention: the model that did the turn - named on the entry's stamp or in what came of it; the first of
    the fleet's models its result speaks of; the warp itself when no model did it."""
    stamp, value = entry.get("stamp"), entry.get("value")
    if isinstance(stamp, dict) and stamp.get("model"):
        return str(stamp["model"])
    if isinstance(value, dict):
        for key in ("model", "at_model"):
            if value.get(key):
                return str(value[key])
    text = json.dumps(value, default=str)
    for name in names:
        if str(name) in text:
            return str(name)
    return THE_WARP


def read_verdicts(said: str) -> dict:
    """Intention: {line number: (verdict, reason)} read out of what the judge wrote - a line that is not a number
    and one of the three words is not a verdict."""
    found = {}
    for line in str(said or "").splitlines():
        hit = VERDICT.match(line.strip())
        if hit:
            found[int(hit.group(1))] = (hit.group(2).upper(), hit.group(3).strip())
    return found


class NewTurns:
    """Intention: the journal read forward from where the judging last stopped. The first time it stands at the
    journal's end - the judge goes over what is new from now on, not the months behind it."""

    def __init__(self, state, kept: dict, own_verb: str) -> None:
        """Intention: the journal, the kept place in it, and the judging's own verb (never judged by itself)."""
        self.journal = Path(state) / "journals" / "continuous.jsonl"
        self.own = str(own_verb)
        at = kept.get("at")
        self.at = int(at) if isinstance(at, int) else self.size()
        self.end = self.at

    def size(self) -> int:
        """Intention: how long the journal is now; none is nothing."""
        return self.journal.stat().st_size if self.journal.is_file() else 0

    def waiting(self) -> bool:
        """Intention: whether anything has been written since the judging last looked."""
        return self.size() > self.at

    def block(self, many: int) -> list:
        """Intention: the next finished turns, at most `many`; where the block ends is kept in `end`."""
        found = []
        if not self.journal.is_file() or many <= 0:
            return found
        with self.journal.open("rb") as lines:
            lines.seek(self.at)
            while len(found) < many:
                line = lines.readline()
                if not line.endswith(b"\n"):
                    break   # Intention: the journal's end, or a line still being written - left for the next look.
                self.end = lines.tell()
                try:
                    entry = json.loads(line)
                except ValueError:  # fault: ok a line that is not an entry is passed by; the journal is not this file's to mend
                    continue
                if isinstance(entry, dict) and entry.get("verb") and entry.get("outcome") \
                        and entry.get("verb") != self.own:
                    found.append(entry)
        return found


class JudgeTurnsStep(Step):
    """Intention: one model, in its turn as judge, over everything new; each verdict on the doer's own record."""

    verb = "judge_what_is_new"
    sizes_itself = True
    target = "state:training"
    produced = ("state:training",)

    def place(self) -> Path:
        """Intention: where the judging keeps its place, whose turn it is, and what is held for the next judge."""
        return Path(self.shared.state).joinpath(*KEPT)

    def kept(self) -> dict:
        """Intention: what the last turn kept; nothing kept is a first turn."""
        from warp2.record.kept_file import read_kept
        return dict(read_kept(self.place(), dict))

    def behind(self) -> bool:
        """Intention: behind while there is anything new nobody has judged, or lines held for the next judge."""
        kept = self.kept()
        if bool(kept.get("held")) or NewTurns(self.shared.state, kept, self.verb).waiting():
            return True
        if self.new_to_models(1, 1):
            return True
        if self.sent_waiting(kept):   # BUILD_LOG 2663: a record sent to GitHub that nobody has judged
            return True
        return self.cut_record().waiting(int(kept.get("cuts_at") or 0))   # BUILD_LOG 2718: a history cut not judged

    def body(self) -> dict:
        """Intention: the next judge takes the seat, reads the new turns, and each verdict is written down."""
        from warp2.record.kept_file import write_kept
        names = self.names()
        if not names:
            return {"judged": 0, "why": "no model is here to judge"}
        kept = self.kept()
        cut, losses_at = self.cut_steps(kept)
        slow, slow_seen = self.slow_steps(kept)
        seat = int(kept.get("seat") or 0)
        judge = names[seat % len(names)]
        room = int(self.room(judge))
        many = max(1, math.isqrt(max(1, room)))
        reader = NewTurns(self.shared.state, kept, self.verb)
        waiting = [tuple(one) for one in (kept.get("held") or [])]
        waiting += [(doer_of(entry, names), str(entry.get("verb")), str(entry.get("target") or ""),
                     line_of(entry, many), tuple(things_of(entry)))
                    for entry in reader.block(max(0, many - len(waiting)))]
        already = {(one[0], one[2]) for one in waiting if one[1] == NEW_VERB}
        waiting += [one for one in self.new_to_models(max(0, many - len(waiting)), many)
                    if (one[0], one[2]) not in already]
        # Intention (BUILD_LOG 2663): and every build sent to GitHub since the judging last looked there.
        sent, sent_at = self.sent_to_github(kept, max(0, many - len(waiting)), many)
        waiting += sent
        # Intention (BUILD_LOG 2718): and every history cut of a conversation since the judging last read them.
        cuts, cuts_at = self.cuts_to_judge(kept, max(0, many - len(waiting)), many)
        waiting += cuts
        mine = [one for one in waiting if one[0] == judge]
        others = [one for one in waiting if one[0] != judge]
        # Intention (BUILD_LOG 2634; measured 2026-12-04 10:05: the coder was handed 97 lines at once, wrote nothing
        # that could be read, and all 97 were held - the next judge would be handed all 97 again): A JUDGE IS ASKED
        # ONLY AS MANY LINES AS IT HAS SHOWN IT CAN READ. Each judge's count is kept: it doubles from what it read
        # last time, and falls to one line when it read none (BUILD_LOG 2641). The lines not asked
        # keep their place for the next turn.
        can_read = dict(kept.get("can_read") or {})
        # Intention (BUILD_LOG 2730; live 2026-12-06 10:34Z: granite-4.1-3b, with no count yet, was handed all ~150
        # held lines - more than its room's root, and lines cut for other judges' rooms (up to 311 characters) -
        # and broke again, CUDA out of memory, 11.53 GiB asked on an 8 GiB card): NO JUDGE IS ASKED MORE LINES THAN
        # THE ROOT OF ITS OWN ROOM, NOR ANY LINE LONGER THAN THAT ROOT, whatever its count says or when it has none.
        # The count still searches below that; a line cut shorter here keeps its whole text in `held`.
        limit = max(1, min(len(others), many, int(can_read.get(judge) or many)))  # fault: ok one line is the least a judge can be asked
        # Intention (BUILD_LOG 2745; live 2026-12-06 18:38Z: qwen2.5-coder-1.5b-instruct, whose room is 32,768
        # tokens, was handed 306 lines - 19,843 tokens - and broke, CUDA out of memory, 17.60 GiB asked on an 8 GiB
        # card; granite-4.1-3b and the coder had each broken once already, and the doubling from one line climbs back
        # to where it broke): A JUDGE IS NEVER AGAIN HANDED AS MANY LINES AS IT BROKE ON. The count it broke on is
        # kept; its next counts stay at or under half of it, so a second break halves again. Measured per judge,
        # nothing set here.
        broke_at = dict(kept.get("broke_at") or {})
        if int(broke_at.get(judge) or 0) > 0:
            limit = max(1, min(limit, int(broke_at[judge]) // 2))  # fault: ok one line is the least a judge can be asked
        asked, not_asked = others[:limit], others[limit:]
        prompt = ASKING % "\n".join(f"{at}. {one[3][:many]}" for at, one in enumerate(asked, start=1))
        try:
            said = self.ask(judge, prompt) if asked else ""
        except Exception:  # fault: ok - the step's error still goes on, after its place is kept
            # Intention (BUILD_LOG 2701; live 2026-12-05 20:08Z and again: granite-4.1-3b, with no count yet, was
            # handed all 133 held lines, its answer broke - CUDA out of memory, 11.38 GiB asked on an 8 GiB card -
            # and nothing was kept, so the same judge was handed the same 133 lines the next turn and broke the
            # same way): A JUDGE WHOSE ANSWER BROKE READ NOTHING. It is asked one line next time (BUILD_LOG 2641's
            # floor), the seat moves on, and every line keeps its place for the next judge.
            can_read[judge] = 1
            broke_at[judge] = len(asked)
            write_kept(self.place(), {"at": reader.end, "seat": seat + 1, "held": [list(one) for one in waiting],
                                      "models": dict(kept.get("models") or {}), "losses_at": losses_at,
                                      "slow_seen": slow_seen, "can_read": can_read, "sent_at": sent_at,
                                      "cuts_at": cuts_at, "broke_at": broke_at})
            raise
        verdicts = read_verdicts(said) if asked else {}
        tally = dict(kept.get("models") or {})
        counts, unread, repaired = {IMPROVED: 0, BEST: 0, FAILED: 0}, [], 0
        for at, one in enumerate(asked, start=1):
            if at not in verdicts:
                unread.append(one)
                continue
            verdict, why = verdicts[at]
            if one[1] == NEW_VERB:
                self.record_new(one, judge, verdict, why)
            elif one[1] == CUT_VERB:
                # Intention (BUILD_LOG 2718): the word on the cut is kept beside the cuts, by the cut's key, and goes on
                # the Eye's record (the cut is the Eye's), so how each kind of cut does can be read and learned from.
                self.cut_record().judged(one[2], verdict, why, judge)
                self.record(one, judge, verdict, why)
            elif one[1] == SENT_VERB:
                # Intention (BUILD_LOG 2663): on the builder's own record; a build is not a step, so there is no
                # step to space out - a failed one is said in the thread, by its build and its builder.
                self.record(one, judge, verdict, why)
                if verdict == FAILED:
                    self.shared.tell(f"The judge ({judge}) FAILED something sent to GitHub - {one[2]} by {one[0]}: "
                                     f"{why or 'no reason given'}")
            else:
                self.record(one, judge, verdict, why)
                self.note_for_the_step(one[1], verdict, why, judge)
            repaired += self.repair_tags(one, verdict != FAILED)
            counts[verdict] += 1
            row = tally.setdefault(one[0], {IMPROVED: 0, BEST: 0, FAILED: 0})
            row[verdict] = int(row.get(verdict, 0)) + 1
        judged = sum(counts.values())
        answer_receipt = {}
        if asked:
            # Intention (BUILD_LOG 2641; measured 2026-12-04 17:25: qwen3 was handed 133 lines, took 393 s and wrote
            # one code; halving would have cost seven more such turns): a judge that read NOTHING is asked one line
            # next time, and doubles from what it reads - the search starts again from the floor.
            can_read[judge] = max(1, 2 * judged) if judged else 1  # fault: ok doubling is the step of the search, one line its floor
            if not judged:
                answer_receipt = self.judge_read_nothing(judge, prompt, said, len(asked))
        held = [list(one) for one in mine + unread + not_asked]
        write_kept(self.place(), {"at": reader.end, "seat": seat + 1, "held": held, "models": tally,
                                  "losses_at": losses_at, "slow_seen": slow_seen, "can_read": can_read,
                                  "sent_at": sent_at, "cuts_at": cuts_at, "broke_at": broke_at})
        if judged:
            self.shared.tell(f"The judge ({judge}): {judged} new turns read - {counts[IMPROVED]} improved, "
                             f"{counts[BEST]} best possible, {counts[FAILED]} failed; {len(held)} held for the next judge")
        return {"judge": judge, "judged": judged, "improved": counts[IMPROVED], "best_possible": counts[BEST],
                "failed": counts[FAILED], "held_for_the_next_judge": len(held), "asked": len(asked),
                "judge_can_read": int(can_read.get(judge) or 0),
                "tags_repaired": repaired, "cut_steps_failed": cut, "slow_steps_failed": slow,
                **answer_receipt}

    def record(self, one: tuple, judge: str, verdict: str, why: str) -> None:
        """Intention: the verdict on the doer's own record - what it did, whether it passed, who judged and why."""
        from warp2.train.outputs import Outputs
        doer, verb, target, line = one[:4]
        outputs = Outputs.for_state(self.shared.state)
        oid = outputs.keep(doer, f"{verb} on {target}", line, kind=f"turn: {verb}", about=target)
        passed = verdict != FAILED
        outputs.graded(oid, passed=passed, score=float(passed), faults=() if passed else (why or "nothing came of it",),
                       by={judge: float(passed)}, how=f"the judge of new turns: {verdict}", kind=f"turn: {verb}",
                       about=target, target=target)

    def judge_read_nothing(self, judge: str, prompt: str, said: str, asked: int) -> dict:
        """Intention (BUILD_LOG 2634; Andrew 2026-12-04: "All the wrong should be added to eye and lora training"):
        a judge that was asked and wrote no verdict that could be read has failed as a judge - that goes on the
        judge's own record, with what it was asked and what it wrote."""
        from warp2.train.outputs import Outputs
        # Intention: join this ask's identity to its exact answer, including silence; a non-house model has
        # no house request ID. The verdict parser and the existing grade are unchanged by this receipt.
        fleet = getattr(getattr(self.shared, "loop", None), "fleet", None)
        request_id_of = getattr(fleet, "request_id_of", None)
        request_id = str(request_id_of(judge) or "") if callable(request_id_of) else ""
        outputs = Outputs.for_state(self.shared.state)
        oid = outputs.keep(judge, prompt, said, kind="turn: judge_what_is_new", about="the judge's own answer")
        outputs.graded(oid, passed=False, score=0.0,
                       faults=(f"asked for a verdict on {asked} lines and wrote none that could be read",),
                       by={"the warp": 0.0}, how="read by the judge step: no numbered verdict in the answer",
                       kind="turn: judge_what_is_new", about="the judge's own answer", target="judge_what_is_new")
        return {"request_id": request_id,
                "answer_evidence": {"root": str(outputs.evidence.root.resolve()), "sha256": outputs.evidence.put(said)}}

    def store(self):
        """Intention: the KG, where what was new to a model is marked; none for a stand-in with no loop."""
        return getattr(getattr(self.shared, "loop", None), "store", None)

    def new_to_models(self, most: int, room: int) -> list:
        """Intention: the parts of the KG a model was given for the first time and nobody has judged yet - at most
        `most`, each as (the model, NEW_VERB, the part, the line a judge reads)."""
        from warp2.store.parts_sent import NEW_TO, WAITING
        store = self.store()
        found = []
        if store is None or most <= 0:
            return found
        for thing, attr in sorted(store.attributed_like(NEW_TO)):
            if len(found) >= most:
                break
            rows = store.current(subject=thing, attr=attr)
            said = str(rows[0].get("value") or "") if rows else ""
            if not said.startswith(WAITING):
                continue
            model = attr[len(NEW_TO):]
            _state, kind, went = (said.split("|") + ["", ""])[:3]
            about = "; ".join(f"{row.get('attr')}: {row.get('value')}" for row in store.current(subject=thing)
                              if row.get("attr") and not str(row.get("attr")).startswith((NEW_TO, "helped", "judged")))
            line = f"NEW TO {model}: {thing} ({about}) - given for {kind} work that {went}"
            found.append((model, NEW_VERB, str(thing), " ".join(line.split())[:max(1, int(room))]))
        return found

    def sent(self):
        """Intention (BUILD_LOG 2663): the reader of what was sent to GitHub; none for a stand-in with no tree."""
        root = getattr(self.shared, "root", None)
        if root is None:
            return None
        from warp2.publish.sent_builds import SentBuilds
        return SentBuilds(root)

    def sent_waiting(self, kept: dict) -> bool:
        """Intention (BUILD_LOG 2663): whether a record has been sent to GitHub since the judging last looked there.
        A folder that cannot say (no tree, no git, never sent) has nothing waiting."""
        reader = self.sent()
        tip = reader.tip() if reader is not None else ""
        return bool(tip) and tip != str(kept.get("sent_at") or "")

    def sent_to_github(self, kept: dict, most: int, room: int) -> tuple:
        """Intention (BUILD_LOG 2663): (the builds sent to GitHub that nobody has judged, each as (the builder,
        SENT_VERB, the build, the line a judge reads, no things); the record the judging now stands at). With no
        room left this turn, nothing is taken and the place does not move."""
        from warp2.publish.sent_builds import line_for
        last = str(kept.get("sent_at") or "")
        reader = self.sent()
        if reader is None or most <= 0:
            return [], last
        builds, at = reader.since(last, most)
        return [(build["by"], SENT_VERB, f"build:{build['build']}" if build["build"] else f"record:{build['record']}",
                 line_for(build, room), ()) for build in builds], at

    def cut_record(self):
        """Intention (BUILD_LOG 2718): the chat's record of history cuts and of the judge's word on them."""
        from warp2.chat_learning.cuts import CutRecord
        return CutRecord(Path(self.shared.state) / "chat_learning")

    def cuts_to_judge(self, kept: dict, most: int, room: int) -> tuple:
        """Intention (BUILD_LOG 2718): (the history cuts nobody has judged, each as (the Eye, CUT_VERB, the cut's
        key, the line a judge reads, no things); the line the reading now stands at)."""
        from warp2.chat_learning.cuts import line_for
        found, at = self.cut_record().since(int(kept.get("cuts_at") or 0), most)
        return [(EYE_DOER, CUT_VERB, cut["key"], line_for(cut, room), ()) for cut in found], at

    def record_new(self, one: tuple, judge: str, verdict: str, why: str) -> None:
        """Intention: the judge's word on a thing that was new to a model, written on the thing in the KG, and
        the mark that it was waiting taken off."""
        from warp2.store.parts_sent import JUDGED_NEW_TO, NEW_TO
        store = self.store()
        if store is None:
            return
        model, _verb, thing, _line = one[:4]
        store.assert_fact(thing, "has", attr=f"{JUDGED_NEW_TO}{model}", value=f"{verdict} by {judge}: {why}")
        store.assert_fact(thing, "has", attr=f"{NEW_TO}{model}", value="judged")
        # Intention (BUILD_LOG 2615; Andrew 2026-12-04 01:30: "All the wrong should be added to eye and lora
        # training"): and on the model's own record, which is what the models' training and the Eye's lessons are
        # made from - a thing that did not help the model it was given to is a wrong like any other.
        self.record(one, judge, verdict, why)

    def note_for_the_step(self, verb: str, verdict: str, why: str, by: str) -> None:
        """Intention (BUILD_LOG 2614): a failure is ACTED ON - it is kept by the step's name for the side lane, which
        treats it at the step's next turn as it treats a step that broke (warp2/work/side/judged_failures.py). A
        pass ends the step's run of failures."""
        from warp2.work.side.judged_failures import JudgedFailures
        held = JudgedFailures(self.shared.state)
        if verdict == FAILED:
            held.failed(verb, why or "nothing came of it", by)
        else:
            held.passed(verb)

    def cut_steps(self, kept: dict) -> tuple:
        """Intention (BUILD_LOG 2614): A STEP THAT WAS CUT IS A FAILURE, WITH NO MODEL ASKED. A step ended by a
        restart - the supervisor's for a stuck step among them - writes no journal line, so the judge reads the
        record of what restarts lost (state/control/restart_losses.jsonl) from where it last stopped; the first
        time it stands at the end. (How many were failed, where the reading now stands.)"""
        path = Path(self.shared.state) / "control" / "restart_losses.jsonl"
        size = path.stat().st_size if path.is_file() else 0
        at = kept.get("losses_at")
        if not isinstance(at, int):
            return 0, size
        failed = 0
        if size > at:
            with path.open("rb") as lines:
                lines.seek(at)
                for line in lines:
                    if not line.endswith(b"\n"):
                        break
                    at += len(line)
                    try:
                        row = json.loads(line)
                    except ValueError:  # fault: ok a line that is not a row names no step
                        continue
                    if not isinstance(row, dict) or not row.get("verb"):
                        continue
                    why = (f"cut after {row.get('ran_seconds')} s against a usual {row.get('usual_seconds')} s; "
                           f"lost: {row.get('lost')}")
                    said = " ".join(f"{row['verb']} was cut by a restart ({row.get('who')}): {why}".split())
                    self.record((THE_WARP, str(row["verb"]), "", said), "the supervisor", FAILED, why)
                    self.note_for_the_step(str(row["verb"]), FAILED, why, "the supervisor")
                    failed += 1
        return failed, at

    def slow_steps(self, kept: dict) -> tuple:
        """Intention (BUILD_LOG 2615): A STEP THE SUPERVISOR CALLS SLOW OR STUCK IS A WRONG, RECORDED ONCE. Its
        verdict is only in the supervisor's own record (state/control/supervision.json); read here, the step goes
        on the warp's record as a failure with the measure beside it, once for that run of the step. (How many
        were failed, the run last seen.)"""
        from warp2.record.kept_file import read_kept
        seen = kept.get("slow_seen")
        said = read_kept(Path(self.shared.state) / "control" / "supervision.json", dict)
        work, step = said.get("step_work"), said.get("step_overdue")
        if not isinstance(work, dict) or not isinstance(step, dict) or work.get("verdict") not in ("slow", "stuck"):
            return 0, seen
        run = [str(step.get("verb")), step.get("since")]
        if run == seen:
            return 0, seen
        why = (f"{work.get('verdict')}: ran {step.get('running_seconds')} s against a usual {step.get('usual_seconds')} s - "
               f"{work.get('why')}; share of a processor {work.get('share_of_a_processor')}, "
               f"others took {work.get('others_share')}")
        line = " ".join(f"{run[0]} was {why}".split())
        self.record((THE_WARP, run[0], "", line), "the supervisor", FAILED, why)
        self.note_for_the_step(run[0], FAILED, why, "the supervisor")
        return 1, run

    def repair_tags(self, one: tuple, passed: bool) -> int:
        """Intention (BUILD_LOG 2613; Andrew 2026-12-04 01:17: "have tag repair happen on the judge step ... the
        judge will be for the newest"): the things this line was about have their tags repaired as the judge reads
        them (warp2/tags/repair.py), and the verdict is given to the check family. How many tags were put on."""
        from warp2.tags import repair
        store = self.store()
        if store is None:
            return 0
        things = list(one[4]) if len(one) > 4 else [one[2]]
        put = 0
        for thing in things:
            put += repair.repair_thing(store, str(thing))
            put += repair.after_a_check(store, str(thing), str(one[1]), passed)
        return put

    def names(self) -> list:
        """Intention: the models that take the judge's seat in turn; a test hands in its own."""
        fleet = getattr(getattr(self.shared, "loop", None), "fleet", None)
        return list(fleet.names()) if fleet is not None else []

    def room(self, judge: str) -> int:
        """Intention: how many characters this judge can be given."""
        return int(self.shared.loop.fleet.room_for_prompt(judge))

    def ask(self, judge: str, prompt: str) -> str:
        """Intention: the judge asked once."""
        return str(self.shared.loop.fleet.ask(judge, prompt) or "")
