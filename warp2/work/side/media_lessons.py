# WARP3/warp2/work/side/media_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/media_lessons.py
#  Used by   : warp2/work/side/sound_lessons.py (SoundLessonsStep), warp2/work/side/picture_lessons.py
#              (PictureLessonsStep - the curated pictures, warp2/ask/picture_clips.py), warp2/work/side/video_lessons.py
#              (VideoLessonsStep), warp2/work/side/tests/test_sound_and_video_lessons.py.
#  Uses      : warp2/ask/media_clips.py (SoundClips, VideoClips), projects/behemoth_eye/eye/warp_eye.py (EyeBook.look
#              and EyeBook.answer - a lesson as whole looks, eye/lesson_look.py, BUILD_LOG 2697; WarpEye.save), projects/behemoth_eye/eye/turn_clock.py (current, turn),
#              warp2/record/kept_file.py (read_kept, write_kept),
#              warp2/work/side/asked_child.py (put_down_picture_work), warp2/work/side/true_image_lessons.py
#              (UNTRAINED_TURN_SECONDS), warp2/work/side/pace.py (Pace - what ClipTime is),
#              warp2/work/side/set_aside.py (SetAside - adapters set aside this turn, BUILD_LOG 2843);
#              warp2/work/side/tree_need.py (TreeNeed - each label's need by how thin its concept's tree is,
#              BUILD_LOG 2935);
#              warp2/work/side/change_form.py (AsChanges - a clip as its exact change form, BUILD_LOG 2829);
#              warp2/tags/media/clips.py (is_small, keep_clip - clips kept in the
#              dehydrated media form, BUILD_LOG 2209); warp2/work/side/web_tag_form.py (AsWebTags - a clip as
#              windows of web-tag entries, BUILD_LOG 2587); projects/behemoth_eye/eye/phase_peaks.py
#              (PhasePeaks 2914/2915; ClipMemory - one memory line per clip, BUILD_LOG 2916); (stdlib) time, pathlib.
#  Description:
#    The Eye taught real sound and real video, the way the depth lessons teach it photos. A turn takes the next clip
#    of its source, reads it through the Eye's own head for it ("sound samples", "video"), and teaches the Eye's part
#    for that source (e.g. "sounds: esc50") the clip's label; it goes on while the turn has the time one more clip
#    has measurably taken. Which label's clip comes next goes by how thin the label's concept's tree is in the Eye
#    (BUILD_LOG 2935). Each held-apart answer is also written to the record of graded answers under the Eye's own
#    part (BUILD_LOG 2996), so the Eye stands in the graded graphs beside every other model.
#    Then one clip held apart (never taught) is read, in turn, and its answer kept - the part's
#    score is the share of held-apart clips it last answered right. The Eye is saved at the end of the turn (a
#    child's paced save would be held back and lost). The turn runs in a child process, as the depth lessons do,
#    so its memory ends with it. Every clip goes through the dehydrated media form (BUILD_LOG 2209): read from its
#    file once, kept small then, and read from the small form after that (ClipReading). A turn's pace leaves out
#    what it cost to get the part ready (BUILD_LOG 2472): the first clip of a turn is measured apart from the clips
#    after it, this turn's own clips are the pace once there are any, and the held clips read have a pace of their
#    own - so a turn teaches as many clips as it has time for instead of one.
#    A LESSON IS A LOOK, NOT A CLASS LIST (BUILD_LOG 2697): each window of a clip is looked at by the whole Eye with
#    "<part>: <label>" on it as a person's tag (EyeBook.look, eye/lesson_look.py). The Eye's own system does the
#    rest - the label becomes a concept, what nothing explains becomes hidden concepts under it, concepts that fire
#    together make hidden concepts on top of them, the master is taught. A held clip is answered by quiet looks:
#    each label's share is how strongly its concept fired (EyeBook.answer). No flat part is taught any more, and the
#    stand-in breakdown of 2590 (BuildUp) is gone.
#    AS WEB TAGS (BUILD_LOG 2587): the sound lessons no longer give the Eye an array. A clip is written against
#    the arrays' web-tag book kept beside the Eye and taught, through the door, as windows of web-tag entries
#    spread evenly over the clip; a held clip is read the same way and its windows' answers added into one.
#    AS CHANGE FORMS (BUILD_LOG 2829): the turns now give every clip as its exact change form - a sound, a picture,
#    a video - through the door, each into its own "... as changes" part (change_form.py).
#  User intention (Andrew, 2026-11-23 10:57, "suere" - to: a sound step feeding real audio to the Eye, a video
#    reader, and a step that teaches from it). (2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR AND TAKE
#    IN AND GIVE DEHYDRATED FORMS TO INCLUDE WEB TAGS". (2026-12-05 13:18-13:42): "EVERY PART THAT TRAINS THE EYE
#    SHOULD BREAK ITSELF DOWN INTO BASIC CONCEPTS"; "The eye works of of fucking concepts not god dam classes and the
#    concepts should feed into bigger concepts".
# ============================================================================
"""Sound and video lessons for the Eye, from real clips."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.work.side.pace import Pace


# Intention (BUILD_LOG 2479): ClipTime IS the shared pace (warp2/work/side/pace.py). It was built here for the
# clips (2472) and the picture parts needed the very same thing, so it moved to one place rather than being written
# twice. The name stays what this file's readers and tests know it by.
ClipTime = Pace


class HeldApart:
    """Intention: the held-apart clips' last answers, read in rotation; the share right.

    Intention (Andrew, 2026-11-30 16:25, of the ways to improve things): AS MANY AS THE TURN HAS TIME FOR, NOT ONE.
    Measured that day: the sounds had 10 answers on file over 50 classes (0.0 right) and the videos 5 (0.2 right) -
    numbers too small to steer anything, because one held clip was read a turn. The turn now reads held clips
    while it has the time one more takes, by the same measured pace the lessons use, so the share means something
    sooner. Nothing is set: a slow machine still reads one.
    """

    def __init__(self, progress: dict) -> None:
        """Intention: the kept answers ({name: right}) and where the rotation is."""
        self.progress = progress
        self.answers = progress.setdefault("held_answers", {})

    def next_index(self, count: int) -> int:
        """Intention: which held clip is read this turn - round and round."""
        at = int(self.progress.get("held_at", 0))
        self.progress["held_at"] = at + 1
        return at % max(1, int(count))

    def noted(self, name: str, right: bool) -> None:
        """Intention: a held clip's newest answer."""
        self.answers[str(name)] = bool(right)

    def share(self):
        """Intention: the share of held clips last answered right; None before any was read."""
        return (sum(1 for v in self.answers.values() if v) / len(self.answers)) if self.answers else None


class ClipReading:
    """Intention (BUILD_LOG 2209; Andrew 2026-11-23: "warp2 has a system to make images dehydrated tags"): a clip
    read through the Eye's head - which reads the small form first - and, when it was read from its file, kept in the
    small form then, with its label as its subject; so every clip is taught from its dehydrated form after its first
    reading. How many were read each way is counted in the kept progress."""

    def __init__(self, reader, progress: dict) -> None:
        """Intention: the head that reads the clips, and the kept counts ({"from_small", "from_files", "kept_small"})."""
        self.reader = reader
        self.counts = progress.setdefault("read", {"from_small": 0, "from_files": 0, "kept_small": 0})

    def read(self, path, label: str):
        """Intention: the clip's array - from the small form when it is kept, else from its file and then kept."""
        from warp2.tags.media.clips import is_small, keep_clip
        was_small = is_small(path)
        data, meta = self.reader.read(path)
        if was_small:
            self.counts["from_small"] = int(self.counts.get("from_small", 0)) + 1
            self.counts["taught_from_small"] = int(self.counts.get("taught_from_small", 0)) + 1
            return data
        self.counts["from_files"] = int(self.counts.get("from_files", 0)) + 1
        if keep_clip(path, data, meta, subject=label) is None:
            return data
        self.counts["kept_small"] = int(self.counts.get("kept_small", 0)) + 1
        # Intention (Andrew, 2026-12-03 16:38: the Eye is to "learn and work through dehydrated forms"; 2026-11-13:
        # "Everything should be dehydrated and everything should run from that"): THE LESSON IS TAUGHT FROM THE
        # SMALL FORM EVEN THE FIRST TIME. The clip was just kept; it is read again from where it was kept and that
        # reading is what the Eye is taught. Counted 2026-12-03: 27 of 28 sound lessons and 18 of 26 video lessons
        # were taught from the file's own reading, because each clip is new the first time it comes round. A small
        # form that does not give back the clip that was kept is not taught from - it is said, and the turn stops.
        import numpy as np
        again, _meta = self.reader.read(path)
        if not is_small(path) or not np.array_equal(np.asarray(again), np.asarray(data)):
            raise ValueError(f"{path}: the small form just kept does not read back as the clip that was kept")
        self.counts["taught_from_small"] = int(self.counts.get("taught_from_small", 0)) + 1
        return again


def _fits_in_all(looked: list) -> dict:
    """Intention (BUILD_LOG 3019): every clip's fits of this turn added into one - so a receipt says in one line
    whether the Eye's concepts were brought to their rows this turn, and a turn that fitted nothing says so."""
    out = {"looks": 0, "fitted": 0, "steps": 0}
    # Intention (BUILD_LOG 3020): "rose" is a SHARE of the rows fitted, so the turn's is the mean over the clips that
    # fitted anything - never a sum, which would read as more than every row there was.
    rose, clips = 0.0, 0
    for clip in looked:
        fits = clip.get("fits")
        if isinstance(fits, dict):
            for key in out:
                out[key] += int(fits.get(key) or 0)
            if int(fits.get("fitted") or 0):
                rose += float(fits.get("rose") or 0.0)
                clips += 1
    out["rose"] = round(rose / clips, 4) if clips else 0.0
    return out


class MediaLessons:
    """One turn of lessons from one source of clips into one part of the Eye."""

    def __init__(self, state, clips, part: str, modality: str, progress_name: str, as_web_tags: bool = False,
                 as_changes: bool = False) -> None:
        """Intention: the state folder, the clips, the Eye part taught, the head that reads them, and the kept
        progress file's place. With `as_web_tags` (BUILD_LOG 2587) a clip is never given to the Eye as an array:
        it is written against the arrays' web-tag book and taught as windows of web-tag entries through the door.
        With `as_changes` (BUILD_LOG 2829) a clip is given as its exact change form through the door."""
        self.state, self.clips, self.part, self.modality = Path(state), clips, str(part), str(modality)
        self.as_web_tags, self.as_changes = bool(as_web_tags), bool(as_changes)
        self.progress_file = Path(clips.home) / progress_name

    def _progress(self) -> dict:
        """Intention: the kept progress; a fresh one only when there is none."""
        from warp2.record.kept_file import read_kept
        return read_kept(self.progress_file, lambda: {"taught": 0})

    def _given(self, form, data) -> list:
        """Intention: what the Eye is given for one clip - windows of web-tag entries when the lessons are taught as
        web tags, else the clip's array with its head named (the form being set aside)."""
        return form.lessons(data) if form is not None else [(data, self.modality)]

    def _graded(self, clip: str, label: str, said, shares: dict) -> None:
        """Intention (BUILD_LOG 2996): THE EYE'S HELD-APART ANSWER IS A GRADED ANSWER LIKE ANY MODEL'S. A clip the
        Eye was never taught from, answered right or wrong, is exactly what the record of graded answers is for
        (state/training/outputs.jsonl) - and until now nothing wrote the Eye's there, so the Eye stood in none of
        the graded-answers graphs on the "Is it improving?" tab (BUILD_LOG 2979) while every other model stood in
        one. It is written under the name of the Eye's own part, which its line in that tab's table already
        carries. The score is the share the Eye gave the RIGHT label, so a wrong answer that nearly had it is not
        the same as one that had nothing. Nothing here feeds the Eye: a held clip is a measure only (2489).
        """
        who = f"eye:{self.part}"
        try:
            from warp2.train.outputs import Outputs
            Outputs(self.state).graded_answer(
                who, str(said or "nothing"), passed=bool(said == label),
                score=float(shares.get(label, 0.0)) if shares else 0.0,
                by={who: 1.0}, how="held apart", kind=f"eye:{self.modality}", about=str(clip))
        except Exception as trouble:  # noqa: BLE001
            # Intention: a measure that cannot be written down must never stop the lesson turn that made it; it is
            # said where the swallowed troubles are read.
            from warp2.record.swallowed import noted
            noted("warp2/work/side/media_lessons.py:MediaLessons._graded", trouble)

    def _form_said(self) -> str:
        """Intention: how the turn's clips were given to the Eye, in words for its receipt."""
        if self.as_changes:
            return "change forms through the door"
        return "web tags through the door" if self.as_web_tags else "arrays"

    def body(self, book=None) -> dict:
        """Intention: clips taught while the turn has time for one more (at least one), one held clip read, the
        Eye saved; what was done said."""
        # Intention (BUILD_LOG 2431): WHAT THERE IS TO LEARN IS ASKED FIRST, BEFORE ANYTHING IS READ OR LOADED.
        # Listing the clips reaches the dataset's home on the web, which a machine kept offline (and every test)
        # cannot do, and a machine that has not downloaded the set has nothing to list - neither is a fault of
        # this step. It used to RAISE, which makes the turn a failure and grows the step's failure streak;
        # measured 2026-11-29, it is one of four steps the test that exists to run every step could never run.
        # Asking first also means a turn with nothing to learn costs nothing: no Eye is read for it.
        try:
            classes = self.clips.labels()
        except Exception as nothing:  # noqa: BLE001 - said, and the turn ends with nothing learned
            from warp2.record.swallowed import noted
            noted(f"warp2/work/side/media_lessons.py:{self.modality}.labels", nothing)
            return {"taught": [], "checked": None, "why": f"the {self.modality} clips cannot be listed: {nothing}"}
        if not classes:
            return {"taught": [], "checked": None, "why": f"no {self.modality} clip is here yet"}
        # Intention (BUILD_LOG 2713): WHERE THE TURN'S TIME GOES, on its receipt. Measured 2026-12-05/06: a 600 s
        # turn ran 1,047-2,210 s and looked at one window of a clip (1 of 14 for sound, 1 of 30 for a picture), and
        # nothing on the receipt said whether getting the Eye ready, the looks, the held clips or the save took it.
        from projects.behemoth_eye.eye.phase_clock import PhaseClock
        clock = PhaseClock(0.0, first="getting_the_eye_ready")
        # Intention (BUILD_LOG 2914, Muse 3704): WHERE THE TURN'S MEMORY PEAK IS MADE, beside where its time goes -
        # learn_sounds peaked at 34 GB and learn_pictures at 38.5 GB on 16 GB with no word on which phase did it.
        from projects.behemoth_eye.eye.phase_peaks import PhasePeaks
        peaks = PhasePeaks("getting_the_eye_ready")
        clock.into = _both(clock.into, peaks.into)
        if book is None:
            from projects.behemoth_eye.eye.warp_eye import EyeBook
            book = EyeBook(self.state)
        progress = self._progress()
        # Intention (BUILD_LOG 2843, closes 2832.11): which adapters this turn set aside goes on its receipt.
        from warp2.work.side.set_aside import SetAside
        aside = SetAside(book)
        # Intention (BUILD_LOG 2843): clips that read themselves (the 3-D volumes, drawn into files) say how; every
        # other source is read through the Eye's own head and kept in the small form.
        reading = (self.clips.reading(progress) if hasattr(self.clips, "reading")
                   else ClipReading(book.warp.eye.heads.readers[self.modality], progress))
        form = None
        if self.as_changes:
            # Intention (BUILD_LOG 2829; Andrew 2026-12-08 23:46: "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE
            # EYE"): the clip as its exact change form, read back to its exact changes by the Eye's own head.
            from warp2.work.side.change_form import AsChanges
            # Intention (BUILD_LOG 3017): the state folder is handed over so the measures of the whole can be named
            # by their value against the spread the book beside the Eye has seen.
            form = AsChanges(self.modality, self.state)
        elif self.as_web_tags:
            from warp2.work.side.web_tag_form import AsWebTags
            form = AsWebTags(self.state)
        timing, held = ClipTime(progress, "seconds_per_clip"), HeldApart(progress)
        # Intention (BUILD_LOG 2472): the held clips are read, not taught, and reading one costs a fraction of a
        # lesson (measured 0.9 s against 17.8 s for sound, 3.4 s against 8.5 s for video). They get their own pace,
        # so neither kind of work is paced by the other's seconds.
        held_timing = ClipTime(progress, "seconds_per_held")
        taught, looked = [], []
        # Intention (BUILD_LOG 2916, Muse 3710): each clip's own memory line, so a climb in "looking" is found at the
        # clip, the pile or the join before anything is cut.
        from projects.behemoth_eye.eye.phase_peaks import ClipMemory
        clip_memory = ClipMemory()
        # Intention (BUILD_LOG 2935; Andrew 2026-12-13 13:51: "they should form trees that funnel into bigger
        # concepts"; 17:33, to "the lesson chooser by thinness": "then continue"): WHICH LABEL IS TAUGHT NEXT GOES
        # BY HOW THIN ITS CONCEPT'S TREE IS. The Eye is open here, so each label's concept is asked how many things
        # feed it (tree_need.py); the labels take turns in that measure (the clips' next_by_need). A source of clips
        # that only goes round its list is taken as it comes, as before.
        from warp2.work.side.tree_need import TreeNeed
        need = TreeNeed(book, self.part)
        by_need = getattr(self.clips, "next_by_need", None)
        clock.into("looking")
        while not taught or timing.one_more():
            began = time.monotonic()
            clip_memory.start()
            path, label, name = by_need(need) if by_need is not None else self.clips.next()
            fed_by = need.feeders(label)
            data = reading.read(path, label)
            given = self._given(form, data)
            # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:42: "it has a entire system to create hidden concepts on
            # top of hidden concepts for this exact scenario"): the clip is looked at by the whole Eye, window by
            # window, with its label on it - the Eye breaks it into its own concepts and builds up to the label.
            said = book.look(self.part, given, label, classes)
            looked.append({"clip": name, "label": label, "looked": said["looked"], "of": said["of"],
                           "new_concepts": said["new_concepts"], "made": len(said["made"]),
                           "memory": clip_memory.end(data),
                           # Intention (BUILD_LOG 2935): what fed the label's concept when it was chosen, and after.
                           "fed_by": fed_by, "fed_by_after": need.feeders(label),
                           # Intention (BUILD_LOG 3019): WHETHER THE LABEL'S CONCEPT WAS ACTUALLY FITTED on this
                           # clip's looks, and whether it got better on the rows it was fitted on.
                           "fits": said.get("fits")})
            # Intention (BUILD_LOG 2472): the FIRST clip of the turn pays for the part being made ready in this
            # child process, so its seconds are the warm-up's, not a clip's.
            timing.measured(time.monotonic() - began, warming=not taught)
            taught.append({"clip": name, "label": label})
            progress["taught"] = int(progress.get("taught", 0)) + 1
        clock.into("reading_held_clips")
        held_clips = self.clips.held_apart(len(classes))
        checked, checked_now = None, []
        # Intention (BUILD_LOG 2463): held clips are read while the turn has the time one more takes, so the share
        # right is made of as many answers as the machine can give in a turn instead of one. Every clip read is a
        # clip never taught from, so this costs the lessons nothing but the reading.
        while held_clips and (checked is None or held_timing.one_more()):
            path, label, name = held_clips[held.next_index(len(held_clips))]
            began = time.monotonic()
            data = reading.read(path, label)
            # Intention (BUILD_LOG 2489; Andrew's law: a self-test is a measure and a store, never a training input):
            # a held clip is read to MEASURE only - nothing from it is set aside for the Eye's self-training.
            shares = book.answer(self.part, self._given(form, data), classes)
            said = max(shares, key=shares.get) if shares else None
            held.noted(name, said == label)
            self._graded(name, label, said, shares)
            held_timing.measured(time.monotonic() - began, warming=not checked_now)
            checked = {"clip": name, "label": label, "said": said}
            checked_now.append(checked)
            if len(checked_now) >= len(held_clips):
                break
        # Intention (BUILD_LOG 2489): the Eye is written at the end of the turn unless the last lesson already ended on
        # a written save - the held reads after it change nothing, so a second whole save wrote the same Eye again
        # (measured 2026-12-01 12:21-12:41 UTC: two full saves in one learn_sounds turn, the second ~3 of its 20 min).
        # Intention (BUILD_LOG 2697; Andrew 2026-12-05 13:53: "all the funtions of mergeing and droping that it had
        # before"): after the looks, the Eye's own growth round in what is left of the turn - merges, drops, folds.
        clock.into("growing")
        grew = book.grow()
        clock.into("saving")
        saved = "already" if getattr(book.warp, "lesson_ended_saved", False) else "now"
        if saved == "now":
            # Intention (BUILD_LOG 2880): THE LEARNED WEIGHTS AND BOOKS ARE WRITTEN; THE DERIVED VIEWS WAIT. A full save
            # also made hierarchy.json and concept_web.json again - measured 2026-12-11, 2-5 of a lesson turn's 4-7.5
            # saving minutes - and they are views worked out from what is written (the web's key moves with the Eye,
            # so the next full save of any step - train_eye's every turn - makes them again). So a lesson turn writes a
            # checkpoint (warp_eye.save checkpoint=True: every learned weight and book) and does not hold the
            # process's end to write the views as well.
            book.warp.save(checkpoint=True)
            book.warp.unsaved = False
            saved = "checkpoint (views at the next full save)"
        clock.into("done")
        # Intention (BUILD_LOG 2880): what this turn paid that is not learning - opening the Eye and saving it -
        # kept, so the next turn is given at least that long to learn (MediaInChild).
        progress["fixed_seconds"] = round(float(clock.seconds.get("getting_the_eye_ready", 0.0))
                                          + float(clock.seconds.get("saving", 0.0)), 1)
        from warp2.record.kept_file import write_kept
        self.progress_file.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.progress_file, progress)
        web_tags = form.keep() if form is not None else None
        return {"taught": len(taught), "clips": taught, "taught_in_all": progress["taught"], "held_checked": checked,
                "form": self._form_said(), "web_tags": web_tags,
                "looked": looked, "made_this_turn": sum(x["made"] for x in looked), "grew": grew,
                # Intention (BUILD_LOG 3019): the turn's fitting in one line - how many looks fitted the label's
                # concept, how many steps that took in all, and how many more kept rows it had right afterwards.
                "fits_this_turn": _fits_in_all(looked),
                "held_checked_this_turn": len(checked_now), "adapters_set_aside": aside.this_turn(),
                "held_right": held.share(), "held_read": len(held.answers), "classes": len(classes),
                "seconds_per_clip": round(float(progress["seconds_per_clip"]["mean"]), 1),
                "seconds_warming": round(float(progress["seconds_per_clip_warming"]["mean"]), 1),
                "seconds_per_held": round(float(progress["seconds_per_held"]["mean"]), 1),
                "read": dict(reading.counts), "saved": saved,
                "phases": {name: round(sec, 1) for name, sec in clock.seconds.items()},
                "peak_by_phase": peaks.said()}


def _both(first, second):
    """Intention (BUILD_LOG 2914): one phase change told to the seconds clock and the memory peaks alike, so the two
    can never split the turn at different places."""
    def into(phase: str) -> None:
        """Intention: move both to `phase`."""
        first(phase)
        second(phase)
    return into


def held_level(value):
    """Intention (BUILD_LOG 2719; Andrew 2026-12-05 22:57: "includes how things are doing"): how good a media lesson
    step is now - the share of its held-apart clips it last answered right; None before any was read. What its
    need is worked out from (warp2/work/side/need.py)."""
    from warp2.work.side.need import measured_share
    return measured_share(value, "held_right")


class MediaInChild:
    """Intention: a media lesson turn as a callable that crosses into a child process - paths, the kind, the time."""

    def __init__(self, root, state, kind: str, seconds: float) -> None:
        """Intention: only plain values, so it can be sent to a spawned child."""
        self.root, self.state, self.kind, self.seconds = str(root), str(state), str(kind), float(seconds)

    def __call__(self) -> dict:
        """The turn inside its clock, in the child.

        Intention (BUILD_LOG 2880; Andrew 2026-12-11 11:22: "get the eye training more"): A TURN LEARNS AT LEAST AS
        LONG AS IT SPENDS OPENING AND SAVING THE EYE. Measured 2026-12-11: a turn spent 40-55 s opening the Eye and
        4-7.5 minutes saving it, and its share of time ended after one clip - most of every turn was not learning.
        The turn is given the longer of its share and what the last turn of this kind paid to open and save.
        """
        import os
        from projects.behemoth_eye.eye.in_flight_capture import SETTLE_LATER
        from projects.behemoth_eye.eye.turn_clock import turn
        # Intention (BUILD_LOG 2880): this child's raw captures are settled by the backlog step, not by the turn.
        os.environ[SETTLE_LATER] = "1"
        lessons = lessons_of(self.kind, self.state)
        fixed = float(lessons._progress().get("fixed_seconds", 0.0) or 0.0)
        with turn(max(self.seconds, fixed)):
            said = lessons.body()
        return {**said, "in_child": True, "turn_seconds": round(max(self.seconds, fixed), 1)}


def lessons_of(kind: str, state) -> MediaLessons:
    """Intention: the lessons for a kind of media - "sound" (ESC-50), "picture" (the curated pictures) or "video"
    (Kinetics-mini) or "volume" (the study's 3-D figures, warp2/ask/volume_clips.py), each as its own "... as changes" part.

    Intention (BUILD_LOG 2829; Andrew 2026-12-08: "We need to set dehydration as a universal input, because if we
    get it correct, that's what it will be"): every clip goes in as its exact change form - the Eye can put the
    clip back from what it was given. The "... as web tags" parts are left as they are and not taught any more, as
    the array parts were left when web tags came (2587); the web-tag lessons stay in lessons_by_web_tags.
    """
    from warp2.ask.media_clips import SoundClips, VideoClips
    if kind == "sound":
        return MediaLessons(state, SoundClips(state), "sounds: esc50 as changes", "sound samples",
                            "progress_changes.json", as_changes=True)
    if kind == "picture":
        from warp2.ask.picture_clips import PictureClips
        return MediaLessons(state, PictureClips(state), "pictures: curated as changes", "picture",
                            "progress_changes.json", as_changes=True)
    if kind == "video":
        return MediaLessons(state, VideoClips(state), "videos: kinetics_mini as changes", "video",
                            "progress_changes.json", as_changes=True)
    if kind == "volume":
        # Intention (BUILD_LOG 2843, closes 2832.9): the study's 3-D figures as volumes, through the 3-D door.
        from warp2.ask.volume_clips import VolumeClips
        return MediaLessons(state, VolumeClips(state), "volumes: solids as changes", "volume",
                            "progress_changes.json", as_changes=True)
    raise ValueError(f"no lessons for {kind!r}")


def lessons_by_web_tags(kind: str, state) -> MediaLessons:
    """Intention: the earlier lessons, as web tags through the door (BUILD_LOG 2587-2605) - kept so their parts can
    still be read and measured; the turns teach by lessons_of."""
    from warp2.ask.media_clips import SoundClips, VideoClips
    if kind == "sound":
        # Intention (BUILD_LOG 2587; Andrew 2026-12-03 17:12: a part not trained in the dehydrated form is
        # "USELESS"): the sound lessons teach a NEW part, from web tags through the door. The old "sounds: esc50"
        # part was taught on arrays; it is left as it is and is not taught any more.
        return MediaLessons(state, SoundClips(state), "sounds: esc50 as web tags", "sound samples",
                            "progress_web_tags.json", as_web_tags=True)
    if kind == "picture":
        # Intention (BUILD_LOG 2605; Andrew 2026-12-03 23:01: "do not leave things like that form not on"): THE
        # PICTURES IN THE DEHYDRATED FORM. The older picture lessons gave the Eye arrays and are paused. The warp's
        # curated pictures, each with its topic, are taught as a new part from web tags through the door.
        from warp2.ask.picture_clips import PictureClips
        return MediaLessons(state, PictureClips(state), "pictures: curated as web tags", "picture",
                            "progress_web_tags.json", as_web_tags=True)
    if kind == "video":
        # Intention (BUILD_LOG 2589): video the same way - a new part, from web tags through the door. A clip is
        # read with time innermost, so a web tag is what a point of the picture does through the frames.
        return MediaLessons(state, VideoClips(state), "videos: kinetics_mini as web tags", "video",
                            "progress_web_tags.json", as_web_tags=True)
    raise ValueError(f"no lessons for {kind!r}")


def turn_seconds(step) -> float:
    """Intention: the time a media lesson turn has - the same the depth lessons get (true_image_lessons.py), by the
    step's share of the machine."""
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    return float(UNTRAINED_TURN_SECONDS) * float(getattr(step, "share", 1.0) or 1.0)
