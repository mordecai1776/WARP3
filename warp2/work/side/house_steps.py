# WARP2/warp2/work/side/house_steps.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/house_steps.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/house/{client,shelf,tag_lora}.py, warp2/work/side/step.py,
#              warp2/work/side/asked.py (_requests: where a person's asks wait),
#              warp2/models/free_card.py (_put_down_the_eye),
#              warp2/record/kept_file.py.
#  Description:
#    THE HOUSE'S TWO TURNS.
#      TagLoraStep - one house language model (the one taught longest ago)
#        taught the new lessons in the Eye's tags, in a fenced child; the house
#        and the runner's Eye put their models down first, so the lesson has
#        the room.
#      HouseDrawStep - a picture a person asked for is also drawn once by the
#        house's picture model (SD 1.5), and shown in the thread beside the
#        Eye's own work. The Eye's painter keeps the asked picture; this is a
#        second look, not a replacement.
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama and
#    comfy could inside the warp ... add back in loras and training those new
#    models ... keep the bulk on the eye still." (BUILD_LOG 1484.)
# ============================================================================
"""The house's turns: a little tag learning for one model, and a drawing for a person's ask."""
from __future__ import annotations

import hashlib
from pathlib import Path

from warp2.work.side.step import Step


class TagLoraChild:
    """The tag lesson as a callable that crosses into a child process."""

    def __init__(self, root, state) -> None:
        """Intention: only paths, so it can be sent to a spawned child."""
        self.root, self.state = str(root), str(state)

    def __call__(self) -> dict:
        """Intention: the house language model taught longest ago, taught its new tag lessons."""
        from warp2.house.shelf import Shelf
        from warp2.house.tag_lora import TagLora
        shelf = Shelf(self.root, self.state)
        names = shelf.names("text")
        if not names:
            return {"did": "nothing", "why": "no language model in the house (models.json, \"how\": \"house\")"}

        def last_taught(name):
            """Intention: when this model's adapter was last kept; never is first."""
            marker = shelf.adapter(name) / "taught.json"
            return marker.stat().st_mtime if marker.is_file() else 0.0
        name = min(names, key=lambda n: (last_taught(n), n))
        return TagLora(self.root, self.state, shelf.find(name)).teach()


class TagLoraStep(Step):
    """A little learning in the Eye's tags for one house model."""

    verb = "teach_house_tags"
    target = "house:tags"
    produced = ("state:house",)
    learning = True

    def child(self):
        """Intention: the lesson runs in a child of its own, fenced to its room."""
        return TagLoraChild(self.shared.root, self.shared.state)

    def before_child(self) -> None:
        """Intention: the house's models and the runner's Eye put down, so the lesson has the room."""
        from warp2.house.client import HouseClient
        from warp2.models.free_card import _put_down_the_eye
        HouseClient(self.shared.root, self.shared.state).put_down()
        _put_down_the_eye(save=True)

    def body(self) -> dict:
        """Intention: the same lesson, here, when the runner runs the step itself."""
        return TagLoraChild(self.shared.root, self.shared.state)()

    def progress(self, value) -> float | None:
        """Intention: how much the held-back lessons' loss fell, as a share of where it was."""
        value = value or {}
        if not value.get("kept") or not value.get("before"):
            return None
        return max(0.0, (float(value["before"]) - float(value["after"])) / float(value["before"]))


class HouseDrawStep(Step):
    """The house's own drawing of a picture a person asked for, once per ask."""

    verb = "house_draw"
    target = "asked:images"
    produced = ("state:house",)

    def _waiting(self) -> list:
        """Intention: [(id, subject)] of the asks waiting that the house has not drawn yet."""
        from warp2.work.side.asked import _requests
        folder = _requests(self.shared)
        drawn = self._drawn()
        out = []
        for path, asked in (folder.waiting("request") if folder else []):
            ident = str(asked.get("id") or Path(path).stem)
            if ident not in drawn and str(asked.get("media") or "image") == "image":
                out.append((ident, str(asked.get("subject") or "")))
        return out

    def _drawn(self) -> list:
        """Intention: the asks the house has drawn."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            return list(read_kept(Path(self.shared.state) / "house" / "drawn.json", []))
        except UnreadableKept:  # fault: ok - a torn record draws an ask again; nothing is lost
            return []

    def urgent(self) -> bool:
        """Intention: a person is waiting while an ask has no drawing from the house yet and the house can draw."""
        from warp2.house.shelf import Shelf
        return bool(Shelf(self.shared.root, self.shared.state).names("image")) and bool(self._waiting())

    def body(self) -> dict:
        """Intention: the oldest undrawn ask drawn by the house's picture model and shown in the thread."""
        from warp2.ask.media import extract_visual_subject
        from warp2.house.client import HouseClient
        from warp2.house.shelf import Shelf
        from warp2.record.kept_file import write_kept
        painters = Shelf(self.shared.root, self.shared.state).names("image")
        waiting = self._waiting()
        if not painters or not waiting:
            return {"did": "nothing", "why": "no picture model in the house" if not painters else "nothing asked"}
        ident, words = waiting[0]
        subject = extract_visual_subject(words)
        seed = int(hashlib.sha256(ident.encode("utf-8")).hexdigest()[:8], 16)
        made = HouseClient(self.shared.root, self.shared.state).draw(painters[0], subject, seed=seed)
        write_kept(Path(self.shared.state) / "house" / "drawn.json", self._drawn() + [ident])
        self.shared.tell(f"The house's own drawing of '{subject}' ({painters[0]}, on the {made.get('where', '')}). "
                         f"The Eye goes on with its own.", system=False, subject=subject, image=made.get("path"))
        return {"did": "drew", "ask": ident, "subject": subject, **made}
