# WARP3/warp2/models/lifecycle/tend.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/tend.py
#  Used by   : warp2/work/side/models_life.py (ModelLifeStep — one turn).
#  Uses      : warp2/models/lifecycle/{ollama,worth,scout,cold,roster_edit,
#              pull}.py, warp2/models/sizing.py (probe_cuda — how big the card
#              is), warp2/record/processes.py (so ALL_STOP reaches the child),
#              warp2/util.py; stdlib json, shutil, subprocess, sys.
#  Description:
#    One turn of the fleet's life, in this order: finish reading any job in
#    flight; retire a model the record shows is not worth keeping; enlist a
#    model Ollama already holds that the roster does not; and only then, with
#    nothing in flight and no candidate still being tried, scout the Hub and
#    start pulling one new model. One job at a time, never waited on.
#    WHILE ONLY INTERNAL MODELS ARE USED the middle two are skipped (there is
#    no Ollama to enlist from or pull into) and the scout is the HOUSE scout
#    instead: a repository the house itself could run, judged by the layer and
#    fetched into the house's own store, then kept in its small form. Before
#    2026-12-17 the turn simply said "nothing" there, so the fleet never
#    cycled at all while internal_only was set.
#  User intention (Andrew, 2026-09-23): "look for new models to add in the mix
#    and try with everything along with a system to remove models that are
#    deemed not worthy to keep."
#    2026-11-09 18:49: "we should not use ollama we need to use only internal
#    models" - with "internal_only" in models.json nothing is enlisted from or
#    pulled into Ollama; retiring still runs (BUILD_LOG 1483).
#    2026-12-17 20:14: "We should have the ability to run models from the warp
#    itself instead of Ollama, and that should be cycling through models."
# ============================================================================
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from warp2.util import atomic_write_bytes, now_iso
from warp2.record.swallowed import noted

# Intention: room left on the card beside the weights, for the context. A
# model whose file alone fills the card would run mostly on the CPU.
KV_HEADROOM_MB = 1024


class Tending:
    """The fleet's life, one turn at a time."""

    def __init__(self, root, state, fleet, refresh=None, scout=None, ollama=None, house_scout=None) -> None:
        """Intention: keep the folders, fleet and roster, and the paths of the job and ledger files."""
        from warp2.models.lifecycle.roster_edit import RosterEdit
        self.root, self.state = Path(root), Path(state)
        self.fleet = fleet
        self.refresh = refresh
        self.roster = RosterEdit(root)
        self.home = self.state / "models" / "lifecycle"
        self.job_path = self.home / "job.json"
        self.ledger_path = self.home / "ledger.json"
        self._scout = scout
        self._ollama = ollama
        # Intention: the house's own scout, made when it is first needed (a test gives its own).
        self._house_scout = house_scout

    # -- the record of what was tried --------------------------------------

    def _ledger(self) -> dict:
        """Intention: read the ledger of models already tried; missing or broken reads as nothing tried."""
        try:
            return json.loads(self.ledger_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"tried": {}}

    def _save_ledger(self, ledger: dict) -> None:
        """Intention: write the ledger of models tried."""
        self.home.mkdir(parents=True, exist_ok=True)
        # Intention (check G3): written whole and moved into place — a torn
        # ledger read as "tried nothing" and every model was tried again.
        atomic_write_bytes(self.ledger_path, json.dumps(ledger, indent=1).encode("utf-8"))

    def _server(self):
        """Intention: the Ollama server to use, made once from the roster's Ollama path or the default."""
        if self._ollama is None:
            from warp2.models.lifecycle.ollama import DEFAULT, Ollama
            url = next((str(e.get("path")) for e in self.roster.entries()
                        if str(e.get("how")) == "ollama" and e.get("path")), DEFAULT)
            self._ollama = Ollama(url)
        return self._ollama

    # -- the job in flight ---------------------------------------------------

    def _job(self) -> dict:
        """Intention: read the job in flight; missing or broken reads as no job."""
        try:
            return json.loads(self.job_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _job_ended(self, job: dict) -> dict:
        """The last line of a job's status file if it has ended, else {}."""
        try:
            lines = Path(job["status"]).read_text(encoding="utf-8").splitlines()
        except (OSError, KeyError):
            lines = []
        last = json.loads(lines[-1]) if lines else {}
        if last.get("done"):
            return last
        from warp2.record.processes import Processes
        pid = int(job.get("pid") or 0)
        try:
            alive = Processes()._alive({"pid": pid, **job.get("who", {})}) if pid else False
        except Exception as exc:  # noqa: BLE001
            # Intention (2026-11-07): a check that fails is said as such - it used to say "alive", so a dead job was
            # never retried.
            return {"done": True, "ended": "unknown", "said": f"could not tell whether pid {pid} is alive: {type(exc).__name__}: {exc}"}
        return {} if alive else {"done": True, "ended": "failed", "said": "the job's process ended without saying"}

    def _start(self, job: dict) -> dict:
        """Start the slow half in its own process, registered so ALL_STOP can stop it."""
        self.home.mkdir(parents=True, exist_ok=True)
        job["status"] = str(self.home / f"{job['do']}_{now_iso()[:19].replace(':', '')}.jsonl")
        flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
        child = subprocess.Popen([sys.executable, "-B", "-m", "warp2.models.lifecycle.pull", json.dumps(job)],
                                 cwd=str(self.root), stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=flags)
        job.update(pid=child.pid, started=now_iso())
        try:
            from warp2.record.processes import Processes
            job["who"] = Processes().register(f"model_{job['do']}", child.pid)
        except Exception as exc:
            noted("warp2/models/lifecycle/tend.py:Tending._start", exc)
        atomic_write_bytes(self.job_path, json.dumps(job, indent=1).encode("utf-8"))
        return job

    # -- one turn -------------------------------------------------------------

    def turn(self) -> dict:
        """Intention: at most one change a turn, the cheapest useful one first."""
        job = self._job()
        if job:
            ended = self._job_ended(job)
            if not ended:
                return {"did": "waiting", "job": job.get("do"), "model": job.get("name")}
            return self._finish(job, ended)
        retired = self._retire_one()
        if retired:
            return retired
        # Intention (BUILD_LOG 1483): with only internal models, nothing is enlisted from Ollama or pulled into it.
        from warp2.models.internal import internal_only
        if internal_only(self.root):
            # Intention (Andrew 2026-12-17 20:14): with no Ollama there is still a cycle to run - the house's own.
            return self._scout_house_one()
        enlisted = self._enlist_held()
        if enlisted:
            return enlisted
        return self._scout_one()

    def _finish(self, job: dict, ended: dict) -> dict:
        """Close the job: a pulled model joins the roster; the ledger says what happened."""
        self.job_path.unlink(missing_ok=True)
        ledger = self._ledger()
        ledger["tried"].setdefault(job["name"], {}).update(
            ended=ended.get("ended"), said=ended.get("said"), at=now_iso(), do=job["do"])
        self._save_ledger(ledger)
        if job["do"] == "pull" and ended.get("ended") == "pulled":
            self.roster.add(job["name"], job["url"], job.get("found") or {})
            self._refreshed()
            return {"did": "enlisted", "model": job["name"], "why": "pulled; it is tried on every kind of work"}
        # Intention: a house fetch joins the roster only when the weights are all there and kept small - the
        # roster is written here and never by the child, so a half download is never a model the fleet tries.
        if job["do"] == "fetch_house" and ended.get("ended") == "fetched":
            self.roster.add_house(job["name"], job["folder"], job.get("found") or {})
            self._refreshed()
            return {"did": "enlisted", "model": job["name"], "how": "house",
                    "why": f"fetched into the house ({ended.get('said')}); it is tried on every kind of work"}
        return {"did": f"{job['do']} {ended.get('ended')}", "model": job["name"], "said": ended.get("said")}

    def _refreshed(self) -> None:
        """Intention: ask the caller to reload the fleet after a change; a failure here is ignored."""
        if self.refresh is not None:
            try:
                self.refresh()
            except Exception as exc:
                noted("warp2/models/lifecycle/tend.py:Tending._refreshed", exc)

    def _retire_one(self) -> dict:
        """Retire the first model the scoreboard calls unworthy."""
        from warp2.models.lifecycle.worth import Worth
        entries = self.roster.entries()
        by_name = {str(e.get("name")): e for e in entries}
        for said in Worth(self.fleet, entries).all():
            if said["verdict"] == "unworthy":
                name = said["model"]
                entry = by_name.get(name, {})
                self.roster.retire(name, f"{said['why']}: {said.get('scores')}")
                self._refreshed()
                if str(entry.get("how")) == "ollama":
                    self._start({"do": "retire", "name": name, "base": self._server().base,
                                 "scores": said.get("scores") or {}, "entry": entry})
                else:
                    from warp2.models.lifecycle.cold import ColdStore
                    ColdStore().keep(name, "", said.get("scores") or {}, entry)
                return {"did": "retired", "model": name, "why": said["why"], "scores": said.get("scores")}
            if said["verdict"] == "keep" and by_name.get(said["model"], {}).get("role") == "candidate":
                if "performance" in said["why"]:
                    self.roster.graduate(said["model"])
        return {}

    def _enlist_held(self) -> dict:
        """A model Ollama already holds that the roster has never listed is tried first — no download."""
        from warp2.models.lifecycle.cold import ColdStore
        try:
            held = self._server().held()
        except Exception:
            return {}
        listed = {str(e.get("name")) for e in self.roster.entries()} | ColdStore().names()
        for name in sorted(held):
            if name not in listed and "embed" not in name.lower():
                self.roster.add(name, self._server().base + "/api/chat", {"term": "already on this machine",
                                                                           "bytes": held[name]})
                self._refreshed()
                return {"did": "enlisted", "model": name, "why": "Ollama held it and the roster did not"}
        return {}

    def _budget_bytes(self) -> int:
        """Intention: what fits on this card, measured — the card's size less room for the context."""
        from warp2.models.sizing import probe_cuda
        total = int(probe_cuda().get("total_vram_mb") or 0)
        return max(0, total - KV_HEADROOM_MB) * 1024 * 1024

    def _layer_room(self) -> dict:
        """Intention: the room ONE layer has to fit, which is all the house ever holds at once - the card's own
        room for weights, or this process's room when it is larger (a layer streamed to the processor lives
        there). {"bytes", "where"} - so the reason a candidate was refused names which room was too small."""
        from warp2.room.mine import my_room
        card = self._budget_bytes()
        room = int(my_room() or 0)
        if card >= room:
            return {"bytes": card, "where": "the card, less room for the context"}
        return {"bytes": room, "where": "this process's room"}

    def _house_store(self) -> Path:
        """Intention: where the house keeps its models - beside the ones it already holds, else the machine's own
        local app folder. Never inside the tree: OneDrive corrupts new model folders (BUILD_LOG, 2026-06-27)."""
        for entry in self.roster.entries():
            if str(entry.get("how")) == "house" and entry.get("path"):
                parent = Path(str(entry["path"])).parent
                if parent.name:
                    return parent
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "hf_dl"

    def _scout_house_one(self) -> dict:
        """Intention: one model the house itself could run, found and fetched - at most one a turn, and only while
        nothing else is being tried. Judged by the layer: a repository whose biggest shard fits the room is one
        whose every layer fits it, because no layer can be bigger than the shard that holds it."""
        entries = self.roster.entries()
        trying = [e["name"] for e in entries if e.get("role") == "candidate" and e.get("enabled", True)]
        if trying:
            return {"did": "nothing", "why": f"{trying[0]} is still being tried"}
        room = self._layer_room()
        if not room["bytes"]:
            return {"did": "nothing", "why": "no room measured, so nothing can be judged by the layer"}
        where = self._house_store()
        where.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(where).free
        weakest = min(("build", "test", "revise", "connect", "practice"),
                      key=lambda k: max([r["performance"] for r in self.fleet.standing(k)] or [0]))
        from warp2.models.lifecycle.cold import ColdStore
        from warp2.models.lifecycle.house_scout import HouseScout
        scout = self._house_scout or HouseScout()
        known = ({str(e.get("name")) for e in entries} | set(self._ledger()["tried"]) | ColdStore().names())
        try:
            found = scout.find(scout.term_for(weakest), room["bytes"], free, known)
        except Exception as exc:  # noqa: BLE001
            return {"did": "nothing", "why": f"the Hub could not be read: {type(exc).__name__}"}
        if not found:
            return {"did": "nothing",
                    "why": f"nothing new on the Hub has an open licence and a layer inside {room['bytes']} bytes "
                           f"({room['where']})"}
        pick = found[0]
        self._start({"do": "fetch_house", "name": pick["name"], "repo": pick["repo"],
                     "folder": str(where / pick["name"]), "taken": pick["taken"],
                     "state": str(self.state), "found": pick})
        return {"did": "fetching", "model": pick["name"], "repo": pick["repo"],
                "why": f"weakest at {weakest}; biggest layer under {pick['biggest']} bytes fits {room['where']}; "
                       f"{pick['bytes']} bytes to download"}

    def _scout_one(self) -> dict:
        """Find and start pulling one new model, if none is still being tried."""
        entries = self.roster.entries()
        trying = [e["name"] for e in entries if e.get("role") == "candidate" and e.get("enabled", True)]
        if trying:
            return {"did": "nothing", "why": f"{trying[0]} is still being tried"}
        budget = self._budget_bytes()
        if not budget:
            return {"did": "nothing", "why": "no card measured, so nothing can be sized to fit"}
        weakest = min(("build", "test", "revise", "connect", "practice"),
                      key=lambda k: max([r["performance"] for r in self.fleet.standing(k)] or [0]))
        from warp2.models.lifecycle.cold import ColdStore
        from warp2.models.lifecycle.scout import Scout
        scout = self._scout or Scout()
        cold = ColdStore()
        known = ({str(e.get("name")) for e in entries} | set(self._ledger()["tried"]) | cold.names())
        try:
            found = scout.find(scout.term_for(weakest), budget, known)
        except Exception as exc:
            return {"did": "nothing", "why": f"the Hub could not be read: {type(exc).__name__}"}
        if not found:
            return {"did": "nothing", "why": "nothing new on the Hub fits this card"}
        pick = found[0]
        from warp2.models.lifecycle.ollama import store_folder
        where = store_folder()
        where.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(where).free
        needed = int(pick["bytes"] * 1.2)
        if free < needed:
            cleared = cold.make_room(needed, free)
            free = shutil.disk_usage(where).free
            if free < needed:
                return {"did": "nothing", "why": f"not enough disk for {pick['name']}", "cleared": cleared}
        self._start({"do": "pull", "name": pick["name"], "base": self._server().base,
                     "url": self._server().base + "/api/chat", "found": pick})
        return {"did": "pulling", "model": pick["name"], "why": f"weakest at {weakest}; {pick['bytes']} bytes fits"}
