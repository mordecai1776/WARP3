# WARP3/warp2/house/held_small/book_linear.py
#
# Pathway   : warp2/house/held_small/book_linear.py
# Used by   : house/held_small/small_fill.py for exact forms without row arithmetic.
# Uses      : torch; the tensor-book door supplied by the loader.
# Description: A frozen linear base reads its exact stored operand only while computing; backward reads it again.
# User intention: Andrew, 2026-11-19: stored parts remain remembered and the working footprint stays small.
# BUILD_LOG 1951h (Claude, hourly run, 2026-11-20): WHILE ONE ANSWER IS BEING MADE, A WEIGHT ONCE READ IS KEPT
#   ON ITS DEVICE, AS FAR AS THE ROOM GOES. Measured 2026-11-20 00:59 UTC (py-spy, state/control/commands/out/
#   house_raw_0110.txt): of the house's time on a qwen3-1.7b answer, 61% was reading each layer's bytes off the
#   book's pages and 28% putting them on the card - again for every token - so answers of usually 71 s took
#   4,000-5,000 s and the main lane waited hours. Now `held_for_an_answer(model)` holds each weight it reads for
#   the rest of that answer while the device keeps at least half the room it had when the answer began (the
#   room the device has, not a set number); every held weight is let go when the answer ends. Between answers,
#   and in training (backward), nothing is held - as before.
#   Andrew 2026-11-10 20:09: "This should dramaticly shorten everything that uses them in the time they take."
#   2026-11-11 18:40: "the important thing is that ours are faster than normal files".
#   2026-11-09 18:37: "if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to that."
# BUILD_LOG 2271 (Claude, hourly run, 2026-11-26): WHILE AN ADAPTER IS PUT ON, EACH LAYER'S WEIGHT IS READ ONCE.
#   Measured (state/control/commands/out/claude-hourly-1400-adapterprof.txt): putting the coder's tag adapter on
#   read base weights off the book 4,116 times for 196 layers (384 of 392 s) - peft asks each layer's weight about
#   21 times only to learn its device and kind. `held_one_at_a_time(model)` keeps the weight last read until the
#   next layer reads its own, so one layer's weight is held at a time and each is read once.
# BUILD_LOG 2273 (Claude, hourly run, 2026-11-26): WHILE AN ADAPTER IS PUT ON, NO BASE WEIGHT IS READ AT ALL.
#   After 2271 the one read per layer was still most of a load (live: coder adapter 20.7-22.0 s, qwen3 21-25 s,
#   of loads of 22-28 s; profile: 196 reads, ~0.09 s each). peft asks a base weight only for its shape, device and
#   kind while it puts a plain LoRA on. `shapes_only(model)` answers those asks with an unfilled tensor of the
#   weight's shape, device and kind; the book is not read. Used only when the adapter's config says its values
#   are not needed (adapter_on.py `values_unused`); otherwise held_one_at_a_time, as before.
# BUILD_LOG 2349 (Claude, hourly run, 2026-11-28): AN ANSWER LEAVES THE CARD ROOM FOR ITS OWN ATTENTION, AND
#   MEMORY THAT SPILLED PAST THE CARD IS NOT ROOM. Live 2026-11-28 00:21Z (house residency, granite-4.1-3b, 700.9 s,
#   status 500): "CUDA out of memory. Tried to allocate 1.40 GiB. GPU 0 has a total capacity of 7.96 GiB of which 0
#   bytes is free. Of the allocated memory 12.38 GiB is allocated by PyTorch" - in scaled_dot_product_attention,
#   after 617 s of work. Two things let it happen: the floor was only half the room at the start, whatever the
#   prompt's attention needs; and the card's free count can stay up while what torch holds has passed the card.
#   Now `room_on` gives a card's room as the smaller of its free count and its total less what torch has reserved,
#   and `held_for_an_answer(model, keep=...)` keeps at least `keep` bytes free (text_runner.attention_room).
#   Andrew 2026-11-09 18:37: "if it doesn't have enough, it needs to adjust. If it has more, it needs to adjust to
#   that."
# BUILD_LOG 2424 (Claude, hourly run, 2026-11-29): EACH HOLD COUNTS WHAT IT READ AND HELD (hold_tally.py), so the
#   residency line says whether a slow answer read its weights again for every token. granite-4.1-3b streams all
#   280 layers from the book (layers_run_small 0) at 16-57 s a token; how much of it was held was not said.
# BUILD_LOG 2430 (Claude, hourly run, 2026-11-29): EACH HOLD SAYS ITS ROOM - start, floor, keep, lowest room seen,
#   and what the answer's own work took beyond its held weights (hold_tally.py). Live 21:17Z qwen3-1.7b read 346
#   weights and held 171 (4,896 MB read, 2,320 held): the half-the-room floor turned 175 reads away. Lowering the
#   floor to the attention keep needs a measured margin (Muse 2724), and this is that measurement.
# BUILD_LOG 2431 (Claude, hourly run, 2026-11-29): EACH LOOK ALSO READS WHAT THIS PROCESS HOLDS ON THE DEVICE
#   (own_on), so the room's fall is split into the answer's own work and what the rest of the machine took - a
#   sample taken while an Eye child ran keeps its clean part (Muse 2726).
# BUILD_LOG 2435 (Claude, hourly run, 2026-11-29): ON A CARD THE ANSWER'S OWN TRUE PEAK IS READ (peak_on): torch's
#   peak count is reset at the answer's first look at the card and read when the answer ends, so a peak between
#   looks is no longer missed. Checked first (Muse 2730): in the house's process nothing else reads that count -
#   the only other reader, projects/behemoth_eye/eye/step_room.py, runs in the Eye's own processes, and torch keeps
#   the count per process.
# BUILD_LOG 2477 (Claude, hourly run, 2026-12-01): WHEN AN ANSWER ENDS, THE CARD MEMORY IT USED IS GIVEN BACK.
#   Measured (state/house/residency/2026-12-01.jsonl): coder 03:24:27Z began with 6,331 MB room and held 258
#   weights (3,225 MB); the next coder ask 39 s later began with 191 MB and held none, though nothing else had
#   taken the card (others 0). qwen3 02:54Z began with 0 MB and streamed all 196 layers for every token (188 GB
#   read, 23.2 s a token). Cause: letting the held weights go left their blocks reserved in torch's cache, and
#   room_on counts reserved memory as not free (BUILD_LOG 2349), so the next answer saw no room. The room came
#   back only when the keeper put a whole model down (it empties the cache). Now held_by empties the card's cache
#   when its layers live on a card, after letting go.
#   Andrew 2026-11-09 18:37: "If it has more, it needs to adjust to that."
# BUILD_LOG 2686 (Claude, hourly run, 2026-12-05): A WEIGHT THE CARD HAS NO ROOM TO HOLD IS KEPT IN RAM FOR THE REST
#   OF THE ANSWER, WHILE RAM HAS ROOM. Measured (state/house/residency/2026-12-05.jsonl, make_code's two granite-4.1-3b
#   answers 12:45-13:42Z, 1,737 s and 1,688 s for 168 tokens each, 10.0-10.3 s a token): 251 of 280 weights were held
#   on the card; the other 29 (~970 MB) were read off the book again for every token - 5,123 reads, 162,980 MB read.
#   Reading the book is most of a read (BUILD_LOG 1951h: 61% reading pages, 28% putting on the card). Now such a
#   weight's read form is kept in RAM (`spare`) while the machine keeps at least half the RAM it had free when the
#   answer's first spare was kept; later tokens put it on the card from there. All let go when the answer ends.
# BUILD_LOG 2854 (Claude, hourly run, 2026-12-10): AFTER THE PROMPT HAS BEEN READ, THE FLOOR IS NO MORE THAN HALF THE
#   ROOM AT THE START (OR THE ANSWER'S ATTENTION KEEP). Measured (state/house/residency/2026-12-10.jsonl): three granite
#   chats of 3,000-5,000-token prompts (04:35Z 2,641 s, 05:23Z 1,799 s, 06:11Z 2,261 s) held 0 weights - the floor
#   (twice the work seen for that length, seen_live up to 13 GB) was 8-21 GB on a card with 5-6 GB free - so every one
#   of 280 weights went to the card again for every token (1.5 TB copied in one answer) and the RAM copies took free
#   RAM to 12-67 MB. The work that big is the prompt's own pass; each token after it needs little. `asks` sees the
#   first weight asked a second time (the next token's pass) and lowers each floor to min(its floor, half the start
#   room or the keep) - never raises it. The prompt pass's work is measured at that moment (`prompt_took`).
# BUILD_LOG 2699 (Claude, hourly run, 2026-12-05; Codex 808): each RAM look also reads this process's private RAM,
#   and the tally keeps the bytes of RAM copies kept right then, so the residency line can say how much of a fall
#   in free RAM was the house's own and how much was other work on the machine.
#   The residency line says it: `from_ram`, `from_ram_mb`. Andrew 2026-11-09 18:37: "if it doesn't have enough, it
#   needs to adjust. If it has more, it needs to adjust to that."
"""A linear layer backed by its exact book form, without a persistent dense weight."""
from __future__ import annotations

from contextlib import contextmanager

import torch

from warp2.house.held_small.hold_tally import HoldTally


def room_on(device) -> int | None:
    """Intention: the bytes free on a device now - the card's own count, or the machine's free memory; None when
    it cannot be read (then nothing is held)."""
    device = torch.device(device)
    try:
        if device.type == "cuda":
            # Intention (BUILD_LOG 2349): what torch holds past the card's size is not room on the card.
            free, total = torch.cuda.mem_get_info(device)
            return max(0, min(int(free), int(total) - int(torch.cuda.memory_reserved(device))))
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:  # fault: ok - a room that cannot be read holds nothing; the layer reads its weight each time
        return None


def own_on(device) -> int | None:
    """Intention (BUILD_LOG 2431): the bytes this process holds on a device now - what torch has reserved on a card,
    or the process's resident memory; None when it cannot be read (then no own split is said)."""
    device = torch.device(device)
    try:
        if device.type == "cuda":
            return int(torch.cuda.memory_reserved(device))
        import psutil
        return int(psutil.Process().memory_info().rss)
    except Exception:  # fault: ok - an own count that cannot be read only leaves the split unsaid
        return None


def peak_on(device, reset: bool = False) -> int | None:
    """Intention (BUILD_LOG 2435): the most this process has had reserved on a card since the last reset; `reset`
    starts the count again (and says nothing). None off a card, or when it cannot be read - then own stays a lower
    bound read at looks."""
    device = torch.device(device)
    try:
        if device.type != "cuda":
            return None
        if reset:
            torch.cuda.reset_peak_memory_stats(device)
            return None
        return int(torch.cuda.max_memory_reserved(device))
    except Exception:  # fault: ok - a peak that cannot be read leaves own as the largest seen at looks
        return None


def live_on(device, peak: bool = False) -> int | None:
    """Intention (BUILD_LOG 2667): the bytes of tensors this process has LIVE on a card now - or, with `peak`, the
    most it has had live since the peak was last reset (peak_on's reset resets this too). Not what torch keeps
    reserved: reserved room holds blocks that were freed and kept, so it says nothing of what the work needs.
    None off a card, or when it cannot be read."""
    device = torch.device(device)
    try:
        if device.type != "cuda":
            return None
        return int(torch.cuda.max_memory_allocated(device) if peak else torch.cuda.memory_allocated(device))
    except Exception:  # fault: ok - a count that cannot be read leaves the work to be measured the older way
        return None


def ram_free() -> int | None:
    """Intention (BUILD_LOG 2686): the bytes of RAM the machine has free now; None when it cannot be read."""
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:  # fault: ok - no reading means no RAM copy is kept; the book is read as before
        return None


def own_ram() -> int | None:
    """Intention (2699/2700): private committed bytes when available, otherwise RSS, at each RAM look.

    This process counter is recorded beside available physical RAM; it cannot be subtracted from that RAM to
    attribute a remainder to other work. None when it cannot be read.
    """
    try:
        import psutil
        info = psutil.Process().memory_info()
        return int(getattr(info, "private", 0) or info.rss)
    except Exception:  # fault: ok - no reading means the line says only the copies kept, not the split
        return None


def card_relief(device, size: int) -> bool:
    """Intention (BUILD_LOG 2635): when the card memory torch has reserved but is not using is at least `size`
    bytes, it is given back to the card; True when it was. Off a card, or when it cannot be read: False, nothing
    done."""
    device = torch.device(device)
    try:
        if device.type != "cuda":
            return False
        if int(torch.cuda.memory_reserved(device)) - int(torch.cuda.memory_allocated(device)) < int(size):
            return False
        torch.cuda.empty_cache()
        return True
    except Exception:  # fault: ok - a card that cannot be read gives nothing back; the weight is read each time, as before
        return False


class AnswerHold:
    """Intention: the weights held during one answer, and the room each device must keep - half its room at the
    start."""

    def __init__(self, room=room_on, keep: int = 0, own=own_on, peak=peak_on, relief=None) -> None:
        """Intention: nothing held; the room reader is given so a test can say the room. BUILD_LOG 2349: `keep` is
        the least room each device keeps free whatever it began with - the room the answer's own work needs.
        BUILD_LOG 2431: `own` reads what this process holds on a device (given so a test can say it).
        BUILD_LOG 2435: `peak` reads (and at the first look resets) the device's true own peak."""
        self.room, self.floor, self.layers, self.keep = room, {}, [], max(0, int(keep or 0))
        # Intention (BUILD_LOG 2635): the bytes already held on a device as the answer began (carried in from the
        # last answer) - counted with the room, so the floor is half of the same whole as before.
        self.already: dict = {}
        # Intention (BUILD_LOG 2639): the bytes this answer's own work is expected to take, from what answers to
        # prompts at least this long were seen to take (Carried.expected); None when nothing that long was seen yet.
        self.expected = None
        # Intention (BUILD_LOG 2653): True when `expected` was worked out for a prompt longer than any seen
        # (Carried.stretches) - then it may only lower the floor from half the room, never raise it.
        self.stretched = False
        self.tokens = 0
        self.own, self.peak = own, peak
        # Intention (BUILD_LOG 2635): how room torch is only keeping for itself is given back (card_relief; a test
        # gives its own).
        self.relief = relief if relief is not None else card_relief
        self.tally = HoldTally()   # BUILD_LOG 2424: what this answer read and held
        # Intention (BUILD_LOG 2667): what was live on each device just before this answer's first weight there,
        # and the reader of it (given so a test can say it) - the answer's own work is measured from these.
        self.live = live_on
        self.live_start: dict = {}
        self.live_took: dict = {}
        # Intention (BUILD_LOG 2686): the RAM reader (given so a test can say it), and the RAM each spare must leave
        # free - half of what was free at the first spare; None until then.
        self.ram, self.ram_floor = ram_free, None
        self.ram_own = own_ram   # BUILD_LOG 2699: this process's private RAM at each RAM look (a test can say it)
        # Intention (BUILD_LOG 2854): the layers asked so far, whether the prompt's pass is over, each device's start
        # whole (room and what was already held), and the work each device took in the prompt's pass.
        self.asked: set = set()
        self.after_prompt = False
        self.whole: dict = {}
        self.prompt_took: dict = {}

    def floor_of(self, whole: int) -> int:
        """Intention (BUILD_LOG 2639): the room a device keeps free out of `whole` bytes. With the answer's own work
        seen before, that much and as much again (torch needs room to move its blocks while it works), or the
        answer's stated need if more; with nothing seen, half the room, as it always was."""
        if self.expected is not None:
            floor = 2 * int(self.expected)  # fault: ok the work's room and as much again for torch to move blocks in
            if self.stretched:
                # Intention (BUILD_LOG 2653): an expectation stretched from shorter prompts is a guess; it keeps
                # no more free than the rule it replaces did (half the room).
                floor = min(floor, int(whole) // 2)
            return max(floor, self.keep)
        return max(int(whole) // 2, self.keep)

    def keeps(self, device, size: int) -> bool:
        """Intention: whether a weight of `size` bytes may be held on `device` and leave it its floor."""
        key = str(torch.device(device))
        start = None
        if key not in self.floor:
            start = self.room(device)
            self.floor[key] = None if start is None else self.floor_of(start + int(self.already.get(key, 0)))
            if start is not None:   # BUILD_LOG 2854: the start whole, for the floor after the prompt
                self.whole[key] = start + int(self.already.get(key, 0))
        floor, now = self.floor[key], self.room(device)
        if floor is not None and now is not None:   # BUILD_LOG 2430: the room said on the residency line
            own = self.own(device) if self.own is not None else None   # BUILD_LOG 2431
            if key not in self.tally.rooms:
                if self.peak is not None and own is not None:   # BUILD_LOG 2435: the true peak counts from here
                    self.peak(device, reset=True)
                    live = self.live(device) if self.live is not None else None
                    if live is not None:   # BUILD_LOG 2667: the weight being asked about is already there - less it
                        self.live_start[key] = max(0, int(live) - int(size))
                self.tally.room(key, now if start is None else start, floor, self.keep, now, own)
            self.tally.room(key, 0, 0, 0, now, own)
        kept = floor is not None and now is not None and now - int(size) >= floor
        if not kept and floor is not None and now is not None and self.relief(device, int(size)):
            # Intention (BUILD_LOG 2635; measured 2026-12-04, qwen3-1.7b's written answers: 73 of 392 weights held,
            # the rest read again for every token - 18 GB read for 10 tokens): after the prompt has been read, torch
            # still keeps the room that work took, so the card looked full for the rest of the answer. When what
            # torch keeps unused is itself enough for this weight, it is given back and the room is read again.
            now = self.room(device)
            kept = now is not None and now - int(size) >= floor
        if kept:
            self.tally.held_on(key, size)
        return kept

    def asks(self, layer) -> None:
        """Intention (BUILD_LOG 2854): `layer` asks for its weight. The first layer to ask a second time begins the
        next token's pass - the prompt has been read - and the floors are lowered for the tokens after it."""
        mark = id(layer)
        if self.after_prompt:
            return
        if mark in self.asked:
            self.prompt_read()
            return
        self.asked.add(mark)

    def prompt_read(self) -> None:
        """Intention (BUILD_LOG 2854): the prompt's pass is over. Its work is measured now, while its peak is the
        peak; then each device's floor becomes no more than half its start whole, or the keep if that is more -
        the rule before the work seen was doubled (2639), which now holds only for the prompt's own pass."""
        self.after_prompt = True
        self.asked = set()
        for key, start in self.live_start.items():
            most = self.live(key, peak=True) if self.live is not None else None
            if most is not None:
                held = int((self.tally.rooms.get(key) or {}).get("held", 0))
                self.prompt_took[key] = max(0, int(most) - int(start) - held)
        for key, floor in list(self.floor.items()):
            if floor is None or key not in self.whole:
                continue
            lowered = min(int(floor), max(int(self.whole[key]) // 2, self.keep))
            self.floor[key] = lowered
            if key in self.tally.rooms:
                self.tally.rooms[key]["after_prompt"] = lowered

    def spares(self, size: int) -> bool:
        """Intention (BUILD_LOG 2686): whether a weight of `size` bytes the card could not hold may be kept in RAM
        for the rest of this answer - while RAM keeps half of what it had free at the first spare, and never less than
        the warp's own least free RAM (BUILD_LOG 2690)."""
        now = self.ram() if self.ram is not None else None
        if now is None:
            return False
        if self.ram_floor is None:
            # Intention (BUILD_LOG 2690; Grok 1001): half of what was free, but never under the warp's own least free
            # RAM (warp2/work/memory_gate.py MIN_FREE_MB) - with little free, half of it left the runner short.
            from warp2.work.memory_gate import MIN_FREE_MB
            self.ram_floor = max(int(now) // 2, int(MIN_FREE_MB) * 1024 * 1024)
        own = self.ram_own() if getattr(self, "ram_own", None) is not None else None   # BUILD_LOG 2699
        self.tally.ram(int(now), self.ram_floor, own)   # BUILD_LOG 2690: the RAM side said on the residency line
        return int(now) - int(size) >= self.ram_floor

    def let_go(self) -> None:
        """Intention: every weight held for this answer let go."""
        for layer in self.layers:
            layer.held = None
        self.layers = []

    def end(self) -> None:
        """Intention (BUILD_LOG 2435): at the answer's end, each looked-at device's true own peak is read into the
        tally, before anything is let go."""
        # Intention (BUILD_LOG 2667; measured 2026-12-05 05:20Z and 06:21Z, granite-4.1-3b: a 705-token answer was
        # written down as 1,275 MB of own work, and after it every longer answer kept half the card free again -
        # 91 of 280 weights held, 28 s a token): THE ANSWER'S OWN WORK IS WHAT WAS LIVE, NOT WHAT WAS RESERVED.
        # Reserved room is what torch keeps, used or not. Right after a load it already holds room the weights
        # then fill, so the work read as nothing; and when weights cannot be held, each is put on the card and let
        # go again for every token, torch keeps those blocks, and the "work" swells - which keeps more room free,
        # so fewer weights are held, so it swells again. Live bytes at their peak, less what was live before the
        # first weight and less the weights this answer held, is what the work itself took.
        for key, start in self.live_start.items():
            most = self.live(key, peak=True) if self.live is not None else None
            if most is not None:
                held = int((self.tally.rooms.get(key) or {}).get("held", 0))
                self.live_took[key] = max(0, int(most) - int(start) - held)
        for key, took in self.prompt_took.items():
            # Intention (BUILD_LOG 2854): weights held after the prompt are not in its peak; the prompt's own measure,
            # taken before they were held, is kept when it is the larger.
            self.live_took[key] = max(int(self.live_took.get(key, 0)), int(took))
        if self.peak is None:
            return
        for key in list(self.tally.rooms):
            self.tally.peak(key, self.peak(key))


class Carried:
    """Intention (BUILD_LOG 2635): THE WEIGHTS ONE MODEL KEEPS HELD FROM ONE ANSWER TO THE NEXT.

    Measured 2026-12-04 (state/house/residency): a one-token yes/no chance read the whole model off the book
    (qwen3-1.7b: 392 weights, 5,376 MB, 42-46 s), held nearly all of it, used none of it again, and let it all go
    as the answer ended - so the next chance, seconds later, read it all again. A panel of judges is dozens of
    such chances in a row. Now what an answer held is kept for the model's next answer. It is let go when the next
    answer needs the room (the same floor as before: half the room, or the answer's own need), when another model
    is asked, when the model is put down, or when it has sat unused for longer than reading it again would take.
    """

    def __init__(self, clock=None, kept=None) -> None:
        """Intention: nothing carried yet; the clock is given so a test can say the time. BUILD_LOG 2653: `kept` is
        the file what was seen is kept in, so a house started again does not begin from nothing."""
        import time
        self.clock = clock or time.monotonic
        self.kept = kept
        self.layers: list = []
        self.cost, self.since = 0.0, None
        # Intention (BUILD_LOG 2639): {prompt tokens: the most bytes an answer's own work took on its device}.
        self.seen: dict = self._read_seen()

    def _read_seen(self) -> dict:
        """Intention (BUILD_LOG 2653): what earlier houses saw this model's answers take, read once; nothing kept
        or unreadable is a fresh start."""
        if self.kept is None:
            return {}
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            # Intention (BUILD_LOG 2659): a nought written before is dropped as it is read - it was never a measure.
            return {int(tokens): int(work) for tokens, work in dict(read_kept(self.kept, {})).items() if int(work) > 0}
        except (UnreadableKept, ValueError, TypeError):  # fault: ok - an unread record is learned again
            return {}

    def _keep_seen(self) -> None:
        """Intention (BUILD_LOG 2653): what was seen written down; a write that fails is learned again next time."""
        if self.kept is None:
            return
        from warp2.record.kept_file import write_kept
        try:
            write_kept(self.kept, {str(tokens): work for tokens, work in sorted(self.seen.items())})
        except OSError:  # fault: ok - what was seen stays in this house; the file is written at the next answer
            pass

    def stretches(self, tokens: int) -> bool:
        """Intention (BUILD_LOG 2653): whether a prompt of `tokens` is longer than any seen, so its expectation is
        stretched from shorter ones."""
        return bool(self.seen) and int(tokens) > max(self.seen)

    def expected(self, tokens: int):
        """Intention (BUILD_LOG 2639; measured 2026-12-04 16:58: a 21-token yes/no question's own work took 2-38 MB
        while half the card - 1.7 to 3.2 GB - was kept free for it, so a third of the model was read again for
        every answer): the bytes an answer to a prompt of `tokens` is expected to need - the most any answer took
        whose prompt was no longer than the shortest seen prompt at least this long. None when nothing has been
        seen: then half the room is kept, as before.

        Intention (BUILD_LOG 2653; measured 2026-12-04 23:32Z, granite-4.1-3b: a 19-token prompt came after only
        17-token ones had been seen, half the room was kept - 3,176 MB for work that took 6.5 MB - 31 of 280
        weights were held and the answer took 30.8 s a token; a written answer then held the runner 55 minutes):
        A PROMPT LONGER THAN ANY SEEN IS EXPECTED BY PROPORTION. An answer's work grows with the length it reads,
        so the longest prompt seen gives bytes a token, and that many for each token of this one - never under
        the most any answer took. The hold is told it is a stretch (`stretches`), so it keeps no more than half."""
        if not self.seen:
            return None
        tokens = int(tokens)
        longer = [seen for seen in self.seen if seen >= tokens]
        if not longer:
            longest = max(self.seen)
            by_length = -(-int(self.seen[longest]) * tokens // longest) if longest > 0 else 0
            return max(by_length, max(self.seen.values()))
        upto = min(longer)
        above = max(work for seen, work in self.seen.items() if seen <= upto)
        shorter = [seen for seen in self.seen if seen < tokens]
        if upto == tokens or not shorter:
            return above
        # Intention (BUILD_LOG 2659; measured 2026-12-05 04:07Z, granite-4.1-3b: a 21-token yes/no question, with 19
        # and 20 tokens seen at 84 and 28 MB and one 610-token prompt at 306 MB, was expected at the 610-token work;
        # 612 MB was kept free, 17 held weights were let go to make it and read again): BETWEEN TWO SEEN LENGTHS THE
        # WORK IS BY PROPORTION - from the most any prompt up to the shorter one took, to the most up to the longer,
        # by how far between them this prompt is. Never under what a shorter prompt took.
        under = max(shorter)
        below = max(work for seen, work in self.seen.items() if seen <= under)
        return below + -(-(above - below) * (tokens - under) // (upto - under))

    def learn(self, tokens: int, tally, live=None) -> None:
        """Intention (BUILD_LOG 2639): what this answer's own work took beyond the weights it held, kept by its
        prompt's length - this process's own true peak when it was read, else the fall in the device's room.
        BUILD_LOG 2667: with `live` ({device: bytes the work took, by what was live on the card}) that is the
        measure, and the reserved-room reading is not used."""
        # Intention (BUILD_LOG 2659; found 2026-12-05 in state/house/seen_work: "1824": 0, "3065": 0 and others):
        # NOTHING MEASURED IS NOT A MEASURE OF NOUGHT. An answer made wholly from carried weights never looks at a
        # device's room, so its tally has no room in it - and that was written down as "this length takes 0 bytes",
        # which leaves only the answer's stated need kept free the next time. Such an answer teaches nothing, and
        # a work of nought is never kept: every answer's work takes some room.
        if int(tokens) <= 0 or not tally.rooms:
            return
        work = max(int(took) for took in live.values()) if live else 0
        for room in ([] if live else tally.rooms.values()):
            if room.get("own_start") is not None:
                took = int(room["own_peak"]) - int(room["own_start"]) - int(room["held"])
            else:
                took = int(room["start"]) - int(room["lowest"]) - int(room["held"])
            work = max(work, took)
        was = self.seen.get(int(tokens))
        if max(int(was or 0), work) <= 0:
            return
        self.seen[int(tokens)] = max(int(was or 0), work)
        if was != self.seen[int(tokens)]:
            self._keep_seen()

    def bytes(self) -> int:
        """Intention: the bytes of the weights carried now."""
        return sum(layer.held.numel() * layer.held.element_size() for layer in self.layers
                   if getattr(layer, "held", None) is not None)

    def offer(self, hold) -> int:
        """Intention: as an answer begins, the carried weights are handed to it when that still leaves the device its
        floor - half of the room there would be without them, or the answer's own need if that is more. Else they
        are let go first, as every answer used to begin. The bytes brought in."""
        mine = self.bytes()
        if not mine:
            self.let_go()
            return 0
        device = next(layer.held.device for layer in self.layers if getattr(layer, "held", None) is not None)
        now = hold.room(device)
        if now is None:
            layers = list(self.layers)
            self.let_go()
            give_back_card(layers)
            return 0
        # Intention: only as much is let go as the floor needs - the weights read last go first - so an answer that
        # held right up to its floor still hands nearly all of it on.
        dropped = []
        while self.layers and now < hold.floor_of(now + mine):
            layer = self.layers.pop()
            size = layer.held.numel() * layer.held.element_size()
            layer.held = None
            dropped.append(layer)
            now, mine = now + size, mine - size
        if dropped:
            give_back_card(dropped)
        if not self.layers:
            self.let_go()
            return 0
        hold.layers = list(self.layers)
        hold.already[str(torch.device(device))] = mine
        return mine

    def take(self, layers: list, seconds: float, read_bytes: int) -> None:
        """Intention: as an answer ends, what it held is kept. What reading it again would cost is worked out from
        this answer's own pace - its seconds for the bytes it read - so no time is set."""
        self.layers = [layer for layer in layers if getattr(layer, "held", None) is not None]
        if read_bytes > 0 and seconds > 0:
            self.cost = float(seconds) * self.bytes() / float(read_bytes)
        self.since = self.clock()

    def worth_keeping(self) -> bool:
        """Intention: held weights are worth their room while they have sat unused for no longer than reading them
        again would take."""
        return bool(self.layers) and self.since is not None and self.clock() - self.since <= self.cost

    def let_go(self) -> int:
        """Intention: every carried weight let go; the bytes that were held."""
        was = self.bytes()
        for layer in self.layers:
            layer.held = None
        self.layers, self.cost, self.since = [], 0.0, None
        return was


class OneHeld(AnswerHold):
    """Intention (BUILD_LOG 2271): one weight held at a time - the last one read; a new read lets the others go."""

    def keeps(self, device, size: int) -> bool:
        """Intention: always keep the new weight, after letting go of the one held before."""
        self.let_go()
        return True

    def spares(self, size: int) -> bool:
        """Intention (BUILD_LOG 2686): the one held weight is all that is kept; no RAM copies."""
        return False


class ShapesOnly(AnswerHold):
    """Intention (BUILD_LOG 2273): a weight asked only for its shape, device and kind - nothing read, nothing held."""

    shape_only = True

    def keeps(self, device, size: int) -> bool:
        """Intention: never hold; the weight answered here is an unfilled stand-in."""
        return False

    def spares(self, size: int) -> bool:
        """Intention (BUILD_LOG 2686): nothing is read, so nothing is kept in RAM."""
        return False


@contextmanager
def shapes_only(model):
    """Intention (BUILD_LOG 2273): during the `with`, each BookLinear's weight is an unfilled tensor of its shape,
    device and kind - for work that asks only those (peft putting a plain LoRA on); the book is not read."""
    with held_by(model, ShapesOnly()) as hold:
        yield hold


@contextmanager
def held_one_at_a_time(model):
    """Intention (BUILD_LOG 2271): during the `with`, the last weight read stays held until the next layer reads its
    own - so work that walks the layers one by one (putting an adapter on) reads each weight once, and holds one."""
    with held_by(model, OneHeld()) as hold:
        yield hold


@contextmanager
def held_for_an_answer(model, room=room_on, keep: int = 0, own=own_on, peak=peak_on, carried=None, tokens: int = 0):
    """Intention: during the `with`, each BookLinear in `model` keeps the weight it read while there is room; all
    let go at the end, whatever happened. BUILD_LOG 2349: at least `keep` bytes stay free on each device.
    BUILD_LOG 2431: `own` reads what this process holds there, for the own/others split. BUILD_LOG 2435: `peak`
    reads the device's true own peak."""
    hold = AnswerHold(room, keep, own, peak)
    # Intention (BUILD_LOG 2639): `tokens` is the prompt's length - with a model's own Carried, the room kept free is
    # what answers to prompts that long were seen to take.
    hold.tokens = int(tokens or 0)
    if carried is not None and hold.tokens:
        hold.expected = carried.expected(hold.tokens)
        hold.stretched = carried.stretches(hold.tokens)   # BUILD_LOG 2653
    with held_by(model, hold, carried) as hold:
        yield hold


@contextmanager
def held_by(model, hold, carried=None):
    """Intention: each BookLinear in `model` answers to `hold` during the `with`; all let go at the end, whatever
    happened. BUILD_LOG 2635: with `carried` (a model's own Carried), what the last answer held is brought in when
    the room allows, and what this answer holds is kept for the next instead of let go."""
    import time
    layers = [m for m in model.modules() if isinstance(m, BookLinear)] if model is not None else []
    began = time.monotonic()
    # Intention (BUILD_LOG 2657; measured 2026-12-05 03:53Z, qwen3-1.7b's first answer after its load: 2,688 MB of
    # weights were held, the card's room fell only 2,418 MB, and the answer's own work was said to be 0 MB for a
    # prompt of 1,017 tokens and 629 made): BEFORE THE ROOM IS READ, WHAT TORCH ONLY KEEPS FOR ITSELF GOES BACK TO
    # THE CARD. Loading leaves torch holding room it is not using; the weights then went into that room, so the
    # card looked no fuller and the work looked like nothing - and what is seen is what the next answer's room is
    # kept by (Carried.learn). Read after this, the start is the true start.
    give_back_card(layers)
    hold.brought = carried.offer(hold) if carried is not None else 0
    for layer in layers:
        layer.hold = hold
        if not hold.brought:
            layer.held = None
    try:
        yield hold
    finally:
        hold.end()   # BUILD_LOG 2435: the true peak read while the answer's work is still held
        if carried is not None:
            carried.take(hold.layers, time.monotonic() - began, hold.tally.read_bytes)
            carried.learn(getattr(hold, "tokens", 0), hold.tally, getattr(hold, "live_took", None))
            hold.layers = []
        else:
            hold.let_go()
        for layer in layers:
            layer.hold = None
            layer.spare = None   # BUILD_LOG 2686: RAM copies last one answer
        give_back_card(layers)   # BUILD_LOG 2477: the next answer sees the room this one used


def give_back_card(layers) -> bool:
    """Intention (BUILD_LOG 2477): after an answer lets its weights go, the card memory torch still keeps for them
    is given back to the card, so the next answer's room is read true; True when a card's cache was emptied.
    Layers not on a card change nothing."""
    if not any(getattr(getattr(layer, "_location", None), "device", None) is not None
               and layer._location.device.type == "cuda" for layer in layers):
        return False
    try:
        torch.cuda.empty_cache()
    except Exception:  # fault: ok - a cache that cannot be emptied leaves the room as it was, as before 2477
        return False
    return True


class _LinearFromBook(torch.autograd.Function):
    """Intention: backward retains a book reference, not every expanded base weight in the model."""

    @staticmethod
    def forward(ctx, inputs, layer):
        """Intention: the exact ordinary linear operation, with only this layer's weight reconstructed."""
        ctx.layer = layer
        ctx.device_type = inputs.device.type
        ctx.autocast_enabled = torch.is_autocast_enabled(ctx.device_type)
        ctx.autocast_dtype = torch.get_autocast_dtype(ctx.device_type)
        return torch.nn.functional.linear(inputs, layer.weight)

    @staticmethod
    def backward(ctx, gradient):
        """Intention: propagate the same input gradient through a frozen base without retaining its dense weight."""
        with torch.autocast(ctx.device_type, enabled=ctx.autocast_enabled, dtype=ctx.autocast_dtype):
            return torch.matmul(gradient, ctx.layer.weight), None


class BookLinear(torch.nn.Linear):
    """Intention: keep the tensor's book reference and reconstruct only the current arithmetic operand."""

    def __init__(self, door, kept: dict, ordinary, kind, device) -> None:
        """Intention: the same linear contract and bias, with a zero-sized device marker instead of base weights."""
        torch.nn.Module.__init__(self)
        self.door, self.reference = door, kept
        self.in_features, self.out_features = ordinary.in_features, ordinary.out_features
        self.bias = ordinary.bias
        self.register_buffer('_location', torch.empty(0, dtype=kind, device=device), persistent=False)
        self.hold = self.held = None   # BUILD_LOG 1951h: set only inside held_for_an_answer
        self.spare = None   # BUILD_LOG 2686: the read form kept in RAM for one answer when the card has no room

    @property
    def weight(self):
        """Intention: exact values from the stored form, on this layer's current device; never cached whole - except
        held for the rest of one answer while the device has room (BUILD_LOG 1951h)."""
        held = getattr(self, "held", None)
        hold = getattr(self, "hold", None)
        if held is not None:
            if hold is not None:
                hold.tally.reuse()   # BUILD_LOG 2424
            return held
        if hold is not None:
            hold.asks(self)   # BUILD_LOG 2854: a layer asked again means the prompt has been read
        if getattr(hold, "shape_only", False):   # BUILD_LOG 2273: shape, device and kind only - the book is not read
            return torch.empty((self.out_features, self.in_features), dtype=self._location.dtype,
                               device=self._location.device)
        spare = getattr(self, "spare", None)
        if spare is not None and hold is not None:
            # Intention (BUILD_LOG 2686): the card still has no room to hold it, so it goes there from RAM again.
            weight = spare.to(device=self._location.device)
            size = weight.numel() * weight.element_size()
            if hold.keeps(weight.device, size):
                hold.tally.ram_copy(-spare.numel() * spare.element_size())   # BUILD_LOG 2699: its RAM copy let go
                self.held, self.spare = weight, None
                hold.layers.append(self)
                hold.tally.held_bytes += size
                hold.tally.held += 1
            hold.tally.spare(size)
            return weight
        read = self.door.tensor(self.reference)
        weight = read.to(device=self._location.device, dtype=self._location.dtype)
        if hold is not None:
            size = weight.numel() * weight.element_size()
            kept = hold.keeps(weight.device, size)
            if kept:
                self.held = weight
                hold.layers.append(self)
            elif weight.device.type != "cpu" and hold.spares(size):
                # Intention (BUILD_LOG 2686): on a card with no room, the read form waits in RAM for the next token.
                self.spare = read.to(device="cpu", dtype=self._location.dtype)
                hold.tally.ram_copy(self.spare.numel() * self.spare.element_size())   # BUILD_LOG 2699
            hold.tally.read(size, kept)   # BUILD_LOG 2424: counted, held or not
        return weight

    def forward(self, inputs):
        """Intention: inference and adapter training use the stored base without holding expanded weights for backward."""
        result = _LinearFromBook.apply(inputs, self)
        return result if self.bias is None else result + self.bias

    def _save_to_state_dict(self, destination, prefix, keep_vars):
        """Intention: explicit model checkpoints still contain every original weight with its ordinary name."""
        super()._save_to_state_dict(destination, prefix, keep_vars)
        destination[prefix + 'weight'] = self.weight
