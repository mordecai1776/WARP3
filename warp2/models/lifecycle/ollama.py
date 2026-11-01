# WARP2/warp2/models/lifecycle/ollama.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/lifecycle/ollama.py
#  Used by   : warp2/models/lifecycle/{tend,pull,cold}.py.
#  Uses      : stdlib json, os, pathlib, urllib.
#  Description:
#    The few things asked of the local Ollama server: which models it holds and
#    how big, where a model's weights file is, pulling one, and deleting one.
#  User intention (Andrew, 2026-09-23): the fleet finds and drops models by
#    itself; Ollama is where most of this machine's models live.
# ============================================================================
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

DEFAULT = "http://127.0.0.1:11434"


def base_of(url: str) -> str:
    """Intention: a roster path like http://127.0.0.1:11434/api/chat, back to the server."""
    url = str(url or DEFAULT)
    return url.split("/api/")[0].rstrip("/") if "/api/" in url else url.rstrip("/")


class Ollama:
    """One Ollama server."""

    def __init__(self, base: str = DEFAULT, timeout: float = 10.0) -> None:
        """Intention: keep the server's base address and the time limit for calls to it."""
        self.base = base_of(base)
        self.timeout = float(timeout)

    def _call(self, path: str, body: dict | None = None, method: str = "") -> dict:
        """Intention: one request, JSON both ways."""
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method or ("POST" if data else "GET"),
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=self.timeout) as answer:
            text = answer.read().decode("utf-8", "replace")
        return json.loads(text) if text.strip() else {}

    def held(self) -> dict:
        """Every model the server holds, name -> size in bytes."""
        return {str(row.get("name")): int(row.get("size") or 0)
                for row in (self._call("/api/tags").get("models") or [])}

    def weights_file(self, name: str) -> str:
        """The GGUF blob a model runs from, read off its modelfile's FROM line."""
        said = self._call("/api/show", {"model": str(name)})
        for line in str(said.get("modelfile") or "").splitlines():
            if line.upper().startswith("FROM "):
                path = line[5:].strip()
                if Path(path).is_file():
                    return path
        return ""

    def delete(self, name: str) -> None:
        """Intention: only ever called after the weights were kept cold (warp2/models/lifecycle/cold.py)."""
        self._call("/api/delete", {"model": str(name)}, method="DELETE")

    def pull(self, name: str, say) -> dict:
        """Pull a model, calling `say` with every progress line. Returns the last line."""
        data = json.dumps({"model": str(name), "stream": True}).encode("utf-8")
        request = urllib.request.Request(self.base + "/api/pull", data=data, method="POST",
                                         headers={"Content-Type": "application/json"})
        last = {}
        with urllib.request.urlopen(request, timeout=max(self.timeout, 600.0)) as answer:
            for raw in answer:
                if raw.strip():
                    last = json.loads(raw.decode("utf-8", "replace"))
                    say(last)
        return last


def store_folder() -> Path:
    """Intention: where Ollama keeps its files, for measuring free space — its own setting first."""
    home = os.environ.get("OLLAMA_MODELS")
    return Path(home) if home else Path.home() / ".ollama" / "models"
