# WARP3/warp2/store/small_kg/layout.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/layout.py
#  Used by   : warp2/store/small_kg/{build,kg,fold}.py.
#  Uses      : warp2/equation_book/kept_files.py, warp2/store/small_kg/names.py
#              (read_json).
#  Description:
#    WHERE THE SMALL KG IS, AND WHAT ITS BUILD SAID. The KG's record is held
#    small in the store's tags folder (tags/dehydrated/web_tagged: the book and
#    the corpus of entries). The small KG's own parts - what tells each tag the
#    facts it is part of - sit beside the book in small_kg/, every file kept by
#    function. layout.json says how far the record has been folded in (the last
#    segment and the last order number), how many facts there are, and where
#    each page of each part starts; it is written last, so a build that did not
#    finish is never read.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one. All of its files should be stored through ... compression by
#    function."
# ============================================================================
"""Where the record's small form and the small KG's parts are, and the build's own record."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.store.small_kg.names import read_json

FOLDER = "small_kg"
LAYOUT = "layout.json"
CURRENT = "current.json"
# Intention: the record's small form, inside the store folder - the web-tagged form, which holds every segment.
RECORD = ("tags", "dehydrated", "web_tagged")


def record_home(store_dir) -> Path:
    """Intention: where the record is held small (the book, done.json, the corpus) for this store folder."""
    return Path(store_dir).joinpath(*RECORD)


def folder(store_dir) -> Path:
    """Intention: where the small KG's builds are for this store folder."""
    return record_home(store_dir) / FOLDER


def current_build(store_dir) -> str:
    """Intention: the name of the build in use ("" when the small KG has not been built)."""
    return str(read_json(folder(store_dir) / CURRENT, {}).get("build") or "")


def build_folder(store_dir, build: str | None = None) -> Path:
    """Intention: the folder of a build - the one in use when none is named."""
    return folder(store_dir) / (build if build is not None else current_build(store_dir))


def read_layout(store_dir, build: str | None = None) -> dict:
    """Intention: what a finished build said - the one in use when none is named ({} when there is none)."""
    build = current_build(store_dir) if build is None else build
    return read_json(folder(store_dir) / build / LAYOUT, {}) if build else {}


def write_json(path, value) -> None:
    """Intention: a JSON file of the small KG, kept by function in place."""
    kept_files.write(Path(path), json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
