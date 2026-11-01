# WARP2/projects/centering_image/tests/test_concept_index.py
# Used by: unittest and pytest discovery.
# Uses: concept_index.py, concept_terms.py, tests/fixtures/commons_metadata.json.
# Description: What admits a concept, and what it means for concepts to be shared.
# User intention: A candidate becomes a concept only when a reader, describing a
#   real image, uses it — so no list of unwanted words is needed anywhere.
import json
import tempfile
import unittest
from pathlib import Path

from concept_index import ConceptIndex, concept_tag
from concept_terms import TermExtractor

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'commons_metadata.json'


class ConceptIndexTests(unittest.TestCase):
    def setUp(self):
        self.real = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.index = ConceptIndex()
        extractor = TermExtractor()
        for subject, rows in self.real.items():
            self.index.propose(subject, extractor.from_references(rows))

    def test_research_alone_admits_nothing(self):
        self.assertGreater(len(self.index.candidates), 100)
        self.assertEqual(self.index.concepts(), [])

    def test_a_reader_naming_something_is_what_admits_it(self):
        self.index.ground('red apple', 'A red apple on a white background.')
        self.assertTrue(self.index.is_concept('red'))
        self.assertTrue(self.index.is_concept('apple'))
        # Filing wording no reader ever says stays a candidate forever, which is
        # the whole reason this project has no list of words to exclude.
        self.assertIn('iso speed rating', self.index.candidates)
        self.assertFalse(self.index.is_concept('iso speed rating'))

    def test_a_reader_can_name_something_research_never_read(self):
        self.assertNotIn('gleaming', self.index.candidates)
        grounded = self.index.read('red apple', 'A gleaming apple.')
        self.assertIn('gleaming', grounded)
        self.assertTrue(self.index.is_concept('gleaming'))

    def test_concepts_are_shared_across_subjects(self):
        self.index.ground('red apple', 'A red apple with a green leaf.')
        self.index.ground('green tree', 'A green tree.')
        self.assertIn('green', self.index.for_subject('red apple'))
        self.assertIn('green', self.index.for_subject('green tree'))
        self.assertNotIn('apple', self.index.for_subject('green tree'))

    def test_coverage_is_how_much_of_a_subject_is_already_held(self):
        self.index.ground('red apple', 'A red apple.')
        self.assertEqual(self.index.coverage(['red', 'apple']), 1.0)
        self.assertEqual(self.index.coverage(['red', 'apple', 'kraken', 'sphinx']), 0.5)
        self.assertEqual(self.index.coverage([]), 0.0)

    def test_a_word_under_every_subject_distinguishes_nothing(self):
        everywhere = ConceptIndex()
        extractor = TermExtractor()
        for subject in ('a', 'b', 'c'):
            everywhere.propose(subject, extractor.from_text('a round shape', 'description'))
        everywhere.propose('a', extractor.from_text('a lantern', 'description'))
        self.assertEqual(everywhere.distinguishing('round'), 0.0)
        self.assertGreater(everywhere.distinguishing('lantern'), 0.0)

    def test_the_index_travels_with_its_checkpoint(self):
        self.index.ground('red apple', 'A red apple.')
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / 'concepts.json'
            self.index.save(path)
            restored = ConceptIndex.load(path)
        self.assertEqual(restored.concepts(), self.index.concepts())
        self.assertEqual(restored.for_subject('red apple'),
                         self.index.for_subject('red apple'))

    def test_a_missing_index_is_an_empty_index(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(ConceptIndex.load(Path(home) / 'absent.json').concepts(), [])

    def test_one_naming_rule_for_a_concept_pair(self):
        self.assertEqual(concept_tag(' Red  APPLE ')['name'], 'red apple')
        self.assertEqual(concept_tag('red apple')['tag_id'], concept_tag('Red Apple')['tag_id'])
        self.assertEqual(concept_tag('red')['class'], 'visual_concept')
        with self.assertRaises(ValueError):
            concept_tag('   ')


if __name__ == '__main__':
    unittest.main()
