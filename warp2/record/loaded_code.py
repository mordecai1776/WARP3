# WARP3/warp2/record/loaded_code.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/loaded_code.py
#  Used by   : warp2/record/supervisor.py (a child step's "loaded" receipt, and the runner's own "writer" hash).
#  Uses      : psutil (this process's start time); stdlib hashlib, os, platform, sys, time, types.
#  Description:
#    Says WHICH BUILD a child step actually ran (BUILD_LOG 2888, Codex 875, Muse 3588). In the child, after the
#    step's code is imported, it hashes the code objects of the step's own function and of every function it calls
#    into from our own code (warp2/ and projects/), following the calls down as far as they go. The standard library
#    and outside packages are not walked: the Python implementation and version in the receipt pin those. The count
#    of functions hashed is said. The walk has no cap: it can never pass the number of functions our own code
#    defines, and measured walks from real steps took 45-89 functions in 0.1-0.2 s (BUILD_LOG 2888), so nothing is
#    left out. The file bytes of the step's module are hashed in a separate field labelled as a disk read, never as
#    proof of what was loaded.
#  User intention (Andrew, 2026-08-27): "nothing runs outside the one guarded pathway, everything is checked,
#    guarded and recorded."
# ============================================================================
from __future__ import annotations

import hashlib
import os
import platform
import sys
import time
import types
from pathlib import Path

import psutil

_BASE = Path(__file__).resolve().parents[2]
_OWN = tuple(str(_BASE / part) + os.sep for part in ("warp2", "projects"))


def own_file(path: str) -> bool:
    """Intention: our own code is any file under WARP3/warp2 or WARP3/projects; nothing else is walked."""
    return os.path.realpath(path).startswith(_OWN) if path else False


def code_digest(code: types.CodeType) -> str:
    """Intention: a hash of what the code DOES - its bytecode, the names it uses and its constants, nested code
    hashed the same way - not of where it sits in its file, so a line moved elsewhere does not change it."""
    h = hashlib.sha256()
    h.update(code.co_code)
    h.update(repr(code.co_names).encode())
    h.update(repr(code.co_varnames).encode())
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            h.update(code_digest(const).encode())
        else:
            h.update(repr(const).encode())
    return h.hexdigest()


def _names(code: types.CodeType) -> set:
    """Intention: every global or attribute name a code object (and the code nested in it) can reach."""
    found = set(code.co_names)
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            found |= _names(const)
    return found


def _plain(obj):
    """Intention: the function under a method wrapper, a property or a callable object; None when there is none."""
    if isinstance(obj, (staticmethod, classmethod)):
        obj = obj.__func__
    if isinstance(obj, property):
        return [f for f in (obj.fget, obj.fset, obj.fdel) if f is not None]
    if isinstance(obj, types.MethodType):
        obj = obj.__func__
    if isinstance(obj, types.FunctionType):
        return [obj]
    return []


class CodeWalk:
    """Intention: one walk from a step's function down through our own code, hashing each function once."""

    def __init__(self) -> None:
        """Intention: what has been hashed, and what has been looked at (so each is walked once)."""
        self.hashed: dict[str, str] = {}
        self._seen: set[int] = set()

    def _key(self, fn: types.FunctionType) -> str:
        """Intention: the name a function is listed under: module and qualified name."""
        return f"{getattr(fn, '__module__', '?')}:{getattr(fn, '__qualname__', fn.__name__)}"

    def walk(self, root) -> "CodeWalk":
        """Intention: hash the root and everything of ours it reaches, breadth first, each once."""
        todo = list(self._starts(root))
        while todo:
            item = todo.pop(0)
            if id(item) in self._seen:
                continue
            self._seen.add(id(item))
            if isinstance(item, types.ModuleType):
                continue
            if isinstance(item, type):
                todo.extend(self._of_class(item))
                continue
            if not own_file(item.__code__.co_filename):
                continue
            self.hashed[self._key(item)] = code_digest(item.__code__)
            todo.extend(self._reached(item))
        return self

    def _starts(self, root) -> list:
        """Intention: a function, a class, or a callable object's __call__."""
        if isinstance(root, type):
            return [root]
        found = _plain(root)
        if found:
            return found
        call = getattr(type(root), "__call__", None)
        return _plain(call) + [type(root)]

    def _of_class(self, cls: type) -> list:
        """Intention: every function a class of ours defines itself (its bases are reached by name if used)."""
        mod = sys.modules.get(cls.__module__)
        if mod is None or not own_file(getattr(mod, "__file__", "") or ""):
            return []
        out = []
        for value in vars(cls).values():
            out.extend(_plain(value))
        out.extend(b for b in cls.__bases__ if b is not object)
        return out

    def _reached(self, fn: types.FunctionType) -> list:
        """Intention: what a function can call: names in its globals, our modules it imports, and their attributes
        under the names it uses."""
        names = _names(fn.__code__)
        glb = fn.__globals__
        mods = []
        out = self._own_class(fn)
        for name in names:
            value = glb.get(name)
            if value is None:
                value = sys.modules.get(name)
            if isinstance(value, types.ModuleType):
                if own_file(getattr(value, "__file__", "") or ""):
                    mods.append(value)
                continue
            if value is not None:
                out.extend(_plain(value) or ([value] if isinstance(value, type) else []))
        for name in names:  # "from warp2.x import y" leaves "warp2.x" and "y" in the names
            mod = sys.modules.get(name)
            if isinstance(mod, types.ModuleType) and own_file(getattr(mod, "__file__", "") or ""):
                mods.append(mod)
        for mod in mods:
            for name in names:
                value = getattr(mod, name, None)
                if isinstance(value, types.ModuleType):
                    continue
                if value is not None:
                    out.extend(_plain(value) or ([value] if isinstance(value, type) else []))
        return out

    def _own_class(self, fn: types.FunctionType) -> list:
        """Intention: a method calls its siblings through self, which no global name shows; so a method reaches the
        class it is defined in (and with it every method the class defines)."""
        parts = fn.__qualname__.split(".")
        if len(parts) < 2 or "<locals>" in parts:
            return []
        holder = sys.modules.get(fn.__module__)
        for part in parts[:-1]:
            holder = getattr(holder, part, None)
        return [holder] if isinstance(holder, type) else []

    def digest(self) -> str:
        """Intention: one hash for the whole build the step ran: every listed function and its hash, in order."""
        h = hashlib.sha256()
        for key in sorted(self.hashed):
            h.update(f"{key}={self.hashed[key]}\n".encode())
        return h.hexdigest()


def _python() -> str:
    """Intention: the interpreter that pins everything not walked."""
    return f"{platform.python_implementation()} {platform.python_version()}"


def _started() -> float:
    """Intention: this process's start time, as the system says it."""
    return float(psutil.Process(os.getpid()).create_time())


def _disk(root) -> dict:
    """Intention: the step module's file bytes as they are on disk NOW - labelled as a disk read, not as the load."""
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        path = sys.modules[root.__module__].__file__
        data = Path(path).read_bytes()
        return {"file": path, "sha256": hashlib.sha256(data).hexdigest(), "read_at": stamp,
                "is": f"disk, read at {stamp} - not proof of what was loaded"}
    except Exception as exc:
        return {"unread": repr(exc), "read_at": stamp}


def loaded_receipt(root) -> dict:
    """Intention: the child's "loaded" block. Never raises: a walk that fails says so, and the step still runs."""
    began = time.monotonic()
    try:
        walk = CodeWalk().walk(root)
        out = {"root": _root_name(root), "functions": len(walk.hashed), "hash": walk.digest(),
               "process_start": _started()}
    except Exception as exc:  # fault: ok the receipt says it is unread and why; the step must still run
        out = {"unread": repr(exc)}
    out.update({"what": "our own code the step calls, hashed in the child after import", "python": _python(),
                "pid": os.getpid(),
                "walk_seconds": round(time.monotonic() - began, 3), "disk": _disk(root)})
    return out


def _root_name(root) -> str:
    """Intention: the name the receipt is listed under: module and qualified name of the step's function or class,
    or of a callable object's class."""
    named = root if isinstance(root, (type, types.FunctionType)) else (_plain(root) or [type(root)])[0]
    return f"{getattr(named, '__module__', '?')}:{getattr(named, '__qualname__', repr(named))}"


def module_digest(module) -> dict:
    """Intention (Muse 3588's question): the runner hashes its own receipt writer as loaded, so a changed writer
    cannot silently change what "loaded" means. Every function and method the module defines itself."""
    walk = CodeWalk()
    for value in vars(module).values():
        if getattr(value, "__module__", None) != module.__name__:
            continue
        for fn in (_plain(value) if not isinstance(value, type) else walk._of_class(value)):
            if isinstance(fn, types.FunctionType):
                walk.hashed[walk._key(fn)] = code_digest(fn.__code__)
    return {"module": module.__name__, "functions": len(walk.hashed), "hash": walk.digest(), "pid": os.getpid()}
