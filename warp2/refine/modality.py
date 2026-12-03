# WARP3/warp2/refine/modality.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/modality.py
#  Used by   : warp2/refine/rows.py (what media a row carries),
#              warp2/refine/refinery.py (every row given features the learner
#              can read, whatever its modality; what could not be read is
#              reported and asked for).
#  Uses      : PIL (images), stdlib hashlib, io, json, math, pathlib, urllib.
#              warp2/tags/media/pictures.py (open_picture - a picture is opened
#              from its small form first; BUILD_LOG 1591c);
#  Description:
#    Every modality turned into something the refinery's learner can read.
#    Text is read as it is. Numbers become one token per field and size.
#    An image becomes the colours of a 4×4 grid and its shape. A modality with
#    no reader yet (audio, video, or anything new) becomes only its kind and
#    format — coarse, but not dropped — and is named as MISSING, so the warp
#    can go and get or make a reader for it.
#  User intention (Andrew, 2026-09-23): "make sure it looks up datasets for all
#    modalities and if it doesn't have the things for it it should try to
#    make it." His Eye brief (2026-09-19): universal adapters for input and
#    output, "but only where needed".
# ============================================================================
from __future__ import annotations
from warp2.tags.media.pictures import open_picture

import hashlib
import io
import json
import math
import urllib.request
from pathlib import Path

# Intention: the hub's own modality tags, searched one by one; "" is the
# unfiltered search, which is mostly text.
MODALITIES = ("", "text", "image", "audio", "video", "tabular")

_IMAGE = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff")
_AUDIO = (".wav", ".flac", ".mp3", ".ogg", ".m4a", ".opus")
_VIDEO = (".mp4", ".webm", ".mov", ".avi", ".mkv")


def plain_src(src: str) -> str:
    """Intention: a media address without its query — the hub signs each link anew, so only the part before `?` says which file it is."""
    return str(src or "").split("?", 1)[0]


def kind_of(item: dict) -> str:
    """Intention: what one media item is, from its declared type, else its file ending, else its shape."""
    declared = str(item.get("type") or "")
    if "/" in declared:
        return declared.split("/", 1)[0]
    src = str(item.get("src") or item.get("path") or "").lower().split("?", 1)[0]
    for kind, ends in (("image", _IMAGE), ("audio", _AUDIO), ("video", _VIDEO)):
        if src.endswith(ends):
            return kind
    if "height" in item and "width" in item:
        return "image"
    return "file"


def media_of(raw) -> list:
    """Every media item a row carries — the hub's {src, …} values, however deep — as {kind, src}."""
    found = []

    def walk(value):
        """Intention: go through a row's dicts, lists and strings and collect every image, audio or
        video item found.
        """
        if isinstance(value, dict):
            if value.get("src") or value.get("path") and str(value.get("path")).lower().endswith(_IMAGE + _AUDIO + _VIDEO):
                found.append({"kind": kind_of(value), "src": str(value.get("src") or value.get("path"))})
                return
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
        elif isinstance(value, str) and value.lower().endswith(_IMAGE + _AUDIO + _VIDEO) and len(value) < 500:
            found.append({"kind": kind_of({"src": value}), "src": value})

    walk(raw)
    return found


def numbers_of(raw) -> dict:
    """Intention: a row's top-level numbers, the tabular part of it."""
    if not isinstance(raw, dict):
        return {}
    return {str(k): float(v) for k, v in raw.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def number_tokens(numbers: dict) -> str:
    """Intention: one token per field and order of size — 3.2 and 3.9 read alike, 3 and 3000 do not."""
    out = []
    for key, value in sorted(numbers.items()):
        size = "0" if value == 0 else f"{'m' if value < 0 else 'p'}{round(math.log10(abs(value)) * 2)}"
        out.append(f"num_{key}_{size}")
    return " ".join(out)


class Readers:
    """The readers the refinery has, and the kinds it does not have one for yet."""

    def __init__(self, state_dir, fetch=None) -> None:
        """Intention: keep the media folder, the fetcher, and the kinds still missing a reader."""
        self.home = Path(state_dir) / "refine" / "media"
        self.fetch = fetch or _fetch
        self.missing: dict = {}

    def tokens(self, row: dict) -> str:
        """Everything a row carries beyond its text, as tokens: its numbers and its media."""
        said = [number_tokens(row.get("numbers") or {})]
        for item in row.get("media") or []:
            reader = getattr(self, f"_{item['kind']}", None)
            if reader is None:
                # Intention: NOT DROPPED, AND ASKED FOR. The kind and format
                # still say something; that no reader exists is counted.
                self.missing[item["kind"]] = self.missing.get(item["kind"], 0) + 1
                ending = item["src"].lower().split("?", 1)[0].rsplit(".", 1)[-1][:5]
                said.append(f"{item['kind']}_{ending}")
                continue
            said.append(reader(item["src"]))
        return " ".join(s for s in said if s)

    def _image(self, src: str) -> str:
        """An image as its shape and the colours of a 4×4 grid, read once and kept.

        Intention: THE SMALLEST READING OF A PICTURE that still tells two apart:
        each cell's colour at four levels a channel, plus how wide and how big
        it is. Kept by the source's hash, so a picture is fetched once.
        """
        key = hashlib.sha256(plain_src(src).encode("utf-8")).hexdigest()[:24]
        kept = self.home / f"{key}.txt"
        if kept.is_file():
            return kept.read_text(encoding="utf-8")
        try:
            from PIL import Image
            data = Path(src).read_bytes() if Path(src).is_file() else self.fetch(src)
            with open_picture(io.BytesIO(data)) as image:
                width, height = image.size
                grid = image.convert("RGB").resize((4, 4))
                cells = [f"img{i}_{r // 64}{g // 64}{b // 64}" for i, (r, g, b) in enumerate(grid.getdata())]
            shape = f"img_aspect{round(math.log2(max(1, width) / max(1, height)))} img_size{round(math.log2(max(1, width * height)))}"
            said = " ".join(cells + [shape])
        except Exception:
            self.missing["image_unreadable"] = self.missing.get("image_unreadable", 0) + 1
            return "image_unreadable"
        self.home.mkdir(parents=True, exist_ok=True)
        kept.write_text(said, encoding="utf-8")
        return said


def _fetch(src: str, timeout: float = 15.0) -> bytes:
    """Intention: one media file's bytes from the web."""
    with urllib.request.urlopen(src, timeout=timeout) as answer:
        return answer.read()


def dumps(missing: dict) -> str:
    """Intention: the missing kinds, most wanted first, for a manifest or a message."""
    return json.dumps(dict(sorted(missing.items(), key=lambda kv: -kv[1])))
