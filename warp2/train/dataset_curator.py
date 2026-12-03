# WARP3/warp2/train/dataset_curator.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/dataset_curator.py
#  Used by   : continuous loop, training runner, autonomous dataset discovery.
#  Uses      : warp2.train.skills (prepare_skill_dataset), warp2.util, PIL,
#              projects.behemoth_eye.eye.turn_clock (the readers look while the turn lasts).
#              warp2/tags/media/pictures.py (open_picture - a picture is opened
#              from its small form first; BUILD_LOG 1591c);
#              warp2/tags/media/pictures.py (is_there, bytes_of - asked of the small form; BUILD_LOG 1596c);
#  Description:
#    Autonomous dataset search, quality curation ("keep the best"), and dynamic
#    dataset generation for local models and the Eye. Searches web media
#    (images, video frames) and code patterns, scores quality, discards noise,
#    and packages standardized train/test splits.
#  User intention (Andrew, 2026-09-22):
#    "build a system to look for new datasets and keep the best of them and
#    create new ones when needed from internet search of things like videos or
#    images."
# ============================================================================
from __future__ import annotations
from warp2.tags.media import pictures
from warp2.tags.media.pictures import open_picture

import hashlib
import io
import json
import logging
import os
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageStat

from warp2.util import atomic_write_bytes, canonical, now_iso
from warp2.record.swallowed import noted

log = logging.getLogger(__name__)


def _reader_passed(sample: dict) -> bool:
    """Intention (fix 7.7): whether the readers passed this sample at a real score — the only thing that confirms it."""
    score = (sample or {}).get("reader_score")
    return (str((sample or {}).get("reader_verdict") or "") == "verified"
            and isinstance(score, (int, float)) and not isinstance(score, bool) and 0.0 <= float(score) <= 1.0)


def compute_image_quality(image_path: Path | str) -> Dict[str, Any]:
    """Score an image's resolution, clarity, aspect ratio, and structural integrity.

    Returns a dict with quality score (0.0 to 1.0) and descriptive metrics.
    """
    p = Path(image_path)
    if not pictures.is_there(p):
        return {"score": 0.0, "reason": "file not found"}

    try:
        with open_picture(p) as img:
            width, height = img.size
            mode = img.mode

            # Verify non-corrupt pixels
            img.verify()

        # Reopen for statistics (verify() closes or invalidates the image pointer)
        with open_picture(p) as img:
            stat = ImageStat.Stat(img.convert("L"))
            variance = stat.var[0] if stat.var else 0.0

            # Resolution scoring: 512+ is ideal (1.0), 256+ is acceptable (0.7)
            min_dim = min(width, height)
            if min_dim >= 512:
                res_score = 1.0
            elif min_dim >= 256:
                res_score = 0.7
            elif min_dim >= 128:
                res_score = 0.4
            else:
                res_score = 0.1

            # Sharpness/contrast scoring based on luminance variance
            # Pure black/white flat noise has variance ~0 or extreme
            if 100.0 <= variance <= 8000.0:
                contrast_score = 1.0
            elif variance > 8000.0:
                contrast_score = 0.6  # High contrast / noise
            else:
                contrast_score = max(0.1, variance / 100.0)

            # Aspect ratio scoring: 1:1 up to 16:9 is standard; extreme slivers are penalized
            ratio = max(width, height) / max(1, min(width, height))
            aspect_score = 1.0 if ratio <= 2.5 else (0.5 if ratio <= 4.0 else 0.2)

            composite_score = round(0.4 * res_score + 0.4 * contrast_score + 0.2 * aspect_score, 3)
            digest = hashlib.sha256(pictures.bytes_of(p)).hexdigest()
            return {
                "score": composite_score,
                "width": width,
                "height": height,
                "variance": round(variance, 1),
                "resolution_score": res_score,
                "contrast_score": contrast_score,
                "aspect_score": aspect_score,
                "digest": digest,
                "valid": True,
            }
    except Exception as exc:
        return {"score": 0.0, "reason": f"corrupt image: {exc}", "valid": False, "digest": ""}


class DatasetCurator:
    """Discovers, filters, curates, and packages datasets autonomously."""

    def __init__(self, root_dir: Path | str = ".", state_dir: Optional[Path | str] = None) -> None:
        """Intention: set the root and state folders and make the dataset and curated-media folders under state."""
        self.root_dir = Path(root_dir).resolve()
        self.state_dir = Path(state_dir).resolve() if state_dir else (self.root_dir / "state")
        self.datasets_dir = self.state_dir / "datasets"
        self.datasets_dir.mkdir(parents=True, exist_ok=True)
        self.curated_cache_dir = self.state_dir / "curated_media"
        self.curated_cache_dir.mkdir(parents=True, exist_ok=True)

    def pull_hub_datasets(self, topic: str, limit_per_dataset: int = 15) -> List[Dict[str, Any]]:
        """Pull image dataset samples from Hugging Face Hub if available."""
        from warp2.chat_learning.datasets import hub_search, hub_rows
        results = []
        topic_clean = topic.strip().lower()
        topic_word = re.escape(topic_clean)
        try:
            hub_ids = hub_search(topic)
            dest_dir = self.curated_cache_dir / "hub"
            dest_dir.mkdir(parents=True, exist_ok=True)
            for hid in hub_ids[:6]:
                hid_lower = hid.lower()
                # Ensure the dataset ID actually relates to the topic (e.g. 'cat' in 'cats_vs_dogs', not 'catholic')
                if not re.search(r'\b' + topic_word + r's?\b', hid_lower) and f"/{topic_clean}" not in hid_lower and f"_{topic_clean}" not in hid_lower:
                    continue
                try:
                    rows = hub_rows(hid, offset=0, length=limit_per_dataset)
                    for idx, row in enumerate(rows):
                        img_info = row.get("image")
                        if not img_info:
                            continue
                        url = img_info.get("src") if isinstance(img_info, dict) else (img_info if isinstance(img_info, str) and img_info.startswith("http") else None)
                        if not url:
                            continue
                        req = urllib.request.Request(url, headers={"User-Agent": "WARP3/1.0 (dataset curator)"})
                        with urllib.request.urlopen(req, timeout=8) as resp:
                            raw_bytes = resp.read(8_000_001)
                        if len(raw_bytes) > 8_000_000:
                            continue
                        with open_picture(io.BytesIO(raw_bytes)) as test_img:
                            w, h = test_img.size
                            if w < 64 or h < 64:
                                continue
                            test_img.verify()
                        ident = hashlib.sha256(raw_bytes).hexdigest()[:20]
                        dest_file = dest_dir / f"hub_{ident}.png"
                        with open_picture(io.BytesIO(raw_bytes)) as test_img:
                            rgb = test_img.convert("RGBA").convert("RGB") if test_img.mode == "P" else test_img.convert("RGB")
                            rgb.save(dest_file)
                        results.append({
                            "topic": topic,
                            "path": str(dest_file.resolve()),
                            "source_title": f"HuggingFace:{hid} #{idx}",
                            "url": url,
                            "is_frame": False,
                            "source": f"hub:{hid}",
                        })
                except Exception as exc:
                    log.debug("Error pulling hub dataset %s: %s", hid, exc)
        except Exception as exc:
            log.warning("Hub dataset discovery failed for %s: %s", topic, exc)
        return results

    def search_internet_media(
        self,
        topic: str,
        limit: int = 15,
        extract_video_frames: bool = True,
    ) -> List[Dict[str, Any]]:
        """Search Wikimedia Commons, Wikipedia, Openverse, and web resources for media.

        Extracts image files and video/animation frame sequences across multiple concept facets.
        """
        results = []
        try:
            ci_path = self.root_dir / "projects" / "centering_image"
            if ci_path.is_dir() and str(ci_path) not in sys.path:
                sys.path.insert(0, str(ci_path))

            from image_search import MultiSourceSearch, CommonsSearch
            dest_dir = self.curated_cache_dir / "incoming"
            dest_dir.mkdir(parents=True, exist_ok=True)

            queries = [
                topic,
                f"{topic} face",
                f"{topic} full body",
                f"{topic} close up",
            ]
            per_query_limit = max(3, limit // len(queries))

            for q in queries:
                try:
                    searcher = MultiSourceSearch(
                        providers=["commons", "wikipedia", "openverse"],
                        timeout=12,
                        limit=per_query_limit,
                        deduplicate=True,
                    )
                    fetched = searcher.fetch({"name": q}, dest_dir)
                except Exception:
                    try:
                        fetched = CommonsSearch(timeout=10, limit=per_query_limit).fetch({"name": q}, dest_dir)
                    except Exception:
                        fetched = []

                for item in fetched:
                    p = Path(item.get("image_path", ""))
                    if p.is_file():
                        if extract_video_frames and p.suffix.lower() in (".gif", ".webp", ".mp4"):
                            frames = self._extract_frames(p, max_frames=4)
                            for f_path, frame_idx in frames:
                                results.append({
                                    "topic": topic,
                                    "path": str(f_path.resolve()),
                                    "source_title": item.get("title", ""),
                                    "url": item.get("url", ""),
                                    "is_frame": True,
                                    "frame_index": frame_idx,
                                })
                        else:
                            results.append({
                                "topic": topic,
                                "path": str(p.resolve()),
                                "source_title": item.get("title", ""),
                                "url": item.get("url", ""),
                                "is_frame": False,
                            })
        except Exception as exc:
            log.warning("DatasetCurator search encountered error: %s", exc)

        return results

    def _extract_frames(self, media_path: Path, max_frames: int = 4) -> List[Tuple[Path, int]]:
        """Extract representative frames from an animation or video."""
        frames = []
        try:
            with open_picture(media_path) as img:
                total_frames = getattr(img, "n_frames", 1)
                step = max(1, total_frames // max_frames)
                for i in range(0, total_frames, step):
                    if len(frames) >= max_frames:
                        break
                    img.seek(i)
                    frame_path = media_path.with_name(f"{media_path.stem}_frame{i}.png")
                    img.convert("RGB").save(frame_path)
                    frames.append((frame_path, i))
        except Exception as exc:
            noted("warp2/train/dataset_curator.py:DatasetCurator._extract_frames", exc)
        return frames

    def curate_and_filter_media(
        self,
        samples: List[Dict[str, Any]],
        min_quality: float = 0.5,
        top_k: int = 20,
    ) -> List[Dict[str, Any]]:
        """Filter media samples, keeping only the best verified items.

        User Intention: 'keep the best of them'
        Intention (2026-11-07, fix 1335): the readers look only at the pictures that are kept. The list is ordered
        and cut by picture quality alone, so a reader's look at a picture past the cut changed nothing and was
        thrown away. MEASURED: learn_true_image grew 676 -> 2,280 s with its time in this loop, every reader asked
        about every searched picture. Same pictures kept, same order, same tags; fewer reader calls. Each kept
        picture now carries how long its readers took (reader_seconds), so the cost per picture is a reading.
        Intention (2026-11-07, Claude hourly; design/RULES_FOR_EVERY_WORKER.md rule 4 - a loop stops when the turn
        ends): the readers look while the step's turn lasts. MEASURED: search_components_for_grown_concepts ran
        50+ minutes against its 600 s turn, every two-minute sample of it inside a reader call in this loop - the
        turn was read only between parts, never between pictures. The picture being read is finished and kept;
        the ones not reached are not kept (they are searched and read again next turn), so no unread picture is
        passed on as read. Outside a turn (no clock) every kept picture is read, as before.
        """
        from projects.behemoth_eye.eye.turn_clock import over
        evaluated = self._quality_ordered(samples, min_quality)[:top_k]
        judged = []
        for entry in evaluated:
            if judged and over(None):
                log.info("The turn ended: %d of %d kept pictures read; the rest wait for the next turn",
                         len(judged), len(evaluated))
                break
            self._judge_entry(entry)
            judged.append(entry)
        return judged

    def _quality_ordered(self, samples: List[Dict[str, Any]], min_quality: float) -> List[Dict[str, Any]]:
        """Intention: the samples that are real, new (by content hash) and good enough, best picture quality first."""
        evaluated = []
        seen_hashes = set()
        for s in samples:
            fpath = Path(s.get("path", ""))
            raw = pictures.bytes_of(fpath) if s.get("path") else None
            if raw is None:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)
            metrics = compute_image_quality(fpath)
            score = metrics.get("score", 0.0)
            if score >= min_quality:
                entry = dict(s)
                entry.update({"score": score, "quality_score": score, "metrics": metrics, "digest": digest})
                evaluated.append(entry)
        evaluated.sort(key=lambda x: x["quality_score"], reverse=True)
        return evaluated

    def _judge_entry(self, entry: Dict[str, Any]) -> None:
        """Intention: the readers say whether this kept picture is of its topic; their tags and verdict go on it,
        and how long they took. If they cannot be asked, the concept tags stand in, as before."""
        fpath = Path(entry.get("path", ""))
        score = entry["quality_score"]
        topic = entry.get("topic") or "visual_subject"
        started = time.monotonic()
        try:
            ci_path = self.root_dir / "projects" / "centering_image"
            if ci_path.is_dir() and str(ci_path) not in sys.path:
                sys.path.insert(0, str(ci_path))
            from readers import test_searched_image
            eval_res = test_searched_image(fpath, {"name": topic})
            entry["tags"] = eval_res.get("tags", [topic])
            entry["concept_scores"] = eval_res.get("detected_concepts", {})
            entry["concept_tags"] = eval_res.get("concept_tags", [])
            entry["attached_datasets"] = eval_res.get("attached_datasets", [])
            entry["preemptive_concepts"] = eval_res.get("preemptive_concepts", [])
            entry["reader_score"] = eval_res.get("score", score)
            # A reader that never looked is "not_judged", not "unverified" (same words as media.py / visual.py).
            entry["reader_verdict"] = "verified" if eval_res.get("passed") else (
                "not_judged" if eval_res.get("judged") is False else "unverified")
        except Exception:
            try:
                from concept_terms import tag_and_attach_concepts
                att = tag_and_attach_concepts({topic: score}, state_dir=self.state_dir)
                entry["tags"] = att["tags"]
                entry["concept_scores"] = att["concept_scores"]
                entry["concept_tags"] = att["concept_tags"]
                entry["attached_datasets"] = att["attached_datasets"]
                entry["preemptive_concepts"] = att["preemptive_concepts"]
            except Exception:
                entry["tags"] = [topic]
                entry["concept_scores"] = {topic: score}
                entry["concept_tags"] = [{"concept": topic, "confidence": score, "attached": False, "dataset": None, "preemptive": True}]
                entry["attached_datasets"] = []
                entry["preemptive_concepts"] = [topic]
        entry["reader_seconds"] = round(time.monotonic() - started, 3)

    def build_visual_dataset(
        self,
        dataset_name: str,
        curated_samples: List[Dict[str, Any]],
        split_ratio: float = 0.8,
    ) -> Dict[str, Any]:
        """Package curated media samples into a standardized training dataset."""
        target_dir = self.datasets_dir / dataset_name
        target_dir.mkdir(parents=True, exist_ok=True)

        examples = []
        for s in curated_samples:
            topic = s.get("topic", "visual_subject")
            examples.append({
                "instruction": f"Generate a visual representation of: {topic}",
                "topic": topic,
                "image_path": s.get("path"),
                "quality_score": s.get("quality_score", 1.0),
                "is_frame": s.get("is_frame", False),
                "source_url": s.get("url", ""),
                "verified": True,
                "tags": s.get("tags", [topic]),
                "concept_scores": s.get("concept_scores", {}),
                "concept_tags": s.get("concept_tags", []),
                "attached_datasets": s.get("attached_datasets", []),
                "preemptive_concepts": s.get("preemptive_concepts", []),
            })

            # Record in concept separation store if available
            try:
                from concept_separation import ConceptSeparationStore
                store = ConceptSeparationStore.instance(self.state_dir)
                store.record_observation(
                    image_id=s.get("digest") or hashlib.sha256(str(s.get("path")).encode()).hexdigest(),
                    path=s.get("path", ""),
                    subject=topic,
                    concept_scores=s.get("concept_scores", {topic: s.get("quality_score", 0.8)}),
                    attached_datasets=s.get("attached_datasets", []),
                    preemptive_concepts=s.get("preemptive_concepts", []),
                )
            except Exception as exc:
                noted("warp2/train/dataset_curator.py:DatasetCurator.build_visual_dataset", exc)

        n_train = max(1, int(len(examples) * split_ratio)) if len(examples) > 1 else len(examples)
        train_examples = examples[:n_train]
        test_examples = examples[n_train:]

        train_file = target_dir / "train.jsonl"
        test_file = target_dir / "test.jsonl"

        atomic_write_bytes(train_file, ("\n".join(canonical(e) for e in train_examples) + "\n").encode("utf-8"))
        atomic_write_bytes(test_file, ("\n".join(canonical(e) for e in test_examples) + "\n").encode("utf-8"))

        # User intention (Andrew, 2026-09-27): "This should happen durring any training on datasets
        # and continue until any data that is found for said thing that it has fits and is 100
        # for all data with the main and their subgroups."
        try:
            from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
            c_engine = CentroidClusterTrainingEngine(state_dir=self.state_dir, root_dir=self.root_dir)
            c_engine.process_dataset(label=dataset_name, dataset=examples)
        except Exception as exc:
            noted("warp2/train/dataset_curator.py:DatasetCurator.build_visual_dataset", exc)

        manifest = {
            "dataset_name": dataset_name,
            "created_at": now_iso(),
            "total_examples": len(examples),
            "total_samples": len(examples),
            "train_count": len(train_examples),
            "train_samples": train_examples,
            "test_count": len(test_examples),
            "test_samples": test_examples,
            "avg_quality_score": round(
                sum(s.get("quality_score", 0.0) for s in curated_samples) / max(1, len(curated_samples)), 3
            ),
        }
        atomic_write_bytes(target_dir / "dataset_manifest.json", canonical(manifest).encode("utf-8"))
        return manifest

    def discover_and_create_needed(
        self,
        topics: Sequence[str],
        min_samples: int = 15,
        target_quality: float = 0.4,
    ) -> List[Dict[str, Any]]:
        """Autonomously seek, curate, and build datasets for missing or requested topics.

        User intention (Andrew, 2026-09-28):
        "whenever it tryies to learn something new it should always get or make as many datasets with said thing
        and then learn all concepts in that dataset and refine it down to what is needed to learn as it learns it"
        """
        manifests = []
        for topic in topics:
            clean_name = "_".join(topic.lower().split())
            dataset_name = f"curated_{clean_name}"

            # If already exists and has sufficient samples, reuse unless empty or sparse
            existing_manifest = self.datasets_dir / dataset_name / "dataset_manifest.json"
            if existing_manifest.exists():
                try:
                    data = json.loads(existing_manifest.read_text(encoding="utf-8"))
                    if data.get("total_examples", 0) >= min_samples:
                        manifests.append(data)
                        continue
                except Exception as exc:
                    noted("warp2/train/dataset_curator.py:DatasetCurator.discover_and_create_needed", exc)

            raw_samples = []
            # 1. Pull real Hugging Face Hub image datasets
            raw_samples.extend(self.pull_hub_datasets(topic, limit_per_dataset=15))

            # 2. Search internet media across sources and concept facets
            raw_samples.extend(self.search_internet_media(topic, limit=20))

            # 3. Filter and curate high-quality media with concepts
            curated = self.curate_and_filter_media(raw_samples, min_quality=target_quality, top_k=35)

            if curated:
                manifest = self.build_visual_dataset(dataset_name, curated)
                manifests.append(manifest)
                log.info("Built dataset '%s' with %d curated items", dataset_name, manifest["total_examples"])

        return manifests

    def ingest_into_visual_learning(
        self,
        curated_samples: Sequence[Dict[str, Any]],
        subject: str,
    ) -> int:
        """Ingest curated dataset items directly into VisualLearning references and ConceptSeparationStore."""
        from warp2.ask.visual import VisualLearning, NORMAL_WEIGHT

        learning = VisualLearning(self.root_dir, self.state_dir)
        data = learning._load()
        ref_dir = self.state_dir / "images" / "references"
        ref_dir.mkdir(parents=True, exist_ok=True)

        added = 0
        for s in curated_samples:
            src_path = Path(s.get("path") or s.get("image_path") or "")
            # Intention (BUILD_LOG 1596c): the sample's own bytes are asked of the small form (the file when it is in
            # the warp, else the very bytes it had), and those bytes are what the reference is written from.
            raw = pictures.bytes_of(src_path) if str(src_path) not in ("", ".") else None
            if raw is None:
                continue

            digest = s.get("digest") or hashlib.sha256(raw).hexdigest()
            dest_file = ref_dir / f"{digest[:20]}.png"
            if not dest_file.is_file():
                atomic_write_bytes(dest_file, raw)

            ident = digest[:20]
            # Intention (2026-10-15, fix 7.7): A SAMPLE NO READER PASSED IS NOT
            # CONFIRMED. Every curated sample was written "confirmed" and
            # "verified" at the reader's score, else its sharpness, else a
            # made-up 0.85 — so a picture no reader judged was taught as the
            # subject. Now only a reader's pass, at its own score, confirms; the
            # rest wait "pending" for the readers or a person, with no score.
            judged = _reader_passed(s)
            score = float(s["reader_score"]) if judged else None
            ref_tags = s.get("tags") or [subject]
            concept_scores = s.get("concept_scores") or ({subject: score} if judged else {})
            concept_tags = s.get("concept_tags") or []
            attached_datasets = s.get("attached_datasets") or []
            preemptive_concepts = s.get("preemptive_concepts") or [subject]

            data["references"][ident] = {
                "id": ident,
                "subject": subject,
                "path": str(dest_file.resolve()),
                "digest": digest,
                "status": "confirmed" if judged else "pending",
                "source": s.get("source") or {"name": subject, "title": s.get("source_title", "")},
                "weight": NORMAL_WEIGHT,
                "found_at": time.time(),
                "round": 0,
                "wanted": [],
                "reader_score": score,
                "reader_observation": s.get("observation", f"Curated dataset reference for {subject}"),
                "reader_verdict": "verified" if judged else str(s.get("reader_verdict") or "not_judged"),
                "readers": ["dataset_curator"],
                "tags": ref_tags,
                "concept_scores": concept_scores,
                "concept_tags": concept_tags,
                "attached_datasets": attached_datasets,
                "preemptive_concepts": preemptive_concepts,
            }
            added += 1

            # Also record in ConceptSeparationStore
            try:
                from concept_separation import ConceptSeparationStore
                store = ConceptSeparationStore.instance(self.state_dir)
                store.record_observation(
                    image_id=ident,
                    path=dest_file,
                    subject=subject,
                    concept_scores=concept_scores,
                    attached_datasets=attached_datasets,
                    preemptive_concepts=preemptive_concepts,
                )
            except Exception as exc:
                noted("warp2/train/dataset_curator.py:DatasetCurator.ingest_into_visual_learning", exc)

        if added > 0:
            data["subjects"][subject] = "prepared"
            learning._save(data)
        return added
