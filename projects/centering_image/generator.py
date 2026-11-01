# WARP2/projects/centering_image/generator.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/generator.py
#  Used by   : projects/centering_image/experiment.py
#              projects/centering_image/tests/test_concept_seeding.py
#              projects/centering_image/tests/test_curriculum.py
#              projects/centering_image/tests/test_research_source.py
#              projects/centering_image/tests/test_retry.py
#              projects/centering_image/tests/test_searched_images_reader_and_tags.py
#              projects/centering_image/tests/test_spaces.py
#              projects/centering_image/tests/test_training.py
#  Uses      : hashlib
#              typing
#  Description:
#    Build image generation using the Eye model structure so centering
#    training can be tested.
#  User intention:
#    Build image generation using the Eye model structure so centering
#    training can be tested. (from: stated)
# ============================================================================
# used by: the centering image generation pipeline
# uses: the Eye model structure to project concept activations
# user intention notes: Build image generation using the Eye model structure so centering training can be tested.

from __future__ import annotations
import hashlib
from typing import Any

def concept_tag(name: str) -> dict:
    """Form a valid concept child tag for NestedTagInput projection."""
    text = " ".join(str(name).lower().split())
    if not text:
        raise ValueError("a concept needs a non-empty name")
    return {"tag_id": "concept:" + hashlib.sha256(text.encode()).hexdigest()[:20],
            "name": text, "class": "visual_concept",
            "data": {"concept": text}, "tags": [], "links": []}

def form_tag(subject: str, tags: Any = None) -> dict:
    """Use stable formed-tag identity; no text tokenizer substitutes for Eye tags.

    Attaches child concept tags so the Eye model projects all concept activations into vector space.
    """
    name = ' '.join(subject.lower().split())
    child_tags: list[dict] = []
    if tags:
        seen: set[str] = set()
        for t in tags:
            if isinstance(t, dict) and t.get("tag_id"):
                if t["tag_id"] not in seen:
                    seen.add(t["tag_id"])
                    child_tags.append(t)
            elif isinstance(t, str):
                cleaned = " ".join(t.lower().split())
                if cleaned and cleaned != name and cleaned not in seen:
                    seen.add(cleaned)
                    child_tags.append(concept_tag(cleaned))
    return {'tag_id': 'image:' + hashlib.sha256(name.encode()).hexdigest()[:20],
            'name': name, 'class': 'visual_subject', 'data': {'subject': name},
            'tags': child_tags, 'links': []}

def generate_image_tags(subject: str, tags: Any = None) -> dict:
    """Generate image tags for a given subject using the Eye model structure."""
    image_tags = form_tag(subject, tags)
    return image_tags

def test_generate_image_tags() -> None:
    """Test the generate_image_tags function."""
    subject = "test subject"
    tags = ["tag1", "tag2"]
    expected_tags = {'tag_id': 'image:' + hashlib.sha256(' '.join(subject.lower().split()).encode()).hexdigest()[:20],
                      'name': ' '.join(subject.lower().split()),
                      'class': 'visual_subject',
                      'data': {'subject': subject},
                      'tags': [{'tag_id': 'concept:' + hashlib.sha256('tag1'.lower().split()[0].encode()).hexdigest()[:20],
                                'name': 'tag1', 'class': 'visual_concept',
                                'data': {'concept': 'tag1'}, 'tags': [], 'links': []},
                       {'tag_id': 'concept:' + hashlib.sha256('tag2'.lower().split()[0].encode()).hexdigest()[:20],
                        'name': 'tag2', 'class': 'visual_concept',
                        'data': {'concept': 'tag2'}, 'tags': [], 'links': []}],
                      'links': []}
    assert generate_image_tags(subject, tags) == expected_tags

if __name__ == "__main__":
    test_generate_image_tags()
