# WARP3/projects/centering_image/research_source.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/research_source.py
#  Used by   : projects/centering_image/experiment.py,
#              projects/centering_image/research_curriculum.py,
#              projects/centering_image/tests/test_research_source.py.
#  Uses      : projects/centering_image/image_search.py (CommonsSearch),
#              projects/centering_image/concept_terms.py (TermExtractor),
#              projects/centering_image/concept_index.py (ConceptIndex);
#              (stdlib) re, time, pathlib, typing.
#  Description:
#    One research pass on one subject: fetch reference images with their
#    original text, strip the transport that Commons wraps that text in, and
#    propose every term the text contains to the shared concept index. It
#    grounds nothing — grounding needs a reader looking at an image.
#  User intention (Andrew, 2026-09-08):
#    "training on being able to produce new kinds of images from research."
#    Research runs because a subject is new, not because training has already
#    failed on it, so this part is callable before the first attempt.
# ============================================================================
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from concept_index import ConceptIndex
from concept_terms import TermExtractor

# Intention: 'File:' and a file extension are how Commons transports a name.
# Removing them is the same act as removing HTML from a description, and it
# carries no opinion about which subjects may be researched.
_FILE_PREFIX = re.compile(r"^\s*file\s*:\s*", re.I)
_EXTENSION = re.compile(r"\.(?:jpe?g|png|gif|tiff?|svg|webp)\s*$", re.I)
_SERIAL = re.compile(r"[\s_-]+\d+\s*$")


def plain_title(title: object) -> str:
    """Intention: recover the words a Commons file name was actually given,
    without the namespace, the extension or the copy number after it."""
    text = _FILE_PREFIX.sub("", str(title or ""))
    text = _EXTENSION.sub("", text)
    text = _SERIAL.sub("", text)
    return text.replace("_", " ").strip()


class CommonsFacts:
    """Reads one Commons result into the text fields research is made of.

    Intention: the smallest part that knows Commons' storage shape. Every
    other part of the research path reads plain fields, so a second source
    can be added later without any of them changing.
    """

    def reference(self, found: Mapping[str, Any]) -> dict[str, Any]:
        """Intention: one search result becomes one reference record, keeping
        the image path and the source page so evidence stays traceable."""
        meta = found.get("attribution") or {}

        def value(key: str) -> str:
            field = meta.get(key)
            if isinstance(field, dict):
                return str(field.get("value", ""))
            return str(field or "")

        return {"title": plain_title(found.get("title")),
                "object_name": value("ObjectName"),
                "description": value("ImageDescription"),
                "categories": value("Categories"),
                "image_path": found.get("image_path"),
                "source_page": found.get("source_page"),
                "url": found.get("url")}

    def references(self, results: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """Intention: a failed download is kept as a reported error rather than
        silently dropped, so a research pass can never look richer than it was."""
        rows = []
        for found in results:
            if found.get("error"):
                rows.append({"error": found["error"], "url": found.get("url"),
                             "title": plain_title(found.get("title"))})
                continue
            rows.append(self.reference(found))
        return rows


class SubjectResearch:
    """One research pass on one subject: references in, candidate terms out.

    Intention: the part that turns 'a subject we have not learned' into
    material. It proposes to the index and never admits anything, because what
    counts as a concept is decided by a reader against a real image.
    """

    def __init__(self, search=None, facts: CommonsFacts | None = None,
                 extractor: TermExtractor | None = None) -> None:
        """Intention: the search adapter is supplied so a test can research
        without a network and the runner can research with one."""
        if search is None:
            from image_search import CommonsSearch
            search = CommonsSearch()
        self.search = search
        self.facts = facts or CommonsFacts()
        self.extractor = extractor or TermExtractor()

    def gather(self, tag: Mapping[str, Any], destination) -> list[dict[str, Any]]:
        """Intention: fetch this subject's references and read their text."""
        found = self.search.fetch(tag, destination)
        return self.facts.references(found)

    def research(self, tag: Mapping[str, Any], destination,
                 index: ConceptIndex, readers: Any = None) -> dict[str, Any]:
        """Run one pass, test searched images with readers, and record candidate terms and training tags.

        User intention (Andrew, 2026-09-08):
        "The reader also needs to test the searched images"
        "It should add as many tags as it can for later training this should happen in the projects as well"
        """
        from readers import test_searched_image
        from concept_terms import extract_all_tags

        references = self.gather(tag, destination)
        usable = [row for row in references if not row.get("error")]

        # Test each searched image with the readers
        all_tags = []
        for ref in usable:
            img_path = ref.get("image_path")
            if img_path and Path(img_path).is_file():
                eval_res = test_searched_image(img_path, tag, readers=readers)
                ref["reader_evaluation"] = eval_res
                ref["score"] = eval_res.get("score", 0.0)
                ref["observation"] = eval_res.get("observation", "")
                ref["reader_verdict"] = "verified" if eval_res.get("passed") else "unverified"
                ref["concept_scores"] = eval_res.get("detected_concepts", {})
                ref["concept_tags"] = eval_res.get("concept_tags", [])
                ref["attached_datasets"] = eval_res.get("attached_datasets", [])
                ref["preemptive_concepts"] = eval_res.get("preemptive_concepts", [])
                # Ground what the reader observed into the concept index
                if eval_res.get("observation"):
                    index.read(tag["name"], eval_res["observation"])
            # Extract as many tags as possible from this reference and reader observations
            ref_tags = (ref.get("reader_evaluation") or {}).get("tags") or extract_all_tags(ref, subject=tag.get("name"))
            ref["tags"] = ref_tags
            all_tags.extend(ref_tags)

        terms = self.extractor.from_references(usable)
        proposed = index.propose(tag["name"], terms)
        known = [term for term in proposed if index.is_concept(term)]
        all_tags = sorted(set(all_tags + proposed))

        return {"subject": tag["name"], "tag_id": tag["tag_id"],
                "time": time.time(),
                "references": references,
                "reference_count": len(usable),
                "errors": [row for row in references if row.get("error")],
                "proposed": sorted(set(proposed)),
                "already_known": sorted(set(known)),
                "all_tags": all_tags,
                "coverage": index.coverage(proposed)}


__all__ = ["CommonsFacts", "SubjectResearch", "plain_title"]
