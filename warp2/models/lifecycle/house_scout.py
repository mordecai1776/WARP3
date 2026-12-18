# WARP3/warp2/models/lifecycle/house_scout.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/house_scout.py
#  Used by   : warp2/models/lifecycle/tend.py (the fleet's turn, while only
#              internal models are used).
#  Uses      : the Hugging Face Hub API (public, read-only);
#              warp2/house/fetch_model.py (OPEN_LICENCES, weights_wanted - the
#              same licence rule and the same choice of weights the fetcher
#              itself makes); warp2/models/lifecycle/scout.py (TERMS, _get);
#              stdlib json, re, urllib.
#  Description:
#    MODELS THE HOUSE ITSELF COULD RUN, FOUND ON THE HUB AND JUDGED BY THE
#    LAYER. The older scout looks for GGUF files for Ollama and refuses a
#    model whose whole file is bigger than the card; the house holds no GGUF
#    and never holds a whole model at once, so neither test fits it. This one:
#      - takes only a licence the fetcher would accept (the same frozen set),
#        so nothing is found that would be refused at the door;
#      - takes only an architecture THIS TREE CAN ACTUALLY LOAD: the
#        repository's own config.json names its model type, and a type the
#        installed transformers does not know cannot be loaded at all. Found
#        the hard way on 2026-12-18: Qwen3.5-9B was fetched whole, 18 GB, and
#        then refused with "Transformers does not recognize this architecture"
#        (`qwen3_5`, transformers 4.57.6). One small read of config.json
#        before a download now answers that;
#      - asks for the weights the fetcher would ask for (weights_wanted), so a
#        repository is sized by the files that would actually be downloaded;
#      - JUDGES BY THE LAYER: no single layer can be bigger than the shard
#        that holds it, so a repository whose BIGGEST SHARD fits the room is
#        one whose every layer fits the room - and that is the only size the
#        house ever holds at once, since each layer's weight is read only
#        while it computes (warp2/house/held_small/book_linear.py);
#      - checks the whole download against the disk, which is the one place
#        the whole model does have to fit.
#    Most-downloaded first, the same as the older scout, and for the same
#    reason: it is the only reading of quality the Hub gives before a model has
#    been tried, and it only decides what to TRY.
#  User intention (Andrew, 2026-12-17 20:14): "We should have the ability to
#    run models from the warp itself instead of Ollama, and that should be
#    cycling through models." 20:47: "Build it to be able to take anything and
#    judge by the layer." 2026-09-23: "look for new models to add in the mix
#    and try with everything along with a system to remove models that are
#    deemed not worthy to keep."
# ============================================================================
"""Models the house could run, found on the Hub, each judged by its biggest layer and not by its whole size."""
from __future__ import annotations

import re
import urllib.parse

from warp2.models.lifecycle.scout import HUB, TERMS, _get

# Intention: how many search results are read in one look. What is taken is judged after, one by one.
A_PAGE = 40  # fault: ok a page of search results from the Hub, not a limit on what may be taken

# Intention: how a licence is named among a search result's tags.
LICENCE_TAG = re.compile(r"^license:(.+)$")


def house_name(repo: str) -> str:
    """Intention: the folder name a repository is kept under - its own last part, as a plain name."""
    last = str(repo).rsplit("/", 1)[-1].strip()
    return re.sub(r"[^A-Za-z0-9._-]+", "-", last).strip("-.").lower() or "model"


class HouseScout:
    """Candidates the house itself could run, from the Hub."""

    def __init__(self, timeout: float = 15.0, get=None) -> None:
        """Intention: the time limit and how the Hub is read (a test gives its own)."""
        self.timeout = float(timeout)
        self.get = get or (lambda url: _get(url, self.timeout))

    def kind_of(self, repo: str) -> str:
        """Intention: the model type the repository's own config.json names; "" when it names none or cannot be
        read. One small read, before any weights are downloaded."""
        said = self.get(f"https://huggingface.co/{urllib.parse.quote(repo, safe='/')}/resolve/main/config.json")
        if not isinstance(said, dict):
            return ""
        return str(said.get("model_type") or "")

    @staticmethod
    def known_here(kind: str) -> bool:
        """Intention: whether the transformers this tree has installed knows that model type. A type it does not
        know cannot be loaded, however open its licence and however well its layers fit."""
        if not kind:
            return False
        try:
            from transformers.models.auto.configuration_auto import CONFIG_MAPPING_NAMES
        except ImportError:  # fault: ok - with no transformers nothing here can be judged, so nothing is refused
            return True
        return str(kind) in CONFIG_MAPPING_NAMES

    def term_for(self, weakest_kind: str) -> str:
        """Intention: the search word for the kind of work that most needs a better model - the fleet's own words."""
        return TERMS.get(str(weakest_kind or ""), TERMS[""])

    @staticmethod
    def licence_in(row) -> str:
        """Intention: the licence a search result names among its tags; "" when it names none."""
        if not isinstance(row, dict):
            return ""
        said = ((row.get("cardData") or {}).get("license") if isinstance(row.get("cardData"), dict) else None)
        if said:
            return str(said).lower()
        for tag in (row.get("tags") or []):
            found = LICENCE_TAG.match(str(tag))
            if found:
                return found.group(1).strip().lower()
        return ""

    def licence_of(self, repo: str, row) -> str:
        """Intention: the licence from the search result when it gives one, else from the repository's own page."""
        said = self.licence_in(row)
        if said:
            return said
        return self.licence_in(self.get(f"{HUB}/{urllib.parse.quote(repo, safe='/')}"))

    def weights(self, repo: str) -> dict:
        """Intention: what would be downloaded from this repository and how big its parts are:
        {"taken", "bytes", "biggest"} - the patterns the fetcher would ask for, the whole download, and the
        biggest single file in it, which no layer inside it can exceed."""
        from fnmatch import fnmatch
        from warp2.house.fetch_model import weights_wanted
        rows = self.get(f"{HUB}/{urllib.parse.quote(repo, safe='/')}/tree/main")
        names = [str(row.get("path") or "") for row in (rows if isinstance(rows, list) else [])]
        taken = weights_wanted(names)
        whole, biggest = 0, 0
        for row in (rows if isinstance(rows, list) else []):
            path = str(row.get("path") or "")
            if not any(fnmatch(path, one) or fnmatch(path.rsplit("/", 1)[-1], one) for one in taken):
                continue
            size = int((row.get("lfs") or {}).get("size") or row.get("size") or 0)
            whole += size
            biggest = max(biggest, size)
        return {"taken": taken, "bytes": whole, "biggest": biggest}

    def find(self, term: str, layer_room: int, disk_free: int, known: set, most: int = 1) -> list:
        """Intention: up to `most` untried repositories the house could take - an open licence, every layer inside
        the room (judged by the biggest shard), and the whole download inside the disk."""
        from warp2.house.fetch_model import OPEN_LICENCES
        query = urllib.parse.urlencode({"search": term, "filter": "safetensors", "sort": "downloads",
                                        "direction": "-1", "limit": str(A_PAGE)})
        found = []
        for row in self.get(f"{HUB}?{query}") or []:
            repo = str(row.get("id") or row.get("modelId") or "")
            name = house_name(repo)
            if not repo or name in known or any(repo.lower() == str(k).lower() for k in known):
                continue
            licence = self.licence_of(repo, row)
            if licence not in OPEN_LICENCES:
                continue
            # Intention: one small read before gigabytes - an architecture this tree cannot load is no candidate.
            kind = self.kind_of(repo)
            if not self.known_here(kind):
                continue
            sized = self.weights(repo)
            if not sized["bytes"] or not sized["biggest"]:
                continue
            if sized["biggest"] > int(layer_room) or sized["bytes"] > int(disk_free):
                continue
            found.append({"name": name, "repo": repo, "licence": licence, "kind": kind, "term": term,
                          "taken": sized["taken"], "bytes": sized["bytes"], "biggest": sized["biggest"],
                          "downloads": int(row.get("downloads") or 0)})
            if len(found) >= int(most):
                break
        return found
