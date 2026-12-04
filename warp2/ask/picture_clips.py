# WARP3/warp2/ask/picture_clips.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/picture_clips.py
#  Used by   : warp2/work/side/media_lessons.py (lessons_of("picture")); tests.
#  Uses      : warp2/ask/media_clips.py (ClipList - the kept list, the place in it, the labels);
#              warp2/tags/media/clips.py (is_small - a picture whose file was sent on is still here in its small
#              form); (stdlib) json, pathlib.
#  Description:
#    THE WARP'S OWN LABELLED PICTURES AS A LIST OF LESSONS. The curated datasets (state/datasets/curated_<topic>/
#    train.jsonl and test.jsonl) name pictures the warp gathered and checked, each with the topic it shows. Every
#    such picture that is here - its file, or its small form - is a lesson with its topic as the label. A topic
#    with more than one picture holds its last one apart (never taught), so there is something to measure with;
#    a topic with one picture is taught only. Nothing is fetched: the pictures are the machine's own.
#  User intention (Andrew, 2026-12-03 17:13): picture, sound, video and 3D are to be experimented with until
#    solutions are found; (23:01): "do not leave things like that form not on" - the picture lessons were paused
#    because they gave the Eye arrays. These are the pictures in the dehydrated form. BUILD_LOG 2605.
# ============================================================================
"""The warp's curated pictures, each with its topic, as the clips a lesson turn takes."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.ask.media_clips import ClipList


def here(path: Path) -> bool:
    """Intention: whether a picture can be read on this machine - its file, or its small form."""
    if Path(path).is_file():
        return True
    from warp2.tags.media.clips import is_small
    return is_small(path)


class PictureClips(ClipList):
    """The curated pictures: a topic a label, the last picture of a topic with several held apart."""

    def __init__(self, state, present=here) -> None:
        """Intention: kept in state/picture_learning/curated; `present` says whether a picture is here (a test
        hands its own)."""
        super().__init__(Path(state) / "picture_learning" / "curated")
        self.state, self.present = Path(state), present

    def by_topic(self) -> dict:
        """Intention: {topic: the pictures that show it and are here}, each named once, in order - read from the
        curated datasets' own rows. A picture is named by where it is under the state folder."""
        found: dict = {}
        home = self.state / "datasets"
        if not home.is_dir():
            return found
        for split in sorted(home.glob("curated_*/*.jsonl")):
            for line in split.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    row = json.loads(line)
                except ValueError:  # fault: ok a line that is not a row names no picture
                    continue
                if not isinstance(row, dict) or not row.get("topic") or not row.get("image_path"):
                    continue
                name = str(row["image_path"]).replace("\\", "/").rsplit("/", 1)[-1]
                address = f"curated_media/incoming/{name}"
                if self.present(self.state / address):
                    found.setdefault(str(row["topic"]), {})[name] = address
        return {topic: sorted(named.items()) for topic, named in found.items()}

    def make_list(self, split: str) -> list:
        """Intention: [address, name, label] - a topic's last picture held apart when it has more than one, every
        other picture taught."""
        held = split == "held"
        out = []
        for topic, pictures in sorted(self.by_topic().items()):
            apart = pictures[-1:] if len(pictures) > 1 else []
            for name, address in (apart if held else [one for one in pictures if one not in apart]):
                out.append([address, name, topic])
        return out

    def fetched(self, address: str, name: str) -> Path:
        """Intention: the picture where it already is - nothing is fetched or copied."""
        return self.state / address
