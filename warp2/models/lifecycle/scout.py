# WARP3/warp2/models/lifecycle/scout.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/scout.py
#  Used by   : warp2/models/lifecycle/tend.py.
#  Uses      : the Hugging Face Hub API (public, read-only); stdlib json,
#              urllib.
#  Description:
#    Finds GGUF models on the Hugging Face Hub that this machine could run and
#    has not tried, most-downloaded first, and names each the way Ollama pulls
#    it: hf.co/<repo>:<quant>.
#  User intention (Andrew, 2026-09-23): "look for new models to add in the mix".
# ============================================================================
from __future__ import annotations

import json
import urllib.parse
import urllib.request

HUB = "https://huggingface.co/api/models"

# Intention: the quantisation Ollama itself picks by default, then the next
# smaller and larger ones. A repo with none of these is skipped.
QUANTS = ("Q4_K_M", "Q4_K_S", "Q5_K_M", "Q3_K_M", "Q6_K", "Q8_0")

# Intention: what to search for, by the kind of work the fleet is weakest at.
# Code work is most of what the warp does; "instruct" is the general fallback.
TERMS = {"build": "coder", "test": "coder", "revise": "coder", "connect": "coder",
         "practice": "instruct", "describe": "vision", "": "instruct"}


def _get(url: str, timeout: float) -> object:
    """Intention: one bounded read of a public endpoint."""
    request = urllib.request.Request(url, headers={"User-Agent": "WARP3-Scout/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.loads(answer.read(4 * 1024 * 1024).decode("utf-8", "replace"))


class Scout:
    """Candidates the machine could run, from the Hub."""

    def __init__(self, timeout: float = 15.0, get=None) -> None:
        """Intention: keep the time limit and the function used to fetch from the Hub (swappable for tests)."""
        self.timeout = float(timeout)
        self.get = get or (lambda url: _get(url, self.timeout))

    def term_for(self, weakest_kind: str) -> str:
        """Intention: the search word for the kind of work that most needs a better model."""
        return TERMS.get(str(weakest_kind or ""), TERMS[""])

    def weights(self, repo: str) -> tuple:
        """The quant tag and file size to pull from this repo, or ("", 0)."""
        files = self.get(f"{HUB}/{urllib.parse.quote(repo, safe='/')}/tree/main")
        sized = {}
        for row in files if isinstance(files, list) else []:
            path = str(row.get("path") or "")
            if not path.lower().endswith(".gguf"):
                continue
            size = int((row.get("lfs") or {}).get("size") or row.get("size") or 0)
            for quant in QUANTS:
                if quant.lower() in path.lower() and quant not in sized:
                    sized[quant] = size
        for quant in QUANTS:
            if sized.get(quant):
                return quant, sized[quant]
        return "", 0

    def find(self, term: str, budget_bytes: int, known: set, most: int = 1) -> list:
        """Up to `most` untried candidates whose weights fit the budget.

        Intention: MOST-DOWNLOADED FIRST. It is the only reading of quality the
        Hub gives before a model has been tried, and it is only used to decide
        what to TRY — whether it stays is decided by its own measured work.
        """
        query = urllib.parse.urlencode({"search": term, "filter": "gguf", "sort": "downloads",
                                        "direction": "-1", "limit": "40"})
        found = []
        for row in self.get(f"{HUB}?{query}") or []:
            repo = str(row.get("id") or row.get("modelId") or "")
            if not repo or any(repo.lower() in str(k).lower() for k in known):
                continue
            quant, size = self.weights(repo)
            if not quant or not size or size > int(budget_bytes):
                continue
            name = f"hf.co/{repo}:{quant}"
            if name in known:
                continue
            found.append({"name": name, "repo": repo, "quant": quant, "bytes": size,
                          "downloads": int(row.get("downloads") or 0), "term": term})
            if len(found) >= int(most):
                break
        return found
