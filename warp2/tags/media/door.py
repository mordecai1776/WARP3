# WARP2/warp2/tags/media/door.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/media/door.py
#  Used by   : projects/behemoth_eye/eye/heads/readers.py (PictureReader,
#              SoundSamplesReader), warp2/train/training_blocks.py
#              (ingest_visual), warp2/work/side/concept_datasets.py,
#              warp2/work/side/keep_kg_small.py, warp2/tags/media/tests/.
#  Uses      : projects/behemoth_eye/eye/held_small/{book,forms,epochs}.py,
#              warp2/tags/media/flower_signature.py, warp2/record/kept_file.py;
#              numpy, hashlib, os, re, time, pathlib.
#  Description:
#    THE DEHYDRATED MEDIA & DATASET DOOR. Stores and works with images (2-D),
#    video (2-D in time), audio (time / 1-D in time), 3-D volumes (3-D and 3-D
#    in time), and datasets as dehydrated tags backed by a TensorBook:
#      - Every 2-D, video, or 3-D spatial item carries its Flower-of-Life 3+5
#        angle signature (`<fl:...>`, `angle_deg`, `scale`, `centre`,
#        `radial_rings`, `three_angles`, `five_angles`), so rotated or scaled
#        views share their flower tag and differ only in angle/scale tags.
#      - Video and 3-D-in-time clips separate frames along time using Form 1
#        (`BaseDiff`) against the clip's base frame so static regions are kept
#        once plus exact frame differences and `time` tags.
#      - Sparse 3-D volumes and audio segments use Form 3 (`SetGroup`) and
#        Form 2 (`Chunked`) in the TensorBook and read back bit-for-bit even
#        when the original media files are moved to deep storage.
#      - Datasets are kept as dehydrated tag nests referencing their sample
#        `<mt:...>` media tags in the Knowledge Graph.
#  User intention (Andrew, 2026-10-31 00:49-00:53; 2026-11-11 22:27-22:48;
#    2026-11-12): datasets, images, video, audio, and 3D with time stored and
#    worked with in dehydrated tags. BUILD_LOG 1582.
# ============================================================================
"""Dehydrated tag storage and bit-for-bit retrieval for images, video, audio, 3D, and datasets."""
from __future__ import annotations

import hashlib
import os
import re
import time
from pathlib import Path

import numpy as np

from projects.behemoth_eye.eye.held_small.book import TensorBook, tag_of
from projects.behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs, make_group_base
from projects.behemoth_eye.eye.held_small.forms import BaseDiff, SetGroup
from warp2.tags.media.flower_signature import flower_reconstruct, flower_signature


def _safe_key(name: str) -> str:
    """Intention: turn a path or media identifier into a safe filename stem."""
    text = str(name or "").strip()
    digest = hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(text).stem if ("/" in text or "\\" in text) else text).strip("_")
    return f"{base}_{digest}" if base else digest


def _listed_place(place: tuple) -> list:
    """Intention: serialize a TensorBook `place` tuple for JSON persistence."""
    tag, page, start, size, dtype, shape, form, needs = place
    return [bytes(tag).hex(), page, int(start), int(size), dtype, shape, int(form), bytes(needs).hex()]


def _tuple_place(kept: list) -> tuple:
    """Intention: deserialize a JSON-persisted `place` list back into a TensorBook `place` tuple."""
    tag, page, start, size, dtype, shape, form, needs = kept
    return (bytes.fromhex(tag), page, int(start), int(size), dtype, shape, int(form), bytes.fromhex(needs))


def _stamp_of(path: Path) -> list:
    """Intention: file size and mtime_ns when `path` is on disk, else empty list."""
    if not path.is_file():
        return []
    st = os.stat(path)
    return [int(st.st_size), int(st.st_mtime_ns)]


class MediaDoor:
    """Intention: one home (`<state>/store/media_small`) for dehydrated images, video, audio, 3D, and datasets."""

    def __init__(self, home) -> None:
        """Intention: set up the media small-form folder; open its TensorBook on first use."""
        self.home = Path(home)
        self.items_dir = self.home / "items"
        self.datasets_dir = self.home / "datasets"
        self._book: TensorBook | None = None

    @property
    def book(self) -> TensorBook:
        """Intention: open the media TensorBook once."""
        if self._book is None:
            self.items_dir.mkdir(parents=True, exist_ok=True)
            self.datasets_dir.mkdir(parents=True, exist_ok=True)
            self._book = TensorBook(self.home / "book")
        return self._book

    def item_file(self, media_id_or_path) -> Path:
        """Intention: where one media item's `.json` small form is kept."""
        return self.items_dir / (_safe_key(str(media_id_or_path)) + ".json")

    def has(self, media_id_or_path) -> bool:
        """Intention: whether a small form exists for `media_id_or_path`."""
        return self.item_file(media_id_or_path).is_file()

    def _place_smart(self, arr: np.ndarray) -> tuple:
        """Intention: place `arr` in `self.book`, upgrading to `SetGroup` immediately when that saves bytes."""
        arr = np.ascontiguousarray(arr)
        place = self.book.place(arr)
        if arr.nbytes >= 32 and int(place[6]) == 0:
            sg = SetGroup()
            packed = sg.pack(arr, [])
            if len(packed) < int(place[3]):
                upgraded = self.book.upgrade(place[0], SetGroup.number, ())
                if upgraded is not None:
                    place = upgraded
        return place

    def keep_media(
        self,
        modality: str,
        data: np.ndarray,
        meta: dict | None = None,
        media_id: str = "",
        subject: str = "",
        timed: bool = False,
        fps: float = 0.0,
        sample_rate: int = 0,
        source_path: str | Path = "",
    ) -> dict:
        """Intention: dehydrate any modality array (picture, video, audio, 3D, with or without time) into the
        media TensorBook and return its dehydrated tag entry."""
        from warp2.record.kept_file import write_kept
        arr = np.ascontiguousarray(data)
        key_source = str(media_id or source_path or tag_of(arr).hex())
        path_obj = Path(source_path) if source_path else None
        stamp = _stamp_of(path_obj) if path_obj is not None else []
        raw_tag_hex = tag_of(arr).hex()
        media_tag = f"<mt:{raw_tag_hex}>"

        # Spatial Flower-of-Life signature for 2-D, video (2-D in time), and 3-D modalities:
        flower = {}
        if modality in ("picture", "video", "3d", "volume_3d", "volume_3d_time") or arr.ndim >= 3:
            flower = flower_signature(arr)

        # Temporal frame separation for timed multi-frame arrays (video `2-D in time` or `3-D in time`):
        frame_places = []
        time_tags = []
        base_place = None
        if timed and arr.ndim >= 3 and arr.shape[-1] > 1:
            num_frames = int(arr.shape[-1])
            frames = [np.ascontiguousarray(arr[..., t]) for t in range(num_frames)]
            base_arr = make_group_base(frames)
            base_place = self._place_smart(base_arr)
            base_tag = base_place[0]
            bd = BaseDiff()
            for t_idx, f_arr in enumerate(frames):
                f_place = self.book.place(f_arr)
                if f_place[0] != base_tag and int(f_place[6]) == 0 and f_arr.nbytes >= 16:
                    cand = bd.pack(f_arr, [base_arr])
                    if len(cand) < int(f_place[3]):
                        up = self.book.upgrade(f_place[0], BaseDiff.number, (base_tag,))
                        if up is not None:
                            f_place = up
                frame_places.append(_listed_place(f_place))
                t_sec = round(t_idx / float(fps), 4) if fps > 0 else t_idx
                time_tags.append({"frame": t_idx, "t": t_sec, "tag": f"<mt:{bytes(f_place[0]).hex()}>"})
            self.book.hold([ bytes.fromhex(fp[0]) for fp in frame_places ] + [base_place[0]])
            whole_place = None
        else:
            whole_place = _listed_place(self._place_smart(arr))
            self.book.hold([bytes.fromhex(whole_place[0])])
            if timed or sample_rate > 0:
                dur = round(float(arr.shape[-1]) / float(sample_rate), 4) if sample_rate > 0 else int(arr.shape[-1])
                time_tags.append({"samples": int(arr.shape[-1]), "rate": int(sample_rate), "duration": dur})

        dehydrated_tree = [
            ["s", f"media:{_safe_key(key_source)}"],
            ["t", "media"],
            ["modality", str(modality)],
            ["media_tag", media_tag],
            ["shape", ",".join(map(str, arr.shape))],
            ["dtype", str(arr.dtype)],
        ]
        if subject:
            dehydrated_tree.append(["subject", str(subject)])
        if flower:
            dehydrated_tree.append(["flower_tag", flower["flower_tag"]])
            dehydrated_tree.append(["angle_deg", flower["angle_deg"]])
            dehydrated_tree.append(["scale", flower["scale"]])
            dehydrated_tree.append(["centre", flower["centre"]])
            dehydrated_tree.append(["radial_rings", flower["radial_rings"]])
            dehydrated_tree.append(["three_angles", flower["three_angles"]])
            dehydrated_tree.append(["five_angles", flower["five_angles"]])
        if time_tags:
            dehydrated_tree.append(["time", time_tags])

        manifest = {
            "id": key_source,
            "media_tag": media_tag,
            "modality": str(modality),
            "subject": str(subject),
            "shape": list(arr.shape),
            "dtype": str(arr.dtype),
            "timed": bool(timed),
            "stamp": stamp,
            "place": whole_place,
            "base_place": _listed_place(base_place) if base_place is not None else None,
            "frame_places": frame_places,
            "time_tags": time_tags,
            "flower": flower,
            "meta": dict(meta or {}),
            "dehydrated": dehydrated_tree,
            "at": round(time.time(), 3),
        }
        write_kept(self.item_file(key_source), manifest)
        return manifest

    def read_media(self, media_id_or_path) -> tuple[np.ndarray, dict] | None:
        """Intention: read back `(data, manifest)` bit-for-bit from `media_small`, or None if not kept or stale."""
        from warp2.record.kept_file import read_kept
        target_file = self.item_file(media_id_or_path)
        if not target_file.is_file():
            return None
        kept = read_kept(target_file, None)
        if not isinstance(kept, dict):
            return None
        path_cand = Path(str(media_id_or_path))
        if path_cand.is_file() and kept.get("stamp") and _stamp_of(path_cand) != kept.get("stamp"):
            return None
        if kept.get("frame_places"):
            frames = [self.book.at(_tuple_place(fp)) for fp in kept["frame_places"]]
            arr = np.stack(frames, axis=-1)
        elif kept.get("place"):
            arr = self.book.at(_tuple_place(kept["place"]))
        elif kept.get("flower") and kept.get("shape"):
            seed = np.zeros(tuple(int(d) for d in kept["shape"]), dtype=np.float64)
            _sections, arr = flower_reconstruct(seed, radius=float(kept["flower"].get("radius", 0.0)))
        else:
            return None
        return arr, kept

    def keep_picture(self, path, data: np.ndarray | None = None, meta=None, subject: str = "") -> dict:
        """Intention: dehydrate a picture file (or decoded `(C, H, W)` array) into `media_small` with its Flower-of-Life
        signature and exact TensorBook tag."""
        path_obj = Path(path)
        if data is None or meta is None:
            if not path_obj.is_file() and self.has(path_obj):
                got_pic = self.read_picture(path_obj)
                if got_pic is not None:
                    data, meta_obj = got_pic
                    meta_dict = meta_obj.to_dict() if hasattr(meta_obj, "to_dict") else {"extra": getattr(meta_obj, "extra", {})}
                else:
                    meta_dict = {}
            else:
                from projects.behemoth_eye.eye.heads.readers import PictureReader
                data, meta_obj = PictureReader().read(path_obj)
                meta_dict = meta_obj.to_dict() if hasattr(meta_obj, "to_dict") else {"extra": getattr(meta_obj, "extra", {})}
        else:
            meta_dict = meta.to_dict() if hasattr(meta, "to_dict") else (dict(meta) if isinstance(meta, dict) else {})
        return self.keep_media(
            modality="picture",
            data=data,
            meta=meta_dict,
            media_id=str(path_obj),
            subject=subject,
            timed=False,
            source_path=path_obj,
        )

    def read_picture(self, path) -> tuple | None:
        """Intention: reconstruct `(data, Metadata)` for a picture from `media_small` even when the image file is in
        deep storage."""
        got = self.read_media(path)
        if got is None:
            return None
        arr, kept = got
        from projects.behemoth_eye.eye.heads.metadata import Metadata, Origin
        meta_raw = kept.get("meta") or {}
        if isinstance(meta_raw, dict) and "modality" in meta_raw and hasattr(Metadata, "from_dict"):
            meta_obj = Metadata.from_dict(meta_raw)
        else:
            extra = meta_raw.get("extra", {"mode": "RGB" if arr.shape[0] == 3 else "L"})
            meta_obj = Metadata(
                "picture",
                "2-D",
                list(arr.shape),
                str(arr.dtype),
                units="pixel",
                origin=Origin(source=str(path), how="media_small"),
                extra=extra,
            )
        return arr, meta_obj

    def keep_dataset(self, name: str, subject: str, modality: str, samples: list, record_kg=None) -> dict:
        """Intention (Andrew, 2026-10-31 00:49: 'inside the kg why are the datasets not in there'): dehydrate a dataset
        and its sample references into a tag structure stored in `media_small/datasets/` and the KG TagLane."""
        from warp2.record.kept_file import write_kept
        prior = self.read_dataset(name)
        sample_tags = list(prior.get("samples", [])) if isinstance(prior, dict) else []
        for item in samples:
            if isinstance(item, dict) and item.get("media_tag"):
                tag = str(item["media_tag"])
            elif isinstance(item, (str, Path)) and Path(item).is_file() and str(item).lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
                kept_pic = self.keep_picture(item, subject=subject)
                tag = kept_pic["media_tag"]
            else:
                digest = hashlib.blake2b(str(item).encode("utf-8"), digest_size=6).hexdigest()
                tag = f"<mt:{digest}>"
            if tag not in sample_tags:
                sample_tags.append(tag)
        ds_tag = f"<mt:ds:{_safe_key(name)}>"
        dehydrated = [
            ["s", f"dataset:{_safe_key(name)}"],
            ["t", "dataset"],
            ["media_tag", ds_tag],
            ["name", str(name)],
            ["subject", str(subject)],
            ["modality", str(modality)],
            ["count", len(sample_tags)],
            ["samples", sample_tags],
        ]
        manifest = {
            "media_tag": ds_tag,
            "name": str(name),
            "subject": str(subject),
            "modality": str(modality),
            "count": len(sample_tags),
            "samples": sample_tags,
            "dehydrated": dehydrated,
            "at": round(time.time(), 3),
        }
        write_kept(self.datasets_dir / (_safe_key(name) + ".json"), manifest)
        if record_kg is not None:
            try:
                record_kg.assert_fact(
                    f"dataset:{name}",
                    "has",
                    attr="dehydrated_dataset",
                    value=str(name),
                    tags=[
                        {"type": "dataset", "name": str(name)},
                        {"type": "subject", "name": str(subject)},
                        {"type": "modality", "name": str(modality)},
                        {"type": "samples", "value": sample_tags},
                    ],
                )
            except Exception:
                pass
        return manifest

    def read_dataset(self, name: str) -> dict | None:
        """Intention: read a dehydrated dataset manifest by name."""
        from warp2.record.kept_file import read_kept
        target = self.datasets_dir / (_safe_key(name) + ".json")
        return read_kept(target, None) if target.is_file() else None

    def separate_epoch(self, max_tensors: int = 32, time_budget_s: float = 1.0) -> dict:
        """Intention: run one bounded epoch of ModelSeparationEpochs on the media TensorBook."""
        return ModelSeparationEpochs(self.book, max_tensors=max_tensors, time_budget_s=time_budget_s).run_epoch()

    def close(self) -> None:
        """Intention: close the media TensorBook."""
        if self._book is not None:
            self._book.close()
            self._book = None


MEDIA_DOORS: dict[str, MediaDoor] = {}


def media_home(state) -> Path:
    """Intention: where a state folder's dehydrated media book and manifests live."""
    return Path(state) / "store" / "media_small"


def media_door_of(home) -> MediaDoor:
    """Intention: one MediaDoor per media_small folder in this process."""
    key = str(Path(home))
    if key not in MEDIA_DOORS:
        MEDIA_DOORS[key] = MediaDoor(home)
    return MEDIA_DOORS[key]
