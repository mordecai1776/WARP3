# WARP3/projects/centering_image/tests/test_concept_seeding.py
# Used by: unittest and pytest discovery.
# Uses: concept_seeding.py, concept_index.py, concept_population.py.
# Description: Every grounded concept gets its persistent pair, and one subject
#   is presented to the population as the concepts it is made of.
# User intention (Andrew, 2026-09-08): "shared concepts that compose" — a subject
#   never seen must reuse the concepts already held.
import unittest

from concept_index import ConceptIndex, concept_tag
from concept_seeding import ConceptSeeding
from generator import form_tag


class SeedingTests(unittest.TestCase):
    def setUp(self):
        self.index = ConceptIndex()
        self.index.read('red apple', 'A red apple with a brown stem.')
        self.seeding = ConceptSeeding(self.index)

    def test_membership_follows_evidence(self):
        added = self.seeding.seed()
        self.assertEqual(sorted(added), self.index.concepts())
        self.assertEqual(self.seeding.population_state()['pairs'], len(self.index.concepts()))

    def test_seeding_twice_creates_nothing_twice(self):
        self.seeding.seed()
        before = self.seeding.population_state()['pairs']
        self.assertEqual(self.seeding.seed(), [])
        self.assertEqual(self.seeding.population_state()['pairs'], before)

    def test_a_proposed_but_ungrounded_term_has_no_pair(self):
        from concept_terms import Term
        self.index.propose('red apple', [Term('cultivar', 'category')])
        self.seeding.seed()
        pair_ids = set(self.seeding.population_state()['members'])
        self.assertNotIn(f"concept:{concept_tag('cultivar')['tag_id']}", pair_ids)

    def test_a_subject_is_read_as_the_concepts_it_is_made_of(self):
        self.seeding.seed()
        reading = self.seeding.reading(form_tag('red apple'))
        self.assertEqual(reading['concepts'], self.index.for_subject('red apple'))
        self.assertEqual(len(reading['attachments']), len(reading['concepts']))
        self.assertEqual(reading['tag']['name'], 'red apple')

    def test_a_never_seen_subject_reuses_what_is_already_held(self):
        self.seeding.seed()
        held = set(self.seeding.population_state()['members'])
        self.index.read('red boat', 'A red boat on grey water.')
        self.seeding.seed()
        after = set(self.seeding.population_state()['members'])
        self.assertTrue(held < after, 'the population grows without being rebuilt')
        self.assertIn('red', self.index.for_subject('red boat'))
        self.assertIn('red', self.index.for_subject('red apple'))
        self.assertEqual(concept_tag('red')['tag_id'], concept_tag('red')['tag_id'])

    def test_the_population_can_be_read_without_being_changed(self):
        self.seeding.seed()
        before = self.seeding.population_state()
        self.seeding.reading(form_tag('a subject nobody researched'))
        self.assertEqual(self.seeding.population_state(), before)


if __name__ == '__main__':
    unittest.main()
