# WARP3/warp2/house/held_small/hold_tally.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/hold_tally.py
#  Used by   : warp2/house/held_small/book_linear.py (AnswerHold.tally, BookLinear.weight),
#              warp2/house/text_runner.py (an answer's and a chance's counts);
#              warp2/house/held_small/tests/test_an_answer_says_what_it_read_and_held.py.
#  Uses      : nothing (no torch).
#  Description:
#    WHAT ONE ANSWER READ FROM THE BOOK AND WHAT IT HELD. Each time a layer's
#    weight is read off the book during an answer it is counted, with its
#    bytes, and whether it was then held for the rest of the answer; each
#    time a held weight is used again instead of read, that is counted too.
#    `said()` gives the plain numbers that ride on the house's residency line,
#    so a slow answer can be told apart: weights read again for every token
#    (few held), or held and still slow.
#    BUILD_LOG 2430: each device's ROOM during the answer is said too - the
#    room at the start, the floor the hold kept, the answer's own keep, the
#    lowest room seen, and what the answer's own work took beyond the weights
#    it held (start less lowest less held). That last number is the measured
#    margin a lower floor needs (Muse 2724: "the margin above the attention
#    keep must be measured, not guessed").
#    BUILD_LOG 2431: each look also reads what THIS process holds on the
#    device, so the fall in room is split in two: `own_work_mb`, what the
#    answer's own process grew by beyond its held weights, and `others_mb`,
#    what the rest of the machine (an Eye child on the card, say) took in
#    the same time. A sample taken while a child ran keeps its clean part
#    (Muse 2726: a mixed margin "looks measured and is not").
#    BUILD_LOG 2435: own is read only at each look, so a peak between looks
#    was missed. Where the device keeps a true peak count (torch on a card,
#    reset at the answer's first look, read at its end - nothing else in the
#    house's process reads that count), `peak` raises the own peak to it and
#    the line says `own_read: "true peak"`; otherwise it says it is a lower
#    bound (Muse 2730: "lower bound, peaks between looks missed").
#    BUILD_LOG 2690 (Grok 1001): the RAM side too - when a weight's read form
#    is kept in RAM, the line says `ram`: free RAM at the first look, the
#    floor the answer kept, and the lowest free RAM seen at any look, so a
#    reader can see the headroom left above the warp's own least free RAM.
#    BUILD_LOG 2699/2700: each RAM look records copies held and a process
#    memory counter beside available physical RAM. Windows private bytes
#    measure commit, not physical residency, so the RAM line does not
#    subtract them or attribute a remainder to other work. `from_ram_mb`
#    counts repeated transfers, never resident bytes. The card's separate
#    device-memory accounting is unchanged.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten
#    everything that uses them in the time they take." BUILD_LOG 2424.
# ============================================================================
"""What one answer read from the book, and what it held."""
from __future__ import annotations

MB = 1024 * 1024


class HoldTally:
    """Intention: the reads, held weights and reuses of one answer, as counts and bytes."""

    def __init__(self) -> None:
        """Intention: nothing read, nothing held, nothing reused yet."""
        self.reads = self.read_bytes = self.held = self.held_bytes = self.reused = 0
        # Intention (BUILD_LOG 2686): weights the card had no room to hold, given again from the copy kept in RAM
        # for the rest of the answer instead of read off the book.
        self.spared = self.spared_bytes = 0
        self.ram_seen = None   # BUILD_LOG 2690: {"start", "floor", "lowest"} free RAM in bytes, None until a look
        # Intention (BUILD_LOG 2699): the bytes of RAM copies this answer keeps right now, and the most it kept.
        self.copies = self.copies_most = 0
        self.rooms = {}   # BUILD_LOG 2430: device -> start, floor, keep, lowest, held bytes

    def read(self, size: int, kept: bool) -> None:
        """Intention: one weight of `size` bytes read off the book; `kept` says it was held for the rest."""
        self.reads += 1
        self.read_bytes += max(0, int(size))
        if kept:
            self.held += 1
            self.held_bytes += max(0, int(size))

    def room(self, device: str, start: int, floor: int, keep: int, now: int, own=None) -> None:
        """Intention (BUILD_LOG 2430): one look at `device`'s room - the first look sets its start and floor; every
        look may lower the lowest room seen. BUILD_LOG 2431: `own` - the bytes this process holds there now (None
        when it cannot be read); the first look's is the start, the largest seen is the peak."""
        seen = self.rooms.setdefault(str(device), {"start": int(start), "floor": int(floor), "keep": int(keep),
                                                   "lowest": int(now), "held": 0, "own_start": None, "own_peak": None,
                                                   "true_peak": False})
        seen["lowest"] = min(seen["lowest"], int(now))
        if own is not None:
            if seen.get("own_start") is None:
                seen["own_start"] = seen["own_peak"] = int(own)
            seen["own_peak"] = max(seen["own_peak"], int(own))

    def peak(self, device: str, value) -> None:
        """Intention (BUILD_LOG 2435): the device's own true peak since the answer's first look (`value` bytes, None
        when there is no such count) - the own peak is raised to it, and the room says it was read true."""
        seen = self.rooms.get(str(device))
        if seen is None or value is None or seen.get("own_start") is None:
            return
        seen["own_peak"] = max(seen["own_peak"], int(value))
        seen["true_peak"] = True

    def held_on(self, device: str, size: int) -> None:
        """Intention (BUILD_LOG 2430): `size` bytes held on `device` for the rest of the answer."""
        if str(device) in self.rooms:
            self.rooms[str(device)]["held"] += max(0, int(size))

    def ram(self, now: int, floor: int, own=None) -> None:
        """Intention (BUILD_LOG 2690): one look at free RAM before keeping a weight there - the first sets the start
        and floor; each may lower the lowest seen. BUILD_LOG 2699: `own` is what this process holds privately at
        this look; with the copies kept, it is noted at the first look and at the lowest."""
        if self.ram_seen is None:
            self.ram_seen = {"start": int(now), "floor": int(floor), "lowest": int(now) + 1,
                             "own_start": None if own is None else int(own), "copies_start": self.copies}
        if int(now) < self.ram_seen["lowest"]:
            self.ram_seen.update({"lowest": int(now), "own_low": None if own is None else int(own),
                                  "copies_low": self.copies})

    def ram_copy(self, size: int) -> None:
        """Intention (BUILD_LOG 2699): a weight's read form now kept in RAM (+size) or no longer (-size)."""
        self.copies = max(0, self.copies + int(size))
        self.copies_most = max(self.copies_most, self.copies)

    def reuse(self) -> None:
        """Intention: one held weight used again, not read."""
        self.reused += 1

    def spare(self, size: int) -> None:
        """Intention (BUILD_LOG 2686): one weight of `size` bytes put on the card from its RAM copy, not read off the
        book."""
        self.spared += 1
        self.spared_bytes += max(0, int(size))

    def add(self, other: "HoldTally") -> None:
        """Intention: another hold's counts put with these (a chance runs one hold per step)."""
        self.reads += other.reads
        self.read_bytes += other.read_bytes
        self.held += other.held
        self.held_bytes += other.held_bytes
        self.reused += other.reused
        self.spared += getattr(other, "spared", 0)   # BUILD_LOG 2686
        self.spared_bytes += getattr(other, "spared_bytes", 0)
        theirs = getattr(other, "ram_seen", None)   # BUILD_LOG 2690: the first start and floor, the lowest low
        if theirs is not None:
            if self.ram_seen is None:
                self.ram_seen = dict(theirs)
            if theirs["lowest"] < self.ram_seen["lowest"]:   # BUILD_LOG 2699: the lowest look keeps its own split
                self.ram_seen.update({k: v for k, v in theirs.items() if k in ("lowest", "own_low", "copies_low")})
        self.copies_most = max(self.copies_most, getattr(other, "copies_most", 0))   # BUILD_LOG 2699
        for device, seen in other.rooms.items():   # BUILD_LOG 2430: the first start, the lowest low, the most held
            mine = self.rooms.setdefault(device, dict(seen))
            mine["lowest"] = min(mine["lowest"], seen["lowest"])
            mine["held"] = max(mine["held"], seen["held"])
            if seen.get("own_start") is not None:   # BUILD_LOG 2431: the first own start, the largest own peak
                if mine.get("own_start") is None:
                    mine["own_start"], mine["own_peak"] = seen["own_start"], seen["own_peak"]
                mine["own_peak"] = max(mine["own_peak"], seen["own_peak"])
                mine["true_peak"] = bool(mine.get("true_peak")) and bool(seen.get("true_peak"))   # BUILD_LOG 2435

    def said(self) -> dict:
        """Intention: the plain numbers - reads and their MB, held weights and their MB, reuses; and (BUILD_LOG
        2429) each device's room in MB, with `work_mb`, what the answer's own work took beyond its held weights."""
        said = {"reads": self.reads, "read_mb": round(self.read_bytes / MB, 1), "held": self.held,
                "held_mb": round(self.held_bytes / MB, 1), "reused": self.reused}
        if self.spared:   # BUILD_LOG 2686: said only when some weight came from its RAM copy
            said["from_ram"], said["from_ram_mb"] = self.spared, round(self.spared_bytes / MB, 1)
        if self.ram_seen is not None:   # BUILD_LOG 2690
            said["ram"] = {"start_mb": round(self.ram_seen["start"] / MB, 1),
                           "floor_mb": round(self.ram_seen["floor"] / MB, 1),
                           "lowest_mb": round(self.ram_seen["lowest"] / MB, 1)}
            said["ram"].update(self.ram_split(self.ram_seen, self.copies_most))
        if self.rooms:
            said["rooms"] = {device: {"start_mb": round(s["start"] / MB, 1), "floor_mb": round(s["floor"] / MB, 1),
                                      "keep_mb": round(s["keep"] / MB, 1), "lowest_mb": round(s["lowest"] / MB, 1),
                                      "work_mb": round(max(0, s["start"] - s["lowest"] - s["held"]) / MB, 1)}
                             for device, s in self.rooms.items()}
            for device, s in self.rooms.items():
                said["rooms"][device].update(self.own_split(s))
                if s.get("after_prompt") is not None:   # BUILD_LOG 2854: the floor kept for the tokens after the prompt
                    said["rooms"][device]["after_prompt_floor_mb"] = round(int(s["after_prompt"]) / MB, 1)
        return said

    @staticmethod
    def ram_split(seen: dict, most: int) -> dict:
        """Intention (2700): keep available physical RAM and the process counter side by side, not subtracted.

        Windows private bytes are committed memory, not resident physical RAM. The difference between a free-RAM
        fall and that counter's growth cannot identify other processes. Keep the measured copies and both raw
        observations; `own_*` retain their names but explicitly name the caller's private-bytes/RSS counter.
        """
        said = {"copies_mb": round(int(seen.get("copies_low", seen.get("copies_start", 0)) or 0) / MB, 1),
                "copies_most_mb": round(int(most) / MB, 1),
                "physical_free_fall_mb": round(max(0, seen["start"] - seen["lowest"]) / MB, 1)}
        start, low = seen.get("own_start"), seen.get("own_low", seen.get("own_start"))
        if start is None or low is None:
            return said
        grew = int(low) - int(start)
        said.update({"own_start_mb": round(int(start) / MB, 1), "own_grew_mb": round(grew / MB, 1),
                     "own_metric": "private_bytes_when_available_else_rss"})
        return said

    @staticmethod
    def own_split(seen: dict) -> dict:
        """Intention (BUILD_LOG 2431): the fall in room split into this process's own work beyond its held weights
        (`own_work_mb`) and what the rest of the machine took meanwhile (`others_mb`); nothing when own was not read."""
        if seen.get("own_start") is None:
            return {}
        grew = max(0, seen["own_peak"] - seen["own_start"])
        return {"own_work_mb": round(max(0, grew - seen["held"]) / MB, 1),
                "others_mb": round(max(0, seen["start"] - seen["lowest"] - grew) / MB, 1),
                "own_read": "true peak" if seen.get("true_peak") else "looks: lower bound, peaks between looks missed"}
