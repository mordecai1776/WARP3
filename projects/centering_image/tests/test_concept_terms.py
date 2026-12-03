# WARP3/projects/centering_image/tests/test_concept_terms.py
# Used by: unittest and pytest discovery.
# Uses: concept_terms.py; tests/fixtures/commons_metadata.json — real Wikimedia
#       Commons metadata for eight subjects, captured 2026-09-08.
# Description: Term extraction is tested against real research text, not invented text.
# User intention: The extractor must propose everything and reject nothing, so
#   that what counts as a concept stays a measured judgement made later.
import json
import unittest
from pathlib import Path

from concept_terms import (TermExtractor, adjacent_pairs, head_phrase,
                           strip_markup, word_terms)

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'commons_metadata.json'


class TermTests(unittest.TestCase):
    def setUp(self):
        self.real = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.extractor = TermExtractor()

    def test_stored_markup_never_becomes_a_term(self):
        described = [row for rows in self.real.values() for row in rows
                     if '<a href' in row['description']]
        self.assertTrue(described, 'the fixture must contain real stored HTML')
        for row in described:
            terms = {t.text for t in self.extractor.from_text(row['description'], 'description')}
            for markup in ('href', 'class', 'title', 'commons', 'wikimedia', 'https'):
                self.assertNotIn(markup, terms)

    def test_a_category_reduces_to_the_thing_it_is_about(self):
        self.assertEqual(head_phrase('Landscapes of Laos'), 'landscapes')
        self.assertEqual(head_phrase('Carved wooden seats'), 'carved wooden seats')
        self.assertEqual(head_phrase('Butterflies images by Zcebeci'), 'butterflies images')

    def test_only_words_that_were_adjacent_become_a_pair(self):
        pairs = adjacent_pairs('a red apple on a white plate')
        self.assertIn('red apple', pairs)
        self.assertIn('white plate', pairs)
        self.assertNotIn('apple white', pairs)

    def test_function_words_are_removed_but_subjects_are_not(self):
        self.assertEqual(word_terms('A trunk against the blue sky'),
                         ['trunk', 'blue', 'sky'])

    def test_nothing_is_rejected_for_being_uninteresting(self):
        terms = {t.text for t in self.extractor.from_references(self.real['wooden chair'])}
        self.assertIn('chairs', terms)
        # Camera and filing wording is proposed like everything else. Refusing
        # it here would be the hand-written filter this design exists without.
        self.assertIn('iso speed rating', terms)

    def test_every_text_field_of_a_reference_is_read(self):
        # Intention: a term keeps the FIRST field it was read from, so this
        # reference gives each field wording the earlier fields do not have.
        row = {'title': 'Orchard', 'object_name': 'Basket',
               'description': 'A ripe apple.', 'categories': 'Autumn harvests|'}
        sources = {t.source: t.text for t in self.extractor.from_reference(row)}
        self.assertEqual(sorted(set(sources)),
                         ['category', 'description', 'object_name', 'title'])

    def test_a_description_cut_off_mid_tag_leaks_no_markup(self):
        # Intention: stored text arrives truncated. The unfinished tag is still
        # transport and its attributes must not become concepts.
        terms = {t.text for t in self.extractor.from_text(
            'A green tree, see <a href="https://en.wikipedia.org/wiki/Tree" class="ext',
            'description')}
        self.assertEqual(terms, {'green', 'tree', 'see', 'green tree', 'tree see'})
        for markup in ('href', 'https', 'wikipedia', 'org', 'class', 'ext'):
            self.assertNotIn(markup, terms)

    def test_transport_is_not_research(self):
        self.assertEqual(strip_markup('<i>Red <a href="x">apple</a></i>'), 'Red apple')


if __name__ == '__main__':
    unittest.main()
