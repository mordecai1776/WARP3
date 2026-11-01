# WARP2/warp2/record/components.py
# Pathway   : WARP2/warp2/record/components.py
# Used by   : work/loop.py between work units; external control surface.
# Uses      : recorded pathway, stopped-aware child runner, atomic checkpoint files.
# Description: replaceable context/model components with tested source generations.
# User intention: reset parts while Warp changes, keeping recovery outside those parts.
from __future__ import annotations

import json
import os
import shutil
import sys
import types
import uuid
from pathlib import Path

from warp2.record.children import run_watched
from warp2.record.locks import Lock
from warp2.record.stop import runtime_dir
from warp2.util import atomic_write_bytes, now_iso, sha256_hex

COMPONENTS = {
    "context": ("warp2/store/context.py",),
    "models": ("warp2/models/backends.py", "warp2/models/fleet.py",
               "warp2/models/worker.py", "warp2/models/roster.py"),
}
CHECKS = {
    "context": ("warp2/store/tests/test_context.py",),
    "models": ("warp2/models/tests/test_backends.py", "warp2/models/tests/test_worker.py",
               "warp2/models/tests/test_roster.py"),
}


def request_reset(state, component, reason, rollback=False):
    """Queue a local control request; it cannot interrupt an active work unit."""
    if component not in COMPONENTS:
        raise ValueError("resettable components: context, models; supervisor/store/gate stay stable")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
        raise ValueError("a reason of 1..2000 characters is required")
    identity = uuid.uuid4().hex
    body = {"id": identity, "component": component, "reason": reason,
            "rollback": bool(rollback), "at": now_iso()}
    home = Path(state) / "components" / "requests"
    atomic_write_bytes(home / f"{identity}.json", json.dumps(body).encode())
    return {**body, "state": "queued", "boundary": "between work units"}


class Components:
    """Stable owner of replacements; never resets the store, gate or itself."""

    def __init__(self, machine, state):
        """Intention: keep the machine and state folder, and the previous live objects and generation per component for rollback."""
        self.machine = machine
        self.state = Path(state)
        self.home = self.state / "components"
        self.previous = {}
        self.generations = {}

    def pending(self):
        """Only unacknowledged requests; ordinary passes avoid validation overhead."""
        return [p for p in sorted((self.home / "requests").glob("*.json"))
                if not p.with_suffix(".receipt").exists()][:4]

    def process(self):
        """Every transition gets a pathway receipt, including a refused replacement."""
        results = []
        for path in self.pending():
            request = json.loads(path.read_text(encoding="utf-8"))
            if request.get("id") != path.stem:
                raise ValueError("component request identity mismatch")
            result = self.machine.pathway.act(
                "reset_component", self.replace, target="component:" + request["component"],
                args=(request["component"], request["reason"], request.get("rollback", False)),
                mutating=True, score=400, basis="tested component generation",
                occurrence=request["id"], isolate=False, produced=("runtime:components",))
            # STOP leaves it pending; a refusal/error is visible and must not loop forever.
            if result["outcome"] != "halted":
                receipt = {"id": request["id"], "outcome": result["outcome"],
                           "value": result.get("value"), "error": result.get("error"),
                           "at": now_iso()}
                atomic_write_bytes(path.with_suffix(".receipt"), json.dumps(receipt).encode())
            results.append(result)
        return results

    def _capture(self, component):
        """The exact references to restore; graph and work queues stay in place."""
        m = self.machine
        if component == "context":
            return {"context": m.context}
        return {"fleet": m.fleet, "worker": m.worker, "roster_skipped": m.roster_skipped}

    def _bind(self, objects):
        """Only the loop thread swaps references, at a quiescent pass boundary."""
        for key, value in objects.items():
            setattr(self.machine, key, value)

    def _sources(self, component):
        """Capture candidate bytes once, before testing or execution."""
        package = Path(__file__).resolve().parents[2]
        return {name: (package / name).read_text(encoding="utf-8")
                for name in COMPONENTS[component]}

    def _validate(self, component, sources):
        """Run the component suite in a fresh code tree with separate state/locks."""
        stage = runtime_dir() / "component-checks" / uuid.uuid4().hex
        package = Path(__file__).resolve().parents[2]
        try:
            for source in (package / "warp2").rglob("*.py"):
                relative = source.relative_to(package)
                target = stage / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
            for relative, text in sources.items():
                (stage / relative).write_text(text, encoding="utf-8")
            env = dict(os.environ, WARP2_RUNTIME_DIR=str(stage / "runtime"),
                       PYTHONPATH=str(stage), PYTHONPYCACHEPREFIX=str(stage / "bytecode"))
            check = run_watched([sys.executable, "-m", "pytest", "-q", *CHECKS[component]],
                                seconds=180, stop=self.machine.pathway.stop,
                                cwd=str(stage), env=env)
            if check["code"] != 0 or check["how"] != "finished":
                raise ValueError("candidate validation failed: " + check["said"][-4000:])
            return {"code": check["code"], "seconds": check["seconds"],
                    "summary": check["said"][-1000:]}
        finally:
            # stage is a literal child created above, never a submitted path.
            if stage.resolve().parent == (runtime_dir() / "component-checks").resolve():
                shutil.rmtree(stage, ignore_errors=True)

    def _candidate(self, component, sources, entries):
        """Fresh module namespaces keep old bound methods intact for rollback."""
        modules = {}
        for name, text in sources.items():
            module = types.ModuleType(name[:-3].replace("/", "."))
            module.__file__ = str(Path(__file__).resolve().parents[2] / name)
            module.__package__ = module.__name__.rsplit(".", 1)[0]
            exec(compile(text, module.__file__, "exec"), module.__dict__)
            modules[name] = module
        m = self.machine
        if component == "context":
            obj = modules[COMPONENTS[component][0]].Context(m.store, m.overgraph, cookbook=m.cookbook,
                                                           procedural=getattr(m, "procedural", None),
                                                           helped=getattr(m, "helped", None))
            # A pure render probe avoids incrementing cookbook counters.
            if not isinstance(obj.render({"focus": "probe", "used": 0, "available": 0,
                                          "items": [], "recipes": []}), str):
                raise ValueError("context failed its health probe")
            return {"context": obj}
        roster = modules["warp2/models/roster.py"]
        backends = modules["warp2/models/backends.py"]
        roster.Fleet = modules["warp2/models/fleet.py"].Fleet
        roster.Worker = modules["warp2/models/worker.py"].Worker
        roster.http_model, roster.command_model = backends.http_model, backends.command_model
        built = roster.assemble(m.root, m.tagnet, deadlines=m.pathway.deadlines,
                                gate=m.gate, stop=m.pathway.stop, proving=m.proving,
                                state=self.state, entries=entries)
        bad = [row for row in built["skipped"] if row.get("entry") in
               {r.get("name") for r in entries if r.get("enabled") is not False}]
        if bad:
            raise ValueError("candidate models were refused: " + json.dumps(bad))
        return {key: built[key] for key in ("fleet", "worker")} | {"roster_skipped": built["skipped"]}

    def replace(self, component, reason, rollback=False):
        """Test, checkpoint and swap; failed preparation leaves the old objects active."""
        if component not in COMPONENTS:
            raise ValueError("component is not resettable")
        if self.machine.pathway.stop.raised():
            raise ValueError("STOP is raised")
        old = self._capture(component)
        if rollback:
            if component not in self.previous:
                raise ValueError("no prior live generation in this process")
            candidate = self.previous[component]
            validation, generation = {"rollback": True}, uuid.uuid4().hex
            sources, entries = {}, None
        else:
            sources = self._sources(component)
            entries = None
            if component == "models":
                path = self.machine.root / "models.json"
                raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"models": []}
                entries = raw.get("models") if isinstance(raw, dict) else raw
                if not isinstance(entries, list) or any(not isinstance(r, dict) for r in entries):
                    raise ValueError("invalid model roster; keeping the current fleet")
            validation = self._validate(component, sources)
            if self.machine.pathway.stop.raised():
                raise ValueError("STOP raised during validation")
            candidate = self._candidate(component, sources, entries)
            generation = sha256_hex(json.dumps([sources, entries], sort_keys=True).encode())[:24]
        # Persist metadata before changing live references. Do not persist credentials.
        checkpoint = {"component": component, "generation": generation,
                      "previous": self.generations.get(component, "boot"), "reason": reason,
                      "validation": validation, "at": now_iso(),
                      "source_hashes": {p: sha256_hex(t.encode()) for p, t in sources.items()},
                      "preserved": ["facts", "queue", "evidence", "gate", "supervisor"]}
        with Lock(self.home / component):
            atomic_write_bytes(self.home / "history" / f"{uuid.uuid4().hex}.json",
                               json.dumps(checkpoint, indent=2).encode())
            self._bind(candidate)
            self.previous[component] = old
            self.generations[component] = generation
        return {**checkpoint, "state": "rolled_back" if rollback else "replaced"}
