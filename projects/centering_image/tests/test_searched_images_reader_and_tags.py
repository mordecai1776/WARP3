# WARP3/projects/centering_image/tests/test_searched_images_reader_and_tags.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_searched_images_reader_and_tags.py
#  Used by   : unittest and pytest discovery.
#  Uses      : readers.py, concept_terms.py, generator.py, trainer.py, research_source.py.
#  Description:
#    Verifies that searched images are tested by vision readers, that rich concept
#    and attribute tags are extracted from observations and metadata, and that tags
#    are retained for later training in both the formed tag and TrainingBlock.
#  User intention (Andrew, 2026-09-08):
#    "The reader also needs to test the searched images"
#    "It should add as many tags as it can for later training this should happen in the projects as well"
# ============================================================================
import json
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

from concept_index import ConceptIndex
from concept_terms import extract_all_tags, TermExtractor
from generator import form_tag
from readers import test_searched_image
from research_source import SubjectResearch
from trainer import TrainingBlock


def _create_sample_image(path: Path, pattern: str = "circle", size: tuple[int, int] = (64, 64)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, color="white")
    draw = ImageDraw.Draw(im)
    if pattern == "circle":
        draw.ellipse([size[0] // 4, size[1] // 4, size[0] * 3 // 4, size[1] * 3 // 4], fill="red")
    elif pattern == "stripes":
        for x in range(0, size[0], 8):
            draw.line([(x, 0), (x, size[1])], fill="blue", width=2)
    elif pattern == "blank":
        pass  # Solid white
    im.save(path, format="PNG")
    return path


class MockReader:
    def __init__(self, name="mock_vision", score=0.92, observation="A sharp red apple on a desk"):
        self.name = name
        self.score = score
        self.observation = observation

    def read(self, image_path, tag):
        return {
            "name": self.name,
            "observation": self.observation,
            "difference": "No major flaws",
            "score": self.score,
            "quality": {"clarity": 0.9, "shape_accuracy": 0.9, "detail": 0.85, "artifact_free": 0.95},
            "score_kind": "explicit",
            "basis": "mock reader validation",
            "raw": self.observation,
            "model": self.name,
            "duration_seconds": 0.05,
        }


class SearchedImagesReaderAndTagsTest(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path("/tmp/test_centering_reader") if Path("/tmp").is_dir() else Path("./temp_test_reader")
        self.test_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        import shutil
        if self.test_dir.exists() and "temp_test_reader" in str(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_test_searched_image_with_custom_reader(self):
        """test_searched_image uses vision reader to evaluate candidate image."""
        img = _create_sample_image(self.test_dir / "apple.png", pattern="circle")
        mock = MockReader(score=0.95, observation="A bright red apple with clear stem")

        eval_res = test_searched_image(img, {"name": "red apple"}, readers=[mock])
        self.assertTrue(eval_res["passed"])
        self.assertEqual(eval_res["score"], 0.95)
        self.assertIn("bright red apple", eval_res["observation"])
        self.assertEqual(len(eval_res["readers"]), 1)

    def test_extract_all_tags_from_reader_observation_and_metadata(self):
        """extract_all_tags extracts single words, pairs, and categories into clean tags."""
        meta = {
            "title": "File:Vintage Sports Car 1965.jpg",
            "description": "A classic red convertible driving along coastal highway.",
            "categories": "Sports cars of Italy|Vintage vehicles|Automotive photography",
            "reader_observation": "A red sports car with chrome bumpers and wire wheels.",
        }
        tags = extract_all_tags(meta, subject="sports car")

        self.assertIn("sports car", tags)
        self.assertIn("car", tags)
        self.assertIn("red", tags)
        self.assertIn("vintage", tags)
        self.assertIn("convertible", tags)
        self.assertIn("chrome", tags)
        # Function words like 'of', 'and', 'with' are excluded
        self.assertNotIn("of", tags)
        self.assertNotIn("with", tags)
        self.assertGreater(len(tags), 10)

    def test_form_tag_with_child_tags(self):
        """form_tag incorporates child concept tags."""
        tags_list = ["red", "circle", "bright", "glossy"]
        tag = form_tag("red circle", tags=tags_list)

        self.assertEqual(len(tag["tags"]), 4)
        for child in tag["tags"]:
            self.assertEqual(child["class"], "visual_concept")
            self.assertTrue(child["tag_id"].startswith("concept:"))

        # Intention: the Eye's tag input was taken out with the other Eye parts
        # on 2026-09-19; the formed tag itself is what is checked now.

    def test_training_block_stores_tags(self):
        """TrainingBlock.add stores and preserves tags on training examples."""
        block = TrainingBlock("eye-pixel-pairs-v1")
        img = _create_sample_image(self.test_dir / "train.png", pattern="stripes")
        tag = form_tag("blue stripes", tags=["blue", "stripes"])

        ex = block.add(tag, img, 0.9, readers=[], tags=["blue", "stripes", "pattern"])
        self.assertEqual(ex["tags"], ["blue", "stripes", "pattern"])

        # Deduplication retains/merges tags
        ex2 = block.add(tag, img, 0.9, readers=[], tags=["vertical"])
        self.assertIn("vertical", ex2["tags"])
        self.assertIn("blue", ex2["tags"])

    def test_subject_research_evaluates_searched_images_and_returns_tags(self):
        """SubjectResearch.research tests candidates with reader and outputs all_tags."""
        class StubSearchWithRealFiles:
            def __init__(self, file_path):
                self.file_path = file_path

            def fetch(self, tag, destination):
                return [{
                    "image_path": str(self.file_path),
                    "title": "File:Crimson Apple Fruit.jpg",
                    "attribution": {
                        "ObjectName": "Crimson Apple",
                        "ImageDescription": "Crisp red apple on a wooden branch",
                        "Categories": "Apples|Orchard fruit|Red objects",
                    },
                    "source_page": "https://commons.wikimedia.org/wiki/apple",
                }]

        test_img = _create_sample_image(self.test_dir / "research_apple.png", pattern="circle")
        search = StubSearchWithRealFiles(test_img)
        researcher = SubjectResearch(search=search)
        index = ConceptIndex()

        mock_reader = MockReader(score=0.9, observation="A ripe red apple with polished skin")
        record = researcher.research(form_tag("red apple"), self.test_dir, index, readers=[mock_reader])

        self.assertEqual(record["reference_count"], 1)
        ref = record["references"][0]
        # Verified that reader evaluation was performed
        self.assertIn("reader_evaluation", ref)
        self.assertEqual(ref["reader_verdict"], "verified")
        self.assertEqual(ref["score"], 0.9)
        # Verified that tags were extracted
        self.assertIn("tags", ref)
        self.assertIn("apple", ref["tags"])
        self.assertIn("red", ref["tags"])
        # Verified all_tags is present in research record
        self.assertIn("all_tags", record)
        self.assertGreater(len(record["all_tags"]), 5)


if __name__ == "__main__":
    unittest.main()
