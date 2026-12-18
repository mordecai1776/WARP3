# WARP3/warp2/house/fetch_model.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/fetch_model.py
#  Used by   : GET_PICTURE_MODEL.bat, GET_PICTURE_READER.bat (python -m
#              warp2.house.fetch_model <repo> <folder> [file patterns]).
#  Uses      : huggingface_hub (model_info, snapshot_download);
#              warp2/record/kept_file.py; stdlib sys, pathlib.
#  Description:
#    A MODEL FETCHED FOR THE HOUSE, ONLY WITH A LICENCE THAT LETS IT BE USED.
#    The repository's licence is read from its card first; a repository with
#    no licence, or one not on the list below, is refused and nothing is
#    downloaded. Only what the house loads is taken: the configs, the
#    tokenizer, and the weights - WHICHEVER WEIGHTS THAT REPOSITORY HAS. The
#    repository's own file list decides: half-size weights alone when it has
#    them (the smallest download that still answers), else every safetensors
#    file it holds, however its shards are named, else its older .bin files.
#    Nothing is refused for its size: the house reads a layer at a time from
#    the small form, so a model larger than this machine still answers
#    (warp2/room/by_the_layer.py, warp2/house/held_small/book_linear.py).
#    Where it came from (the repository, its licence, its author, when, and
#    which files were wanted) is kept beside it in warp2_source.json.
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama and
#    comfy could inside the warp" - chosen: SD 1.5. Standing rule: the fetcher
#    refuses repositories with no licence and records source, licence and
#    author. (BUILD_LOG 1484.)
#    2026-12-17 20:45: "Then we need to change the house to take bigger models
#    and have it work like deepseek in air llm ways." 20:47: "Build it to be
#    able to take anything and judge by the layer."
# ============================================================================
"""A model fetched for the house - refused without a licence that lets it be used, kept with where it came from."""
from __future__ import annotations

import sys
import time
from pathlib import Path

# Intention: licences (as Hugging Face names them) that let a model be used here.
OPEN_LICENCES = frozenset({"mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "openrail", "openrail++",
                           "creativeml-openrail-m", "bigscience-openrail-m", "cc-by-4.0", "cc0-1.0"})

# Intention: what the house loads from a diffusers or transformers folder besides its weights.
BESIDE = ["*.json", "*.txt", "*.model"]

# Intention: the weight namings looked for, smallest download first - the first kind a repository has is the kind
# taken, so nothing is downloaded twice and no naming of shards is left behind.
WEIGHTS_WANTED = ["*fp16.safetensors", "*.safetensors", "*.bin", "*.pt"]

# Intention: what is taken from a repository whose own file list cannot be read - every safetensors naming.
TAKEN = BESIDE + ["*.safetensors"]


class Refused(RuntimeError):
    """Intention: a repository not fetched, and why."""


def licence_of(info) -> str:
    """Intention: the repository's licence as its card names it; "" when it names none."""
    card = getattr(info, "card_data", None) or getattr(info, "cardData", None) or {}
    found = card.get("license") if isinstance(card, dict) else getattr(card, "license", None)
    return str(found or "").lower()


def named_files(info) -> list:
    """Intention: the file names a repository holds, as its card lists them; empty when it lists none."""
    found = []
    for item in (getattr(info, "siblings", None) or []):
        name = getattr(item, "rfilename", None)
        if name is None and isinstance(item, dict):
            name = item.get("rfilename")
        if name:
            found.append(str(name))
    return found


def weights_wanted(names) -> list:
    """Intention: the one weight naming to take from this repository - the first kind it has, smallest first.
    With nothing recognised (or no file list), every safetensors naming is asked for, so a repository that
    names its shards in a way nobody foresaw is still taken whole."""
    from fnmatch import fnmatch
    for pattern in WEIGHTS_WANTED:
        if any(fnmatch(name, pattern) or fnmatch(name.rsplit("/", 1)[-1], pattern) for name in names):
            return [pattern]
    return ["*.safetensors"]


def fetch(repo: str, folder, hub=None, taken=None) -> dict:
    """Intention: the repository checked, then fetched into `folder` with its record; Refused without an open licence.
    `taken` names the files wanted when they are not the usual ones (BUILD_LOG 1485)."""
    asked = list(taken or [])
    from warp2.record.kept_file import write_kept
    if hub is None:
        import huggingface_hub as hub
    info = hub.model_info(repo)
    licence = licence_of(info)
    if licence not in OPEN_LICENCES:
        raise Refused(f"{repo}: licence {licence or 'none'!r} is not one that lets it be used here")
    # Intention (Andrew 2026-12-17, "take anything"): the repository's own file list says which weights it has, so
    # a repository with no fp16 copy is taken by whatever naming it does use instead of coming back with no weights.
    taken = asked or (BESIDE + weights_wanted(named_files(info)))
    folder = Path(folder)
    hub.snapshot_download(repo_id=repo, local_dir=str(folder), allow_patterns=taken)
    record = {"source": f"https://huggingface.co/{repo}", "licence": licence,
              "author": str(getattr(info, "author", "") or repo.split("/")[0]),
              "fetched": time.strftime("%Y-%m-%d %H:%M:%S"), "taken": taken}
    write_kept(folder / "warp2_source.json", record, indent=1)
    return record


def main(argv=None) -> int:
    """Intention: the .bat's door - says what was fetched, or why not."""
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        said = fetch(argv[0], argv[1], taken=argv[2:])
    except Refused as exc:
        print(f"Not fetched: {exc}")
        return 1
    print(f"Fetched {argv[0]} ({said['licence']}, by {said['author']}) into {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
