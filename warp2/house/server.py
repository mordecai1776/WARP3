# WARP3/warp2/house/server.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/server.py
#  Used by   : warp2/house/client.py (starts it: python -m warp2.house.server
#              <root> <state>).
#  Uses      : warp2/house/house.py, warp2/room/own_fence.py,
#              warp2/record/{processes,stop,kept_file}.py,
#              warp2/house/residency.py (BUILD_LOG 1972); stdlib http.server,
#              json, os, sys.
#  Description:
#    THE HOUSE'S ONE PROCESS. It listens on this machine only (127.0.0.1, a
#    port the machine gives it), says where in state/house/address.json, and
#    answers one request at a time - so two models are never loaded at once
#    by two askers. It is on the WARP's register, so ALL_STOP ends it, and
#    it ends itself when ALL_STOP is raised, and when its own code has been
#    written again since it started (BUILD_LOG 1706) - the next ask starts it
#    anew on the new code. It fences itself (on Windows, a
#    job object around its own process) to what it holds plus the room a new
#    piece of work may take, measured again before every request.
#      POST /api/chat     {model, messages | prompt, options.num_predict}
#      POST /api/draw     {model, prompt, seed, steps, width, height}
#      POST /api/read     {model, image, subject, reference}
#      POST /api/chance   {model, prompt}   (BUILD_LOG 1706: the chance of "yes")
#      POST /api/put_down {model}            GET /api/ps    GET /api/tags
#    A SPOILT CARD ENDS THE HOUSE (BUILD_LOG 2147). A CUDA fault raised by the
#    driver ("CUDA error: ...", torch's AcceleratorError) spoils the card for
#    the whole process: from 2026-11-20 14:44 UTC every load failed with
#    "CUDA error: out of memory" while the card had 6.8 of 8 GB free, until
#    the process was ended. So after such a fault the house ends between
#    requests, and the next ask starts it anew (warp2/house/client.py:start).
#    A plain "CUDA out of memory" from torch's allocator is not this - it
#    leaves the card usable, and the house goes on.
#    After every POST it writes one residency line (BUILD_LOG 1972):
#    state/house/residency/<day>.jsonl - what was asked, where it ran, what
#    was held, and the house's size; a failed ask's reason, and whether the
#    asker had hung up first (BUILD_LOG 2138).
#    BUILD_LOG 2178: a chat ask may carry the asker's `wait` (seconds); the
#    answer is worked on no longer than that, and says `cut` when it was
#    stopped there - the house is never held by an asker who has gone.
#    BUILD_LOG 2445: it says in house.log when it starts (pid, port, code
#    mark) and why it ends (ALL_STOP, new code, spoilt card) - Lifecycle.
#    BUILD_LOG 2904: the start line also names who asked it up - the parent
#    process's pid, name and start time (UTC), read once at start; a part
#    that cannot be read is "none", never guessed (Muse 3656).
#    BUILD_LOG 2180: that `cut` is kept on the request's residency line too.
#    BUILD_LOG 2249: the asker's per-attempt id (header X-Warp-Request-Id) is
#    kept unchanged on that line too.
#    BUILD_LOG 2268: the line also says how long the ask took, and how much
#    of that was loading the model and how much the answer itself ("took").
#    BUILD_LOG 2327: and, for a language model's answer, its token counts
#    (prompt, made, asked) and working seconds per token made.
#  User intention (Andrew, 2026-11-09 19:05): "a system that holds models like
#    ollama and comfy could inside the warp". (BUILD_LOG 1484; its fence is
#    the shared warp2/room/own_fence.py since BUILD_LOG 1485.)
# ============================================================================
"""The house's one process: answers on this machine only, one request at a time, fenced to its room."""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from warp2.house.residency import REQUEST_ID_HEADER


class Lifecycle:
    """Intention (BUILD_LOG 2445): the house says in house.log when it starts and why it ends.

    Codex 708 (2026-11-30) asked for a record of why house 13588 ended and 31248 started; house.log had none - only
    torch's warnings carry a pid, and the end for new code (BUILD_LOG 1706) was silent. Each line has the time, the
    pid and the code mark, so a house's life is read from its own log, not guessed from timing."""

    def __init__(self, mark: float) -> None:
        """Intention: the code mark this house started on."""
        self.mark = float(mark)

    @staticmethod
    def when(mark: float) -> str:
        """Intention: a code mark (a file write time) as local date and time."""
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(mark))) if mark else "none"

    def _say(self, words: str) -> None:
        """Intention: one line, stamped with the time and this process's id."""
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} house {os.getpid()} {words}", flush=True)

    def started(self, port: int, asker: dict | None = None) -> None:
        """Intention: the start line - where it listens, which code it runs, and (BUILD_LOG 2904) who asked it up."""
        words = f"starts: listening on 127.0.0.1:{port}, code of {self.when(self.mark)}"
        if asker is not None:
            words += f"; asked up by pid {asker['pid']} ({asker['name'] or 'none'}, started {asker['started'] or 'none'})"
        self._say(words)

    def ending(self, why: str) -> None:
        """Intention: the end line - why the house ends."""
        self._say(f"ends: {why}")


class Asker:
    """Intention (BUILD_LOG 2904): who started this house, read once as it starts.

    Muse 3656 (2026-12-12) asked whether house.log names the asking process by pid and start time, so the house's
    own start record can be set beside an owed program's chain of parents and matched or not. It named only the
    house's own pid. The house is started by whichever process first asks (client.py _spawn), so its parent at
    start is that asker. A part that cannot be read is None; a parent that started after the house is a reused
    pid, so its name and start time are None too."""

    @staticmethod
    def seen(pid: int | None = None) -> dict:
        """Intention: {pid, name, started (UTC)} of this process's parent, read now; None where unreadable."""
        said = {"pid": os.getppid() if pid is None else int(pid), "name": None, "started": None}
        try:
            import psutil
            me = psutil.Process(os.getpid())
            parent = psutil.Process(said["pid"])
            began = float(parent.create_time())
            if began > float(me.create_time()) + 1.0:
                return said  # a reused pid: not the asker, so nothing more is filed
            said["name"] = parent.name()
            said["started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(began))
        except Exception:  # fault: ok - an asker that is gone or cannot be read is filed as None, never guessed
            pass
        return said


def address_file(state) -> Path:
    """Intention: where the house says it is listening."""
    return Path(state) / "house" / "address.json"


def code_mark(root) -> float:
    """The newest write among the house's own code files (its tests aside); nought when there are none.

    Intention (BUILD_LOG 1706): a house started on 2026-11-14 was still answering with the code of that day on
    11-17, after its answer length was fixed (BUILD_LOG 1705) - it outlives the warp's restarts. Comparing this
    mark with the one it started with, the house sees when it is out of date.
    """
    home = Path(root) / "warp2" / "house"
    marks = [p.stat().st_mtime for p in home.rglob("*.py") if "tests" not in p.relative_to(home).parts]
    return max(marks, default=0.0)


def took_from(seconds: float, last) -> dict:
    """Intention (BUILD_LOG 2268): one ask's time, split - `seconds` in all, and when the house said how its model
    was had, `loaded` (whether it had to be loaded), `load_seconds` and `work_seconds` (the rest: the answer itself)."""
    took = {"seconds": round(float(seconds), 1)}
    if isinstance(last, dict) and "load_seconds" in last:
        load = round(float(last["load_seconds"]), 1)
        took.update({"loaded": bool(last.get("loaded")), "load_seconds": load,
                     "work_seconds": round(max(0.0, float(seconds) - load), 1)})
        # Intention (BUILD_LOG 2269): a load's own split rides with it - room waited for, and each stage of the load.
        if isinstance(last.get("load_parts"), dict):
            took["load_parts"] = dict(last["load_parts"])
    # Intention (BUILD_LOG 2327): an answer's token counts ride with it, and its working seconds per token made, so a
    # slow answer says whether it was long or each token was slow.
    if isinstance(last, dict) and isinstance(last.get("answer"), dict):
        took["answer"] = dict(last["answer"])
        made = int(last["answer"].get("made_tokens") or 0)
        # Intention (BUILD_LOG 2355): a chance's made tokens are added marks, not an answer's words - no speed per
        # token is said for them.
        if made > 0 and "work_seconds" in took and last["answer"].get("made_are") != "added marks":
            took["answer"]["seconds_per_token"] = round(float(took["work_seconds"]) / made, 3)
    return took


class SpoiltCard:
    """Whether this process has met a driver-level CUDA fault, after which its card cannot be used again."""

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.seen = ""

    def look(self, exc: BaseException) -> bool:
        """Intention (BUILD_LOG 2147): a fault named AcceleratorError, or saying "CUDA error:", marks the card spoilt
        (its first line kept); torch's recoverable "CUDA out of memory" does not. Whether the card is spoilt now."""
        text = f"{type(exc).__name__}: {exc}"
        if type(exc).__name__ == "AcceleratorError" or "CUDA error:" in text:
            self.seen = text.splitlines()[0]
        return bool(self.seen)


def _handler(house, fenced, residency=None, spoilt=None):
    """Intention: the request handler bound to this house; `spoilt` notes a fault that spoils the card."""

    class Handler(BaseHTTPRequestHandler):
        """One request: read, answer as JSON."""

        def log_message(self, *args) -> None:
            """Intention: quiet - what was asked is in the answers, not a console."""

        def _send(self, code: int, body: dict) -> None:
            """Intention: one JSON answer (its status and placement kept for the residency line)."""
            if hasattr(self, "answered"):
                # Intention (BUILD_LOG 2180): a chat answer the house stopped at the asker's wait keeps `cut`
                # for the residency line, so a clean cut is seen in the house's own record.
                self.answered = {"status": code, "where": body.get("where"), "cut": bool(body.get("cut"))}
            data = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            """Intention: what is held, and what is on the shelf."""
            if self.path == "/api/ps":
                self._send(200, house.ps())
            elif self.path == "/api/tags":
                self._send(200, house.tags())
            else:
                self._send(404, {"error": f"no {self.path}"})

        def do_POST(self) -> None:
            """Intention: read the ask, answer it, and keep the residency line however it went."""
            # Intention (BUILD_LOG 1974): when the ask came in, so its residency line names its own request.
            asked_at = residency.clock() if residency is not None else None
            # Intention (BUILD_LOG 2249): the asker's id for this one attempt, kept as it came (none when not sent).
            request_id = str(self.headers.get(REQUEST_ID_HEADER) or "") or None
            asked = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            fenced.again()
            self.answered = {"status": 0, "where": None}
            # Intention (BUILD_LOG 2138): the reason a failed ask failed, and whether the asker had already hung
            # up, are kept on the house's own line - two 500s on 2026-11-20 08:02/08:03 left no reason anywhere.
            self.why, self.asker_left = None, False
            # Intention (BUILD_LOG 2476, Codex 724): a failed ask's whole stack is kept on the house's own line too -
            # two coder 500s on 2026-12-01 01:48Z ("not on the expected device meta") kept only their last line,
            # and the stack went only to the asker, so the failing tensor's place could not be found afterwards.
            self.stack = None
            # Intention (BUILD_LOG 2268): the ask's whole time, and the house's own split of it into loading the model
            # and working on the answer - answers took 390-2,331 s on 2026-11-26 and no record said where it went.
            if hasattr(house, "last"):
                house.last = {}
            began = time.monotonic()
            try:
                self._answer(asked)
            except ConnectionError:  # fault: ok - the asker hung up; nothing more can be sent, the line says so
                self.asker_left = True
            finally:
                # Intention (BUILD_LOG 1972): the house's own record of what it held and where, one line a request.
                if residency is not None:
                    try:
                        held = house.ps().get("models", []) if hasattr(house, "ps") else []
                    except Exception:  # fault: ok - the line is still kept, saying nothing about what was held
                        held = []
                    took = took_from(time.monotonic() - began, getattr(house, "last", None))
                    # Intention (BUILD_LOG 2275, Codex 625): the asked model's own load record rides on its line.
                    used = next((m.get("run_small") for m in held if isinstance(m, dict)
                                 and m.get("name") == str(asked.get("model") or "")), None)
                    residency.note(self.path, str(asked.get("model") or ""), self.answered["status"],
                                   self.answered["where"], [{k: m.get(k) for k in ("name", "size", "idle_seconds")}
                                                            for m in held], asked_at=asked_at,
                                   why=self.why, stack=getattr(self, "stack", None), asker_left=self.asker_left,
                                   cut=bool(self.answered.get("cut")), request_id=request_id, took=took,
                                   run_small=used)

        def _answer(self, asked: dict) -> None:
            """Intention: chat, draw, read, chance or put down - a model that cannot be had says why."""
            try:
                if self.path == "/api/chat":
                    prompt = asked.get("prompt") or "\n".join(str(m.get("content", "")) for m in asked.get("messages", []))
                    # Intention (BUILD_LOG 2178): no longer than the asker waits; `cut` says it was stopped there.
                    timed = {"wait": float(asked["wait"])} if float(asked.get("wait") or 0.0) > 0 else {}
                    got = house.chat(asked["model"], prompt, int((asked.get("options") or {}).get("num_predict") or 0),
                                     **timed)
                    self._send(200, {"model": got["model"], "where": got["where"],
                                     "message": {"role": "assistant", "content": got["content"]}, "done": True,
                                     "cut": bool(got.get("cut")), "short_of_room": bool(got.get("short_of_room"))})
                elif self.path == "/api/chance":
                    self._send(200, house.chance(asked["model"], str(asked.get("prompt") or "")))
                elif self.path == "/api/draw":
                    self._send(200, house.draw(asked["model"], asked.get("prompt", ""), int(asked.get("seed") or 0),
                                               int(asked.get("steps") or 0), int(asked.get("width") or 0),
                                               int(asked.get("height") or 0)))
                elif self.path == "/api/read":
                    self._send(200, house.read(asked["model"], asked["image"], asked.get("subject", ""),
                                               str(asked.get("reference") or "")))
                elif self.path == "/api/put_down":
                    self._send(200, house.put_down(str(asked.get("model") or "")))
                else:
                    self._send(404, {"error": f"no {self.path}"})
            except ConnectionError:
                # Intention (BUILD_LOG 2138): the asker hung up while the answer was being sent - not a failure of
                # the answer, so it is not answered again as a 500; do_POST marks the line asker_left.
                raise
            except KeyError as exc:
                self.why = str(exc).strip("'\"")
                self._send(404, {"error": self.why})
            except Exception as exc:  # fault: ok - the asker is told why, and the house goes on serving
                # Intention: keep the failing loader's stack and stage notes across HTTP; no locals or prompts.
                self.why = "".join(traceback.format_exception_only(exc)).strip()
                self.stack = "".join(traceback.format_exception(exc))
                if spoilt is not None:
                    spoilt.look(exc)
                self._send(500, {"error": self.stack})

    return Handler


def serve(root, state, house=None, stop=None, board=None, fenced=None, residency=None) -> None:
    """Intention: listen, say where, answer one request at a time until ALL_STOP; leave the register on the way out.
    A test hands in its own house, stop, register and fence (BUILD_LOG 1487: a test must not fence the test run)."""
    from warp2.house.house import House
    from warp2.record import heartbeat
    from warp2.record.kept_file import write_kept
    from warp2.record.stop import Halt
    house = house or House(root, state)
    stop = stop or Halt(state)
    if fenced is None:
        from warp2.room.own_fence import OwnFence
        fenced = OwnFence()
    began = code_mark(root)
    if residency is None:
        from warp2.house.residency import Residency
        residency = Residency(state)
    spoilt = SpoiltCard()
    server = HTTPServer(("127.0.0.1", 0), _handler(house, fenced, residency, spoilt))
    server.timeout = float(heartbeat.BEAT_SECONDS)
    if board is None:
        from warp2.record.processes import Processes
        board = Processes()
    board.register("house")
    write_kept(address_file(state), {"host": "127.0.0.1", "port": server.server_address[1], "pid": os.getpid()})
    said = Lifecycle(began)
    said.started(server.server_address[1], Asker.seen())
    try:
        while True:
            if stop.raised():
                said.ending("ALL_STOP was raised")
                break
            server.handle_request()
            # Intention (BUILD_LOG 1487): KEPT ONLY WHILE THERE IS ROOM. Each wake - a request answered, or a beat
            # with none - the house looks at the machine's room and puts down its longest-unused model when none is
            # left for new work (warp2/house/keeper.py).
            house.give_back()
            # Intention (BUILD_LOG 2635): weights carried between answers are let go once they have sat unused
            # longer than reading them again would take (warp2/house/held_small/book_linear.py Carried).
            rest = getattr(house, "rest", None)
            if callable(rest):
                rest()
            # Intention (BUILD_LOG 1706): its code written again since it started - it ends between requests, and
            # the next ask starts the house anew on the new code (warp2/house/client.py:start).
            if code_mark(root) > began:
                said.ending(f"its code was written again ({said.when(began)} -> {said.when(code_mark(root))}); "
                            "the next ask starts it anew on the new code")
                break
            # Intention (BUILD_LOG 2147): a card spoilt by a CUDA fault fails every later load in this process - the
            # house ends, and the next ask starts it anew on a fresh card.
            if spoilt.seen:
                said.ending(f"the card is spoilt ({spoilt.seen}); the next ask starts it anew")
                break
    finally:
        server.server_close()
        house.put_down()
        board.unregister()


def main(argv=None) -> int:
    """Intention: the door - the WARP's root and state."""
    argv = list(sys.argv[1:] if argv is None else argv)
    # Intention (BUILD_LOG 2551; Andrew, 2026-12-02 22:52): the model house stands behind the window
    # (warp2/room/priority.py).
    try:
        from warp2.room.priority import background
        background()
    except Exception as trouble:  # noqa: BLE001 - a standing that cannot be set must never stop the house
        from warp2.record.swallowed import noted
        noted("warp2/house/server.py:main.background", trouble)
    serve(argv[0], argv[1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
