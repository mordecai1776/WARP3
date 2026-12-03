# WARP3/warp2/research/papers_waiting.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/papers_waiting.py
#  Used by   : warp2/research/fetch_ahead.py (the fetcher, which asks and puts);
#              warp2/work/side/whole_papers.py (the step, which asks and takes); tests.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept - only a missing file is a fresh start, and
#              every write goes whole under a temporary name and is moved into place);
#              (stdlib) hashlib, shutil, time, pathlib.
#  Description:
#    THE SHELF BETWEEN THE FETCHING AND THE WRITING. arXiv asks for three
#    seconds between requests, and a turn of the loop is often shorter than
#    that, so a turn that fetches reads ONE paper and the other three thousand
#    wait for ever (measured 2026-12-01: 3,435 papers named, 1 kept whole).
#    The waiting is not the machine's work and does not belong inside a turn.
#    This is the shelf that lets them come apart: the step ASKS for the papers
#    that are not settled, a process of its own fetches them at arXiv's own
#    spacing and PUTS each one here as it arrives, and the step TAKES as many
#    as its turn has time to write into the KG. Neither waits on the other.
#    A paper's file is removed only once the KG has it, so a turn that ends
#    part way loses nothing. The pace both sides read is measured, not set:
#    the seconds a paper has really taken to write in, and how many the writer
#    took last turn.
#  User intention (Andrew, 2026-11-19 17:23): "it should keep all research
#    papers and users intentions no matter what" - so the keeping cannot be
#    bounded by how long a turn happens to be. BUILD_LOG 2505.
# ============================================================================
"""The shelf a paper waits on between being fetched and being written into the KG."""
from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

ASK, PACE, STOP = "to_fetch.json", "pace.json", "stop.flag"
GOT = "got-"
SPELLED = ".json"


def name_of(url: str) -> str:
    """Intention: one paper's own file name, from its link - the same link always names the same file, so a paper
    is never put on the shelf twice."""
    return GOT + hashlib.blake2b(url.encode("utf-8"), digest_size=8).hexdigest() + SPELLED


class Waiting:
    """Intention: the shelf itself. One folder; every answer a file; nothing held in memory between the two sides."""

    def __init__(self, home) -> None:
        """Intention: where the shelf is, made if it is not there yet."""
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)

    # -- what is wanted ----------------------------------------------------

    def ask_for(self, papers) -> int:
        """Intention: the papers the fetcher should read, as (link, DOI) each, written down only when the list has
        changed - a list written again every turn would be churn for nothing. How many are asked for."""
        wanted = [[str(url), str(doi)] for url, doi in papers]
        if read_kept(self.home / ASK, list) == wanted:
            return len(wanted)
        write_kept(self.home / ASK, wanted)
        return len(wanted)

    def asked(self) -> list:
        """Intention: the list the fetcher reads (empty when nothing has been asked for yet)."""
        return [(str(url), str(doi)) for url, doi in read_kept(self.home / ASK, list)]

    # -- what is on the shelf ----------------------------------------------

    def put(self, paper: dict) -> Path:
        """Intention: one paper's answer put on the shelf - written whole and moved into place, so a reader never
        sees half a file."""
        where = self.home / name_of(str(paper.get("url") or ""))
        write_kept(where, paper)
        return where

    def holds(self) -> list:
        """Intention: every answer on the shelf now, oldest first, so the longest wait is written in first."""
        files = [path for path in self.home.glob(GOT + "*" + SPELLED)]
        return sorted(files, key=lambda path: path.stat().st_mtime)

    def holds_url(self, url: str) -> bool:
        """Intention: whether this paper's answer is already on the shelf (the fetcher skips it)."""
        return (self.home / name_of(url)).exists()

    def how_many(self) -> int:
        """Intention: how many answers wait to be written in - counted by READING THE FOLDER ONLY, never by asking
        after each file, because the loop asks this on every pass to see whether the step has fallen behind and
        there can be thousands of files."""
        return sum(1 for _ in self.home.glob(GOT + "*" + SPELLED))

    def bytes_held(self) -> int:
        """Intention: how much room the shelf is taking, so the fetcher can stop before it takes the drive."""
        return sum(path.stat().st_size for path in self.holds())

    def read(self, path) -> dict:
        """Intention: one answer read off the shelf. Every answer is written whole and moved into place, so there is
        no such thing as half a file here: one that cannot be read is real trouble and stops the taker rather than
        being taken for an empty answer and lost (warp2/record/kept_file.py)."""
        return dict(read_kept(Path(path), dict))

    def took(self, path) -> None:
        """Intention: an answer taken OFF the shelf - only ever called once the KG holds it, so nothing is lost by
        a turn that ends part way."""
        Path(path).unlink(missing_ok=True)

    # -- the pace, measured ------------------------------------------------

    def pace(self) -> dict:
        """Intention: what the two sides have measured of each other - the seconds a paper takes to write in, and
        how many the writer took last turn."""
        return dict(read_kept(self.home / PACE, dict))

    def _added(self, kind: str, papers: int, seconds: float) -> dict:
        """Intention: one side's measurement added to what is known - how many papers it has done and how long they
        really took, kept apart by `kind` so the writing and the fetching each measure themselves."""
        held = self.pace()
        now = dict(held)
        now[kind + "_papers"] = int(held.get(kind + "_papers") or 0) + int(papers)
        now[kind + "_seconds"] = float(held.get(kind + "_seconds") or 0.0) + float(seconds)
        now[kind + "_last"] = int(papers)
        now["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        write_kept(self.home / PACE, now)
        return now

    def _each(self, kind: str):
        """Intention: the measured seconds ONE paper takes on that side; None while nothing of it is measured, which
        is the only honest answer before the first one is done."""
        held = self.pace()
        papers, seconds = int(held.get(kind + "_papers") or 0), float(held.get(kind + "_seconds") or 0.0)
        if papers <= 0 or seconds <= 0.0:
            return None
        return seconds / papers

    def wrote(self, papers: int, seconds: float) -> dict:
        """Intention: what a turn of writing really cost, so the next turn takes as many as it has time for instead
        of a number someone chose."""
        return self._added("wrote", papers, seconds)

    def seconds_each(self):
        """Intention: the measured seconds one paper takes to write into the KG; None while nothing is measured."""
        return self._each("wrote")

    def fetched(self, papers: int, seconds: float) -> dict:
        """Intention: what the fetching really cost, so its own window is the length its work has been taking."""
        return self._added("fetched", papers, seconds)

    def seconds_fetching(self):
        """Intention: the measured seconds one paper takes to fetch (the spacing and the reading together); None
        while nothing is measured."""
        return self._each("fetched")

    def last_took(self) -> int:
        """Intention: how many papers the writer took on its last turn - what the fetcher keeps ahead of."""
        return int(self.pace().get("wrote_last") or 0)

    def how_many_fit(self, seconds: float) -> int:
        """Intention: how many papers this turn has room to write in - the time it has over what one really takes,
        and at least one, so a turn always moves the work on."""
        each = self.seconds_each()
        if each is None:
            return 1  # fault: ok nothing is measured yet; one paper is what measures it
        return max(int(float(seconds) // each), 1)  # fault: ok a turn always takes at least one

    # -- room --------------------------------------------------------------

    def room_to_go_on(self) -> bool:
        """Intention: whether the drive has room to go on fetching - the shelf may not grow past what is free, which
        is the drive's own answer and not a size anyone chose."""
        free = shutil.disk_usage(str(self.home)).free
        return free > self.bytes_held()

    def told_to_stop(self) -> bool:
        """Intention: whether something has asked the fetcher to stop (the file is the asking)."""
        return (self.home / STOP).exists()
