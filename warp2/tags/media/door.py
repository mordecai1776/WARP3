# WARP3/warp2/tags/media/door.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/door.py
#  Used by   : projects/behemoth_eye/eye/heads/readers.py (PictureReader,
#              SoundSamplesReader), warp2/train/training_blocks.py
#              (ingest_visual), warp2/work/side/concept_datasets.py,
#              warp2/work/side/keep_kg_small.py, warp2/tags/media/tests/.
#  Uses      : projects/behemoth_eye/eye/held_small/{book,forms,epochs}.py,
#              warp2/tags/media/flower_signature.py, warp2/record/kept_file.py;
#              warp2/tags/media/state_walk.py (the walk over the state's pictures
#              and its kept place - every kind of media, BUILD_LOG 2210),
#              warp2/tags/media/clips.py (clip_modality, keep_clip_file - sound
#              and video taken in by keep_file, BUILD_LOG 2210),
#              warp2/store/store.py (writing_many);
#              warp2/corpus/kinds/png.py (pixels_kept - a picture's pixels
#              straight from form 6, BUILD_LOG 1653c); numpy, hashlib, os, re,
#              time, pathlib.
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
#      - AN ITEM HAS ONE NAME (BUILD_LOG 1599c): its path as said from the
#        warp's root (`said_from_the_root`), whatever spelling it is kept
#        or asked by. Before, the name was the spelling, and a picture
#        kept under one spelling was not found under another.
#      - A MOVED PICTURE TAKES ITS SMALL FORM WITH IT (`moved`, BUILD_LOG
#        1606c): the item is kept under the name it has now; its tensors
#        stay where they are.
#      - A PICTURE IS READ STRAIGHT FROM ITS PIXELS (`codec_picture`,
#        BUILD_LOG 1653c; Andrew 2026-11-15 01:01: "start working more directly
#        through the kg"): one the book keeps in form 6 as its pixels is
#        opened from them - no PNG made again and decoded.
#      - A NEW PICTURE IS KEPT AS IT IS FIRST OPENED (`keep_as_opened`,
#        BUILD_LOG 1610c; asked by warp2/tags/media/pictures.py) and noted
#        under `as_opened/`. The next keeping turn JOINS each one noted (said
#        in the knowledge graph, added to its collection's dataset) or, when
#        its file has gone and was never sent to deep storage, LETS IT GO
#        (`let_go_item`: its record, and its tensors in the book).
#  User intention (Andrew, 2026-10-31 00:49-00:53; 2026-11-11 22:27-22:48;
#    2026-11-12): datasets, images, video, audio, and 3D with time stored and
#    worked with in dehydrated tags. BUILD_LOG 1582.
# ============================================================================
"""Dehydrated tag storage and bit-for-bit retrieval for images, video, audio, 3D, and datasets."""
from __future__ import annotations

import hashlib
import io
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

    def said_from_the_root(self, media_id_or_path) -> str:
        """THE ONE NAME OF A FILE IN THE SMALL FORM, HOWEVER ITS PATH WAS SPELLED (BUILD_LOG 1599c).

        Intention: a file under the warp is named by its path as said from the folder the state folder is in, its
        parts joined by a backslash ("state\\visual_learning\\...\\a.png") - whether it was asked for by a whole
        path, a path from where the process stands, or with either slash. Measured 2026-11-13: all 75,803 pictures
        were kept under the path as one process spelled it (from the warp's root), and the running warp asked by the
        whole path - a different name, so not one picture was found small (209 opened from files, 0 from the small
        form) and the next keeping turn would have kept every one a second time. The one name is the spelling they
        were kept under, so nothing is kept twice and nothing is renamed. An id that is not a path (no slash in it,
        not a path object), and a path that is not under the warp, is its own name as before.
        """
        text = str(media_id_or_path)
        if not (isinstance(media_id_or_path, os.PathLike) or "/" in text or "\\" in text):
            return text
        root = Path(os.path.abspath(self.home)).parent.parent.parent
        try:
            inside = Path(os.path.abspath(text)).relative_to(root)
        except ValueError:  # fault: ok - a path that is not under the warp has no name from its root; it keeps its own
            return text
        return "\\".join(inside.parts)

    def item_file(self, media_id_or_path) -> Path:
        """Intention: where one media item's `.json` small form is kept - by its one name (said_from_the_root)."""
        return self.items_dir / (_safe_key(self.said_from_the_root(media_id_or_path)) + ".json")

    def has(self, media_id_or_path) -> bool:
        """Intention: whether a small form exists for `media_id_or_path`."""
        return self.item_file(media_id_or_path).is_file()

    def keep_as_opened(self, picture, collection: str, subject: str) -> dict:
        """A NEW PICTURE IS KEPT SMALL AS IT IS FIRST OPENED (BUILD_LOG 1610c); its record.

        Intention: the keeping walk reaches a new picture at its turn - about twice a day - and until then every
        lesson that opened it read a file (measured live 2026-11-13: 76 opened from files, 0 from the small form,
        all new pictures). Here the picture is kept at once, as the walk would keep it, and a note is left
        (`as_opened/`) so the next keeping turn says it in the knowledge graph and adds it to its collection's
        dataset - or lets it go if its file was removed meanwhile. A picture whose file was written again since it
        was kept is kept anew, and the small form it had is let go.
        """
        from warp2.record.kept_file import write_kept
        if self.has(picture):
            self.let_go_item(picture)
        manifest = self.keep_picture(picture, subject=subject)
        notes = self.home / AS_OPENED
        notes.mkdir(parents=True, exist_ok=True)
        write_kept(notes / (self.item_file(picture).stem + ".json"),
                   {"file": os.path.abspath(str(picture)), "collection": str(collection), "subject": str(subject)})
        return manifest

    def let_go_item(self, media_id_or_path) -> bool:
        """Intention (BUILD_LOG 1610c): ONE ITEM'S SMALL FORM LET GO - its record removed, and the tensors it held let
        go in the book (a tensor nothing else holds leaves the book, and its place is room for the next). Whether
        there was one. Before this the picture door could only ever grow."""
        from warp2.record.kept_file import read_kept
        record = self.item_file(media_id_or_path)
        if not record.is_file():
            return False
        kept = read_kept(record, None)
        held = []
        if isinstance(kept, dict):
            places = [kept[name] for name in ("place", "codec_place", "base_place") if kept.get(name)]
            held = [bytes.fromhex(place[0]) for place in places + list(kept.get("frame_places", []))]
        record.unlink()
        if held:
            self.book.let_go(held)
        return True

    def _settle_as_opened(self, record_kg) -> dict:
        """Intention (BUILD_LOG 1610c): each picture kept as it was first opened since the last keeping turn is JOINED
        - said in the knowledge graph and added to its collection's dataset, as the walk does for a picture it keeps
        itself - or, when its file has gone and its original was never sent to deep storage (a render the Eye
        already knew, a picture that was dropped), LET GO. {"joined", "let_go"}."""
        from warp2.record.kept_file import read_kept
        from warp2.tags.media.pictures import SentNames
        said = {"joined": 0, "let_go": 0}
        notes = self.home / AS_OPENED
        if not notes.is_dir():
            return said
        sent, together = SentNames(self.home), {}
        for note in sorted(notes.glob("*.json")):
            written = read_kept(note, dict)   # a note that cannot be read names no picture; it is only taken away
            note.unlink()
            if not written.get("file"):
                continue
            picture = Path(str(written["file"]))
            if not (picture.is_file() or sent.has(picture)):
                said["let_go"] += int(self.let_go_item(picture))
                continue
            manifest = read_kept(self.item_file(picture), dict)
            if manifest.get("media_tag"):
                subject = str(written.get("subject", ""))
                # Intention (BUILD_LOG 2210): said with the subject it was kept under (a clip's label; for a picture
                # the same as its collection's), joined to its collection under the collection's subject.
                self._say_picture(record_kg, picture, manifest, str(manifest.get("subject") or subject))
                together.setdefault((str(written.get("collection", "")), subject), []).append(
                    {"media_tag": manifest["media_tag"], "modality": str(manifest.get("modality", "picture"))})
                said["joined"] += 1
        for (name, subject), samples in together.items():
            if name:
                self.keep_dataset(name=name, subject=subject, modality=self._modality_of(name, samples),
                                  samples=samples, record_kg=record_kg)
        return said

    def moved(self, was, now) -> bool:
        """A MOVED PICTURE TAKES ITS SMALL FORM WITH IT (BUILD_LOG 1606c); whether it did.

        Intention: the item kept under the name it had is kept under the name it has now - the same record, the same
        tensors where they are in the book (the item holds them, whatever it is called), and the stamp of the file
        where it now lies. Before this a picture moved inside the warp left its small form behind: the place it left
        went on saying a picture was there, and the picture where it now lay was a file to be read and kept again.
        Nothing is done when there was no small form under the old name, or one stands under the new name already.
        """
        from warp2.record.kept_file import read_kept, write_kept
        old, new = self.item_file(was), self.item_file(now)
        if old == new or not old.is_file() or new.is_file():
            return False
        kept = read_kept(old, None)
        if not isinstance(kept, dict):
            return False
        name = self.said_from_the_root(now)
        lead = ["s", f"media:{_safe_key(str(kept.get('id', '')))}"]
        kept["id"] = name
        kept["dehydrated"] = [["s", f"media:{_safe_key(name)}"] if record == lead else record
                              for record in kept.get("dehydrated", [])]
        if Path(now).is_file():
            kept["stamp"] = _stamp_of(Path(now))
        write_kept(new, kept)
        old.unlink()
        return True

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
        # Intention (BUILD_LOG 1599c): the item is named by its one name, not by how this caller spelled its path.
        key_source = self.said_from_the_root(media_id or source_path) if (media_id or source_path) else tag_of(arr).hex()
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
        codec_place = None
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
        elif (
            modality == "picture"
            and path_obj is not None
            and path_obj.is_file()
            and path_obj.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")
            and path_obj.stat().st_size < arr.nbytes
        ):
            file_bytes = np.frombuffer(path_obj.read_bytes(), dtype=np.uint8)
            c_place = self.book.place(file_bytes)
            codec_place = _listed_place(c_place)
            self.book.hold([bytes.fromhex(codec_place[0])])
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
            "codec_place": codec_place,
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
        elif kept.get("codec_place"):
            with self.codec_picture(kept["codec_place"]) as picture:
                decoded = np.asarray(picture)
            arr = decoded[None, ...] if decoded.ndim == 2 else np.moveaxis(decoded, -1, 0)
        elif kept.get("flower") and kept.get("shape"):
            seed = np.zeros(tuple(int(d) for d in kept["shape"]), dtype=np.float64)
            _sections, arr = flower_reconstruct(seed, radius=float(kept["flower"].get("radius", 0.0)))
        else:
            return None
        return arr, kept

    def codec_picture(self, codec_place):
        """Intention (BUILD_LOG 1653c; Andrew 2026-11-15 01:01: "start working more directly through the kg"): a
        picture kept as its file's bytes, opened as a PIL picture - STRAIGHT FROM ITS PIXELS when the book keeps it in
        form 6 as pixels (no PNG made again and decoded), else from the file's bytes as before."""
        from PIL import Image
        from projects.behemoth_eye.eye.held_small.forms import Picture
        from warp2.corpus.kinds.png import pixels_kept
        place = _tuple_place(codec_place)
        form, kept = self.book.form_at(place)
        pixels = pixels_kept(kept) if form == Picture.number else None
        if pixels is not None:
            return Image.fromarray(pixels)
        return Image.open(io.BytesIO(self.book.at(place).tobytes()))

    def keep_picture(self, path, data: np.ndarray | None = None, meta=None, subject: str = "") -> dict:
        """Intention: dehydrate a picture file (or decoded `(C, H, W)` array) into `media_small` with its Flower-of-Life
        signature and exact TensorBook tag."""
        path_obj = Path(path)
        if data is None or meta is None:
            if not path_obj.is_file() and self.has(path_obj):
                got_pic = self.read_picture(path_obj)
                if got_pic is not None:
                    data, meta_obj = got_pic
                    meta_dict = _whole_record(meta_obj)
                else:
                    meta_dict = {}
            else:
                from projects.behemoth_eye.eye.heads.readers import PictureReader
                # Intention (BUILD_LOG 1587): keeping reads the file itself - the head's own `read` gives the small form.
                data, meta_obj = PictureReader().read_file(path_obj)
                meta_dict = _whole_record(meta_obj)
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
                    value={
                        "media_tag": ds_tag,
                        "name": str(name),
                        "subject": str(subject),
                        "modality": str(modality),
                        "count": len(sample_tags),
                    },
                )
            except Exception as exc:   # the manifest is kept on disk already; the KG fact's failure is said, not dropped
                from warp2.record.swallowed import noted
                noted("warp2/tags/media/door.py:keep_dataset:kg_fact", exc)
        return manifest

    def read_dataset(self, name: str) -> dict | None:
        """Intention: read a dehydrated dataset manifest by name."""
        from warp2.record.kept_file import read_kept
        target = self.datasets_dir / (_safe_key(name) + ".json")
        return read_kept(target, None) if target.is_file() else None

    def separate_epoch(self, max_tensors: int = 32, time_budget_s: float = 1.0) -> dict:
        """Intention: run one bounded epoch of ModelSeparationEpochs on the media TensorBook."""
        return ModelSeparationEpochs(self.book, max_tensors=max_tensors, time_budget_s=time_budget_s).run_epoch()

    def ingest_state_media(self, state_dir, record_kg=None, seconds: float | None = None, clock=time.monotonic) -> dict:
        """Intention: dehydrate the picture collections under `state_dir` into `media_small` and assert their
        `<mt:...>` and `<fl:...>` Flower-of-Life tags into the KG `TagLane`.

        BUILD_LOG 1584: IT GOES AS FAR AS ITS SECONDS AND CARRIES ON NEXT TIME. There is no count of pictures. The
        walk (warp2/tags/media/state_walk.py) begins after the last picture reached, takes one picture at a time
        until `seconds` are spent (None: until the last picture), and keeps the place it reached. Before, each turn
        began at the first file again, looked at every picture, and kept a set 4 a collection (measured 2026-11-12:
        15 s of looking a turn for 76 pictures, of 75,804). The facts of one call are written as one batch.
        """
        from warp2.store.store import writing_many
        from warp2.tags.media.state_walk import StatePictures, WalkPlace
        began = clock()
        place = WalkPlace(self.home)
        said = {"pictures_kept": 0, "datasets_kept": 0, "already_kept": 0, "failed": 0, "round_done": True}
        open_name, open_subject, open_samples, last = "", "", [], ""
        with writing_many(record_kg):
            # Intention (BUILD_LOG 1610c): first, the pictures kept as they were first opened since the last turn are
            # joined (or let go when their file has gone) - whatever place the walk has reached.
            settled = self._settle_as_opened(record_kg)
            said["joined_after_opening"], said["let_go_after_opening"] = settled["joined"], settled["let_go"]
            from warp2.tags.media.state_walk import MEDIA
            # Intention (BUILD_LOG 2210): every kind of media the Eye reads is taken in - sound and video too.
            for name, subject, folder, inside in StatePictures(state_dir, MEDIA).after(place.read()):
                if seconds is not None and clock() - began >= float(seconds):
                    said["round_done"] = False
                    break
                if name != open_name:
                    said["datasets_kept"] += self._close_collection(open_name, open_subject, open_samples, record_kg)
                    if open_name and last:
                        place.reached(open_name, last)
                    open_name, open_subject, open_samples, last = name, subject, [], ""
                picture = Path(folder) / inside
                if self.has(picture):
                    said["already_kept"] += 1
                else:
                    try:
                        manifest = self.keep_file(picture, subject=subject)
                        open_samples.append({"media_tag": manifest["media_tag"], "modality": manifest["modality"]})
                        said["pictures_kept"] += 1
                        self._say_picture(record_kg, picture, manifest, subject)
                    except Exception:  # fault: ok - one picture that cannot be read never stops the rest; it is counted
                        said["failed"] += 1
                last = inside
            said["datasets_kept"] += self._close_collection(open_name, open_subject, open_samples, record_kg)
        if said["round_done"]:
            place.went_round()
        elif open_name and last:
            place.reached(open_name, last)
        said["seconds"] = round(clock() - began, 3)
        return said

    def _close_collection(self, name: str, subject: str, samples: list, record_kg) -> int:
        """Intention: the media just kept for one collection joined to its dataset; whether a dataset was written."""
        if not name or not (samples or self.read_dataset(name) is None):
            return 0
        self.keep_dataset(name=name, subject=subject, modality=self._modality_of(name, samples), samples=samples,
                          record_kg=record_kg)
        return 1

    def _modality_of(self, name: str, samples: list) -> str:
        """Intention (BUILD_LOG 2210): what a collection's dataset holds - the kinds of its samples just kept (joined
        by "+" when they differ), else what the dataset already said, else a picture (what every collection was)."""
        kinds = sorted({str(item.get("modality")) for item in samples if isinstance(item, dict) and item.get("modality")})
        if kinds:
            return "+".join(kinds)
        prior = self.read_dataset(name)
        return str(prior.get("modality", "picture")) if isinstance(prior, dict) else "picture"

    def keep_file(self, path, subject: str = "") -> dict:
        """Intention (BUILD_LOG 2210; Andrew 2026-11-23: "it also had a universal import system for images"): ONE
        DOOR IN FOR EVERY KIND OF MEDIA FILE - a picture kept as keep_picture keeps it, a sound or video clip read by
        the Eye's head for it and kept through time (warp2/tags/media/clips.py)."""
        from warp2.tags.media.clips import clip_modality, keep_clip_file
        if clip_modality(path) is None:
            return self.keep_picture(path, subject=subject)
        return keep_clip_file(self, path, subject)

    @staticmethod
    def _say_picture(record_kg, picture: Path, manifest: dict, subject: str) -> None:
        """Intention: one kept picture said in the KG - its media tag, its flower tag, its angle and scale."""
        if record_kg is None:
            return
        fl = manifest.get("flower") or {}
        record_kg.assert_fact(
            f"media:{manifest['media_tag']}",
            "has",
            attr="dehydrated_media",
            value={
                "file": str(picture.name),
                "media_tag": manifest["media_tag"],
                "flower_tag": str(fl.get("flower_tag", "")),
                "subject": str(subject),
                "angle_deg": float(fl.get("angle_deg", 0.0)),
                "scale": float(fl.get("scale", 1.0)),
                # Intention (BUILD_LOG 2210): a clip says what it is; a picture's fact stays as it always was.
                **({} if manifest.get("modality", "picture") == "picture" else {"modality": str(manifest["modality"])}),
            },
        )

    def close(self) -> None:
        """Intention: close the media TensorBook."""
        if self._book is not None:
            self._book.close()
            self._book = None


MEDIA_DOORS: dict[str, MediaDoor] = {}
# Intention (BUILD_LOG 1610c): the folder, beside the items, of one small note for each picture kept as it was first
# opened and not yet joined by a keeping turn (which picture, and the collection and subject it belongs to).
AS_OPENED = "as_opened"


def _whole_record(meta) -> dict:
    """Intention (BUILD_LOG 1587): everything a reading says beside the picture, as plain values. The Eye's record
    gives it as `as_dict`; before this only its `extra` was kept, so where a picture came from and its units were
    not in the small form."""
    for way in ("as_dict", "to_dict"):
        if hasattr(meta, way):
            return dict(getattr(meta, way)())
    return {"extra": dict(getattr(meta, "extra", {}) or {})}


def media_home(state) -> Path:
    """Intention: where a state folder's dehydrated media book and manifests live."""
    return Path(state) / "store" / "media_small"


def media_door_of(home) -> MediaDoor:
    """Intention: one MediaDoor per media_small folder in this process."""
    # Intention (BUILD_LOG 1599c): one door for one folder, however the folder's path was spelled.
    key = os.path.abspath(str(home))
    if key not in MEDIA_DOORS:
        MEDIA_DOORS[key] = MediaDoor(home)
    return MEDIA_DOORS[key]
