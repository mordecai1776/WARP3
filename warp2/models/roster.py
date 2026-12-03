# WARP3/warp2/models/roster.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/roster.py
#  Used by   : the loop, which asks for a worker at boot and gets one if this
#              machine has models; Andrew, who writes the roster file;
#              warp2/work/side/chat_child.py (the chat turn's child: models only).
#  Uses      : warp2/models/patience.py, warp2/models/turn_wait.py, warp2/record/heartbeat.py,
#              warp2/models/{fleet,worker,backends,legacy}.py, warp2/util.py,
#              warp2/parts/ (the worker builds new files in parts;
#              warp2/parts/reliable_size.py — how big an answer each model
#              has proven it can write),
#              warp2/gate/import_table.py, warp2/train/outputs.py (the
#              record every answer is kept in).
#  Description:
#    The one file that says which models this machine has and how to reach
#    them, and the assembly of a working worker from it.
#  User intention (Andrew):
#    The models are on his machine and nowhere else. Which ones exist is a fact
#    about the machine, not about the system, so it lives in a file he edits
#    rather than in code somebody has to change.
#    2026-11-09 18:49: "we should not use ollama we need to use only internal
#    models" - with "internal_only" in models.json, an Ollama entry is skipped
#    with its reason (warp2/models/internal.py; BUILD_LOG 1483).
#    19:05: "a system that holds models like ollama and comfy could inside the
#    warp" - an entry with "how": "house" is asked through the WARP's own
#    model house (warp2/house/; BUILD_LOG 1484).
#    2026-09-24: "if there really has to be one make it adaptive" - a house
#    ask waits its model's learned patience, like every model (BUILD_LOG 2177);
#    a house yes/no (chance) ask waits it too (BUILD_LOG 2179).
#    BUILD_LOG 2250: a house ask keeps the id of its last attempt
#    (.last_request_id) and an Unreachable it raises carries it (.request_id).
# ============================================================================
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from warp2.models.backends import command_model, direct_model, discover, http_model
from warp2.models.fleet import Fleet
from warp2.models.worker import Worker
from warp2.util import atomic_write_bytes

# Where the roster lives, relative to the tree. Named once so a person and the
# system are always looking at the same file.
ROSTER = "models.json"

EXAMPLE = {
    "models": [
        {"name": "qwen2.5-coder-7b", "how": "http",
         "url": "http://127.0.0.1:8080/v1/chat/completions",
         "kinds": ["build", "test", "connect"]},
        {"name": "a-script-that-answers", "how": "command",
         "argv": ["python", "ask.py"], "kinds": ["describe"]},
    ]
}


def find(root, kinds=("build", "test", "revise", "connect"),
         bases=(), write: bool = False) -> dict:
    """Ask this machine what models it has, and offer to write the roster.

    Intention: a person should not have to know which port their runner chose.
    It PROPOSES by default and writes only when told to, for the same reason
    the area carry does — what is on this machine is a fact, but which of them
    should be doing the work is a decision.
    """
    seen = discover(bases)
    named = {str(row.get("name")) for row in seen}
    seen += [row for row in legacy_seats(root, bases) if row["name"] not in named]
    report = {"found": seen, "written": "", "already": read(root)}
    if not seen or not write:
        return report
    path = Path(root) / ROSTER
    known = {str(entry.get("name")) for entry in report["already"]}
    models = list(report["already"]) + [
        {**entry, "kinds": list(kinds)} for entry in seen
        if str(entry.get("name")) not in known]
    write_roster(path, models)
    report["written"] = str(path)
    return report


# Intention: LEGACY SEATS ARE PROPOSED WITH EVERYTHING ELSE. Andrew,
# 2026-07-20: "put new legacy models for every task in case there is no trained
# dehydrated token model for a task." Wired 2026-09-18. A model dropped into
# `models/`, `models_restore/` or `drop_in_models/` beside the workspace is
# offered as a direct seat, marked `legacy`, so a person can tell a base model
# standing in from a trained specialist. Only when scanning the defaults, like
# the weight store, and never twice under one name.
def legacy_seats(root, bases=()) -> list:
    if bases:
        return []
    from warp2.models.legacy import discover_legacy_models
    return [{"name": row["model_id"], "how": "direct", "path": row["path"],
             "legacy": True, "source": row["source"]}
            for row in discover_legacy_models(root)]


# Intention: THE ONE WRITER OF THE ROSTER FILE, and the one place it is written
# ATOMICALLY. DEFECT 42: it was written with `write_text`, which truncates
# first — so an interrupted write leaves an empty or half-written models.json,
# and the machine then reports "no models, so nothing can do the work", which
# reads like a configuration somebody forgot rather than a file that was torn.
# On a tree that lives on OneDrive that is not a hypothetical.
# DEFECT 41: `train/projects.py` also wrote this file, by its own hardcoded
# name and its own parser, so the roster had two owners and a change to its
# shape in one was invisible to the other — the boundary rule this tree already
# holds for the store, applied to the other file everything depends on.
def write_roster(path, models) -> Path:
    """Write the roster, whole or not at all.

    Intention (BUILD_LOG 1483): the roster's other settings ("internal_only") are kept; only the models are written.
    """
    from warp2.record.kept_file import UnreadableKept, read_kept
    try:
        written = read_kept(path, {})
    except UnreadableKept:  # fault: ok - a torn roster is being replaced whole; only its models were ever readable
        written = {}
    kept = {k: v for k, v in written.items() if k != "models"} if isinstance(written, dict) else {}
    body = json.dumps({**kept, "models": list(models)}, indent=2) + "\n"
    return atomic_write_bytes(Path(path), body.encode("utf-8"))


def read(root) -> list:
    """What the roster file says, or nothing at all.

    Intention: A MISSING ROSTER IS NOT AN ERROR. Most of this tree is tested on
    machines with no models on them, and a system that refuses to start without
    one would be untestable everywhere except the one place it runs.
    """
    path = Path(root) / ROSTER
    if not path.is_file():
        return []
    try:
        written = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    entries = written.get("models") if isinstance(written, dict) else written
    return [entry for entry in (entries or []) if isinstance(entry, dict)]


def assemble(root, tagnet, deadlines=None, gate=None, stop=None, proving=None,
             state=None, entries=None, with_worker=True):
    """Build the fleet and the worker this machine can actually run.

    Intention: every model in the roster is enlisted, and one that cannot be
    understood is SKIPPED WITH ITS REASON rather than stopping the assembly.
    One malformed line in a config file must not be able to take the whole
    system down — that is the same rule as everywhere else here, applied to the
    file a person edits by hand and is therefore most likely to get wrong.
    """
    fleet = Fleet(tagnet, deadlines=deadlines, proving=proving)
    # Intention: every answer this fleet gives is kept (warp2/train/outputs.py).
    if state is not None:
        from warp2.train.outputs import Outputs
        fleet.outputs = Outputs.for_state(state)
    skipped = []
    # Intention: how long each model may go quiet, learned and kept (Andrew,
    # 2026-09-24: no time out, only a check it is still running, and more room
    # each time everything fails).
    from warp2.models.patience import Patience
    patience = Patience(Path(state) / "models" / "patience.json" if state is not None else None)
    from warp2.models.internal import internal_only, outside
    inside_only = internal_only(root)
    for entry in (read(root) if entries is None else entries):
        if entry.get("enabled") is False:
            skipped.append({"entry": entry.get("name"), "why": entry.get("disabled_reason", "disabled")})
            continue
        # Intention (BUILD_LOG 1483): only the WARP's own models, when the roster says so.
        if inside_only and outside(entry):
            skipped.append({"entry": entry.get("name"), "why": "only internal models are used (models.json)"})
            continue
        name = str(entry.get("name") or "").strip()
        how = str(entry.get("how") or "").strip().lower()
        kinds = tuple(str(kind) for kind in (entry.get("kinds") or ()))
        if not name:
            skipped.append({"entry": entry, "why": "no name"})
            continue
        chance = None
        if how == "http" and entry.get("url"):
            key_env = str(entry.get("key_env") or "")
            key = os.environ.get(key_env, "") if key_env else str(entry.get("key") or "")
            if key_env and not key:
                skipped.append({"entry": name, "why": f"credential environment variable {key_env} is unset"})
                continue
            ask = http_model(str(entry["url"]), str(entry.get("model") or name), key=key,
                             timeout=float(entry.get("seconds") or 0.0))
        elif how == "external":
            from warp2.models.exchange import Exchange
            exchange = Exchange(state or Path(root) / "state", name)
            ask = _external_backend(exchange, float(entry.get("seconds") or 180), stop)
        elif how in ("direct", "transformers", "local") and entry.get("path"):
            ask = _isolated(entry, name, stop, patience)
        elif how == "house" and entry.get("path"):
            # Intention (BUILD_LOG 1484): held by the WARP's own model house (warp2/house/).
            # (BUILD_LOG 1485) Only its language models answer prompts; a picture maker or reader is not enlisted.
            from warp2.house.shelf import Shelf
            if Shelf.kind(entry["path"]) != "text":
                skipped.append({"entry": name, "why": "held by the house to draw or read pictures, not to answer"})
                continue
            ask = _house(root, state, name, entry, patience)
            # Intention (BUILD_LOG 1706; Andrew item f): the house holds the model itself, so a yes/no question is
            # answered as the chance of "yes" from its token chances - the judges read fixed options, not words.
            chance = _house_chance(root, state, name, patience)
        elif how in ("airllm", "ollama") and entry.get("path"):
            ask = _isolated(entry, name, stop, patience)
            # Intention (item f, 2026-10-17): an Ollama model can also answer a
            # yes/no question as a chance read from its token chances.
            if how == "ollama":
                chance = _isolated_chance(entry, name, stop, patience)
        elif how == "command" and entry.get("argv"):
            ask = command_model(entry["argv"], name=name,
                                timeout=float(entry.get("seconds") or 0.0),
                                stop=stop)
        else:
            skipped.append({"entry": name, "why": f"cannot reach it: how={how!r}"})
            continue
        # Intention (Andrew, 2026-11-20 16:43): nanny LLMs keep their LoRAs but are given full forms directly
        # instead of being forced through the dehydrated tag door (the dehydrated tag system is for storage and the
        # Eye). Any model entry explicitly marked `"tag_door": true` still goes through `tag_door`.
        if entry.get("tag_door"):
            from warp2.models.tag_door import through_the_door, chance_through_the_door
            ask = through_the_door(ask, name, state)
            chance = chance_through_the_door(chance) if chance is not None else None
        # Intention: CARRY WHAT THE ENTRY ALREADY SAYS. `context_budget` and
        # `max_tokens` were written in the roster from the first day and read
        # by the cockpit's display alone — so the prompt builder had no idea
        # how much the model it was about to ask could actually take.
        fleet.enlist(name, ask, kinds=kinds, note=str(entry.get("note") or ""),
                     context_budget=int(entry.get("context_budget") or 0),
                     answer_tokens=int(entry.get("max_tokens") or 0), chance=chance)
    # Intention (BUILD_LOG 1078): a child that only asks models (warp2/work/side/chat_child.py) builds no coding worker —
    # the worker reads the tree and the store, and a child never opens a second store.
    worker = Worker(fleet, gate=gate) if with_worker and fleet.names() else None
    if worker is not None:
        # Intention: new files are built in parts first (Andrew, 2026-09-18),
        # with the imports accepted files have taught, when there is a state.
        from warp2.gate.import_table import ImportTable
        from warp2.parts import PartsBuilder
        worker.parts = PartsBuilder(root, ImportTable(state) if state is not None else None)
        # Intention: and how big an answer each model has proven it can write
        # (Andrew, 2026-09-23), so a file bigger than that is asked for in parts.
        if state is not None:
            from warp2.parts.reliable_size import ReliableSize
            worker.sizes = ReliableSize(state, fleet)
            # Intention: and the connection web of the part it works on,
            # read from the KG and the tree's shape index (Andrew, 2026-09-23).
            from warp2.parts.patterns import Patterns
            from warp2.parts.web import PartWeb
            store = getattr(getattr(fleet, "tagnet", None), "store", None)
            from warp2.parts.blame import PartBlame
            from warp2.parts.from_siblings import FromSiblings
            worker.blame = PartBlame(state)
            patterns = Patterns(root, state)
            worker.web = PartWeb(store, patterns, blame=worker.blame)
            # Intention: and new parts written from the common set first.
            worker.parts.siblings = FromSiblings(root, patterns)
    report = {"fleet": fleet, "worker": worker, "skipped": skipped,
              "models": fleet.names()}
    if not fleet.names():
        # Intention: an empty fleet says WHAT TO WRITE, in the same shape the
        # reader above expects. A system that reports "no models" without
        # saying how to give it one has made the person go and read the code.
        report["write_this_to"] = str(Path(root) / ROSTER)
        report["example"] = EXAMPLE
    return report


def _external_backend(exchange, seconds, stop):
    """Keep each enlisted participant bound to its own mailbox and deadline."""
    def answer(prompt):
        """Intention: ask the outside participant through its exchange, with this backend's time limit and stop."""
        return exchange.ask(prompt, seconds=seconds, stop=stop)
    return answer


# Intention: A MODEL RUNS IN ITS OWN PROCESS, NEVER IN THIS ONE. A local model
# loaded in-process takes the loop's memory with it, and a model that crashes or
# wedges takes the loop down with it — which is the whole reason the pathway
# supervises children with an enforced deadline instead of calling things. So
# the weights are loaded by `warp2.models.inference` behind a command boundary,
# and the answer comes back as one envelope line: anything else the process
# printed on its way — a loader's progress bar, a CUDA warning — is not mistaken
# for what the model said.
def served_name(entry, name: str) -> str:
    """The name the model's server knows it by.

    Intention: A ROSTER NAME IS NOT ALWAYS THE SERVER'S NAME. Measured
    2026-09-25: "candidate_fast_coder" is qwen3:1.7b on Ollama
    (`ollama_model`), but the roster name was sent, Ollama answered 404,
    and every judge's turn for it came back "(said nothing)".
    """
    return str(entry.get("ollama_model") or name) if str(entry.get("how")) == "ollama" else name


def _isolated(entry, name, stop, patience=None, chance=False):
    """Intention: a backend that runs the model in its own child process.

    Builds the warp2.models.inference command for this roster entry and returns
    an ask function; the child is watched by patience, not by a fixed clock.
    """
    from warp2.record import heartbeat
    cmd = [sys.executable, "-m", "warp2.models.inference",
           "--path", str(entry["path"]), "--name", served_name(entry, name),
           "--how", str(entry.get("how", "direct")),
           "--tokens", str(entry.get("max_tokens", 1024)),
           # Intention: the model's own window, and the parent's beat pace.
           "--ctx", str(int(entry.get("context_budget") or 0)),
           "--beat", str(float(heartbeat.BEAT_SECONDS))]
    if entry.get("adapter_path"):
        cmd.extend(["--adapter", str(entry["adapter_path"])])
    if chance:
        cmd.append("--chance")
    # Intention: NO CLOCK ON THE ANSWER. The child says it is still running;
    # it is ended only when it stops saying so, and how long that silence
    # may be is learned per model. The roster's `seconds` no longer ends work.
    if patience is None:
        from warp2.models.patience import Patience
        patience = Patience()
    ask = command_model(cmd, name=name, stop=stop, patience=patience)
    def answer(prompt):
        """Intention: ask the child process and return the answer from its WARP2_ANSWER line; fails if there is none."""
        raw = ask(prompt)
        for line in reversed(raw.splitlines()):
            if line.startswith("WARP2_ANSWER="):
                return json.loads(line.split("=", 1)[1])
        raise RuntimeError(f"{name} returned no inference envelope")
    return answer


def _house(root, state, name, entry, patience=None):
    """Intention (BUILD_LOG 1484): an answer from the WARP's own model house; the house unreachable is Unreachable.

    Intention (BUILD_LOG 2177): the house ask is watched by the same learned patience as every other model (Andrew,
    2026-09-24: "if there really has to be one make it adaptive"): it may wait the model's call budget; an answer
    that has not come by then ends the ask as Unreachable and doubles that model's room for next time; an answer
    keeps the room that worked. Before this, a house ask had no clock and held the runner for over two hours.
    """
    from warp2.house.client import HouseClient, HouseUnreachable
    from warp2.house.house import ANSWER_TOKENS
    from warp2.models.backends import Unreachable
    if patience is None:
        from warp2.models.patience import Patience
        patience = Patience()
    client = HouseClient(root, state if state is not None else Path(root) / "state")
    # Intention (BUILD_LOG 1705): an entry with no "max_tokens" asks for the house's full answer length, not 0 - the
    # house already running reads 0 as one token until it is started again.
    tokens = int(entry.get("max_tokens") or 0) or ANSWER_TOKENS

    def answer(prompt):
        """Intention: one prompt to the house's model, waited for as long as its learned patience allows."""
        # Intention (BUILD_LOG 2423): where the asking work keeps its asks to its turn (turn_wait.py), the wait is
        # no longer than what is left of the turn, and an ask after the turn's end is not sent.
        from warp2.models.turn_wait import TurnWait
        wait = TurnWait(patience.call_budget(name))
        if wait.spent():
            answer.last_request_id = ""
            ended = Unreachable(f"{name}: not asked - the turn it was asked in is spent")
            ended.request_id = ""
            raise ended
        client.wait = wait.seconds
        began = time.monotonic()
        try:
            said = client.chat(name, prompt, tokens)
        except TimeoutError as exc:
            # Intention (BUILD_LOG 2342): an answer cut while the house itself had no room is not the model being
            # slow - its wait is not doubled for it; nor (BUILD_LOG 2423) one cut at the turn's end
            if not getattr(exc, "short_of_room", False) and not wait.by_turn:
                patience.ran_out(name)
            raise _with_id(Unreachable(f"{name}: no answer from the house in its {client.wait:.0f}s; "
                                       f"its next allowance is {patience.call_budget(name):.0f}s"),
                           answer, client, exc) from exc
        except (HouseUnreachable, OSError) as exc:
            if isinstance(getattr(exc, "reason", None), TimeoutError) and not wait.by_turn:
                patience.ran_out(name)
            raise _with_id(Unreachable(f"{name}: {exc}"), answer, client, exc) from exc
        # Intention (BUILD_LOG 2342): how long the answer was waited for, so the wait comes back to what worked
        patience.answered(name, time.monotonic() - began)
        # Intention (BUILD_LOG 2250): the id of the attempt that answered, for the asker's record.
        answer.last_request_id = client.last_request_id
        return said
    answer.last_request_id = ""
    return answer


def _with_id(ended, asked, client, cause):
    """Intention (BUILD_LOG 2250): `ended` carrying the house attempt's id, also kept as `asked`'s last id.

    The id the house client minted for this one attempt (BUILD_LOG 2249) is carried up past the roster: on the
    Unreachable the asker sees (.request_id) and on the ask itself (.last_request_id), so a timeout or an error in
    the asker's record (ask_why, the oracle's tried lines) joins the house's residency line by the id alone.
    """
    sent = str(getattr(cause, "request_id", "") or client.last_request_id or "")
    ended.request_id = sent
    asked.last_request_id = sent
    return ended


def _house_chance(root, state, name, patience=None):
    """Intention (BUILD_LOG 1706): a house model's chance of "yes" (None when it gave none); the house unreachable is
    Unreachable, so a judge that could not be asked is skipped, not charged with an unreadable verdict.

    Intention (BUILD_LOG 2179; Andrew 2026-09-24: "if there really has to be one make it adaptive"): a yes/no ask
    waits the same learned patience as the model's chat asks (BUILD_LOG 2177) - before this it had no clock, so a
    chance queued behind a long house answer could hold the runner without end. No answer in time is Unreachable and
    doubles the room; an answer keeps it.
    """
    from warp2.house.client import HouseClient, HouseUnreachable
    from warp2.models.backends import Unreachable
    if patience is None:
        from warp2.models.patience import Patience
        patience = Patience()
    client = HouseClient(root, state if state is not None else Path(root) / "state")

    def chance_of(prompt):
        """Intention: one yes/no question to the house's model, waited for as long as its learned patience allows."""
        client.wait = patience.call_budget(name)
        try:
            found = client.chance(name, prompt)
        except TimeoutError as exc:
            patience.ran_out(name)
            raise _with_id(Unreachable(f"{name}: no chance from the house in its {client.wait:.0f}s; "
                                       f"its next allowance is {patience.call_budget(name):.0f}s"),
                           chance_of, client, exc) from exc
        except (HouseUnreachable, OSError) as exc:
            if isinstance(getattr(exc, "reason", None), TimeoutError):
                patience.ran_out(name)
            raise _with_id(Unreachable(f"{name}: {exc}"), chance_of, client, exc) from exc
        patience.answered(name)
        # Intention (BUILD_LOG 2250): the id of the attempt that answered, for the asker's record.
        chance_of.last_request_id = client.last_request_id
        return found
    chance_of.last_request_id = ""
    return chance_of


def _isolated_chance(entry, name, stop, patience=None):
    """Intention (item f, 2026-10-17): a yes/no question answered as the chance of "yes", or None.

    The same watched child as `_isolated`, asked with --chance; None when the
    service gave no token chances or the child's answer is not the chance it
    should be, so the caller keeps the text path and says so.
    """
    answer = _isolated(entry, name, stop, patience, chance=True)

    def chance_of(prompt):
        """Intention: the child's {"chance"} read as a number from 0 to 1, or None."""
        try:
            found = json.loads(answer(prompt)).get("chance")
            return None if found is None else max(0.0, min(1.0, float(found)))
        except (TypeError, ValueError, AttributeError):
            return None
    return chance_of
