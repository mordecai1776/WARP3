# WARP3/warp2/work/side/asked.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/asked.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/request_folder.py (the project's request folder),
#              warp2/ask/taking.py (Taking.where_requests_wait — where it is),
#              warp2/ask/media.py (make_project_image, make_project_video,
#              search_and_research_subject, train_on_image),
#              warp2/ask/research_said.py (what a search & research says),
#              warp2/ask/picture_size.py (the size asked for),
#              warp2/ask/waiting.py, warp2/work/side/step.py + shared.py,
#              warp2/work/side/asked_child.py (the asked picture made in a
#              child process of its own, 2026-10-08).
#              warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
#  Description:
#    The loop's side of the image buttons. A picture, a video or a search &
#    research someone asked for is made here, and a picture someone judged is
#    learned from here. The window
#    only writes the ask; nothing is made or trained at the moment of a click.
#  User intention (Andrew, 2026-09-18):
#    "detach the immediate change that image user stuff works and place that
#    into something that adds to the work instead of acting like a trigger."
#    And 2026-09-17: "It should also just add to something and not trigger a
#    training at the moment I click the buttons."
# ============================================================================
from __future__ import annotations

import time
from pathlib import Path

from warp2.settings import number
from warp2.tags.media import pictures
from warp2.work.side.step import Step
from warp2.record.swallowed import noted

# Intention: how many judged pictures one turn learns from. A turn is small on
# purpose; the rest wait for the next turn, which the cadence spaces by cost.
FEEDBACK_PER_TURN = number("WARP3_FEEDBACK_PER_TURN", 5, minimum=1)


def _requests(shared):
    """Intention: the request folder Taking writes to, or None if no project makes pictures."""
    from warp2.ask.request_folder import RequestFolder
    where = shared.loop.taking.where_requests_wait()
    return RequestFolder(where) if where is not None else None


def caption_for(subject: str, made: dict) -> str:
    """What the thread says about a picture the loop made.

    Intention: the same words the window used to say, so the conversation
    reads the same whichever side made the picture.
    User intention (Andrew, 2026-09-26): "lets have it make a thing to do that
    is done until it passes when the user ask for it and have it get back to the
    user when it is done. We should have this be the case when ever the user ask
    for something."
    """
    if not made.get("approved"):
        return (f"🎨 Here is the picture I made of '{subject}'! "
                f"It is ready in 'Needs your eye' on the Pictures tab for your review.")
    return (f"🎉 Done! I made a picture of '{subject}' that passed the reader!\n"
            f"(Trained on {made.get('trained_refs', 0)} real-world reference(s), "
            f"{made.get('updates', 0)} model updates):")


def reader_percent(evidence) -> int | None:
    """The readers' lowest score as a whole percent, or None when the round was not scored.

    Intention (2026-10-16, BUILD_LOG 294): A ROUND NO READER SCORED IS NOT
    SCORED. `minimum` is None when no reader could judge the picture, and
    float(None) ended the whole picture turn (three times on 2026-10-16) —
    while writing 0% instead would record a measurement nobody made.
    """
    if not isinstance(evidence, dict):
        return None
    lowest = evidence.get("minimum")
    if type(lowest) not in (int, float):
        return None
    return int(float(lowest) * 100)


def reader_rise(value) -> float | None:
    """How much the readers' score for this ask rose this round, 0 to 1, or None when nothing was measured.

    Intention (2026-10-17, BUILD_LOG 297): A PASSED PICTURE TURN WAS NEVER
    MEASURED. The turn book (warp2/work/side/progress.py) found no progress
    words and no level in the answer, so every "ok" counted for nothing and
    only failures were recorded — make_asked_image sat at 0 with every
    observation a failure. The measure is the ask's own: the readers' score
    after this round against its score after the round before
    (`reader_before`, `reader_now`, whole percents). Rounds of one ask are
    compared only with each other, never with another subject. A drop counts
    as no rise, as in the Eye's turn; a round no reader scored, or the first
    round of an ask, measures nothing.
    """
    if not isinstance(value, dict):
        return None
    before, now = value.get("reader_before"), value.get("reader_now")
    if type(before) not in (int, float) or type(now) not in (int, float):
        return None
    return max(0.0, min(1.0, (float(now) - float(before)) / 100.0))


def _last_percent(asked: dict) -> int | None:
    """Intention: the readers' score the ask was left at by its last round (whole percent), or None."""
    last = asked.get("last_score") if isinstance(asked, dict) else None
    return int(last) if type(last) in (int, float) else None


def _memory_words(memory) -> str:
    """Intention (BUILD_LOG 698, muse-621/624): a part's memory said in a few words — start → end MB, growth, pictures taken; empty when unknown."""
    if not isinstance(memory, dict) or memory.get("end_mb") is None:
        return ""
    start, end, growth = memory.get("start_mb"), memory.get("end_mb"), memory.get("growth_mb")
    grew = f" ({growth:+d} MB)" if isinstance(growth, int) else ""
    return (f" · memory {start if start is not None else '?'} → {end} MB{grew}"
            f", {int(memory.get('pictures_taken') or 0)} picture(s) taken, pid {memory.get('pid')}")


class AskedImageStep(Step):
    """Make the oldest picture a person asked for.

    Intention: URGENT. A person asked, so it goes before the machine's own
    work, and it raises the waiting mark so training does not start a round
    under it. One picture a pass.
    """

    verb = "make_asked_image"
    target = "asked:images"
    produced = ("state:images", "state:asked")

    def urgent(self) -> bool:
        """Intention: urgent exactly while a request is waiting."""
        folder = _requests(self.shared)
        return bool(folder and folder.waiting("request"))

    def child(self):
        """The body as a child process can run it: the root, the state and the request folder.

        Intention (Andrew, 2026-10-08: "go on with 3"): the picture work is
        long and heavy; in a child of its own the runner keeps beating and the
        other steps keep their turns (warp2/work/side/asked_child.py).
        """
        from warp2.work.side.asked_child import AskedInChild
        # Intention: a loop with no request folder to name (a stand-in, a
        # test) runs the body here, as it always did — and so does any run
        # with WARP3_ASKED_INLINE=1 (tests that check the step's own logic
        # in-process, or a person who wants the old way back).
        import os
        if os.environ.get("WARP3_ASKED_INLINE") == "1":
            return None
        taking = getattr(getattr(self.shared, "loop", None), "taking", None)
        if taking is None:
            return None
        where = taking.where_requests_wait()
        return AskedInChild(self.shared.root, self.shared.state, str(where) if where is not None else "")

    def progress(self, value) -> float | None:
        """Intention: this turn's progress is the rise in the readers' score for the ask (`reader_rise`)."""
        return reader_rise(value)

    def before_child(self) -> None:
        """Intention: the runner's Eye off the card and its picture model dropped, before the child loads its own."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the child's mistakes into the runner's store; the runner's copies dropped again so the child's saved work is what is read next."""
        from warp2.work.side.asked_child import put_down_picture_work, replay
        replay(value, getattr(self.shared.loop, "mistakes", None))
        put_down_picture_work(save=False)  # the child's save is the newer one

    def body(self) -> dict:
        """One whole round of the oldest ask, its parts back to back.

        Intention (2026-10-02, measured): the parts of a round are short now,
        but each part waited a whole pass of the loop's other work — a
        training phase alone is minutes — so a cat part ran about every twenty
        minutes. A person is waiting, so the parts of a round now run one
        after another; where it got to is still saved after every part (by
        the turn itself), so a restart loses at most the part in hand. It
        stops at the round's end, when it is done, or the moment ALL_STOP is
        raised. The next round is the next turn.
        """
        from warp2.record.stop import Halt
        # Intention (BUILD_LOG 2479; Andrew's project rule: "nothing is done in chunks"): THE TURN IS WHAT BOUNDS
        # THIS, NOT THE PICTURE BEING FINISHED. Measured 2026-12-01: this step averaged 8,008 s a turn over 73
        # turns against the ~900 s its turn was given, and the side lane - 55 steps - took 65 hours to come round,
        # so the steps at the back of it ran once in two or three days. The loop now goes on only while the turn
        # has the time one more part has measurably taken. Where it got to is already saved after every part, so
        # the next turn carries straight on; nothing is lost and nothing is redone.
        pace = self._pace()
        began = time.monotonic()
        said = self._one_turn()
        parts = 1
        pace.measured(time.monotonic() - began, warming=True)
        while (said.get("part") and not said.get("done") and not Halt(self.shared.state).raised()
               and pace.one_more()):
            began = time.monotonic()
            said = self._one_turn()
            parts += 1
            pace.measured(time.monotonic() - began)
        self._keep_pace(pace)
        return {**said, "parts_this_turn": parts, **pace.said()}

    def _pace_file(self):
        """Intention: where this step's measured pace is kept - beside the requests it works through, so it lives
        with the work and a child process reads the same file the lane does."""
        folder = _requests(self.shared)
        # Intention: RequestFolder keeps its path in `folder`; with no request folder (no project makes pictures,
        # or a stand-in) the pace lives under the state folder, so a turn always has somewhere to keep it.
        where = getattr(folder, "folder", None) if folder is not None else None
        return (Path(where) if where is not None else Path(self.shared.state) / "asked") / "picture_pace.json"

    def _pace(self):
        """Intention: the pace of one part of a picture, read from what every turn before measured."""
        from warp2.record.kept_file import read_kept
        from warp2.work.side.pace import Pace
        return Pace(read_kept(self._pace_file(), lambda: {}), "seconds_a_part")

    def _keep_pace(self, pace) -> None:
        """Intention: what this turn measured written back, so the next turn knows the pace before its first part.
        A pace that cannot be written costs the turn nothing - it is measured again next turn."""
        from warp2.record.kept_file import write_kept
        from warp2.record.swallowed import noted
        try:
            path = self._pace_file()
            path.parent.mkdir(parents=True, exist_ok=True)
            write_kept(path, pace.kept_in)
        except OSError as trouble:
            noted("warp2/work/side/asked.py:_keep_pace", trouble)

    def _one_turn(self) -> dict:
        """Intention: make it until it passes, show progress in the thread, and mark handled when done."""
        from warp2.ask.media import extract_visual_subject, make_project_image
        from warp2.ask.picture_size import requested_size
        from warp2.ask.waiting import Waiting
        folder = _requests(self.shared)
        waiting = folder.waiting("request") if folder else []
        if not waiting:
            return {"made": "", "why": "nothing asked for"}
        path, asked = waiting[0]
        # Intention (2026-10-17, BUILD_LOG 297): the score this ask was left
        # at, read before this round writes a new one, so the turn can say
        # how much it rose.
        before = _last_percent(asked)
        subject = extract_visual_subject(str(asked.get("subject") or ""))
        if str(asked.get("media") or "image") != "image":
            return self._other_media(folder, path, asked, subject)
        # Intention (Andrew, 2026-10-03): "it should be able to make images of
        # any size requested" — the size is read from the same words.
        size = requested_size(str(asked.get("subject") or ""))
        with Waiting(self.shared.state) as mark:
            mark.begin(f"an image of {subject}")
            resume_info = asked.get("resume")
            def on_round(short, total_rounds):
                """Intention: after each picture round, tell the thread the round, the reader's score
                and the latest image.
                """
                r_score = int(float(short.get("score", 0.0)) * 100) if short.get("score") is not None else 0
                img_path = short.get("image_path")
                self.shared.tell(
                    f"🎨 In progress for '{subject}': round {short.get('round', 1)} — reader score is {r_score}% (target: 100%). "
                    f"Continuing to train with new internet data until 100% verified by the reader...",
                    system=False,
                    subject=subject,
                    stored=str(asked.get("id") or ""),
                    image=str(img_path) if (img_path and Path(img_path).is_file()) else None,
                )

            # Intention (Andrew, 2026-10-02): "that is too long to wait for a
            # possible failure. We need to split it out into more small
            # directed parts." One part of a round per turn
            # (warp2/ask/picture_round.py), each said in the thread with how
            # long it took.
            def on_part(report):
                images = report.get("images") or []
                # Intention (BUILD_LOG 698): the part's memory goes on its line.
                memory = _memory_words(report.get("memory"))
                if images:
                    for preview in images:
                        image = preview.get("image")
                        if not image or not Path(image).is_file():
                            continue
                        seed = preview.get("seed")
                        role = preview.get("role", "same-code progress preview")
                        self.shared.tell(
                            f"🎨 '{subject}' · {role} · round {report.get('round')} · seed {seed}"
                            + (" · reader pending" if role == "reader candidate" else " · not reader-checked") + memory,
                            system=False, subject=subject, stored=str(asked.get("id") or ""), image=image,
                        )
                else:
                    self.shared.tell(
                        f"🎨 '{subject}' · round {report.get('round')} · {report.get('part')} · "
                        f"{report.get('said', '')} · {report.get('seconds', 0)} s{memory}",
                        system=False, subject=subject, stored=str(asked.get("id") or ""),
                        image=report.get("image") if report.get("image") and Path(report["image"]).is_file() else None,
                    )

            # Intention (2026-10-09, fix 6.4, check E5): ONE CALL, AND ITS
            # ERROR COMES OUT. Retrying with fewer arguments on any TypeError
            # was for older signatures; it caught a bug inside one part and ran
            # the whole un-split job instead, with the bug hidden. Raised, the
            # turn is a failure the record sees and the repair loop is offered.
            made = make_project_image(self.shared.root, self.shared.state, subject,
                                      mistakes=self.shared.loop.mistakes,
                                      until_it_passes=True,
                                      resume=resume_info,
                                      on_progress=on_round,
                                      one_part=True, on_part=on_part,
                                      **({"size": size} if size else {})) or {}
        # Intention (2026-10-09, fix 3.1): the picture round's verdict is the
        # verdict. A second judgment here with its own rule (round count
        # standing in for progress) could approve what the round refused.
        is_approved = bool(made.get("approved"))
        result = {
            "image_path": str(made.get("image_path") or ""),
            "approved": is_approved,
            "status": str(made.get("status") or ""),
            "evidence": made.get("evidence"),
        }

        # User intention (Andrew, 2026-09-27):
        # "when a user ask for something it should not let it go until it can produce it at a 100 from the reader"
        if is_approved or made.get("status") == "out_of_rounds":
            # 100% verified by reader (or rounds budget completed): show and mark handled
            self._show(subject, str(asked.get("id") or ""), made)
            folder.handled(path, result)
            folded = self._fold(folder, subject, result)

            # Intention (2026-10-09, fix 3.5): the centroid learns the subject
            # only from an approved picture, at the readers' own score, and only
            # from references they passed with a score — it learned a refused
            # picture at 1.0, and any reference at 0.8 when it had no score.
            if is_approved:
                try:
                    from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
                    engine = CentroidClusterTrainingEngine(state_dir=self.shared.state)
                    engine.process_dataset(label=subject, dataset=_centroid_rows(subject, result, made))
                except Exception as exc:
                    noted("warp2/work/side/asked.py:AskedImageStep._one_turn", exc)

            return {"subject": subject, **result, "folded": folded, "done": True,
                    "reader_before": before, "reader_now": reader_percent(made.get("evidence"))}
        elif (made.get("resume") or {}).get("part_state"):
            # Intention: part-way through a round — the part already said what
            # it did; only where it got to is kept for the next turn.
            try:
                import json
                from warp2.util import atomic_write_bytes
                updated_body = dict(asked)
                updated_body["resume"] = made["resume"]
                atomic_write_bytes(path, json.dumps(updated_body, ensure_ascii=False).encode("utf-8"))
            except Exception as exc:
                self.shared.tell(f"Could not keep where the picture round got to: {exc!r}"[:300], system=True)
            return {"subject": subject, **result, "part": True, "done": False}
        else:
            # DO NOT LET IT GO. Stays waiting in folder, retrying until 100% reader verification.
            r_score = reader_percent(made.get("evidence"))
            scored = (f"reader score is {r_score}%" if r_score is not None
                      else "the readers gave no score this round")
            self.shared.tell(
                f"🎨 In progress for '{subject}': round {made.get('rounds', 1)} — {scored} (target: 100%). "
                f"Continuing to train with new internet data until 100% verified by the reader...",
                system=False,
                subject=subject,
                stored=str(asked.get("id") or ""),
                image=made.get("image_path") if made.get("image_path") else None,
            )
            # Update resume data in request file so next pass continues with accumulated missing parts
            try:
                import json
                from warp2.util import atomic_write_bytes
                updated_body = dict(asked)
                updated_body["resume"] = {
                    "round": made.get("rounds", 1),
                    "wanted": made.get("missing", []),
                }
                updated_body["last_score"] = r_score
                atomic_write_bytes(path, json.dumps(updated_body, ensure_ascii=False).encode("utf-8"))
            except Exception as exc:
                noted("warp2/work/side/asked.py:AskedImageStep._one_turn", exc)

            folded = self._fold(folder, subject, result, exclude_path=path)
            return {"subject": subject, **result, "folded": folded, "done": False, "status": "retrying_until_100_percent",
                    "reader_before": before, "reader_now": r_score}

    # Intention: THE SAME ASK TWICE IS ONE PICTURE. MEASURED 2026-09-19: the
    # inbox held eleven waiting "cat" asks, some from ten days before. Each
    # was made on its own, about sixteen minutes each, and because an ask is
    # urgent every other side step waited behind them. In six and a half
    # hours no side step but this one ever ran. So every ask still waiting
    # for the subject just made is answered by the same picture.
    # Intention (2026-10-09, fix 3.7, check B10): a video or a search &
    # research someone asked for, made on the loop's turn — it ran in the
    # window at the click — and shown in the thread when done.
    def _other_media(self, folder, path, asked: dict, subject: str) -> dict:
        """Make the asked video or search & research; show it; mark it handled."""
        from warp2.ask import media
        from warp2.ask.research_said import research_said
        kind = str(asked.get("media"))
        stored = str(asked.get("id") or "")
        if kind == "video":
            made = media.make_project_video(self.shared.root, self.shared.state, subject, frames=16, fps=8) or {}
            if made.get("video_path"):
                self.shared.tell(f"🎯 Video of '{subject}' (conditioned on {made.get('trained_refs', 0)} "
                                 "reference(s) the readers passed):", system=False, video=made["video_path"],
                                 subject=subject, stored=stored)
            else:
                self.shared.tell(f"🎯 Could not make a video of '{subject}' this time.",
                                 system=False, subject=subject, stored=stored)
        elif kind == "research":
            made = media.search_and_research_subject(self.shared.root, self.shared.state, subject,
                                                     limit=6, deduplicate=True) or {}
            turn = research_said(subject, made)
            self.shared.tell(turn["said"], system=False, references=turn["references"],
                             reference_reviews=turn["reference_reviews"], subject=subject,
                             grounds="Multi-source research results", stored=stored)
        else:
            made = {"why": f"nothing here makes {kind}"}
        result = {"media": kind, "video_path": str(made.get("video_path") or ""),
                  "found": len(made.get("results") or []), "why": str(made.get("why") or "")}
        folder.handled(path, result)
        return {"subject": subject, **result, "done": True}

    @staticmethod
    def _fold(folder, subject: str, result: dict, exclude_path=None) -> int:
        """Intention: answer every waiting ask for a picture of this subject with this picture (never a video or a search)."""
        from warp2.ask.media import extract_visual_subject
        folded = 0
        for path, asked in folder.waiting("request"):
            if exclude_path is not None and str(path) == str(exclude_path):
                continue
            if str(asked.get("media") or "image") != "image":
                continue
            if extract_visual_subject(str(asked.get("subject") or "")) == subject:
                folder.handled(path, {**result, "folded_into": "the same picture"})
                folded += 1
        return folded

    def _show(self, subject: str, asked_id: str, made: dict) -> None:
        """Intention: the window renders these fields; they are the ones it always used."""
        if not made.get("image_path"):
            self.shared.tell(f"🎯 Trying to make: '{subject}' — could not make it this time.",
                             system=False, subject=subject, stored=asked_id)
            return
        more = {"image": made["image_path"], "subject": subject, "attempt": 1,
                "stored": asked_id, "reference_reviews": made.get("reference_reviews") or []}
        if made.get("references"):
            more["references"] = made["references"]
        if made.get("reference_path"):
            more["reference"] = made["reference_path"]
        self.shared.tell(caption_for(subject, made), system=False, **more)


class ImageFeedbackStep(Step):
    """Learn from pictures a person confirmed or turned down.

    Intention: this is the training that used to run the moment the button
    was clicked. It is practice, so its share follows competence.
    """

    verb = "learn_image_feedback"
    target = "asked:feedback"
    produced = ("state:images",)
    learning = True

    # Intention: WHAT HE SAID ABOUT A SUBJECT IS LEARNED BEFORE THAT SUBJECT IS
    # MADE AGAIN. On 2026-09-19 he turned down three cat pictures, and the
    # loop made nine more cats without learning from one of those clicks,
    # because an ask is urgent and this step was not. It is urgent now
    # exactly while feedback waits on a subject that is also asked for.
    def urgent(self) -> bool:
        """Intention: urgent while an ask waits on a subject that has unlearned feedback."""
        folder = _requests(self.shared)
        return bool(folder and self._before_asks(folder))

    @staticmethod
    def _before_asks(folder) -> list:
        """Intention: the feedback rows whose subject is also waiting to be made."""
        from warp2.ask.media import extract_visual_subject
        asked = {extract_visual_subject(str(body.get("subject") or ""))
                 for _, body in folder.waiting("request")}
        return [(path, row) for path, row in folder.waiting("feedback")
                if extract_visual_subject(str(row.get("subject") or "")) in asked]

    def body(self) -> dict:
        """Intention: a few a turn; a picture that is gone or fails is marked, never retried for ever."""
        from warp2.ask.media import train_on_image
        folder = _requests(self.shared)
        if not folder:
            return {"learned": [], "left": 0}
        first = self._before_asks(folder)
        rest = [item for item in folder.waiting("feedback") if item not in first]
        waiting = (first + rest)[:int(FEEDBACK_PER_TURN)]
        learned = []
        for path, row in waiting:
            picture = str(row.get("path") or "")
            if not pictures.is_there(picture):
                folder.handled(path, {"trained": False, "why": "the picture is gone"})
                continue
            try:
                got = train_on_image(self.shared.root, self.shared.state, picture,
                                     score=float(row.get("score") or 0.0),
                                     subject=str(row.get("subject") or "")) or {}
            except Exception as exc:
                got = {"trained": False, "why": f"{type(exc).__name__}: {exc}"}
            # Intention: train_on_image says a failure as {"error": ...}. That
            # was read as trained, because only "trained" was looked at.
            trained = bool(got.get("trained", True)) and not got.get("error")
            folder.handled(path, {**got, "trained": trained})
            learned.append({"path": picture, "trained": trained})
        return {"learned": learned, "left": len(folder.waiting("feedback"))}


# Intention (2026-10-09, fix 3.5): what the centroid is taught for an
# approved picture — the picture at its score, and the passed references at theirs.
def _centroid_rows(subject: str, result: dict, made: dict) -> list:
    """The rows for CentroidClusterTrainingEngine.process_dataset."""
    rows = []
    score = (result.get("evidence") or {}).get("score") if isinstance(result.get("evidence"), dict) else None
    if type(score) in (int, float):
        rows.append({"id": f"{subject}_img", "data": result["image_path"], "certainty": float(score), "label": subject})
    for idx, review in enumerate(made.get("reference_reviews") or []):
        said = review.get("reader_score")
        if review.get("reader_verdict") == "verified" and type(said) in (int, float) and review.get("path"):
            rows.append({"id": f"{subject}_ref_{idx}", "data": str(review["path"]),
                         "certainty": float(said), "label": subject})
    return rows
