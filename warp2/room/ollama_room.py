# WARP3/warp2/room/ollama_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/ollama_room.py
#  Used by   : warp2/models/inference.py (before each question to Ollama),
#              warp2/ask/subconcepts.py (the same).
#  Uses      : warp2/models/free_card.py (_call: one small request to Ollama),
#              warp2/room/budget.py.
#  Description:
#    ONE MODEL IN THE ROOM AT A TIME WHEN THE ROOM IS SMALL. Ollama keeps every
#    model it answered with loaded for a while; measured 2026-10-29 to
#    11-09: its servers held up to 12 GB (three at once) on a 16 GB machine.
#    Before a question, the model's size (as Ollama says it, loaded or on
#    disk) is set against the room a new piece of work may take now; while it
#    does not fit, the other loaded models are put down, the one used longest
#    ago first. The model is then kept loaded after its answer (as
#    long as Ollama keeps models) only when the room left after it could hold
#    one more of its size; otherwise it is put down at once (keep_alive 0) -
#    the AirLLM trade: loaded only while used.
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to ...
#    adapt this to the gui and all of the models with a splitting the way air
#    llm does or something similar." (BUILD_LOG 1481.)
# ============================================================================
"""Room made for one Ollama model before it answers; kept loaded only while there is room."""
from __future__ import annotations

class OllamaRoom:
    """Makes room for one Ollama model and says how long to keep it."""

    def __init__(self, call=None, budget=None) -> None:
        """Intention: how Ollama is asked, and the room to fit in."""
        from warp2.room.budget import Budget
        if call is None:
            from warp2.models.free_card import _call as call
        self.call = call
        self.budget = budget or Budget()

    def loaded(self) -> list:
        """Intention: [{name, size, expires_at}] Ollama holds now; none when it is not there."""
        got = self.call("/api/ps") or {}
        return [{"name": str(m.get("name") or m.get("model") or ""), "size": int(m.get("size") or 0),
                 "expires_at": str(m.get("expires_at") or "")}
                for m in got.get("models", []) if isinstance(m, dict)]

    def size_of(self, name: str, loaded: list) -> int:
        """Intention: the bytes the model takes - as loaded when it is, else its size on disk; nought when unknown."""
        for one in loaded:
            if one["name"] == name:
                return one["size"]
        for one in (self.call("/api/tags") or {}).get("models", []):
            if isinstance(one, dict) and str(one.get("name") or one.get("model")) == name:
                return int(one.get("size") or 0)
        return 0

    def make_room_for(self, name: str) -> dict:
        """{"put_down", "need", "room", "keep_alive"}: the others put down until the model fits; keep_alive 0 to put it
        down after its answer, None to leave it to Ollama."""
        loaded = self.loaded()
        need = self.size_of(name, loaded)
        room = self.budget.reading(held=False)["new"]
        if any(one["name"] == name for one in loaded):
            room += need
        put_down = []
        for one in sorted((m for m in loaded if m["name"] != name), key=lambda m: m["expires_at"]):
            if need <= room:
                break
            self.call("/api/generate", {"model": one["name"], "keep_alive": 0})
            put_down.append(one["name"])
            room += one["size"]
        return {"put_down": put_down, "need": need, "room": room,
                "keep_alive": None if need <= room - need else 0}
