# WARP3/warp2/house/tag_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tag_lessons.py
#  Used by   : warp2/house/tag_lora.py (what the house's language models are
#              taught).
#  Uses      : warp2/app/parts/eye_digest.py (read_digest: the Eye's hierarchy,
#              read small in a process of its own); warp2/house/
#              web_tag_lessons.py (the graph's web tags, BUILD_LOG 1508); warp2/house/
#              door_lessons.py (every exchange with a model, tags in and out - BUILD_LOG 1657c);
#              stdlib hashlib, re.
#  Description:
#    LESSONS IN THE EYE'S TAGS, BOTH WAYS. A tag is a concept's name as the Eye
#    keeps it, short: "#" and the name with "_" for spaces. From what the Eye
#    last wrote:
#      - each concept's mix (what it is made of, strongest part first):
#          tags in, tags out:   "#cat ->parts"           -> "#paw #fur"
#                               "#paw #fur ->whole"      -> "#cat"
#          words in, tags out:  "Name the parts of cat as tags." -> "#paw #fur"
#          tags in, words out:  "Say in words: #cat #paw #fur"
#                                                -> "cat is made of paw, fur."
#      - each concept's strongest tie:  "#cat ~?" -> "#dog"
#    EVERY LESSON IS IN THE DOOR'S FORM (BUILD_LOG 2643): the prompt as the tag
#    door gives one, the answer as the door reads one - the form the models are
#    really asked in. The forms above are what is taught inside it.
#    Every lesson has a key (its prompt's hash). Lessons alternate, by key,
#    between being learned and being held back to check that learning helped.
#  User intention (Andrew, 2026-11-09 19:05): "training those new models to give
#    adaptation to at least run from compressed tags like the eye" - chosen:
#    both ways. (BUILD_LOG 1484.)
# ============================================================================
"""Lessons in the Eye's tags, both ways, from what the Eye last wrote; half learned, half held back."""
from __future__ import annotations

import hashlib
import re


def tag(name: str) -> str:
    """Intention: a concept's name as a short tag."""
    return "#" + re.sub(r"\s+", "_", str(name).strip())


def key(prompt: str) -> str:
    """Intention: a lesson's key - the same prompt, the same key, on any machine."""
    return hashlib.sha256(str(prompt).encode("utf-8")).hexdigest()


# Intention: the kind the door's own lessons carry (warp2/house/door_lessons.py) - already in the door's form.
DOOR_KIND = "(door)"


def in_the_doors_form(lesson: dict) -> dict:
    """A lesson as the warp really asks and reads: tags in through the door, the answer in the form the door takes.

    Intention (BUILD_LOG 2643; measured 2026-12-04: with their tag adapters on, all three house models answered 0 of
    3 real asks in words; with them off, 3 of 3. What they answered instead was "#decide:_gate_accepts:_accept",
    '#"' and "<wt:709033>" - the bare answers of these lessons): THE LESSONS TAUGHT ANSWERS THE DOOR DOES NOT TAKE.
    Every real ask reaches a model through the tag door (warp2/models/tag_door.py): the key to the form, the prompt
    as tags, and "nothing outside tags is read". The Eye's tag lessons and the web-tag lessons were taught bare -
    "tags: #cat ->parts" answered "#paw #fur", "web tag: ... ->token" answered "<wt:7>" - in the same chat form as
    a real ask. So the adapter learned that the answer to anything is a bare code, outside every tag. Now each such
    lesson goes in as the door gives a prompt and its answer is held as the door reads one ([[say "#paw #fur"]
    answer]). What is taught is the same; the form is the one the model is used in. A door lesson is already so.
    """
    if str(lesson.get("kind") or "").endswith(DOOR_KIND):
        return lesson
    from warp2.models.tag_door import as_answer_tags, tags_in
    prompt = tags_in(lesson["prompt"])
    return {**lesson, "key": key(prompt), "prompt": prompt, "answer": as_answer_tags(lesson["answer"])}


class TagLessons:
    """The lessons the Eye's last write gives."""

    def __init__(self, state, digest=None) -> None:
        """Intention: where the Eye writes; a test hands in its own hierarchy."""
        self.state = state
        self._digest = digest

    def digest(self) -> dict:
        """Intention: the Eye's hierarchy, read small; {} when the Eye has written none."""
        if self._digest is None:
            from warp2.app.parts.eye_digest import read_digest
            self._digest = read_digest(self.state)
        return self._digest

    def lessons(self) -> list:
        """Intention: [{key, prompt, answer, kind}] from every mix and every strongest tie, in key order."""
        side = self.digest().get("concepts") or {}
        out = []
        for name, mix in sorted((side.get("mixes") or {}).items()):
            parts = [p for p, _w in sorted((mix.get("parts") or {}).items(), key=lambda kv: -abs(float(kv[1])))]
            if not parts:
                continue
            tags = " ".join(tag(p) for p in parts)
            out += [self._one(f"tags: {tag(name)} ->parts", tags, "tags to tags"),
                    self._one(f"tags: {tags} ->whole", tag(name), "tags to tags"),
                    self._one(f"Name the parts of {name} as tags.", tags, "words to tags"),
                    self._one(f"Say in words: {tag(name)} {tags}", f"{name} is made of {', '.join(parts)}.",
                              "tags to words")]
        relations = side.get("relations")
        for name in (relations.named() if hasattr(relations, "named") else []):
            ties = relations.ties(name, 1)
            if ties:
                out.append(self._one(f"tags: {tag(name)} ~?", tag(ties[0][0]), "tags to tags"))
        # Intention (Andrew, 2026-11-10 20:04: "We need to train a lora for the models"; 18:58: tags learned "exactly
        # like tokens, to include web tags"; BUILD_LOG 1508): and the knowledge graph's own web tags, both ways
        # (warp2/house/web_tag_lessons.py).
        if self.state is not None:
            from warp2.house.web_tag_lessons import WebTagLessons
            out += WebTagLessons(self.state).lessons()
            # Intention (Andrew, 2026-11-15 13:59: the LoRAs are "to make the models work with the dehydrated tag
            # system"; BUILD_LOG 1657c): and every exchange the warp has had with a model, tags in, tags out.
            from warp2.house.door_lessons import DoorLessons
            out += DoorLessons(self.state).lessons()
        return sorted((in_the_doors_form(lesson) for lesson in out), key=lambda lesson: lesson["key"])

    @staticmethod
    def _one(prompt: str, answer: str, kind: str) -> dict:
        """Intention: one lesson with its key."""
        return {"key": key(prompt), "prompt": prompt, "answer": answer, "kind": kind}

    @staticmethod
    def halves(lessons: list) -> tuple:
        """Intention: (to learn, held back) - every other lesson in key order."""
        return lessons[0::2], lessons[1::2]
