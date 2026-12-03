# WARP3/warp2/wise_men/rounds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/rounds.py
#  Used by   : warp2/work/side/wise_men.py (WiseMenStep).
#  Uses      : warp2/wise_men/{judges,ballot,tally,book,blocks}.py,
#              warp2/chat_learning/asking.py (ask, ask_why, one_line),
#              warp2/chat_learning/ledger.py (Ledger — each learner's trust),
#              warp2/chat_learning/files.py (read_json, write_json).
#  Description:
#    One 3 wise men round, done one stage a turn so no turn is long:
#      1. ask      — every model asks one question;
#      2. judge    — every model votes on the new questions, in as many
#                    categories as it can tell apart; the votes are kept with
#                    each question and every question becomes a block;
#      3. choose   — every model votes on which known question to try;
#      4. answer   — every model answers it;
#      5. weigh    — every model votes on the answers the same way; the
#                    best answer becomes a block under its question; every
#                    answer and its votes is written to rounds.jsonl;
#    then back to 1. Learners' trust follows how closely their votes matched
#    what was agreed; legacy models always count 1. Where a stage gets
#    nothing back (no model answered), it stays at that stage for next turn.
#    A vote counts only with a quorum — voters holding more than half of the
#    panel's vote weight (tally.py heard_enough); without one the stage gives
#    no result, moves no trust, and is tried again next turn (fix 6.2).
#    State: state/wise_men/{round.json, questions.json, ledger.json,
#    rounds.jsonl}.
#    BUILD_LOG 2277: judge, choose and weigh results (and rounds.jsonl) carry
#    "sent" - each voter's house request id - to join the house's lines.
#    BUILD_LOG 2278: they also carry "heard" - per voter, whether its answer
#    was read, came but could not be read, or never came (and why).
#  User intention (Andrew, 2026-10-08):
#    "Each model gives a question and all models vote to see what question is
#    best in as many categories as it can determine. All of that is tagged to
#    the question and they are all added to training. Then it chose from all
#    known questions to try by all of them voting. Then all of them try to
#    answer the question and then the best in categories thing again and it
#    is sent with the question to train on then they all train on everything
#    with the standard weighted block system of training we have then that
#    happens over and over again. It is a form of synthetic data training."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.chat_learning.asking import ask, ask_why, one_line
from warp2.chat_learning.files import read_json, write_json
from warp2.chat_learning.ledger import TAGGING, Ledger
from warp2.wise_men.ballot import PROMPT, vote_read
from warp2.wise_men.blocks import WiseBlocks
from warp2.wise_men.book import QuestionBook
from warp2.wise_men.judges import Judges
from warp2.wise_men.tally import count, heard_enough, per_item

ASK, JUDGE, CHOOSE, ANSWER, WEIGH = "ask", "judge", "choose", "answer", "weigh"

ASKING = ("You are one of several models learning from each other. Ask one question that "
          "would teach something worth knowing — about reasoning, mathematics, code, science, "
          "or talking with people. Say only the question.")
ANSWERING = ("Answer this question as well and as correctly as you can. Say only your answer."
             "\n\nQuestion: {question}")


class WiseRound:
    """Where the round stands, and the one stage that runs this turn."""

    def __init__(self, state, fleet, roster: list, ingestor) -> None:
        """Intention: everything kept under state/wise_men."""
        self.home = Path(state) / "wise_men"
        self.fleet = fleet
        self.judges = Judges(fleet, roster)
        self.blocks = WiseBlocks(ingestor)
        self.book = QuestionBook(self.home)
        self.ledger = Ledger(self.home)
        self.at = read_json(self.home / "round.json", {"stage": ASK}, dict)

    # -- the shared parts ----------------------------------------------------

    def _weights(self, voters: list) -> dict:
        """Intention: each voter's weight — 1 for a legacy model, trust for a learner."""
        return {v: self.judges.weight(v, self.ledger) for v in voters}

    def _poll(self, task: str, kind: str, items: list, context: str = "") -> dict:
        """Every model's ballot on the items, counted, with whether it had a quorum; each learner's trust moved only when it did.

        Intention: legacy models' trust is never moved — they are the fixed
        point; a learner's trust follows how closely it agreed.
        Intention (2026-10-09, fix 6.2, check E1): with no quorum there is no
        agreement to measure against — one voter alone always "agrees" with
        itself — so no trust is moved.
        """
        voters = self.judges.all()
        weights = self._weights(voters)
        # Intention (item f, 2026-10-23): each voter's ballot with the path its
        # "correct" was read by (chance / text / mixed / none), kept with the count.
        read = {v: vote_read(self.fleet, v, task, kind, items, context) for v in voters}
        ballots = {v: r["ballot"] for v, r in read.items()}
        counted = count(ballots, weights, len(items))
        counted["paths"] = {v: r["path"] for v, r in read.items()}
        # Intention (BUILD_LOG 2277): each voter's house request id, so a lost vote joins the house's line by id.
        counted["sent"] = {v: r["sent"] for v, r in read.items() if r.get("sent")}
        # Intention (BUILD_LOG 2278): how each voter's answer was heard, so a parse rejection is told from a cut.
        counted["heard"] = {v: r.get("heard", "") for v, r in read.items()}
        counted["quorum"] = heard_enough(counted, weights)
        counted["asked"] = len(voters)
        if counted["quorum"]:
            for voter, agreed in counted["agreement"].items():
                if not self.judges.is_legacy(voter):
                    self.ledger.add(TAGGING, voter, "*", agreed)
        return counted

    @staticmethod
    def _no_quorum(stage: str, counted: dict) -> dict:
        """Intention: what a stage says when too few voted — how many did — and that it stays to be tried again."""
        return {"stage": stage, "did": f"no quorum: {len(counted['voters'])} of {counted['asked']} voted; "
                                      "tried again next turn", "voters": counted["voters"],
                "paths": counted.get("paths", {}), "sent": counted.get("sent", {}), "heard": counted.get("heard", {})}

    def _room(self) -> int:
        """Intention: the smallest prompt room any voter declares, in characters; 0 when none declares one."""
        rooms = [getattr(self.fleet, "room_for_prompt", lambda _n: 0)(v) for v in self.judges.all()]
        rooms = [r for r in rooms if r > 0]
        return min(rooms) if rooms else 0

    def _next(self, stage: str, **kept) -> None:
        """Intention: where the round goes next, saved at once."""
        self.at = {"stage": stage, **kept}
        write_json(self.home / "round.json", self.at)

    def _save(self) -> None:
        """Intention: the questions and the trust, saved together after a stage that changed them."""
        self.book.save()
        self.ledger.save()

    # -- the five stages -----------------------------------------------------

    def _ask(self) -> dict:
        """Intention: every model asks one question; the new ones go to be judged."""
        new = []
        for model in self.judges.all():
            text = one_line(ask(self.fleet, model, ASKING))
            if text:
                key = self.book.add(text, model)
                if key not in new:
                    new.append(key)
        if not new:
            return {"stage": ASK, "did": "no model asked a question"}
        self.book.save()
        self._next(JUDGE, new=new)
        return {"stage": ASK, "asked": len(new)}

    def _judge(self) -> dict:
        """Intention: the new questions voted on by category; each kept with its votes and written as a block."""
        keys = [k for k in self.at.get("new", []) if k in self.book.questions]
        if not keys:
            self._next(ASK)
            return {"stage": JUDGE, "did": "nothing to judge"}
        items = [self.book.text(k) for k in keys]
        counted = self._poll("Judge these questions: how good each is to ask and learn from.",
                             "questions", items)
        if not counted["quorum"]:
            return self._no_quorum(JUDGE, counted)
        for at, key in enumerate(keys, 1):
            cats, overall = per_item(counted, at), counted["overall"][at]
            self.book.score(key, cats, overall)
            row = self.book.questions[key]
            self.blocks.question(row["text"], ",".join(row["by"]), cats, overall)
        self._save()
        self._next(CHOOSE)
        return {"stage": JUDGE, "judged": len(keys), "categories": sorted(counted["categories"]),
                "voters": counted["voters"], "paths": counted["paths"], "sent": counted.get("sent", {}), "heard": counted.get("heard", {})}

    def _choose(self) -> dict:
        """Intention: every model votes on which known question to try; the winner goes to be answered."""
        overhead = len(PROMPT) + 200
        keys = self.book.choices(self._room(), overhead)
        if not keys:
            self._next(ASK)
            return {"stage": CHOOSE, "did": "no questions known yet"}
        if len(keys) == 1:
            chosen = keys[0]
        else:
            counted = self._poll("Choose which question the group should try to answer next.",
                                 "questions", [self.book.text(k) for k in keys])
            if not counted["quorum"]:
                return self._no_quorum(CHOOSE, counted)
            best = max(sorted(counted["overall"]), key=lambda at: counted["overall"][at])
            chosen = keys[best - 1]
            self.ledger.save()
        self.book.tried(chosen)
        self.book.save()
        self._next(ANSWER, question=chosen)
        chose = {"stage": CHOOSE, "from": len(keys), "question": self.book.text(chosen)}
        if len(keys) > 1:
            chose["sent"] = counted.get("sent", {})  # Intention (BUILD_LOG 2277): the voters' house request ids.
            chose["heard"] = counted.get("heard", {})  # Intention (BUILD_LOG 2278): how each answer was heard.
        return chose

    def _answer(self) -> dict:
        """Intention: every model answers the chosen question; the answers go to be weighed."""
        key = self.at.get("question", "")
        if key not in self.book.questions:
            self._next(CHOOSE)
            return {"stage": ANSWER, "did": "the chosen question is gone"}
        answers, why = {}, {}
        for model in self.judges.all():
            text, reason = ask_why(self.fleet, model, ANSWERING.format(question=self.book.text(key)))
            if text:
                answers[model] = text
            else:
                why[model] = reason
        if not answers:
            # Intention (2026-11-20): say why each model gave nothing, so the
            # stall is seen in the talk log and not only counted.
            told = "; ".join(f"{m}: {r}" for m, r in sorted(why.items())) or "no models in the fleet"
            return {"stage": ANSWER, "did": f"no model answered ({told})", "why": why}
        self._next(WEIGH, question=key, answers=answers)
        return {"stage": ANSWER, "answers": len(answers)}

    def _weigh(self) -> dict:
        """The answers voted on by category; the best taught under its question, every one kept in the round's record.

        Intention (2026-10-09, fix 6.2, check E1): ONLY THE BEST IS TAUGHT
        (Andrew, 2026-10-08: "the best in categories thing again and it is
        sent with the question to train on"). Every answer was written as a
        training block, wrong ones too; nothing read the `best` mark. The
        others are not thrown away: each is in rounds.jsonl with its votes.
        """
        key, answers = self.at.get("question", ""), dict(self.at.get("answers", {}))
        if key not in self.book.questions or not answers:
            self._next(ASK)
            return {"stage": WEIGH, "did": "nothing to weigh"}
        question = self.book.text(key)
        makers = sorted(answers)
        counted = self._poll("Judge these answers to the question.", "answers",
                             [answers[m] for m in makers], context=f"The question was: {question}")
        if not counted["quorum"]:
            return self._no_quorum(WEIGH, counted)
        best = max(sorted(counted["overall"]), key=lambda at: counted["overall"][at])
        self.blocks.answer(question, answers[makers[best - 1]], makers[best - 1], per_item(counted, best),
                           counted["overall"][best], best=True)
        self._save()
        record = {"question": question, "best_by": makers[best - 1],
                  "best_overall": round(counted["overall"][best], 4),
                  "categories": sorted(counted["categories"]), "voters": counted["voters"],
                  "paths": counted["paths"], "sent": counted.get("sent", {}), "heard": counted.get("heard", {}), "legacy": self.judges.legacy(),
                  "answers": [{"by": maker, "text": answers[maker], "overall": round(counted["overall"][at], 4),
                               "categories": per_item(counted, at)} for at, maker in enumerate(makers, 1)]}
        self.home.mkdir(parents=True, exist_ok=True)
        with (self.home / "rounds.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._next(ASK)
        return {"stage": WEIGH, **record}

    def turn(self) -> dict:
        """Intention: the one stage due this turn, or why nothing ran."""
        if not self.judges.all():
            return {"stage": self.at.get("stage", ASK), "did": "no models to talk"}
        stage = self.at.get("stage", ASK)
        run = {ASK: self._ask, JUDGE: self._judge, CHOOSE: self._choose,
               ANSWER: self._answer, WEIGH: self._weigh}.get(stage, self._ask)
        return run()
