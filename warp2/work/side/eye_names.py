# WARP3/warp2/work/side/eye_names.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_names.py
#  Used by   : warp2/work/side/eye.py (EyeStep); warp2/work/side/tests.
#  Uses      : projects/behemoth_eye/eye (Eye.propose_name — graduation by
#              agreement; heads.dominant), warp2/models/fleet.py (through
#              the loop: the models this machine has), a web fetcher
#              (warp2/research/look.py web_fetcher, given by the caller);
#              (stdlib) json, pathlib, re.
#  Description:
#    Names for what the Eye found. Each turn the found pair with the most
#    evidence that has not yet been put to every model is described in
#    plain words — a synthetic pair by the tokens it holds, most given
#    first; a hidden pair by the known concepts whose overlapping firing
#    it was found in, the count pattern it was found by, or the tokens it
#    fires over — and every model the WARP has is asked, once, what one
#    concept that is. The web is asked too (research/look.py's fetcher):
#    each page found for its tokens is a source, and its title is that
#    source's name. Each answer is a vote (Eye.propose_name); when more
#    than half of the sources that answered agree, and at least two, the
#    pair graduates to that name. A found pair with nothing to describe it
#    by is not asked about.
#    Who was asked about what is kept beside the Eye
#    (state/models/eye/names_asked.json), as soon as each one answers.
#    One source answers per turn (BUILD_LOG 2377): the asking holds the
#    runner's main lane, so the votes gather a turn at a time.
#    Each ask keeps a receipt (BUILD_LOG 2561): a request id, the pair and
#    the source, written to names_asking.json when the ask starts, and the
#    same id with its seconds and outcome added to names_asks.jsonl when it
#    ends - so a long wait on the main lane can be told apart from a slow
#    answer while it is still going, without stopping it.
#    BUILD_LOG 2563: the open receipt uses the kept-file atomic writer; the
#    completion keeps the complete error so its final cause is not cut off.
#  User intention (the KG, graduation): "Research results and model answers
#    become tags and hypotheses, and when models and sources reach majority
#    agreement, the cluster graduates to a canonical concept pair."
#    Andrew (2026-09-19): "lets do all but the chat".
# ============================================================================
"""Asking the WARP's models to name what the Eye found."""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path

from warp2.record.kept_file import write_kept


def describe(pair) -> str:
    """What a found pair is, in words a model can name — or "" when there is nothing to go on.

    Intention: only what was measured: the tokens a synthetic pair holds,
    the concepts a hidden pair's firing overlapped, or its count pattern.
    """
    if pair.kind == "synthetic" and pair.holds:
        tokens = [t for t, _ in sorted(pair.holds.items(), key=lambda kv: (-kv[1], kv[0]))]
        return ("These tokens keep coming in together and no concept owns them: "
                + ", ".join(tokens) + ".")
    if pair.kind == "hidden" and pair.signature:
        parts = sorted(pair.signature.items(), key=lambda kv: -abs(kv[1]))
        return ("A thing was found where these known concepts all partly fire, at these strengths: "
                + ", ".join(f"{c} {v:.2f}" for c, v in parts) + ".")
    if pair.kind == "hidden" and pair.pattern:
        return f"A thing was found that keeps coming back as this pattern of counts: {list(pair.pattern)}."
    if pair.kind == "hidden" and pair.near:
        return ("A thing was found in the data, over these tokens most: "
                + ", ".join(_most(pair.near)) + ".")
    return ""


def _most(weights: dict) -> list:
    """Intention: the tokens that dominate, strongest first — as many as the effective number of them."""
    from projects.behemoth_eye.eye.heads import dominant
    return list(dominant({k: abs(v) for k, v in weights.items()}))


def query(pair) -> str:
    """Intention: what to look up about a found pair — its own tokens or concepts, strongest first."""
    if pair.kind == "synthetic" and pair.holds:
        return " ".join(_most(pair.holds))
    if pair.kind == "hidden" and pair.signature:
        return " ".join(_most(pair.signature))
    if pair.kind == "hidden" and pair.near:
        return " ".join(_most(pair.near))
    return ""


def title_name(source: dict) -> str:
    """Intention: the name a found page gives — its title, without the site's name after a dash."""
    title = str(source.get("title") or "").strip()
    return re.split(r"\s+[-|–—]\s+", title)[0].strip() if title else ""


def first_name(said: str) -> str:
    """Intention: the name a model gave — its first line, without quotes, labels or an ending stop."""
    line = next((ln for ln in str(said or "").splitlines() if ln.strip()), "")
    line = re.sub(r"^\s*(name|answer|concept)\s*:\s*", "", line, flags=re.IGNORECASE)
    return line.strip().strip("\"'`*.").strip()


def _evidence(pair) -> int:
    """Intention: how much a found pair has been seen — its tokens given, or the pieces it was found in."""
    return sum(pair.holds.values()) if pair.holds else len(pair.found_in)


# Intention: the name the web goes by in who was asked.
WEB = "(the web)"


class AskReceipt:
    """One ask of one source, open while it waits and kept when it ends."""

    def __init__(self, folder) -> None:
        """Intention: the open ask and the record of ended ones live beside names_asked.json."""
        self.open_path = Path(folder) / "names_asking.json"
        self.done_path = Path(folder) / "names_asks.jsonl"

    def start(self, pair: str, source: str) -> dict:
        """Intention: a new request id, written down before the ask goes out, so a watcher sees what is waiting and since when."""
        now = time.time()
        ask = {"request": uuid.uuid4().hex[:12], "pair": pair, "source": source, "pid": os.getpid(),
               "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "started_s": round(now, 3)}
        self.open_path.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.open_path, ask, ensure_ascii=False)
        return ask

    def end(self, ask: dict, error: str = "") -> dict:
        """Intention: the same request id with how long it took and how it ended, added to the record; the open ask is cleared."""
        now = time.time()
        done = dict(ask, ended=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
                    seconds=round(now - ask["started_s"], 3), outcome="error" if error else "answered")
        if error:
            done["error"] = error
        with self.done_path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(done, ensure_ascii=False) + "\n")
        self.open_path.unlink(missing_ok=True)
        return done


class EyeNames:
    """Which models were asked about which found pair."""

    def __init__(self, state, loop, look=None) -> None:
        """Intention: the models are the loop's fleet, and `look` searches the web (research/look.py's fetcher); without them nothing is asked."""
        self.path = Path(state) / "models" / "eye" / "names_asked.json"
        self.loop = loop
        self.look = look

    def _read(self) -> dict:
        """Intention: every found pair asked about, and which models answered."""
        return json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {}

    def _write(self, asked: dict) -> None:
        """Intention: kept whole, beside the Eye."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(asked, ensure_ascii=False, indent=1), encoding="utf-8")

    def _web(self, pair) -> list:
        """Intention: each page the web finds for the pair's tokens is one source, and its title is that source's name for it."""
        found = self.look(query(pair)) or []
        return [(f"web:{s.get('url') or s.get('doi') or s.get('title')}", title_name(s)) for s in found]

    def run(self, eye) -> dict:
        """Intention: the found pair with the most evidence not yet put to every model, asked of the next model it was not.

        Intention (BUILD_LOG 2377): one source answers per turn, and who answered is kept at once. This runs in the
        runner after the Eye's child turn, so every ask holds the main lane: measured 2026-11-27/28, the main lane
        waited 614 s, 1,550 s and 2,137 s after train_eye (the last cut by a restart before anything was kept, so
        the same models were asked again). The votes stay with the Eye, so agreement still comes, a turn at a time.
        A source that fails does not count as answering; the next one is tried in the same turn.
        """
        fleet = getattr(self.loop, "fleet", None)
        models = list(fleet.names()) if fleet is not None else []
        if self.look is not None:
            models.append(WEB)
        if not models:
            return {"asked": 0, "why": "no models on this machine and no web"}
        asked = self._read()
        waiting = [p for p in eye.concepts.pairs.values()
                   if p.kind in ("hidden", "synthetic") and describe(p)
                   and set(models) - set(asked.get(p.name, []))]
        if not waiting:
            return {"asked": 0, "why": "every found pair has been put to every model"}
        pair = max(waiting, key=lambda p: (_evidence(p), p.name))
        prompt = (describe(pair) + " What one concept is this? Answer with only its name, "
                  "a word or a short phrase, on the first line.")
        votes, graduated = [], None
        receipts = AskReceipt(self.path.parent)
        for model in sorted(set(models) - set(asked.get(pair.name, []))):
            ask = receipts.start(pair.name, model)
            try:
                said = self._web(pair) if model == WEB else [(f"model:{model}", first_name(fleet.ask(model, prompt)))]
            except Exception as error:
                receipts.end(ask, str(error) or type(error).__name__)
                votes.append({"model": model, "error": str(error)[:200], "request": ask["request"]})
                continue
            receipts.end(ask)
            asked.setdefault(pair.name, []).append(model)
            self._write(asked)
            for source, name in said:
                if not name:
                    continue
                votes.append({"source": source, "name": name, "request": ask["request"]})
                receipt = eye.propose_name(pair.name, name, source)
                if receipt is not None:
                    graduated = receipt
                    break
            break
        return {"pair": pair.name, "votes": votes, "graduated": graduated}
