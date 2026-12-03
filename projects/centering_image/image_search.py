# WARP3/projects/centering_image/image_search.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/image_search.py
#  Used by   : projects/centering_image/experiment.py; warp2/ask/media.py,
#              visual.py, eye_trainer.py, dedup.py;
#              warp2/train/dataset_curator.py; and their tests.
#  Uses      : Wikimedia Commons API, Wikipedia API, Openverse API, Pillow,
#              stdlib.
#  Description:
#    Multi-source reference acquisition with duplicate filtering and research
#    options. Found pictures are kept at full size.
#  User intention (Andrew, 2026-09-08):
#    "and we need more options for image search and research."
#    "there needs to be a system to look for ducplicates"
#    And references at full resolution (2026-10-09, fix 3.9, check B12).
# ============================================================================
from __future__ import annotations

import hashlib
import io
import json
import logging
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Mapping, Sequence
from PIL import Image

_DEFAULT_USER_AGENT = "CenteringImageResearch/0.2 (local experimental image model; multi-source)"


# Intention (2026-10-09, fix 3.9, check B12): a found picture kept at the
# size it was published — every source was cut down to 768 px. Kept as an
# RGB PNG, as before; PIL's own guard still refuses a decompression bomb.
def _saved_whole(raw: bytes, path: Path) -> tuple[int, int]:
    """Save the picture in `raw` to `path` at full size; its (width, height)."""
    with Image.open(io.BytesIO(raw)) as image:
        rgb = image.convert("RGBA").convert("RGB") if image.mode == "P" else image.convert("RGB")
        rgb.save(path)
        return image.size


class CommonsSearch:
    """Search public images on Wikimedia Commons without an API key."""

    def __init__(self, timeout: int = 20, limit: int = 2) -> None:
        self.timeout, self.limit = timeout, limit

    def fetch(self, tag: Mapping[str, Any], destination: Path | str) -> list[dict[str, Any]]:
        """Download a bounded set for reader verification, retaining attribution metadata."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        query = tag.get("name") or str(tag)
        params = dict(
            action="query",
            format="json",
            generator="search",
            gsrsearch=query,
            gsrnamespace=6,
            gsrlimit=self.limit,
            prop="imageinfo",
            iiprop="url|extmetadata",
        )
        url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
        headers = {"User-Agent": _DEFAULT_USER_AGENT}
        found: list[dict[str, Any]] = []

        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=self.timeout) as response:
                data = json.load(response)
        except Exception as exc:
            return [{"error": f"Commons query failed: {exc}", "query": query}]

        for page in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
            info = next(iter(page.get("imageinfo", [])), {})
            # Intention (2026-10-09, fix 3.9, check B12): the original, not a 384 px thumbnail.
            image_url = info.get("url") or info.get("thumburl")
            if not image_url:
                continue
            host = urllib.parse.urlparse(image_url).hostname or ""
            if not (host.endswith(".wikimedia.org") and image_url.startswith("https://")):
                continue
            try:
                with urllib.request.urlopen(urllib.request.Request(image_url, headers=headers), timeout=self.timeout) as response:
                    raw = response.read()
                identity = hashlib.sha256(raw).hexdigest()[:20]
                path = destination / f"{identity}.png"
                w, h = _saved_whole(raw, path)
                metadata = dict(
                    image_path=str(path.resolve()),
                    url=image_url,
                    source_page=info.get("descriptionurl"),
                    title=page.get("title", ""),
                    attribution=info.get("extmetadata", {}),
                    query=query,
                    source="commons",
                    width=w,
                    height=h,
                )
                path.with_suffix(".source.json").write_text(json.dumps(metadata), encoding="utf-8")
                found.append(metadata)
            except Exception as exc:
                found.append({"error": str(exc), "url": image_url, "title": page.get("title", "")})
        return found


class WikipediaSearch:
    """Search Wikipedia for curated encyclopedic article media."""

    def __init__(self, timeout: int = 20, limit: int = 2) -> None:
        self.timeout, self.limit = timeout, limit

    def fetch(self, tag: Mapping[str, Any], destination: Path | str) -> list[dict[str, Any]]:
        """Fetch article lead images and related diagrams from Wikipedia."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        query = tag.get("name") or str(tag)
        headers = {"User-Agent": _DEFAULT_USER_AGENT}

        # Query Wikipedia search for matching articles and their pageimages
        params = dict(
            action="query",
            format="json",
            generator="search",
            gsrsearch=query,
            gsrlimit=self.limit,
            prop="pageimages|info",
            piprop="original|thumbnail",
            pithumbsize=600,
            inprop="url",
        )
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        found: list[dict[str, Any]] = []

        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=self.timeout) as response:
                data = json.load(response)
        except Exception as exc:
            return [{"error": f"Wikipedia query failed: {exc}", "query": query}]

        pages = data.get("query", {}).get("pages", {}).values()
        for page in sorted(pages, key=lambda p: p.get("index", 0)):
            pinfo = page.get("original") or page.get("thumbnail") or {}
            img_url = pinfo.get("source")
            if not img_url or not img_url.startswith("https://"):
                continue
            try:
                with urllib.request.urlopen(urllib.request.Request(img_url, headers=headers), timeout=self.timeout) as response:
                    raw = response.read()
                identity = hashlib.sha256(raw).hexdigest()[:20]
                path = destination / f"wiki_{identity}.png"
                w, h = _saved_whole(raw, path)
                metadata = dict(
                    image_path=str(path.resolve()),
                    url=img_url,
                    source_page=page.get("fullurl") or page.get("canonicalurl", ""),
                    title=f"Wikipedia: {page.get('title', '')}",
                    attribution={"License": {"value": "CC-BY-SA / Public Domain"}, "Artist": {"value": "Wikipedia Contributor"}},
                    query=query,
                    source="wikipedia",
                    width=w,
                    height=h,
                )
                path.with_suffix(".source.json").write_text(json.dumps(metadata), encoding="utf-8")
                found.append(metadata)
            except Exception as exc:
                found.append({"error": str(exc), "url": img_url, "title": page.get("title", "")})
        return found


class OpenverseSearch:
    """Search Openverse (Creative Commons, museums, cultural archives) for open-licensed images."""

    def __init__(self, timeout: int = 20, limit: int = 2) -> None:
        self.timeout, self.limit = timeout, limit

    def fetch(self, tag: Mapping[str, Any], destination: Path | str) -> list[dict[str, Any]]:
        """Fetch Creative Commons images from Openverse."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        query = tag.get("name") or str(tag)
        headers = {"User-Agent": _DEFAULT_USER_AGENT}

        params = dict(
            q=query,
            page_size=min(self.limit, 20),
            license_type="commercial,modification",
        )
        url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(params)
        found: list[dict[str, Any]] = []

        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=self.timeout) as response:
                data = json.load(response)
        except Exception as exc:
            return [{"error": f"Openverse query failed: {exc}", "query": query}]

        results = data.get("results", [])
        for item in results:
            img_url = item.get("url") or item.get("thumbnail")
            if not img_url or not img_url.startswith("https://"):
                continue
            try:
                with urllib.request.urlopen(urllib.request.Request(img_url, headers=headers), timeout=self.timeout) as response:
                    raw = response.read()
                identity = hashlib.sha256(raw).hexdigest()[:20]
                path = destination / f"open_{identity}.png"
                w, h = _saved_whole(raw, path)
                metadata = dict(
                    image_path=str(path.resolve()),
                    url=img_url,
                    source_page=item.get("foreign_landing_url") or item.get("creator_url", ""),
                    title=item.get("title", f"Openverse Image {identity[:6]}"),
                    attribution={"License": {"value": item.get("license", "CC")}, "Artist": {"value": item.get("creator", "Unknown")}},
                    query=query,
                    source="openverse",
                    width=w,
                    height=h,
                )
                path.with_suffix(".source.json").write_text(json.dumps(metadata), encoding="utf-8")
                found.append(metadata)
                if len(found) >= self.limit:
                    break
            except Exception as exc:
                found.append({"error": str(exc), "url": img_url, "title": item.get("title", "")})
        return found


class LocalCatalogSearch:
    """Search locally stored images and existing reference photos by keyword or topic."""

    def __init__(self, search_dirs: Sequence[Path | str] | None = None, limit: int = 5) -> None:
        self.search_dirs = [Path(d) for d in (search_dirs or [])]
        self.limit = limit

    def fetch(self, tag: Mapping[str, Any], destination: Path | str | None = None) -> list[dict[str, Any]]:
        query = (tag.get("name") or str(tag)).lower().strip()
        tokens = [t for t in query.split() if len(t) > 1]
        found: list[dict[str, Any]] = []

        for base_dir in self.search_dirs:
            # Intention (BUILD_LOG 1601c): the folder's pictures as the small form names them - its files and the
            # ones whose originals were sent to deep storage.
            for img_file in _pictures_in(base_dir):
                if img_file.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
                    continue
                name_lower = img_file.stem.lower().replace("_", " ").replace("-", " ")
                matches = sum(tok in name_lower for tok in tokens) if tokens else 1
                if matches > 0:
                    try:
                        with _open_picture(img_file) as im:
                            w, h = im.size
                        found.append({
                            "image_path": str(img_file.resolve()),
                            "title": img_file.stem,
                            "query": query,
                            "source": "local",
                            "width": w,
                            "height": h,
                            "matches": matches,
                        })
                    except Exception:  # Intention: a file the image library cannot open is not a usable picture; it is left out of the local results.
                        pass
        # Rank by token match count
        found.sort(key=lambda r: r.get("matches", 0), reverse=True)
        return found[:self.limit]


class MultiSourceSearch:
    """Unified search aggregator supporting multi-provider querying, filtering, and deduplication.

    User intention (Andrew, 2026-09-08):
    "and we need more options for image search and research."
    "there needs to be a system to look for ducplicates"
    """

    AVAILABLE_PROVIDERS = ("commons", "wikipedia", "openverse", "local")

    def __init__(self,
                 providers: Sequence[str] | None = None,
                 timeout: int = 15,
                 limit: int = 3,
                 deduplicate: bool = True,
                 orientation: str = "any",
                 min_resolution: int = 0,
                 local_dirs: Sequence[Path | str] | None = None) -> None:
        """
        Args:
            providers: Sequence of provider names ('commons', 'wikipedia', 'openverse', 'local')
                       or None for all online providers.
            timeout: Network request timeout per source in seconds.
            limit: Maximum total results to return across providers.
            deduplicate: If True, uses ImageDeduplicator to prune exact and near-duplicates.
            orientation: 'any' | 'landscape' | 'portrait' | 'square'.
            min_resolution: Minimum width or height in pixels.
        """
        self.providers = list(providers) if providers else ["commons", "wikipedia"]
        self.timeout = timeout
        self.limit = limit
        self.deduplicate = deduplicate
        self.orientation = orientation.lower()
        self.min_resolution = min_resolution
        self.local_dirs = local_dirs or []

    def fetch(self, tag: Mapping[str, Any], destination: Path | str) -> list[dict[str, Any]]:
        """Fetch candidates across all active providers, apply filters, and deduplicate."""
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        per_provider_limit = max(1, (self.limit // max(1, len(self.providers))) + 1)
        raw_results: list[dict[str, Any]] = []

        # 1. Fetch from requested sources
        for prov in self.providers:
            prov_lower = prov.lower().strip()
            try:
                if prov_lower == "commons":
                    s = CommonsSearch(timeout=self.timeout, limit=per_provider_limit)
                    raw_results.extend(s.fetch(tag, destination))
                elif prov_lower == "wikipedia":
                    s = WikipediaSearch(timeout=self.timeout, limit=per_provider_limit)
                    raw_results.extend(s.fetch(tag, destination))
                elif prov_lower == "openverse":
                    s = OpenverseSearch(timeout=self.timeout, limit=per_provider_limit)
                    raw_results.extend(s.fetch(tag, destination))
                elif prov_lower == "local":
                    s = LocalCatalogSearch(search_dirs=self.local_dirs, limit=per_provider_limit)
                    raw_results.extend(s.fetch(tag, destination))
            except Exception as exc:
                raw_results.append({"error": f"Provider {prov} failed: {exc}", "source": prov})

        # 2. Filter errors and check files
        valid_items: list[dict[str, Any]] = []
        for item in raw_results:
            if item.get("error") or not item.get("image_path"):
                continue
            p = Path(item["image_path"])
            if not _is_there(p):
                continue

            # Check min resolution filter
            w = item.get("width", 0)
            h = item.get("height", 0)
            if self.min_resolution > 0 and (w < self.min_resolution or h < self.min_resolution):
                continue

            # Check orientation filter
            if self.orientation == "landscape" and w < h:
                continue
            if self.orientation == "portrait" and h < w:
                continue
            if self.orientation == "square" and abs(w - h) > (max(w, h) * 0.15):
                continue

            valid_items.append(item)

        # 3. Deduplicate across the collected candidates
        if self.deduplicate and valid_items:
            try:
                from warp2.ask.dedup import ImageDeduplicator
                dedup = ImageDeduplicator(max_distance=5)
                accepted_items: list[dict[str, Any]] = []
                accepted_paths: list[str] = []

                for candidate in valid_items:
                    cand_path = candidate["image_path"]
                    is_dup, match = dedup.is_duplicate(cand_path, accepted_paths)
                    if is_dup:
                        # Skip duplicate candidate
                        continue
                    accepted_items.append(candidate)
                    accepted_paths.append(cand_path)
                return accepted_items[:self.limit]
            except Exception as exc:
                logging.getLogger(__name__).warning("fetch: %s: %s", type(exc).__name__, exc)

        return valid_items[:self.limit]


def _is_there(path) -> bool:
    """Intention (BUILD_LOG 1601c): whether there is such a picture - asked of the small form when the warp is beside
    this code (its file, or what is kept small after its original went to deep storage); the project on its own
    asks its file as before."""
    try:
        from warp2.tags.media.pictures import is_there
    except ImportError:  # fault: ok - the project alone, with no warp beside it, has only its file to ask
        return Path(path).is_file()
    return is_there(path)


def _pictures_in(folder) -> list:
    """Intention (BUILD_LOG 1601c): a folder's pictures - asked of the small form when the warp is beside this code
    (the files there and the ones whose originals were sent away); the project on its own lists its files."""
    try:
        from warp2.tags.media.pictures import pictures_in
    except ImportError:  # fault: ok - the project alone, with no warp beside it, lists the folder itself
        return sorted(Path(folder).glob("*.*")) if Path(folder).is_dir() else []
    return pictures_in(folder)


def _open_picture(source):
    """Intention (Andrew, 2026-11-13: "everything should run from dehydrated forms"; BUILD_LOG 1592c): a picture is
    opened from its small form first when the warp is beside this code (warp2/tags/media/pictures.py); the project on
    its own, with no warp beside it, opens the file as before. Looked up at each call, so the order things are loaded
    in cannot leave this reading files for good."""
    try:
        from warp2.tags.media.pictures import open_picture
    except ImportError:  # fault: ok - the project alone, with no warp beside it, opens the file itself
        from PIL import Image
        return Image.open(source)
    return open_picture(source)
