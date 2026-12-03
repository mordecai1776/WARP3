# WARP3/warp2/house/keeper.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/keeper.py
#  Used by   : warp2/house/house.py.
#  Uses      : warp2/room/budget.py (the room a new model may take); psutil
#              (what loading a model cost this process).
#  Description:
#    WHAT THE HOUSE HOLDS, AND WHAT GOES WHEN ROOM IS NEEDED. Each loaded
#    model is kept with what loading it cost this process (measured: the
#    working set before and after) and when it was last used. Before a model
#    is loaded, the ones used longest ago are put down until its measured
#    size fits the room a new piece of work may take now - the way Ollama
#    keeps models, but by the WARP's own room, not a set count or a timer.
#    AND GIVEN BACK WHEN THE ROOM GOES. Kept "while there is room" is looked
#    at as the house waits, not only when a model is loaded: when the machine
#    has no room left for a new piece of work, the model used longest ago is
#    put down, one a look, until there is room again or nothing is held.
#    AND LOOKED AT AGAIN AS EACH ANSWER BEGINS (BUILD_LOG 2136). The house
#    answers one request at a time, so during a long answer the waiting look
#    never comes. Before each answer the model asked keeps its own need, and
#    the others, used longest ago first, are put down until that need fits
#    the room now (seen 2026-11-20: a qwen3 answer read its book for 75 min
#    with granite and the coder model idle beside it, 1 GB free of 16).
#    BUT ONLY WHEN IT CAN HELP (BUILD_LOG 2246). When everything else held
#    together is smaller than what the room still lacks, putting it down
#    cannot make the need fit; nothing is put down, and the held models are
#    not reloaded for nothing. The machine's own lack of room is still met
#    by give_back, one a look. EACH SUCH PUT-DOWN IS SAID in house.log, with
#    whether the machine's free room was read at all (BUILD_LOG 2294), and
#    said before the model is put down (BUILD_LOG 2309).
#    AND A MODEL LOADED WHOLE ON THE CARD WHEN PUTTING OTHERS DOWN LETS IT
#    (BUILD_LOG 2248). The room above is the machine's memory; the card is a
#    room of its own. When a model about to be loaded does not fit the card's
#    free memory now, the others, used longest ago first, are put down until
#    it does or nothing else is held - so it is not split between the card and
#    memory. Seen 2026-11-25 19:23-20:38: granite loaded beside the held qwen3
#    was split, and every granite ask failed at once ("Expected all tensors to
#    be on the same device, cuda:0 and cpu"). Only at a load: a model already
#    held keeps its place, and the models beside it stay (BUILD_LOG 2246).
#    AND A LOAD WAITS WHILE ROOM IS COMING (BUILD_LOG 2342). When a model's
#    need still does not fit after the others were put down, the load looks
#    at the room again, a look at a time, for as long as each look finds
#    more room than the last (the WARP's parts let go of what they hold when
#    memory is short); the moment a look finds no more, it loads as before.
#    Seen 2026-11-27: granite loaded with 190 MB of room, partly off the
#    card, and one answer ran over half an hour.
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama ...
#    inside the warp" - chosen: kept while there is room. (BUILD_LOG 1484.)
#    2026-11-09 18:37: "if it doesn't have enough, it needs to adjust."
#    (BUILD_LOG 1487: measured 22:33 - the house held 5.9 GB with 1.4 GB
#    free on the machine, and a test beside it ran past its ten minutes.)
# ============================================================================
"""The models the house holds, what each cost, and the oldest put down when room is needed."""
from __future__ import annotations

import gc
import time


# Intention (BUILD_LOG 2342): how far apart two looks at the room are while a load waits for room that is coming.
LOOK_SECONDS = 1.0  # fault: ok a look's spacing; how long the wait lasts is by whether room is still coming, not by this


def own_bytes() -> int:
    """Intention: this process's working set now; nought when it cannot be read."""
    try:
        import psutil
        return int(psutil.Process().memory_info().rss)
    except Exception:  # fault: ok - an unread size measures nothing, and nothing is put down by it
        return 0


class Keeper:
    """Loaded models by name: the thing itself, its measured cost, its last use."""

    def __init__(self, budget=None, own=None, clock=time.monotonic, card=None, say=None, pause=time.sleep) -> None:
        """Intention: the room to fit in, how this process's size is read, the clock for last use, how the
        card's free bytes are read (BUILD_LOG 2248; None: no card is looked at - a test's own keeper), and where a
        put-down for no room is said (BUILD_LOG 2294; the house's own log, house.log, by default)."""
        self.say = say or (lambda line: print(line, flush=True))
        from warp2.room.budget import Budget
        self.budget = budget or Budget()
        self.own = own or own_bytes
        self.clock = clock
        self.card = card
        # Intention (BUILD_LOG 2342): how a look's spacing is waited (a test gives its own).
        self.pause = pause
        self.held: dict = {}
        # Intention (BUILD_LOG 2269): how the last load's time went (see load).
        self.parts: dict = {}

    def get(self, name: str):
        """Intention: a loaded model, its use marked now; None when it is not loaded."""
        row = self.held.get(name)
        if row is None:
            return None
        row["used"] = self.clock()
        return row["thing"]

    def load(self, name: str, need: int, make):
        """Intention: room made for `need` bytes, then the model made and kept with what it really cost. `parts`
        (BUILD_LOG 2269) says how long each went: making room in memory, on the card, and the making itself, with
        the names put down - so a slow load is split into waiting for room and loading."""
        began = self.clock()
        gone = self.make_room(need, keep=name)
        room_at = self.clock()
        gone += self.make_card_room(need, keep=name)
        card_at = self.clock()
        waited = self.wait_while_room_comes(name, need)
        make_at = self.clock()
        before = self.own()
        thing = make()
        self.parts = {"room_seconds": round(room_at - began, 1), "card_room_seconds": round(card_at - room_at, 1),
                      "make_seconds": round(self.clock() - make_at, 1), "put_down": list(gone),
                      "wait_for_room_seconds": round(waited, 1)}
        cost = max(0, self.own() - before)
        self.held[name] = {"thing": thing, "bytes": cost or int(need), "need": int(need), "used": self.clock()}
        return thing

    def short_of_room(self) -> bool:
        """Intention (BUILD_LOG 2342): whether the machine has no room for new work now."""
        return self.budget.reading(held=False)["new"] <= 0

    def wait_while_room_comes(self, name: str, need: int) -> float:
        """Intention (BUILD_LOG 2342): a need that does not fit yet waits a look at a time while each look finds
        more room than the last; when a look finds no more (or the need fits) the wait ends; the seconds waited.
        Nothing is refused: a model whose room never comes is loaded as before."""
        began, room = self.clock(), self.budget.reading(held=False)["new"]
        first = room
        while int(need) > room:
            self.pause(LOOK_SECONDS)
            now = self.budget.reading(held=False)["new"]
            if now <= room:
                break
            room = now
        if room > first:
            self.say(f"house waited {self.clock() - began:.0f} s for room before loading {name}: "
                     f"{first // 2 ** 20} MB grew to {room // 2 ** 20} MB (need {int(need) // 2 ** 20} MB)")
        return self.clock() - began

    def make_room(self, need: int, keep: str = "") -> list:
        """Intention: the models used longest ago put down until `need` fits the room; the names put down.
        BUILD_LOG 2246: only when putting the others down can close the gap - when even all of them together
        hold less than the room still lacks, putting them down cannot make `need` fit and only costs each a
        reload (seen 2026-11-25: granite's 6 GB need put the 0.03-0.34 GB coder down before each answer, and
        the coder's next ask waited ~50 s to load again instead of ~5 s)."""
        lack = int(need) - self.budget.reading(held=False)["new"]
        others = {n: row for n, row in self.held.items() if n != keep}
        if lack <= 0 or lack > sum(int(row.get("bytes") or 0) for row in others.values()):
            return []
        gone = []
        while int(need) > self.budget.reading(held=False)["new"]:
            left = sorted((row["used"], n) for n, row in self.held.items() if n != keep)
            if not left:
                break
            gone.append(self.put_down(left[0][1]))
        return gone

    def make_card_room(self, need: int, keep: str = "") -> list:
        """Intention (BUILD_LOG 2248): before a load, the other models, used longest ago first, put down until `need`
        fits the card's free bytes or nothing else is held - so the model is loaded whole on the card, not split
        between the card and memory; the names put down. No card (nought free, or no way to read it): nothing."""
        if self.card is None or not self.card() or int(need) <= self.card():
            return []
        gone = []
        while int(need) > self.card():
            left = sorted((row["used"], n) for n, row in self.held.items() if n != keep)
            if not left:
                break
            gone.append(self.put_down(left[0][1]))
        return gone

    def ready(self, name: str) -> list:
        """Intention (BUILD_LOG 2136): as an answer begins, the other models, used longest ago first, put down until
        the asked model's own need fits the room now - the same rule as a load, looked at again because the room
        may have gone since; the names put down. A model not held is left to its load."""
        row = self.held.get(name)
        if row is None:
            return []
        return self.make_room(int(row.get("need") or row["bytes"]), keep=name)

    def give_back(self) -> list:
        """Intention (BUILD_LOG 1487): with no room left on the machine for new work, the model used longest ago is
        put down - one a look, so the next look reads the room that gave back; the names put down."""
        if not self.held:
            return []
        look = self.budget.reading(held=False)
        if look["new"] > 0:
            return []
        name = min(self.held, key=lambda n: self.held[n]["used"])
        # Intention (BUILD_LOG 2294; Grok 808): THE PUT-DOWN IS SAID, WITH WHETHER THE ROOM WAS READ. An unread
        # free counts as nought room (warp2/room/budget.py), so a model can go for a room nobody saw; before, the
        # names were thrown away and nothing anywhere said so. Now each one is a line in house.log.
        # BUILD_LOG 2309 (Grok 810): the reading is said BEFORE the model is put down, so a put-down that fails or
        # ends the process part way still leaves the reading it was made on.
        how = (f"free {look['free'] // 2 ** 20} MB from {look.get('free_from')}, owed {look['owed'] // 2 ** 20} MB"
               if look.get("free_known", True) else "free NOT READ (counted as none)")
        self.say(f"house put down {name}: no room for new work ({how})")
        self.put_down(name)
        return [name]

    def put_down(self, name: str) -> str:
        """Intention: one model let go, its memory given back."""
        row = self.held.pop(name, None)
        if row is not None:
            close = getattr(row["thing"], "close", None)
            if callable(close):
                close()
            del row
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:  # fault: ok - with no torch or no card there is no card cache to empty
                pass
        return name

    def listing(self) -> list:
        """Intention: [{name, bytes, idle_seconds}] of what is held, longest unused first."""
        now = self.clock()
        return [{"name": n, "bytes": r["bytes"], "idle_seconds": round(now - r["used"], 1)}
                for n, r in sorted(self.held.items(), key=lambda kv: kv[1]["used"])]
