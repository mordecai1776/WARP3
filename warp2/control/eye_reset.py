# WARP3/warp2/control/eye_reset.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/eye_reset.py
#  Used by   : warp2/run.py (go - once, when the runner has taken the workspace and before anything opens the Eye);
#              warp2/control/tests/test_the_eye_is_started_again_only_when_asked_and_all_of_the_old_one_is_kept.py.
#  Uses      : warp2/record/kept_file.py (read_kept, write_kept); (stdlib) json, os, time, pathlib.
#  Description:
#    THE EYE STARTED AGAIN FROM NOTHING, WITH ALL OF THE OLD ONE KEPT. Every concept the Eye held - its parts,
#    its masters, its synthetic and hidden networks, thousands of them - was taught on the old form (arrays, and
#    tags whose words were plain). None of it can work with the dehydrated form, and left beside what is taught
#    from now on it poisons it. So when a request is waiting (state/control/eye_reset.request), the runner, at
#    its start and before any step can open the Eye:
#      * MOVES the Eye's whole folder (state/models/eye) aside, whole, to state/models/eye_set_aside/<when> - a
#        rename, nothing copied and NOTHING DELETED; moving it back is the whole of undoing this;
#      * moves aside with it the record of which training blocks the old Eye had walked
#        (state/models/pairs/blocks_walked.json), so the new Eye is taught them from the first;
#      * makes the new folder with only the list of part names that must not be taught on arrays
#        (set_aside_parts.json), so no step starts an array-taught part again under its old name, and the mark
#        that this Eye takes the dehydrated form only (dehydrated_only.json);
#      * writes down what it did (state/control/eye_reset.done.jsonl) and takes the request away.
#    With no request it does nothing. It runs once for each request. It is done at the runner's start because
#    that is the one moment no process of this warp has the Eye open - an Eye read before the move and saved
#    after it would write the old networks back.
#  User intention (Andrew, 2026-12-03 20:16): "There are thousands of eye parts every trained concept that was
#    not trained on dehydrated forms is useles to the dehydrated form and cannot be used with it. This includes
#    the synthetic and hidden networks they were all trained on the old form ... any place they are left in will
#    poision the network". (17:16): "GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE EYE".
#    Standing rule: nothing is thrown away.
# ============================================================================
"""The Eye started again when asked: its whole folder moved aside and kept, a new one made."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

REQUEST = "eye_reset.request"
DONE = "eye_reset.done.jsonl"
ONLY = "dehydrated_only.json"         # Intention: the mark the new Eye's folder carries (eye/dehydrated_only.py reads it).
KEPT_ON = ("set_aside_parts.json",)   # Intention: the only thing the new Eye is given - names not to teach on arrays.


class EyeReset:
    """Intention: one asked-for start-again of the Eye, done whole or not at all."""

    def __init__(self, state) -> None:
        """Intention: the warp's state folder - where the request, the Eye and the kept old ones are."""
        self.state = Path(state)
        self.request = self.state / "control" / REQUEST
        self.home = self.state / "models" / "eye"
        self.walked = self.state / "models" / "pairs" / "blocks_walked.json"
        self.aside = self.state / "models" / "eye_set_aside"

    def asked(self) -> dict | None:
        """Intention: the waiting request, or None; a request that cannot be read is still a request."""
        if not self.request.is_file():
            return None
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            said = read_kept(self.request, {})
        except UnreadableKept:  # fault: ok - a request file is a request whatever is in it; why is then unknown
            said = {}
        return said if isinstance(said, dict) else {}

    def take(self) -> dict | None:
        """Intention: with a request waiting, the old Eye moved aside whole and a new folder made; what was done,
        said and written down. With none, nothing."""
        said = self.asked()
        if said is None:
            return None
        when = time.strftime("%Y-%m-%d_%H%M%S")
        kept_at = self.aside / when
        done = {"when": when, "why": str(said.get("why", "")), "who": str(said.get("who", "")),
                "old_eye_kept_at": "", "blocks_walked_kept": False, "kept_on": []}
        carried = {name: (self.home / name).read_bytes() for name in KEPT_ON if (self.home / name).is_file()}
        if self.home.is_dir():
            self.aside.mkdir(parents=True, exist_ok=True)
            os.replace(self.home, kept_at)   # Intention: one rename - the whole folder or none of it.
            done["old_eye_kept_at"] = str(kept_at)
        if self.walked.is_file():
            kept_at.mkdir(parents=True, exist_ok=True)
            os.replace(self.walked, kept_at / "blocks_walked_of_the_old_eye.json")
            done["blocks_walked_kept"] = True
        self.home.mkdir(parents=True, exist_ok=True)
        for name, raw in carried.items():
            (self.home / name).write_bytes(raw)
            done["kept_on"].append(name)
        # Intention: the new Eye's folder says what it is - taught on the dehydrated form only. The Eye reads this
        # when it opens and then takes no array of any kind (projects/behemoth_eye/eye/dehydrated_only.py).
        from warp2.record.kept_file import write_kept
        write_kept(self.home / ONLY, {"since": when, "why": done["why"]})
        with (self.state / "control" / DONE).open("a", encoding="utf-8") as record:
            record.write(json.dumps(done) + "\n")
        os.replace(self.request, self.request.with_name(f"eye_reset.{when}.taken"))
        return done


def take(state) -> dict | None:
    """Intention: the one way in for the runner - a waiting request acted on, else nothing."""
    return EyeReset(state).take()
