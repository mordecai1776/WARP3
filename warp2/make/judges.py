# WARP3/warp2/make/judges.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/judges.py
#  Used by   : warp2/make/{stage,final_eval}.py.
#  Uses      : warp2/make/{scoring,trust,step_trust,ledger}.py,
#              warp2/chat_learning/asking.py (ask — one model, one prompt),
#              warp2/make/eye_judge.py (the Eye's votes: master and combined
#              parts),
#              warp2/train/outputs.py (through the fleet's `outputs`: the
#              judged work and each judge's own answer, graded),
#              warp2/wise_men/tally.py (heard_enough — the one quorum rule),
#              warp2/models/backends.py (Unreachable — a judge that could
#              not be asked at all),
#              warp2/house/asking_now.py (PanelNow - the panel's work left,
#              BUILD_LOG 2612),
#              warp2/make/judge_sight.py (JudgeSight — how well each judge
#              tells true from false, BUILD_LOG 1708).
#  Description:
#    Several models judge one answer: each gives a score, whether it is right,
#    which items of a list are wrong, and tags. The
#    verdict is the mean of the scores, each counted 1 + its judge's trust,
#    so an untried judge still counts and a proven one counts more; it passes
#    when that is above one half AND more than half of the judges' weight says
#    it is right, AND the judges who gave a readable verdict (the Eye's
#    votes included) hold more than half of the panel's weight — the same
#    quorum as the 3 wise men. Items most of the weight calls wrong are named. The maker of an answer never
#    judges its own. How many are asked is tempered by trust: once the
#    verdict can no longer change, each judge still waiting is asked with a
#    chance of one less the pool's trust — so with no trusted judges (now)
#    every model judges and tags, and as they earn trust the asking thins
#    and moves to the final evaluation, where all are always asked.
#    Each judge's score and right-or-wrong are read first from its token
#    chances on one yes/no question (the fixed-option path, item f), so they
#    cannot be unreadable; the text answer still gives tags, reasons and
#    wrong items. A judge with no token chances is read from its text, and
#    every verdict says which path it used ("paths"). When both paths give
#    a reading on the same call, both are kept ("readings", and in each
#    judge's graded line), so how far the two agree is measured, not argued.
#    A judge that could not be asked at all (its chance call raised
#    Unreachable and its text came back empty) is SKIPPED, like a judge the
#    thinning passed over: it is not listed as unreadable and not graded as
#    a failed judge, because "did not answer" is not "answered badly"
#    (backends.Unreachable). Its weight stays in the panel, as a skipped one's
#    does, so the quorum rule is unchanged. Verdicts list them ("skipped").
#    SIGHT (BUILD_LOG 1708): with a state, each judge read by its chances
#    has its weight multiplied by its sight - how well its chance of "yes"
#    tells plainly true questions from plainly false ones, read through the
#    same door (warp2/make/judge_sight.py). A judge that says "yes" to
#    everything counts for almost nothing; verdicts list each sight ("sight").
#    TEMPERATURE (BUILD_LOG 1715): the score and the right share are
#    temperatures over the whole panel - a judge's seen part gives its
#    reading, its unseen part gives one half ("cannot tell"), summed over the
#    weights before sight. A panel that cannot see sits at one half and
#    passes nothing; "seeing" in each verdict is how much of it could see.
#    A BLIND JUDGE'S TAGS WAIT FOR THE END (BUILD_LOG 2256): a judge whose
#    kept sight is 0 (it cannot tell true from false, so its score counts for
#    nothing) is read by its chances only on a usual judging call - its text
#    answer (tags, reasons, wrong items) is asked only when everyone is asked,
#    at the final evaluation's one big lump. Measured 2026-11-26: granite's
#    sight 0.0, and each of its text answers held a judging call ~20 min.
#    Its chances still come, so its sight is still measured as it ages; once
#    it can see, its text is asked on every call again. Verdicts list it
#    ("tags_later").
#    EACH JUDGE'S ASKS LEAVE A RECEIPT (BUILD_LOG 2632, Codex 785): every
#    model ask a panel makes is timed, and the house request id it was given
#    is kept (only an id that is new after the ask, so a stale one is never
#    charged to it). Verdicts list them per judge ("receipts": model_asks,
#    model_seconds, request_ids) with the panel's own seconds
#    ("panel_seconds"), so a long step can be joined to the house residency
#    lines by request id and split into its own model calls and the rest.
#  User intention (Andrew, 2026-09-24): "All models should give tags."
#    (2026-10-16, item f): "JUDGES BY FIXED-OPTION SCORING" — score the
#    fixed options directly; keep the text path only where logprobs are not
#    available, and record which path each verdict used. "as
#    the models get more capable the tag phase should be more shifted to the
#    end in one big lump to speed it up".
#    (2026-11-26, to Claude's question - keep asking granite, sight 0, on
#    every judging call, or only at the final evaluation): "Then lets go with
#    your decision on 6 and get it like that." - only at the final evaluation.
# ============================================================================
from __future__ import annotations

import hashlib
import time

from warp2.house.asking_now import PanelNow
from warp2.chat_learning.asking import ask
from warp2.make import scoring, step_trust
from warp2.models.backends import Unreachable
from warp2.record.swallowed import noted
from warp2.wise_men.tally import heard_enough

# Intention: the score an answer must pass — more right than wrong. Since
# BUILD_LOG 1715 the score is a temperature (unseen weight sits at one half),
# so this is the point of "no evidence either way", not a bar a blind panel
# can clear by noise.
PASS = 0.5


def _still_asked(answer: str, model: str, pool_trust: float) -> bool:
    """Intention: a steady draw, the same for the same answer and judge, below 1 - trust."""
    draw = int(hashlib.sha256(f"{answer}|{model}".encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    return draw >= pool_trust


def _settled(scores: dict, weights: dict, waiting: float) -> bool:
    """Intention: whether the judges not yet asked could still move the verdict across PASS."""
    total = sum(weights[m] for m in scores)
    if not total:
        return False
    lean = sum(weights[m] * (scores[m] - PASS) for m in scores)
    return abs(lean) > waiting * max(PASS, 1.0 - PASS)


class AskReceipts:
    """Intention (BUILD_LOG 2632, Codex 785): what one panel's model asks cost, per judge - to be joined to the
    house's own residency lines by request id, without counting house work that was not this panel's."""

    def __init__(self, fleet) -> None:
        """Intention: the fleet the asks go through (it knows each model's last house request id), and no asks yet."""
        self.fleet = fleet
        self.by: dict = {}

    def _last_id(self, model: str) -> str:
        """Intention: the house request id the fleet last sent for this model; "" when the fleet keeps none."""
        sent = getattr(self.fleet, "request_id_of", None)
        try:
            return str(sent(model) or "") if callable(sent) else ""
        except Exception as exc:
            noted("warp2/make/judges.py:AskReceipts._last_id", exc)
            return ""

    def timed(self, model: str, asking, *args):
        """Intention: one model ask passed on as it is; its seconds and its NEW request id kept, answered or raised."""
        before = self._last_id(model)
        began = time.monotonic()
        try:
            return asking(*args)
        finally:
            took = time.monotonic() - began
            got = self.by.setdefault(str(model), {"model_asks": 0, "model_seconds": 0.0, "request_ids": []})
            got["model_asks"] += 1
            got["model_seconds"] = round(got["model_seconds"] + took, 3)
            after = self._last_id(model)
            if after and after != before:
                got["request_ids"].append(after)


class Judges:
    """Every model a judge; the verdict weighted by what each has earned."""

    def __init__(self, fleet, ledger, state_dir=None) -> None:
        """Intention: the fleet asks; the ledger says how far each judge is trusted; with a state, the Eye judges too."""
        self.fleet = fleet
        self.ledger = ledger
        self.state_dir = state_dir

    def eye_votes(self, level: str, seen, answer: str, maker: str) -> dict:
        """The Eye's votes on this answer, none from the maker itself; {} when the Eye cannot vote.

        Intention: THE EYE IS A JUDGE LIKE ANY OTHER (Andrew, 2026-09-25) —
        its master and its combined parts (warp2/make/eye_judge.py), each
        weighted by the trust its record earns, and never grading itself.
        Asking it must never be what stops the others' verdict.
        """
        if self.state_dir is None or seen is None:
            return {}
        try:
            from warp2.make.eye_judge import votes
            return {k: v for k, v in votes(self.state_dir, level, seen, answer).items() if k != maker}
        except Exception:
            return {}

    def pool(self, maker: str = "", level: str = "*") -> list:
        """Intention: every model but the maker, most trusted first — trusted at this level.

        (2026-10-09, fix 5.5, check D9): trust is written by level and was read
        at "*", which nothing writes, so the order was alphabetical.
        """
        names = [n for n in self.fleet.names() if n != maker] if self.fleet is not None else []
        return sorted(names, key=lambda n: (-step_trust.of(self.ledger, n, level), n))

    def _keep(self, level, what, answer, maker, score, scores, right, wrong_items, why, heard_by, total,
              passed, readings=None, target: str = "", seeing: float = 1.0) -> None:
        """The judged work and every judge's own answer, graded in the record of everything.

        Intention: THE TEMPERATURE OF THE WORK (Andrew, 2026-09-25: "how good
        or bad it has done according to all other models who's output should
        be weighted by their competence in said thing") — the score here is
        already weighted by each judge's trust at this level. And each judge
        is graded too: how near its own score came to that weighted verdict,
        and whether it could be read at all — so a judge is taught by being
        right, like everything else. `target` keeps the file or item id the
        work belongs to so the vote can be paired with its later gate/check
        outcome (relay claude-31..33 / muse-53..55).
        """
        outputs = getattr(self.fleet, "outputs", None)
        if outputs is None:
            return
        try:
            faults = [f"item {n} was called wrong by most of the judges' weight" for n in wrong_items]
            faults += [f"{m}: {w}" for m, w in why.items() if w and scores.get(m, 1.0) <= PASS]
            outputs.graded_answer(maker or "unknown", answer, passed=passed,
                                  score=score if total else None, faults=faults, by=scores,
                                  how="judges", kind=f"judged:{level}", about=str(what),
                                  target=str(target or ""))
            for model, heard in heard_by.items():
                read = model in scores
                outputs.graded_answer(model, heard, passed=read,
                                      score=(1.0 - abs(float(scores[model]) - float(score))) if read else 0.0,
                                      faults=[] if read else ["its judgement could not be read"],
                                      how="judge, against the weighted verdict", kind=f"judge:{level}",
                                      about=str(what), readings=(readings or {}).get(model),
                                      target=str(target or ""))
            # Intention (BUILD_LOG 1715): a verdict no judge could see is not a
            # mistake of the work - it is noted only when some of the panel saw.
            if faults and not passed and seeing > 0.0 and self.state_dir is not None:
                from warp2.store.store import Store, store_home
                from warp2.train.mistakes import Mistakes

                mark_target = str(target or f"judged:{level}:{maker or 'unknown'}")
                store = Store(store_home(self.state_dir))
                try:
                    Mistakes(store).note(
                        mark_target,
                        "; ".join(faults[:3]),
                        stamped_by=f"judges:{level}",
                        appeal_check="re-run multi-party judge panel or verification check on current bytes",
                    )
                finally:
                    store.close()
        except Exception as exc:
            noted("warp2/make/judges.py:Judges._keep", exc)

    def judge(self, level: str, what: str, answer: str, checks: list, maker: str = "",
              context: str = "", everyone: bool = False, seen=None, target: str = "") -> dict:
        """The verdict on one answer: {score, passed, by, tags, why}.

        Intention: `everyone` asks every judge whatever trust says — the
        final evaluation's one big lump, and the KG wiring plan — and the
        maker gives its tags too (not its score).
        """
        judges = self.pool(maker, level)
        # Intention (BUILD_LOG 2632, Codex 785): each judge's asks timed, with their house request ids.
        receipts, began = AskReceipts(self.fleet), time.monotonic()
        # Intention (BUILD_LOG 2612, Codex 773): the panel's work is written down as it goes - heard, asking, left.
        panel_now = PanelNow(self.state_dir, target or what, level, judges)
        # Intention (2026-10-08): trust earned at each step counts too (warp2/make/step_trust.py).
        weights = {m: 1.0 + step_trust.of(self.ledger, m, level) for m in judges}
        pool_trust = 0.0 if everyone else step_trust.pool(self.ledger, judges, level)
        asked = scoring.prompt(level, what, answer, checks, context)
        yes_asked = scoring.yes_prompt(level, what, answer, checks, context)
        scores, tags, why, rights, wrong, unread = {}, {}, {}, {}, {}, {}
        # Intention (item f): which path each verdict was read by — "options" or "text".
        paths = {}
        # Intention (relay muse-23): every reading each judge gave — the
        # chance and the text score side by side when both came back.
        readings = {}
        # Intention: what each judge said, word for word, so its own answer is graded as itself.
        heard_by = {}
        # Intention: judges that could not be asked at all, and why (counted as skipped).
        skipped = {}
        # Intention (BUILD_LOG 2256): judges whose text waits for the final evaluation (kept sight 0).
        tags_later = [] if everyone else self._blind(judges)
        for at, model in enumerate(judges):
            waiting = sum(weights[m] for m in judges[at:])
            # Intention (2026-10-16): asking thins only once a quorum has been
            # heard — trust may cut the asking, never below half the panel.
            if (scores and _settled(scores, weights, waiting)
                    and heard_enough({"voters": list(scores)}, weights)
                    and not _still_asked(answer, model, pool_trust)):
                panel_now.passed_over(model)
                continue
            panel_now.asking(model)
            sure, reached = (receipts.timed(model, self._reading, model, yes_asked)
                             if getattr(self.fleet, "chance", None) is not None else self._reading(model, yes_asked))
            if model in tags_later and sure is not None:
                # Intention (BUILD_LOG 2256): a blind judge gives its chance only; its tags come at the end.
                # With no chance to read it by, its text is asked as before.
                said = None
            else:
                heard = receipts.timed(model, ask, self.fleet, model, asked)
                heard_by[model] = heard
                said = scoring.read(heard)
            panel_now.heard(model)
            if said is None and not reached:
                # Intention (Unreachable counted as skipped): nobody was there
                # to ask — not an unreadable answer, so the judge is neither
                # listed as unread nor graded as a failed judge.
                heard_by.pop(model, None)
                skipped[model] = "could not be asked"
                continue
            readings[model] = {k: v for k, v in (("options", sure),
                                                 ("text", said["score"] if said else None))
                               if v is not None}
            if sure is not None:
                # Intention (item f): THE FIXED OPTIONS DECIDE. The score is the
                # judge's chance of "yes"; the text, when it can be read, still
                # gives the tags, the reasons and the wrong items.
                said = said or {"tags": [], "why": "", "wrong_items": []}
                said = dict(said, score=sure, right=sure > PASS)
                paths[model] = "options"
            elif said is not None:
                paths[model] = "text"
            if said is None:
                # Intention: a judge whose answer could not be read says so, with
                # what it said, so a model that never answers usably can be seen.
                unread[model] = " ".join(str(heard).split())[:200] or "(said nothing)"
                continue
            scores[model], tags[model], why[model] = said["score"], said["tags"], said["why"]
            rights[model], wrong[model] = said["right"], said["wrong_items"]
        # Intention (BUILD_LOG 1708; Andrew 2026-09-25 "weighted by their competence in said thing"): a judge read
        # by its chances counts as far as it can tell true from false - its weight times its sight. Measured
        # 2026-11-17 (out/hc_1910.txt): through the tag door every house judge said "yes" 0.70-0.98 to true and
        # false questions alike, so its chance alone passed noise. No sight read: its weight stays as it was.
        sight = self._sight(paths)
        # Intention (BUILD_LOG 1715): each judge's weight as it was before its
        # sight, so the part of a judge that cannot see counts as "cannot
        # tell" (one half) and is not dropped from the panel.
        before = dict(weights)
        for model, seen_by in sight.items():
            weights[model] = weights[model] * seen_by
        # Intention: AND THE EYE'S VOTES (`seen` is the work as the Eye reads it).
        for voter, share in self.eye_votes(level, seen, answer, maker).items():
            weights[voter] = before[voter] = 1.0 + step_trust.of(self.ledger, voter, level)
            scores[voter], rights[voter], wrong[voter] = float(share), float(share) > PASS, []
        # Intention: WHEN EVERY MODEL IS ASKED, THE MAKER TAGS ITS OWN WORK TOO —
        # its tags join everyone's, but its score is never counted: no model
        # grades itself (Andrew, 2026-09-24: "it should have its plan tagged by
        # all of the models").
        if everyone and maker and self.fleet is not None and maker in self.fleet.names():
            own = scoring.read(receipts.timed(maker, ask, self.fleet, maker, asked))
            if own is not None:
                tags[maker], why[maker] = own["tags"], own["why"]
        total = sum(weights[m] for m in scores)
        # Intention (BUILD_LOG 1715; Andrew 2026-10-16 "temperatures, not
        # bars"; Muse-1961/1962, Grok-607): THE VERDICT IS A TEMPERATURE OVER
        # THE WHOLE PANEL. Each judge's seen part (its weight times its sight)
        # gives its score; its unseen part gives one half, "cannot tell". The
        # sum is over the panel's weight BEFORE sight. Before this, the scaled
        # weights were summed and divided by their own total, so a near-blind
        # panel's noise still decided: 23:31 UTC 11-17 qwen3 (sight 0.014,
        # its own noise 0.024) held 89% of the weight at 0.4957 and failed the
        # work. Now a panel that cannot see sits at one half and decides
        # nothing; "seeing" says how much of the panel could see.
        panel = sum(before[m] for m in scores)
        seeing = total / panel if panel else 0.0
        score = sum(weights[m] * scores[m] + (before[m] - weights[m]) * PASS for m in scores) / panel if panel else 0.0
        # Intention: RIGHT OR WRONG IS ITS OWN JUDGEMENT (Andrew, 2026-09-24:
        # "The tag thing should also judge weather it was right"). It passes
        # only when the weighted judges both score it above one half and say
        # it is right; an item most of their weight calls wrong is named.
        right = (sum(weights[m] * (1.0 if rights.get(m) else 0.0) + (before[m] - weights[m]) * PASS
                     for m in scores) / panel) if panel else 0.0
        items: dict = {}
        for model, numbers in wrong.items():
            for n in numbers:
                items[n] = items.get(n, 0.0) + weights[model]
        wrong_items = sorted(n for n, w in items.items() if total and w / total > PASS)
        # Intention (2026-10-16, phase 7 finding): A VERDICT NEEDS A QUORUM.
        # One judge out of many, or the Eye's votes alone while the models
        # could not be read, used to pass work. Now the judges heard must hold
        # more than half of the panel's weight (every judge asked or skipped,
        # plus the Eye's voters) — the rule the 3 wise men already keep.
        quorum = heard_enough({"voters": list(scores)}, weights)
        passed = bool(scores) and quorum and score > PASS and right > PASS
        panel_now.done()
        self._keep(level, what, answer, maker, score, scores, right, wrong_items, why, heard_by, total,
                   passed, readings, target=target, seeing=seeing)
        return {"score": round(score, 4), "right": round(right, 4), "quorum": quorum,
                "seeing": round(seeing, 4),
                "passed": passed,
                "wrong_items": wrong_items, "rights": rights, "unread": unread,
                # Intention (BUILD_LOG 2524): WHICH ITEMS EACH JUDGE CALLED WRONG, by name, not only the ones the
                # panel's weight agreed on. Without it a caller can record the panel's verdict but not each
                # judge's own reading of each thing - and a verdict nobody can attribute to a judge is a verdict
                # that can never be checked against reality or counted as one of many
                # (warp2/store/calibration.py, warp2/store/sureness.py).
                "wrong_by": wrong,
                "paths": paths, "readings": readings, "skipped": skipped, "sight": sight, "by": scores, "tags": tags,
                "why": why, "tags_later": tags_later,
                # Intention (BUILD_LOG 2632, Codex 785): each judge's asks, seconds and house request ids, and the
                # panel's whole seconds - the rest of the panel's time is its own bookkeeping.
                "receipts": receipts.by, "panel_seconds": round(time.monotonic() - began, 3)}

    def _blind(self, judges: list) -> list:
        """The judges whose kept sight is 0 - their text answer waits for the final evaluation; [] with no state.

        Intention (BUILD_LOG 2256; Andrew 2026-10-16 "the tag phase should be
        more shifted to the end in one big lump", 2026-11-26 "get it like
        that"): only the book is read here, nothing is measured; a judge with
        no kept sight, or a book that cannot be read, is asked as before.
        """
        if self.state_dir is None:
            return []
        from warp2.make.judge_sight import SightBook, sight_of
        try:
            kept = SightBook(self.state_dir).read()
        except Exception as exc:
            noted("warp2/make/judges.py:Judges._blind", exc)
            return []
        blind = []
        for model in judges:
            row = kept.get(model)
            if not isinstance(row, dict) or not isinstance(row.get("sight"), (int, float)):
                continue
            probes = (row.get("true"), row.get("false"))
            if all(isinstance(p, list) and p and all(isinstance(c, (int, float)) for c in p) for p in probes):
                seen = sight_of(*probes)
            else:
                seen = float(row["sight"])
            if seen <= 0.0:
                blind.append(model)
        return blind

    def _sight(self, paths: dict) -> dict:
        """{judge: its sight} for every judge read by its chances, when there is a state; {} otherwise.

        Intention (BUILD_LOG 1708): the sight is read through the same chance
        reader as the verdict (warp2/make/judge_sight.py), kept in the state
        and read again as it ages; a judge whose sight cannot be read is left
        out, so its weight is unchanged. Never what stops a verdict.
        """
        reader = getattr(self.fleet, "chance", None)
        if self.state_dir is None or reader is None:
            return {}
        from warp2.make.judge_sight import JudgeSight
        seer, found = JudgeSight(self.state_dir), {}
        for model, path in paths.items():
            if path != "options":
                continue
            try:
                seen_by = seer.of(model, reader)
            except Exception as exc:
                noted("warp2/make/judges.py:Judges._sight", exc)
                continue
            if seen_by is not None:
                found[model] = seen_by
        return found

    def _chance(self, model: str, prompt: str) -> float | None:
        """The judge's chance of "yes" on the fixed-option question, or None to read its text.

        Intention (item f): a fleet without token chances (or a judge that gave
        none, or could not be asked) is read by the text path, as before; one
        judge's trouble never stops the others.
        """
        return self._reading(model, prompt)[0]

    def _reading(self, model: str, prompt: str) -> tuple:
        """(the judge's chance of "yes" or None, whether the judge could be asked at all).

        Intention (judge fix, Unreachable counted as skipped): the same
        reading as `_chance`, but a call that raised `Unreachable` says the
        model could not be asked, so the judge can be skipped rather than
        charged with an unreadable verdict. Any other failure is a judge
        that was there and gave nothing readable, as before.
        """
        reader = getattr(self.fleet, "chance", None)
        if reader is None:
            return None, True
        try:
            return reader(model, prompt), True
        except Unreachable as exc:
            noted("warp2/make/judges.py:Judges._reading", exc)
            return None, False
        except Exception as exc:
            noted("warp2/make/judges.py:Judges._chance", exc)
            return None, True
