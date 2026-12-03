# WARP3/warp2/research/fetch_ahead.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/fetch_ahead.py
#  Used by   : warp2/work/side/whole_papers.py (started by warp2/record/detached.py start_once, one at a time);
#              run on its own as `python -m warp2.research.fetch_ahead <state>`; tests.
#  Uses      : warp2/research/papers_waiting.py (Waiting - the shelf, the measured pace, the room);
#              warp2/research/whole_paper.py (WholePapers.each, ARXIV_SPACING);
#              (stdlib) sys, time, pathlib.
#  Description:
#    THE WAITING TAKEN OUT OF THE TURN. arXiv asks for three seconds between
#    requests. A turn of the loop is often a few seconds long, so a turn that
#    did the fetching itself read ONE paper, and three thousand four hundred
#    papers named in the KG stayed unread (measured 2026-12-01). The waiting
#    is not work and does not need a turn: this process does it, outside the
#    loop entirely, and puts each paper on the shelf the moment it arrives.
#    The runner stays the one writer of the KG - nothing here touches the
#    store; it reads the list the step asked for and writes files.
#    It stops when the list is done, when the shelf is told to stop, or when
#    the drive has no room for the shelf to grow - never on a clock of its
#    own. Each paper's answer is put down as it comes, so being stopped half
#    way loses nothing; the step asks again next turn and it starts again.
#  User intention (Andrew, 2026-11-19 17:23): "it should keep all research
#    papers and users intentions no matter what" - and (2026-11-09) long work
#    "need visuals as they run", so every paper is said in the log as it lands.
#    BUILD_LOG 2505.
# ============================================================================
"""Fetch the papers the KG is waiting on, outside any turn, onto the shelf."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from warp2.research.papers_waiting import Waiting
from warp2.research.whole_paper import ARXIV_SPACING, WholePapers

HERE = "research/papers_waiting"


def shelf_in(state) -> Waiting:
    """Intention: where the shelf lives under the warp's state - one place, so the step and this agree on it."""
    return Waiting(Path(state) / HERE)


def said(line: str) -> None:
    """Intention: every paper as it lands, with the time, because this runs for hours and must show it is working."""
    print(time.strftime("%H:%M:%S"), line, flush=True)


def still_wanted(shelf: Waiting) -> list:
    """Intention: the asked-for papers that are not already on the shelf - a paper is never fetched twice."""
    return [(url, doi) for url, doi in shelf.asked() if not shelf.holds_url(url)]


def window_for(shelf: Waiting, papers: int) -> float:
    """Intention: how long the walk is given - what a paper has really been taking, times how many there are. With
    nothing measured yet it is arXiv's own spacing, which is the one thing known about the cost of a paper. Being
    cut short costs nothing: every paper done is already on the shelf and the step starts this again."""
    each = shelf.seconds_fetching()
    if each is None:
        each = ARXIV_SPACING
    return float(max(each, ARXIV_SPACING)) * float(max(papers, 1))


def fetch_ahead(state) -> dict:
    """Intention: the whole run - the asked-for papers fetched at arXiv's spacing and put on the shelf one by one,
    stopping for the shelf's stop file or for a drive with no room, and saying what it did."""
    shelf = shelf_in(state)
    wanted = still_wanted(shelf)
    said(f"{len(shelf.asked()):,} papers asked for, {len(wanted):,} of them not on the shelf yet")
    if not wanted:
        return {"fetched": 0, "why": "every paper asked for is already on the shelf"}
    seconds = window_for(shelf, len(wanted))
    said(f"the walk has {seconds / 3600.0:.1f} hours for {len(wanted):,} papers")
    work = WholePapers(wanted, seconds)
    began, put, why = time.monotonic(), 0, "the list is done"
    for paper in work.each(began + seconds):
        shelf.put(paper)
        put += 1
        if paper.get("text"):
            said(f"  {put:,}/{len(wanted):,} {paper['url']} - {len(paper['text']):,} characters ({paper.get('how')})")
        elif paper.get("later"):
            said(f"  {put:,}/{len(wanted):,} {paper['url']} - to try again: {paper['later']}")
        else:
            said(f"  {put:,}/{len(wanted):,} {paper['url']} - link only: {paper.get('why')}")
        if shelf.told_to_stop():
            why = "something asked it to stop"
            break
        if not shelf.room_to_go_on():
            why = "the drive has no room left for the shelf to grow"
            break
    took = time.monotonic() - began
    # Intention (BUILD_LOG 2523): and if the WALK ran out of its window, say that and not "the list is done".
    # Measured 2026-12-02: the first walk read 1,289 of 3,434 papers in 171.7 minutes - exactly the window a
    # three-second spacing gave it - and said "the list is done", because `each` simply stops yielding when the
    # time is up and nothing here could tell the two apart. A paper really takes about eight seconds, which the
    # walk has now measured, so the next window is its own length; the only thing wrong was the word.
    if why == "the list is done" and put < len(wanted) and time.monotonic() >= began + seconds:
        why = f"the window of {seconds / 3600.0:.1f} hours ran out; {len(wanted) - put:,} are the next walk's work"
    if put:
        shelf.fetched(put, took)
    said(f"done: {put:,} papers on the shelf in {took / 60.0:.1f} minutes - {why}")
    return {"fetched": put, "why": why, "seconds": took}


def main(argv) -> int:
    """Intention: `python -m warp2.research.fetch_ahead <state>` - the state folder is the only thing it is told."""
    if not argv:
        said("the state folder has to be said: python -m warp2.research.fetch_ahead <state>")
        return 2  # fault: ok the shell's own way of saying it was called wrong
    fetch_ahead(Path(argv[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
