# WARP3/warp2/house/client.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/client.py
#  Used by   : warp2/models/roster.py (a "house" model's answers),
#              warp2/ask/subconcepts.py (the guesses), warp2/house/tag_lora.py
#              (the house puts its models down before a lesson),
#              warp2/house/picture_reader.py (a picture read),
#              warp2/work/side/house_steps.py (the drawings).
#  Uses      : warp2/house/asking_now.py (AskingNow - the ask in flight),
#              warp2/house/server.py (address_file; started as
#              python -m warp2.house.server), warp2/record/{quiet,kept_file}.py,
#              warp2/record/heartbeat.py (how often to look while it starts);
#              psutil; stdlib json, subprocess, sys, time, urllib.
#  Description:
#    ASKING THE HOUSE. The house is found where it said it listens; when it is
#    not there (never started, or ended), it is started - once - and waited for
#    until it says where it is, or until the process it started has ended (then
#    it says why). There is no clock on an answer: loading a model to fit can
#    take as long as it takes; a house that died is seen as a refused
#    connection.
#    BUILD_LOG 1850c: before each ask, the asker gives back the card memory
#    torch holds for it but is not using, so the house's model has the card.
#    BUILD_LOG 2177: an asker may set `wait` - the learned patience for that
#    model (warp2/models/patience.py) - and then an answer that has not come
#    in that time ends the ask, as with every other model. 0 keeps no clock.
#    BUILD_LOG 2178: the wait goes to the house with the ask, so the house
#    stops working on it when the asker has stopped waiting; an answer the
#    house had to cut at that time ends the ask the same way (TimeoutError).
#    BUILD_LOG 2249: every attempt gets its own id, minted before it is sent,
#    sent to the house (which keeps it on its residency line) and kept on the
#    client (last_request_id) and on any error or timeout it raises
#    (.request_id), so the asker's record and the house's line join by id.
#    BUILD_LOG 2612: the ask in flight is written down as it is sent and as it
#    ends (warp2/house/asking_now.py), so an audit names the request a
#    process is waiting on now, and for how long.
#  User intention (Andrew, 2026-11-09 19:05): "a system that holds models like
#    ollama and comfy could inside the warp". (BUILD_LOG 1484.) Andrew,
#    2026-11-09 18:37: "if it has more, it needs to adjust to that."
# ============================================================================
"""Asking the house: found where it listens, started when it is not there."""
from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from warp2.house.asking_now import AskingNow
from warp2.house.residency import REQUEST_ID_HEADER


class HouseUnreachable(RuntimeError):
    """Intention: the house could not be found or started, and why."""


def give_card_back() -> bool:
    """The card memory torch keeps cached in this process but is not using, given back; True when it was.

    Intention (BUILD_LOG 1850c, measured 2026-11-19 in state/house/residency and commands out/gpu_0005_1120.txt):
    one qwen3-1.7b answer on the card took 5007 s against its own median of 71 s, with the card 7.6 of 8.1 GB full
    and both the runner and the house on it. The runner waits on the house while torch keeps the runner's freed
    card memory for later; given back first, that memory is the house's. Only a process that already uses torch is
    touched - torch is never loaded here just to ask.
    """
    torch = sys.modules.get("torch")
    if torch is None:
        return False
    try:
        if not torch.cuda.is_available():
            return False
        torch.cuda.empty_cache()
        return True
    except Exception:  # fault: ok - a card that cannot be asked keeps its cache; the ask goes on as before
        return False


class HouseClient:
    """The house, as the rest of the WARP asks it."""

    def __init__(self, root, state, opener=None, wait: float = 0.0) -> None:
        """Intention: the WARP's root and state; `opener` is urllib's unless a test gives its own.

        Intention (BUILD_LOG 2177): `wait` is how long one ask may wait for its answer; 0 is no clock. On 2026-11-22
        the runner waited over two hours on one house answer that never came, while every other model has its
        learned patience. The asker sets it from that patience.
        """
        self.root, self.state = Path(root), Path(state)
        self.opener = opener or urllib.request.urlopen
        self.wait = float(wait or 0.0)
        # Intention (BUILD_LOG 2249): the id of the last attempt sent; "" before any.
        self.last_request_id = ""
        # Intention (BUILD_LOG 2612, Codex 773): the ask in flight, named where an audit reads it.
        self.asking = AskingNow(self.state)

    def _base(self) -> str:
        """Intention: the house's address when it is listening now; "" when it is not."""
        from warp2.house.server import address_file
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            said = read_kept(address_file(self.state), {})
        except UnreadableKept:  # fault: ok - an address being written is read again on the next look
            return ""
        if not said.get("port"):
            return ""
        base = f"http://{said.get('host', '127.0.0.1')}:{int(said['port'])}"
        try:
            with self.opener(urllib.request.Request(base + "/api/ps")) as answer:
                answer.read()
            return base
        except (urllib.error.URLError, OSError):  # fault: ok - nothing listening there means the house is not up
            return ""

    def start(self) -> str:
        """Intention: the house started and waited for; its address. HouseUnreachable when it ended first."""
        from warp2.house.server import address_file
        from warp2.record import heartbeat
        address_file(self.state).unlink(missing_ok=True)
        (self.state / "house").mkdir(parents=True, exist_ok=True)
        log = open(self.state / "house" / "house.log", "a", encoding="utf-8")
        proc = self._spawn(log)
        log.close()
        while True:
            base = self._base()
            if base:
                return base
            if proc.poll() is not None:
                raise HouseUnreachable(f"the house ended as it started (exit {proc.returncode}); "
                                       f"see {self.state / 'house' / 'house.log'}")
            time.sleep(float(heartbeat.BEAT_SECONDS) / 4.0)

    def _spawn(self, log):
        """The house's process, started outside whatever fence the asker is in.

        Intention (BUILD_LOG 1487): the house outlives the step that first asked it; started inside that step's
        fence it would keep that step's room for ever. Where the asker's fence does not let a child leave (one made
        before this build), the house is started the plain way.
        """
        from warp2.record.quiet import quiet
        command = [sys.executable, "-m", "warp2.house.server", str(self.root), str(self.state)]
        plain = quiet()
        away = dict(plain, creationflags=plain.get("creationflags", 0) | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0))
        for how in (away, plain):
            try:
                return subprocess.Popen(command, cwd=str(self.root), stdout=log, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, **how)
            except OSError:  # fault: ok - a fence that lets nothing leave refuses the first way; the plain way follows
                if how is plain:
                    raise

    def _post(self, path: str, body: dict) -> dict:
        """Intention: one request to the house, starting it when it is not there."""
        base = self._base() or self.start()
        give_card_back()
        # Intention (BUILD_LOG 2249): one id per attempt, minted before it is sent; the house keeps it on its line.
        sent = uuid.uuid4().hex
        self.last_request_id = sent
        request = urllib.request.Request(base + path, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json", REQUEST_ID_HEADER: sent})
        timed = {"timeout": self.wait} if self.wait > 0 else {}
        # Intention (BUILD_LOG 2612, Codex 773 via Muse 3065): THE ASK IN FLIGHT IS NAMED WHILE IT IS IN FLIGHT -
        # its id, door, model and since when - and said ended when it ends. On 2026-12-04 the runner sat 6,800 s
        # in one sweep and two stack snapshots showed the same house wait, but nothing said whether it was one long
        # request or many slow ones.
        self.asking.sent(sent, path, body.get("model", ""))
        try:
            with self.opener(request, **timed) as answer:
                got = json.loads(answer.read().decode("utf-8"))
            self.asking.ended("cut" if isinstance(got, dict) and got.get("cut") else "answered")
            return got
        except urllib.error.HTTPError as exc:
            said = exc.read().decode("utf-8", errors="replace")
            failed = HouseUnreachable(f"{exc.code}: {json.loads(said).get('error', said) if said.startswith('{') else said}")
            failed.request_id = sent
            self.asking.ended(f"refused: {failed}")
            raise failed
        except OSError as exc:
            # Intention (BUILD_LOG 2249): a timeout or a lost connection keeps its id, for the late line it meets.
            exc.request_id = sent
            self.asking.ended(f"{type(exc).__name__}: {exc}")
            raise

    def chat(self, model: str, prompt: str, tokens: int = 0) -> str:
        """Intention: a house language model's answer.

        Intention (BUILD_LOG 2178): the asker's wait is sent with the ask, so the house works on it no longer than
        the asker waits. On 2026-11-22 the runner gave up on granite-4.1-3b at its 600 s twice (16:07, 16:44 UTC) and
        the house kept working 11-12 more minutes for no one each time (residency: 1266 s and 1341 s, asker_left),
        so the next ask queued behind it. An answer the house cut at that time is not a whole answer: it ends the
        ask as a TimeoutError, as an answer that never came does.
        """
        body = {"model": model, "prompt": str(prompt), "options": {"num_predict": int(tokens)}}
        if self.wait > 0:
            body["wait"] = float(self.wait)
        got = self._post("/api/chat", body)
        if got.get("cut"):
            ended = TimeoutError(f"the house cut {model}'s answer at the asker's wait of {self.wait:.0f}s")
            ended.request_id = self.last_request_id
            # Intention (BUILD_LOG 2342): the house says when it was short of room as it cut the answer, so the
            # asker does not take the model for slow
            ended.short_of_room = bool(got.get("short_of_room"))
            raise ended
        return str((got.get("message") or {}).get("content") or "")

    def chance(self, model: str, prompt: str) -> float | None:
        """A house language model's chance of "yes" to a yes/no question; None when it gave none.

        Intention (BUILD_LOG 1706): a house started before /api/chance existed says it has no such door - that is
        None, and the asker keeps its text path, as with any model with no token chances.
        """
        try:
            got = self._post("/api/chance", {"model": model, "prompt": str(prompt)})
        except HouseUnreachable as exc:
            if str(exc).startswith("404: no /api/chance"):
                return None
            raise
        found = got.get("chance")
        return None if found is None else float(found)

    def draw(self, model: str, prompt: str, seed: int = 0, steps: int = 0, width: int = 0, height: int = 0) -> dict:
        """Intention: a house picture model's picture, saved by the house; where it is and how it was drawn."""
        return self._post("/api/draw", {"model": model, "prompt": str(prompt), "seed": int(seed), "steps": int(steps),
                                        "width": int(width), "height": int(height)})

    def read(self, model: str, image: str, subject: str, reference: str = "") -> dict:
        """Intention (BUILD_LOG 1485): a house picture reader's chance that the picture shows the subject."""
        return self._post("/api/read", {"model": model, "image": str(image), "subject": str(subject),
                                        "reference": str(reference or "")})

    def put_down(self, model: str = "") -> dict:
        """Intention: one model put down, or all of them; nothing to do when the house is not up."""
        if not self._base():
            return {"put_down": []}
        return self._post("/api/put_down", {"model": model})
