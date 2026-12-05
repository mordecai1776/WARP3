# WARP3/warp2/house/house.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/house.py
#  Used by   : warp2/house/server.py (the house's one process answers through it).
#  Uses      : warp2/house/{shelf,keeper,text_runner,image_runner,
#              reader_runner}.py, warp2/house/held_small/door.py;
#              projects/behemoth_eye/eye/held_small/small_math/linear.py (its
#              tally, read only when something has already loaded it).
#  Description:
#    THE HOUSE ITSELF, without the network: a model asked for by name is
#    loaded if it is not held (room made first, the oldest put down), a
#    language model whose tag adapter was written again since is loaded
#    again, and then it answers (text), draws (a picture saved under
#    state/house/pictures/<model>/) or reads a picture (BUILD_LOG 1485). What is held, what is on the shelf, and
#    putting models down are said the way Ollama says them. A language model
#    also gives its chance of "yes" to a yes/no question (BUILD_LOG 1706).
#    Before each answer, chance, picture or reading, the room is looked at
#    again and the other models put down until the asked one's need fits
#    (BUILD_LOG 2136; warp2/house/keeper.py ready).
#    `last` says whether the last ask's model had to be loaded and how long
#    that took (BUILD_LOG 2268), for the house's residency line, and where a
#    load's seconds went (BUILD_LOG 2269: need, room, card room, the model's
#    own stages).
#  User intention (Andrew, 2026-11-09 19:05): "a system that holds models like
#    ollama and comfy could inside the warp". (BUILD_LOG 1484.)
# ============================================================================
"""Models held by name: loaded when asked, answering and drawing, put down when room is needed."""
from __future__ import annotations

import time
from pathlib import Path

# Intention (BUILD_LOG 1705): how many new tokens a language model may write when neither the asker nor its roster
# entry says - the same 1024 a model run in its own process is given (warp2/models/roster.py:_isolated). It was 1, so a
# house model with no "max_tokens" in models.json (granite-4.1-3b, qwen2.5-coder-1.5b-instruct) wrote one token for
# every answer and no judge could read it.
ANSWER_TOKENS = 1024


class House:
    """The shelf, what is held, and the work asked of them."""

    def __init__(self, root, state, shelf=None, keeper=None) -> None:
        """Intention: the roster's house models and the keeper of what is loaded."""
        from warp2.house.keeper import Keeper
        from warp2.house.shelf import Shelf
        self.root, self.state = Path(root), Path(state)
        self.shelf = shelf or Shelf(root, state)
        # Intention (BUILD_LOG 2248): the house's own keeper reads the card's free bytes, so a model it loads is put
        # whole on the card when putting the others down lets it.
        from warp2.room.split_load import card_free
        self.keeper = keeper or Keeper(card=card_free)
        # Intention (BUILD_LOG 2268): how the last ask's time went - whether its model had to be loaded, and how
        # long that load took - so the house's own line can split a slow answer into loading and working.
        self.last = {}

    def runner(self, name: str):
        """Intention: the named model, loaded to fit if it is not held; KeyError when it is not on the shelf."""
        entry = self.shelf.find(name)
        if not entry:
            raise KeyError(f"{name} is not in the house (models.json, \"how\": \"house\")")
        began = time.monotonic()
        # Intention (BUILD_LOG 2635): another model is asked - the weights the others carried between their answers
        # are let go first, so this one has the card's room.
        for other, row in list((getattr(self.keeper, "held", None) or {}).items()):
            if other != name:
                let_go = getattr(row.get("thing"), "let_go_held", None)
                if callable(let_go):
                    let_go()
        held = self.keeper.get(name)
        if held is not None and getattr(held, "stale", lambda: False)():
            self.keeper.put_down(name)
            held = None
        if held is not None:
            # Intention (BUILD_LOG 2136): the room looked at again as the work begins - the waiting look cannot
            # come while the house answers. A keeper with no such look (a test's own) is left as it is.
            ready = getattr(self.keeper, "ready", None)
            if callable(ready):
                ready(name)
            self.last = {"loaded": False, "load_seconds": round(time.monotonic() - began, 1)}
            return held
        # Intention (Andrew 2026-11-12 09:09, BUILD_LOG 1562 and BUILD_LOG 1563): every model the house loads is handed the home of
        # the small forms, and loads from there.
        from warp2.house.held_small.door import small_home
        home = small_home(self.state)
        if entry["kind"] == "image":
            from warp2.house.image_runner import ImageRunner
            made = ImageRunner(entry["path"], small_home=home)
        elif entry["kind"] == "reader":
            from warp2.house.reader_runner import ReaderRunner
            made = ReaderRunner(entry["path"], small_home=home)
        else:
            from warp2.house.text_runner import TextRunner
            made = TextRunner(entry["path"], entry["adapter"], small_home=home)
        asked = time.monotonic()
        need = made.need()
        need_seconds = round(time.monotonic() - asked, 1)
        loaded = self.keeper.load(name, need, made.load)
        self.last = {"loaded": True, "load_seconds": round(time.monotonic() - began, 1),
                     "load_parts": self.parts_of(need_seconds, made)}
        return loaded

    def parts_of(self, need_seconds: float, made) -> dict:
        """Intention (BUILD_LOG 2269): where one load's seconds went - measuring its need, making room (memory, card,
        and who was put down), and the model's own stages - so a slow load is cut where it is slow, not guessed at."""
        parts = {"need_seconds": need_seconds}
        kept = getattr(self.keeper, "parts", None)
        if isinstance(kept, dict):
            parts.update(kept)
        own = getattr(made, "parts", None)
        if isinstance(own, dict):
            parts.update(own)
        return parts

    def chat(self, name: str, prompt: str, tokens: int = 0, wait: float = 0.0) -> dict:
        """Intention: a language model's answer, and where it ran.

        Intention (BUILD_LOG 2178): `wait` is how long the asker waits (0: no clock); the answer is worked on no
        longer than that, timed from when this ask began (loading included), and `cut` says it was stopped there.
        """
        began = time.monotonic()
        entry = self.shelf.find(name)
        runner = self.runner(name)
        tokens = int(tokens or entry.get("max_tokens") or 0) or ANSWER_TOKENS
        if float(wait or 0.0) > 0:
            left = float(wait) - (time.monotonic() - began)
            if left <= 0:
                return {"model": name, "content": "", "where": runner.where, "cut": True}
            try:
                said = runner.answer(prompt, tokens, wait=left)
            finally:
                # Intention: measured inputs belong on the failed request's line too; errors still propagate.
                self.counted_from(runner)
            cut = bool(getattr(runner, "cut", False))
            # Intention (BUILD_LOG 2342): an answer cut while the machine had no room for new work says so - the
            # asker then knows the house was short, not the model slow
            keeper = getattr(self, "keeper", None)
            return {"model": name, "content": said, "where": runner.where, "cut": cut,
                    "short_of_room": bool(cut and keeper is not None and keeper.short_of_room())}
        try:
            said = runner.answer(prompt, tokens)
        finally:
            # Intention: the same measurements survive an untimed generation failure.
            self.counted_from(runner)
        return {"model": name, "content": said, "where": runner.where}

    def counted_from(self, runner) -> None:
        """Intention (BUILD_LOG 2327): the answer's token counts, when its runner kept them, ride on `last` to the
        house's residency line. A runner that keeps none (a test's own, a picture model) adds nothing."""
        counted = getattr(runner, "counted", None)
        if isinstance(counted, dict) and counted:
            self.last = dict(self.last, answer=dict(counted))

    def chance(self, name: str, prompt: str) -> dict:
        """Intention (BUILD_LOG 1706): a language model's chance of "yes" to a yes/no question, from its token
        chances; None for a model that cannot read one."""
        runner = self.runner(name)
        reader = getattr(runner, "chance", None)
        found = reader(prompt) if reader is not None else None
        # Intention (BUILD_LOG 2352): the chance's token counts ride to the residency line, as an answer's do. Only when
        # the runner read one, so a count left from an earlier answer is not put on a chance that never ran.
        if reader is not None:
            self.counted_from(runner)
        # Intention: what the chance was read from (the likeliest few next tokens), so a None can be seen for what it is.
        looked = [o.get("token") for o in (getattr(runner, "looked", None) or [])[:8]]
        return {"model": name, "chance": found, "where": runner.where, "looked": looked}

    def draw(self, name: str, prompt: str, seed: int = 0, steps: int = 0, width: int = 0, height: int = 0) -> dict:
        """Intention: a picture model's picture for the prompt, saved under state/house/pictures/<model>/."""
        from warp2.house.shelf import safe
        runner = self.runner(name)
        out = self.state / "house" / "pictures" / safe(name) / f"{time.strftime('%Y%m%d_%H%M%S')}_{int(seed)}.png"
        return {"model": name, **runner.draw(prompt, out, seed, steps, width, height)}

    def read(self, name: str, image: str, subject: str, reference: str = "") -> dict:
        """Intention (BUILD_LOG 1485): a picture reader's chance that the picture shows the subject."""
        return {"model": name, **self.runner(name).read(image, subject, reference)}

    def ps(self) -> dict:
        """Intention: what is held, as Ollama's /api/ps says it. With it (BUILD_LOG 1600c), for each model how many of
        its layers are run from the distinct rows the book keeps them as (`run_small`), and this process's count of
        the small working (`small_math`: rows asked for, rows worked) - the numbers that say what using the
        dehydrated form came to, read without loading anything."""
        import sys
        worked = sys.modules.get("projects.behemoth_eye.eye.held_small.small_math.linear")
        return {"models": [{"name": r["name"], "size": r["bytes"], "idle_seconds": r["idle_seconds"],
                            "run_small": dict(getattr(self.keeper.held[r["name"]]["thing"], "small_use", None) or {})}
                           for r in self.keeper.listing()],
                "small_math": worked.TALLY.said() if worked is not None else {}}

    def tags(self) -> dict:
        """Intention: what is on the shelf, as Ollama's /api/tags says it."""
        return {"models": [{"name": n, "kind": self.shelf.kind(self.shelf.find(n)["path"])} for n in self.shelf.names()]}

    def give_back(self) -> list:
        """Intention (BUILD_LOG 1487): what the keeper put down because the machine had no room left."""
        return self.keeper.give_back()

    def rest(self) -> int:
        """Intention (BUILD_LOG 2635): between asks, each held model lets go of carried weights that have sat unused
        longer than reading them again would take; the bytes let go."""
        freed = 0
        for row in list((getattr(self.keeper, "held", None) or {}).values()):
            rest = getattr(row.get("thing"), "rest", None)
            if callable(rest):
                freed += int(rest() or 0)
        return freed

    def put_down(self, name: str = "") -> dict:
        """Intention: one model put down, or every one when no name is given."""
        names = [name] if name else [r["name"] for r in self.keeper.listing()]
        return {"put_down": [self.keeper.put_down(n) for n in names if n in self.keeper.held]}
