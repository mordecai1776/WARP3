# WARP3/warp2/work/side/keep_kg_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/keep_kg_small.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane, format 2 - each
#              entry against its web tag), warp2/tags/dehydrated/
#              deep_storage.py; warp2/tags/media/door.py, originals.py and
#              pictures.py (the state's pictures kept small, their originals
#              sent to deep storage - and the pictures' book epochs);
#              projects/behemoth_eye/eye/held_small/{door,epochs}.py (the
#              Eye's book: its pairs and its own files; the shared epochs);
#              warp2/house/held_small/keep.py (the house's book epochs) - the
#              books' epochs are given time by one rule (_epochs); also
#              warp2/tags/media/door.py, originals.py and pictures.py (the
#              sent to deep storage, how many were opened from each form and
#              from which folders' files); warp2/store/store.py's lane
#              (handed_on - how its entries were handed on);
#              projects/behemoth_eye/eye/
#              turn_clock.py (the turn it runs inside); warp2/work/side/step.py;
#              warp2/store/small_kg/fold.py (the small KG folded on), warp2/tags/dehydrated/
#              kept_record.py (the record's files kept by function) - BUILD_LOG 1656c.
#              warp2/store/not_dehydrated.py (the check for things in the KG not dehydrated, BUILD_LOG 2379),
#              warp2/record/swallowed.py.
#              warp2/tags/dehydrated/segment_waits.py (how long each paged segment waited since it closed, 2815; flag 2821;
#              raw and less the runner's down time, 2819).
#  Description:
#    THE WARP KEEPS ITS OWN KNOWLEDGE GRAPH DEHYDRATED. Each turn, every closed
#    segment of the tag lane not yet held small is written small - its
#    repeated parts replaced by web tags, made when needed - and read back
#    line by line before it counts, inside the seconds of the turn. A turn
#    that ends part way keeps every segment it finished; the next turn carries
#    on. As the lane grows, each new closed segment is taken in this way, so
#    nobody has to run it by hand.
#    BUILD_LOG 1618c: then every tensor book - the house's models, the Eye's
#    pairs and own files, the pictures - is kept small by ONE shared rule:
#    epochs one after another, a book given more while it gains as fast as
#    the turn's epochs have so far (the models first, the pictures after).
#    BUILD_LOG 1569: once a segment is held small its original text is sent
#    to deep storage (warp2/tags/dehydrated/deep_storage.py), checked there
#    before it leaves the lane - the small form is the only thing there.
#    BUILD_LOG 1653c (Andrew 2026-11-15 00:56: "if we have the old files ...
#    in exact forms we can free up at least disk space removing the
#    originals"): an original whose small form gives back its very bytes is
#    taken out with no copy, and the ones sent to deep storage before are
#    taken out of it the same way (DeepStorage.free, free_small); a picture
#    whose very bytes the book holds likewise (originals.py).
#  User intention (Andrew, 2026-11-10 21:17): "Build it all in and have it
#    active as needed in it building itself ... that way it is all in there
#    and the limiter is not on this side." (18:30): "when it finds things like
#    that in the knowledge graph, it should dehydrate them. There should be an
#    entire segment that does nothing but build out web tags in order to
#    further compress the knowledge graph." BUILD_LOG 1504.
# ============================================================================
"""The warp's own turn of keeping its knowledge graph dehydrated."""
from __future__ import annotations

import time

from warp2.work.side.step import Step


class KeepKgSmallStep(Step):
    """Intention: each turn, the closed segments of the tag lane not yet held small, written small and checked."""

    def _model_books(self, keeper) -> list:
        """Intention (BUILD_LOG 1618c): the models' books, each as (its name, one epoch of it given a number of seconds)
        - the house's book, and the Eye's book (its pairs and its own files, kept in one book, BUILD_LOG 1570), which
        no turn kept small before."""
        from projects.behemoth_eye.eye.held_small.door import PAIRS_FOLDER, door_of
        from projects.behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
        from pathlib import Path
        eye = door_of(Path(self.shared.state) / "models" / "eye" / PAIRS_FOLDER)

        def eye_epoch(max_tensors: int, time_budget_s: float) -> dict:
            """Intention: one epoch of the Eye's book, opened the first time it is needed."""
            return ModelSeparationEpochs(eye._form().book, max_tensors=max_tensors,
                                         time_budget_s=time_budget_s).run_epoch()
        return [("house models", keeper.separate_epoch), ("eye", eye_epoch)]

    @staticmethod
    def _epochs(books: list, clock) -> dict:
        """Every book's epochs by ONE rule - {its name: what its epochs did together}.

        Intention (Andrew, 2026-11-13 20:14-20:16: "Ok continue" to the models' share of the keeping turn set by time
        and gain; "Make sure things are shared with everything for dehydration"; BUILD_LOG 1618c): one epoch of one
        second a turn would take weeks to bring the house's 16.3 GB to the lane form (about 10.5 GB), and the Eye's
        book had no turn at all. The books take turns, in the order given; each epoch is as long as all before it in
        this turn (the first the one second the house's always had), never past what the turn has left; a book is
        asked no more this turn once an epoch of it gains nothing, or gains more slowly than this turn's epochs so
        far - the same rule as the near look's lines. With no turn clock, one epoch of each, as before.
        """
        done = {name: {"upgraded": 0, "gain_bytes": 0, "left_to_try": None, "epochs": 0, "seconds": 0.0}
                for name, _epoch in books}
        waiting = list(books)
        gained = seconds = 0.0
        budget = 1.0
        while waiting:
            for name, epoch_of in list(waiting):
                left = clock.left() if clock is not None else None
                if left is not None and left <= 0.0:
                    return done
                epoch = epoch_of(max_tensors=32, time_budget_s=budget if left is None else min(budget, left))
                if not isinstance(epoch, dict):          # a book with nothing to say has nothing to give
                    waiting.remove((name, epoch_of))
                    continue
                so_far = gained / max(1e-9, seconds)
                mine = done[name]
                mine["epochs"] += 1
                mine["upgraded"] += int(epoch.get("upgraded") or 0)
                mine["gain_bytes"] += int(epoch.get("gain_bytes") or 0)
                mine["seconds"] += float(epoch.get("seconds") or 0.0)
                mine["left_to_try"] = epoch.get("left_to_try")
                first = seconds == 0.0
                gained += float(epoch.get("gain_bytes") or 0)
                seconds += float(epoch.get("seconds") or 0.0)
                rate = float(epoch.get("gain_per_second") or 0.0)
                if clock is None or not int(epoch.get("upgraded") or 0) or (not first and rate < so_far):
                    waiting.remove((name, epoch_of))
                budget = max(budget, seconds)
        return done

    def _check_the_kg(self, clock) -> dict:
        """Intention (Andrew, 2026-11-28 14:43: "there should be a check for nondehydrated things in the upkeep step
        of the warp"; BUILD_LOG 2379): one look through the KG's home for files not dehydrated
        (warp2/store/not_dehydrated.py), for what the turn has left and always at least one folder. A whole sweep
        that found any is said in the thread. The check failing does not undo the keeping this turn did: its error
        is noted and handed back in the turn's answer."""
        from warp2.record.swallowed import noted
        from warp2.store.not_dehydrated import look, words
        try:
            checked = look(self.shared.state, clock.left() if clock is not None else None)
        except Exception as exc:  # Intention: the turn's keeping is done and stays; the check's failure is said, not hidden
            noted("warp2/work/side/keep_kg_small.py:_check_the_kg", exc)
            return {"error": f"{type(exc).__name__}: {exc}"}
        if checked["finished"] and checked["not_dehydrated"]:
            self.shared.tell(words(checked))
        return checked

    def behind(self) -> bool:
        """Intention (2026-11-22): behind when a closed segment of the tag lane is not yet held small, or the small KG
        has not folded in every segment held small - then every process holds the newer facts as plain rows (about
        2 GB each, measured) and opens the store slowly, so this step goes next."""
        from warp2.store.small_kg.fold import behind as fold_behind
        from warp2.store.store import store_home
        from warp2.tags.dehydrated.whole_lane import WholeLane
        from warp2.record.detached import running
        tags_dir = store_home(self.shared.state) / "tags"
        lane = WholeLane(tags_dir, say=lambda text: None, form=2)
        done = lane.record()
        left = sum(path.name not in done for path in lane.segments())
        # Intention: a turn that held none of what was left is not asked again for the same - only when more is left
        # than it last saw (a segment it cannot write small would otherwise take every turn).
        if left and left > getattr(self, "_left_after_stall", -1):
            return True
        # Intention: the fold is behind only while no build is folding it in - a build takes over an hour.
        return bool(fold_behind(store_home(self.shared.state))) and not running("small_kg_build")

    verb = "keep_the_kg_small"
    target = "state:store/tags"
    produced = ("state:store/tags/dehydrated",)
    learning = False

    def body(self) -> dict:
        """Intention: as many segments as the turn has room for; what was done and what is left, said in the thread."""
        from projects.behemoth_eye.eye.turn_clock import current
        from warp2.tags.dehydrated.design_search import WebTagDesignSearch
        from warp2.tags.dehydrated.whole_lane import WholeLane
        from warp2.store.store import store_home
        clock = current()
        began = time.monotonic()
        left = clock.left() if clock is not None else None
        tags_dir = store_home(self.shared.state) / "tags"
        design_report = WebTagDesignSearch(tags_dir).run(max_lines=256)
        # Intention (BUILD_LOG 2410): THE LANE IS ASKED FOR FORM 2, NOT FORM 3, and the measurement says why. A
        # segment's own small file is not where a segment LIVES: once the KG's corpus of tags holds it, that file
        # is sent to deep storage and freed (small_to_deep.py), and the corpus is what the warp reads
        # (small_bytes.py). Measured 2026-11-29 on the live record: the corpus holds 174 segments whose form 2 is
        # 161,369,533 bytes in 106,694,700 - 0.661 - because like numbers are shared across segments in one part.
        # Form 3 with the function book over it came to 0.709 of form 2, and its bytes are not a stream of plain
        # numbers, so keep_kg (warp2/corpus/convert/kg.py) would leave every form-3 segment out of the corpus
        # altogether. Form 3 is built and tested (2405); nothing asks for it until it can beat the corpus, and
        # anything that turns it on must deal with the corpus path first.
        # Intention (BUILD_LOG 2505): AND THE SAME SENTENCE NOW GUARDS FORM 4, WHICH DOES BEAT THE CORPUS.
        # Form 4 (fields_segment.py) keeps a segment's numbers as the FIELDS they are, each against its own
        # kind's history, through an exact coder. Measured on the live record, ALL 188 segments, 2026-12-01:
        # 178,687,089 bytes of form 2 against 74,049,831 in form 4 - 0.414 - where the corpus holds the form-2
        # bytes at 113,791,314, which is 0.637. So form 4 is 0.651 OF WHAT IS ON DISK TODAY, about 39.7 MB, and
        # eight segments spread across the record were opened back and rebuilt the record's own bytes EXACTLY.
        # IT IS STILL NOT ASKED FOR HERE, and the reason is the sentence above, not the measurement: form 4's
        # bytes are a coder's stream and not plain numbers either, so keep_kg (warp2/corpus/convert/kg.py) would
        # leave every form-4 segment OUT of the corpus, and small_to_deep.py would not free its file. The gain is
        # real and the corpus path has to be dealt with first - a form-4 segment's own file IS its home, it does
        # not go in the corpus, and it must not be freed. That is the next build and it touches the only copy of
        # the record, so it gets its own entry and its own proof rather than a flag flipped here.
        # Intention (BUILD_LOG 2541, 2026-12-02): THE CORPUS PATH IS PROVEN SAFE, AND IT WAS NOT THE REAL BLOCKER.
        # Proven on a small lane (tests/test_a_form_four_segment_lives_in_its_own_file.py): form 4 is written, the
        # corpus leaves it out, its file is not sent away, and every line reads back. WHAT STILL STOPS FORM 4 is
        # three readers that take a segment's bytes as form 2 without asking the record which form they are:
        # warp2/store/small_kg/walk.py (walk_job - the small KG the store reads from, in workers that have no
        # book to open form 4 with), warp2/tags/structure/web_tags.py and warp2/tags/structure/entry_fields.py.
        # A form-4 segment would be walked as form-2 numbers and the small KG built wrong. Those three must
        # open by the record's form first (lane_source.py and whole_lane.read already do). Until then: form 2.
        lane = WholeLane(tags_dir, say=lambda text: None, form=2)
        left_before = sum(path.name not in lane.record() for path in lane.segments())
        # Intention (BUILD_LOG 2815; Muse 3379 "file the wait"): each closed segment still to page, with when it
        # closed - so the receipt says how long each one this turn paged had waited, and the oldest still waiting.
        from warp2.tags.dehydrated.segment_waits import SegmentWaits
        waits = SegmentWaits(lane.segments(), lane.record())
        # Intention (BUILD_LOG 1603c): A TURN WITH NO TIME LEFT GIVES THE LANE NONE. To the lane 0 seconds means "no
        # limit", and a turn that is already over says 0 left - so the lane wrote every segment there was, however
        # long that took. With no clock there is still no limit; with time left the lane has that long; with none
        # left it is only asked what stands.
        if left is None:
            said = lane.run()
        elif left > 0.0:
            said = lane.run(seconds=float(left))
        else:
            said = lane.total(lane.record())
        # Intention (2026-11-22): a turn that held nothing small though segments were left is noted, so `behind` does
        # not hand this step every turn for the same segments; any new segment lifts it.
        self._left_after_stall = said["left"] if said["left"] and said["left"] >= left_before else -1
        # Intention (BUILD_LOG 2819, Muse 3390): the runner's own down time is taken out of each wait, beside the raw.
        from pathlib import Path as _Path
        from warp2.tags.dehydrated.segment_waits import DownWindows, SpacingLine, UpkeepSpacing
        # Intention (BUILD_LOG 2821, Muse 3394): and a warp-only wait past the upkeep's own measured spacing is flagged.
        # Intention (BUILD_LOG 2822, Muse 3396): judged against the fixed line, moved only by a stated decision.
        _journal = _Path(self.shared.state) / "journals" / "continuous.jsonl"
        _down = DownWindows(_journal)
        segment_waits = waits.after(lane.record(), down=_down,
                                    spacing=UpkeepSpacing(_journal, down=_down).seconds, line=SpacingLine())
        if said["stopped"]:
            self.shared.tell(f"Knowledge graph: {said['stopped']} did not read back the same when written small; "
                             f"nothing was kept for it.")
        elif said["done"]:
            self.shared.tell(f"Knowledge graph held small with web tags: {said['done']} segment(s), "
                             f"{said['was'] / 2**30:.2f} GB as {said['now'] / 2**30:.3f} GB; {said['left']} left.")
        # Intention (Andrew 2026-11-12 09:38, BUILD_LOG 1569): "The small form of the kg should be the only thing there"
        # - the original text of every segment now held small goes to deep storage, checked there before it leaves.
        from warp2.tags.dehydrated.deep_storage import DeepStorage
        from warp2.house.held_small.keep import KeepAll
        from warp2.tags.media.door import media_door_of, media_home
        deep = DeepStorage(tags_dir)
        sent = deep.send()
        if sent["why"] and deep.folder() is not None:   # with no deep storage said the originals simply stay; the result says so
            self.shared.tell(f"Knowledge graph: {sent['left']} original segment(s) not sent to deep storage - {sent['why']}.")
        elif sent["sent"] or sent["removed"]:
            self.shared.tell(f"Knowledge graph: {sent['removed']} original segment(s) taken out (their small form gives "
                             f"back their very bytes), {sent['sent']} sent to deep storage; the small form is what is there.")
        # Intention (Andrew 2026-11-15 00:56: "if we have the old files ... in exact forms we can free up at least disk
        # space removing the originals"; BUILD_LOG 1653c): the originals sent to deep storage before, taken out of it
        # once their small form gives back their very bytes - a share of the turn, carried on next turn.
        still_left = clock.left() if clock is not None else None
        deep_freed = deep.free(seconds=still_left / 2 if still_left is not None else None)
        if deep_freed["removed"]:
            self.shared.tell(f"Knowledge graph: {deep_freed['removed']} original segment(s) taken out of deep storage "
                             f"({deep_freed['bytes'] / 2**30:.2f} GB freed) - their small form gives back their very bytes.")
        # Intention (Andrew 2026-11-13 20:52, 21:03; BUILD_LOG 1622c): the record's segments go into the KG's corpus of
        # tags once they fill a part, and a segment's own small file goes to deep storage once its anchor gives back the
        # very same bytes - the corpus is the record's small form, and the warp reads it from there (small_bytes.py).
        from warp2.corpus.convert.kg import keep_kg
        from warp2.tags.dehydrated.small_to_deep import free_small, send_small
        record_home = tags_dir / "dehydrated" / "web_tagged"
        in_corpus = keep_kg(record_home, say=lambda _line: None, every=False)
        small_sent = send_small(record_home, deep.folder())
        free_small(record_home, deep.folder())
        if in_corpus["parts"]:
            self.shared.tell(f"Knowledge graph: {in_corpus['segments']} segment(s) kept in its corpus of tags, "
                             f"{sum(part['bytes'] for part in in_corpus['parts']) / 2**20:.1f} MB.")
        # Intention (BUILD_LOG 2418): THE BOOK'S PAGES TOO. The segments live in the corpus of tags and their own
        # files are freed; the pages they are read against were the one part of the record still kept file by
        # file. Each page file now goes into a corpus of its own as well - a part a file, which measured smaller
        # than sharing one part between pages - and only where that part is smaller than the file as it stands.
        # A quarter of what the turn has left, so the pictures and the rest still get theirs.
        from warp2.corpus.convert.kg_book import free_book_pages, keep_book_pages
        page_seconds = clock.left() if clock is not None else None
        pages = keep_book_pages(record_home, say=lambda _line: None,
                                until=None if page_seconds is None else time.monotonic() + page_seconds / 4)
        if pages["files"]:
            self.shared.tell(f"Knowledge graph: {pages['files']} book page file(s) kept in the pages' corpus, "
                             f"{pages['bytes_were'] / 2**20:.1f} MB as {pages['bytes_now'] / 2**20:.1f} MB; "
                             f"{pages['waiting']} left.")
        # Intention (BUILD_LOG 2474, 2418's named next build): AND THEN THE PAGE FILES THE CORPUS HOLDS ARE FREED -
        # the same way the segments' own files already are (small_to_deep.py). Each file is read back out of the
        # corpus and compared byte for byte before it is taken out, and one that differs stays; from then on the
        # warp reads the page from the corpus (page_bytes). This is what turns 2418's smaller form into disk space:
        # 45 MB of page files held as 29.6 MB. Another quarter of what is left, after the keeping.
        left_now = clock.left() if clock is not None else None
        freed = free_book_pages(record_home, say=lambda _line: None,
                                until=None if left_now is None else time.monotonic() + left_now / 4)
        if freed["freed"] or freed["why"]:
            self.shared.tell(f"Knowledge graph: {freed['freed']} book page file(s) freed, "
                             f"{freed['bytes'] / 2**20:.1f} MB of disk back; {freed['left']} left for the next turn"
                             + (f" - {freed['why']}" if freed["why"] else "."))
        elif freed["would_free"]:
            # Intention (BUILD_LOG 2474): freeing is PERMANENT, so the turn only says what it has proved it could
            # free and waits for Andrew's word (a file named free_the_page_files.ok in the record's folder).
            self.shared.tell(f"Knowledge graph: {freed['would_free']} book page file(s), "
                             f"{freed['would_free_bytes'] / 2**20:.1f} MB, read back the same from the pages' "
                             f"corpus and could be freed - waiting on your word "
                             f"(a file named free_the_page_files.ok in the record's folder).")
        if small_sent["why"] and deep.folder() is not None:
            self.shared.tell(f"Knowledge graph: {small_sent['left']} small segment file(s) not sent to deep storage - "
                             f"{small_sent['why']}.")
        # Intention (BUILD_LOG 1656c; Andrew 2026-11-15 13:59: "The KG should be the dehydrated tag one"): the small KG
        # the store answers from is folded on to every segment now held small - a build in a process of its own,
        # started here when the record is ahead of it and none is running.
        from warp2.store.small_kg.fold import start_fold
        folding = start_fold(self.shared.root, self.shared.state)
        # Intention (Andrew 2026-11-15 13:59: "All of its files should be stored through ... compression by function";
        # BUILD_LOG 1656c): every small file of the record not kept by function yet is kept so, outside the turn.
        from warp2.tags.dehydrated.kept_record import start_keeping
        keeping = start_keeping(self.shared.root, self.shared.state)
        if folding["started"]:
            self.shared.tell(f"Knowledge graph: the small KG is being built again to fold in {folding['waiting']} "
                             f"segment(s) (log: state/diagnostics/small_kg_build.log).")
        # Intention (Andrew, 2026-11-13 20:14-20:16: "Ok continue", "Make sure things are shared with everything for
        # dehydration"; BUILD_LOG 1618c): the models' books - the house's and the Eye's - kept small by the shared rule
        # before the pictures, as his order says (the knowledge graph, then the models, then the pictures).
        models = self._epochs(self._model_books(KeepAll(self.shared.root, self.shared.state, say=lambda _line: None)),
                              clock)
        model_epoch, eye_epoch = models["house models"], models["eye"]
        media_door = media_door_of(media_home(self.shared.state))
        # Intention (BUILD_LOG 1584): the pictures take what is left of the turn, and carry on next turn from the
        # picture they reached. With no turn clock they take as long as the rest of this step took - no count is set.
        still_left = clock.left() if clock is not None else None
        media_ingested = media_door.ingest_state_media(
            self.shared.state, record_kg=self.shared.loop.store,
            seconds=still_left if still_left is not None else time.monotonic() - began
        )
        # Intention (BUILD_LOG 1586): once a picture is kept small its original goes to deep storage, checked there
        # before it leaves - for the collections said to be ready (read through warp2/tags/media/pictures.py
        # everywhere); the others keep their files and the result names how many.
        from warp2.tags.media import pictures
        from warp2.tags.media.originals import MediaOriginals
        still_left = clock.left() if clock is not None else None
        originals_sent = MediaOriginals(media_door, self.shared.state).send_ready(
            seconds=still_left if still_left is not None else time.monotonic() - began
        )
        if originals_sent["sent"]:
            self.shared.tell(f"Pictures: {originals_sent['sent']} original(s) taken out of the warp (the book holds "
                             f"their very bytes) or sent to deep storage; "
                             f"the small form is what is there.")
        # Intention (Andrew, 2026-11-12 23:38: "all training that we can get done through dehydrated tags"): how many
        # pictures the lessons opened from the small form, and how many from files, said as numbers every turn.
        pictures.write_counts()
        opened = pictures.read_counts(media_door.home)
        # Intention (Andrew, 2026-11-13 10:06: "do all of it"; BUILD_LOG 1601c): what still does NOT run from the
        # dehydrated form, as numbers each turn - how many folders had pictures opened from files (which ones:
        # read_counts.json `files_from`), and how this process was handed the lane's entries (whole entries rebuilt,
        # against entries in their dehydrated form).
        from_files = pictures.files_from(media_door.home)
        store_lane = getattr(getattr(getattr(self.shared, "loop", None), "store", None), "lane", None)
        lane_handed = store_lane.handed_on() if hasattr(store_lane, "handed_on") else {}
        media_epoch = self._epochs([("pictures", media_door.separate_epoch)], clock)["pictures"]
        checked = self._check_the_kg(clock)
        return {"did": "kept small" if not said["stopped"] else "stopped", **said,
                "segment_waits": segment_waits,
                "kg_not_dehydrated": checked.get("not_dehydrated"), "kg_not_dehydrated_bytes": checked.get("bytes"),
                "kg_check_finished": checked.get("finished"), "kg_check_error": checked.get("error", ""),
                "small_kg_fold": folding, "record_kept_by_function": keeping,
                "web_tag_design": design_report["chosen"]["name"],
                "design_gain_bytes": design_report["gain_bytes"],
                "model_epoch_upgraded": model_epoch["upgraded"],
                "model_epoch_gain_bytes": model_epoch["gain_bytes"],
                "model_epoch_left_to_try": model_epoch["left_to_try"],
                "model_epochs": model_epoch["epochs"],
                "model_epoch_seconds": round(model_epoch["seconds"], 3),
                "eye_epoch_upgraded": eye_epoch["upgraded"],
                "eye_epoch_gain_bytes": eye_epoch["gain_bytes"],
                "eye_epoch_left_to_try": eye_epoch["left_to_try"],
                "eye_epochs": eye_epoch["epochs"],
                "media_pictures_kept": media_ingested["pictures_kept"],
                "media_datasets_kept": media_ingested["datasets_kept"],
                "media_already_kept": media_ingested["already_kept"],
                "media_failed": media_ingested["failed"],
                "media_round_done": media_ingested["round_done"],
                "media_seconds": media_ingested["seconds"],
                "media_originals_sent": originals_sent["sent"],
                "media_originals_stayed": originals_sent["stayed"],
                "media_originals_why": originals_sent["why"],
                "media_collections_not_ready": len(originals_sent["not_ready"]),
                "pictures_opened_from_small_form": opened["from_small"],
                "pictures_opened_from_files": opened["from_files"],
                "folders_with_pictures_opened_from_files": len(from_files),
                "pictures_kept_as_they_were_first_opened": pictures.kept_as_opened(media_door.home),
                "media_joined_after_opening": media_ingested.get("joined_after_opening"),
                "media_let_go_after_opening": media_ingested.get("let_go_after_opening"),
                "lane_entries_handed_on": lane_handed,
                "media_epoch_upgraded": media_epoch["upgraded"],
                "media_epoch_gain_bytes": media_epoch["gain_bytes"],
                "media_epoch_left_to_try": media_epoch["left_to_try"],
                "sent_to_deep_storage": sent["sent"], "not_sent": sent["left"], "not_sent_why": sent["why"],
                "originals_removed": sent["removed"], "deep_freed": deep_freed["removed"], "deep_freed_bytes": deep_freed["bytes"],
                "kg_corpus_segments": in_corpus["segments"], "kg_corpus_waiting": in_corpus["waiting"],
                "small_sent": small_sent["sent"], "small_not_sent": small_sent["left"],
                "small_not_sent_why": small_sent["why"]}
