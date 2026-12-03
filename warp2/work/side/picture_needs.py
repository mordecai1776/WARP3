# WARP3/warp2/work/side/picture_needs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/picture_needs.py
#  Used by   : warp2/work/side/true_image_lessons.py (at the end of a turn),
#              warp2/work/side/tests/test_picture_needs.py.
#  Uses      : warp2/train/dataset_curator.py (DatasetCurator — the dataset
#              generation system), warp2/tags/media/pictures.py (file_of);
#              (stdlib) shutil, time.
#  Description:
#    Each kind of the picture head asks for the pictures it shows best in.
#    When the step it is on keeps losing — its last LOOKED lessons helped
#    less than HELP_BELOW of the time — the dataset generation system is
#    asked for the next of the kind's topics (lens bending: buildings,
#    streets, rooms ...); the pictures it gathers are copied to
#    state/visual_learning/needs/<kind>/<topic>/, which the lessons take
#    pictures from in turn like every other source (warp2/ask/all_pictures.py
#    "needs"). One topic at a time, no more often than ASK_EVERY for a kind.
#  User intention (Andrew, 2026-10-28): "look into wiring the dataset
#    generation system to this part of the eye as well as the normal concept
#    pairs"; "go on and do so". Plan: design/plans/
#    DATASETS_FOR_THE_HEAD_AND_CONCEPTS.md, step 1. BUILD_LOG 863.
# ============================================================================
"""Each kind of the picture head asks the dataset generation system for the pictures it shows best in."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

# Intention: what each family of kinds shows best in — where its error is plainest to see.
LINES = ("building facade", "city street", "room interior", "bridge", "railway tracks", "tiled floor")
TEXTURE = ("fabric texture", "tree foliage", "printed text page", "brick wall", "gravel", "hair close-up")
COLOUR = ("colorful market", "flowers", "sunset sky", "paintings gallery", "fruit stall", "street signs")
LIGHT = ("night street", "dim room", "bright sky", "backlit portrait", "snow field", "stage lights")
NEEDS = {
    **{k: LINES for k in ("lens bending", "rolling shutter", "sub-pixel shift", "row slip", "wrong width")},
    **{k: TEXTURE for k in ("defocus blur", "motion blur", "sharpening halos", "compression", "broken data",
                            "lost blocks", "resize chain")},
    **{k: COLOUR for k in ("colour fringing", "white balance", "tone curve", "colour resolution", "channel mixup",
                           "colour mosaic")},
    **{k: LIGHT for k in ("vignetting", "flare", "light halo", "sensor noise", "clipping")},  # light halo: BUILD_LOG 893
}
# Intention: any other kind — detailed photographs.
DEFAULT = ("detailed photograph", "city street", "tree foliage")
# Intention: how many of the step's last lessons are looked at, and the fewest that are enough to say.
LOOKED, ENOUGH = 200, 40
# Intention: a step whose lessons helped less than this share of the time is losing.
HELP_BELOW = 0.5
# Intention: the least time between two asks for one kind.
ASK_EVERY = 6 * 3600.0
# Intention: where the gathered pictures are kept, under state/.
FOLDER = Path("visual_learning") / "needs"


def topics_of(kind: str) -> tuple:
    """Intention: what a kind shows best in (its family's topics — every resize and upscale shows in fine texture —
    or detailed photographs)."""
    if "resize" in str(kind) or "upscaled" in str(kind):
        return TEXTURE
    return NEEDS.get(str(kind), DEFAULT)


class PictureNeeds:
    """Intention: when a kind's step keeps losing, its next topic asked of the dataset generation system."""

    def __init__(self, root: Path, state: Path, curator=None) -> None:
        """Intention: the curator (passed in by tests) and where the pictures go."""
        self.root, self.state = Path(root), Path(state)
        self._curator = curator

    def curator(self):
        """Intention: the dataset generation system, made when first needed."""
        if self._curator is None:
            from warp2.train.dataset_curator import DatasetCurator
            self._curator = DatasetCurator(self.root, self.state)
        return self._curator

    def due(self, progress: dict, kind: str, strength, now: float | None = None):
        """Intention: the topic to ask for now, or None — the step's lessons are enough to say, they help less than
        HELP_BELOW of the time, and the kind was not asked for within ASK_EVERY."""
        now = time.time() if now is None else float(now)
        rows = [r for r in progress.get("results", []) if r.get("why") == "lesson" and r.get("kind") == kind
                and r.get("strength") == strength][-LOOKED:]
        if len(rows) < ENOUGH:
            return None
        helped = sum(1 for r in rows if r["off_corrected"] < r["off_shown"]) / len(rows)
        asked = progress.get("needs", {}).get(kind, {})
        if helped >= HELP_BELOW or now - float(asked.get("at", 0.0)) < ASK_EVERY:
            return None
        topics = topics_of(kind)
        return topics[int(asked.get("next", 0)) % len(topics)]

    def ask(self, progress: dict, kind: str, topic: str, now: float | None = None) -> dict:
        """Intention: the topic's pictures gathered and copied where the lessons take pictures from; what came, kept
        in the progress (when, the next topic, how many each topic gave)."""
        now = time.time() if now is None else float(now)
        asked = progress.setdefault("needs", {}).setdefault(kind, {"next": 0, "got": {}})
        asked["at"], asked["next"] = now, int(asked.get("next", 0)) + 1
        where = self.state / FOLDER / _slug(kind) / _slug(topic)
        got = 0
        for manifest in self.curator().discover_and_create_needed([topic], min_samples=15):
            for sample in list(manifest.get("train_samples") or []) + list(manifest.get("test_samples") or []):
                # Intention (BUILD_LOG 1586): the file itself is needed here, to copy - one whose original went to
                # deep storage is brought back first (warp2/tags/media/pictures.py).
                from warp2.tags.media import pictures
                source = pictures.file_of(str(sample.get("image_path") or ""))
                if source is not None:
                    where.mkdir(parents=True, exist_ok=True)
                    target = where / source.name
                    if not target.exists():
                        shutil.copy2(source, target)
                        got += 1
        asked.setdefault("got", {})[topic] = int(asked.get("got", {}).get(topic, 0)) + got
        return {"kind": kind, "topic": topic, "pictures": got}


def _slug(text: str) -> str:
    """Intention: a name safe as a folder."""
    return "_".join("".join(c if c.isalnum() else " " for c in str(text).lower()).split()) or "unnamed"
