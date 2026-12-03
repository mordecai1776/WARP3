# WARP3/projects/centering_image/tests/test_research_curriculum.py
# Used by: unittest and pytest discovery.
# Uses: research_curriculum.py, concept_index.py.
# Description: The next subject is a combination of held concepts that has never
#   been a subject, chosen by measured evidence rather than a written list.
# User intention (Andrew, 2026-09-08): "produce new kinds of images from research."
import unittest

from concept_index import ConceptIndex
from research_curriculum import ResearchCurriculum


def grounded_index():
    """Four subjects a reader has described, which is where concepts come from."""
    index = ConceptIndex()
    index.read('red apple', 'A red apple with a brown stem on a white background.')
    index.read('blue butterfly', 'A blue butterfly with dark wings on a green leaf.')
    index.read('green tree', 'A tall green tree with a thick brown trunk under a blue sky.')
    index.read('snowy mountain', 'A white snowy mountain peak under a blue sky.')
    return index


class CurriculumTests(unittest.TestCase):
    def setUp(self):
        self.index = grounded_index()
        self.curriculum = ResearchCurriculum(self.index)

    def test_nothing_is_proposed_before_anything_is_grounded(self):
        self.assertIsNone(ResearchCurriculum(ConceptIndex()).choose())

    def test_which_word_names_the_thing_is_measured_not_declared(self):
        self.assertLess(self.curriculum.headness('blue'), 0)
        self.assertGreater(self.curriculum.headness('sky'), 0)
        self.assertGreater(self.curriculum.headness('apple'), 0)

    def test_a_proposal_puts_a_describing_word_onto_a_named_thing(self):
        subjects = {p.subject for p in self.curriculum.proposals()}
        self.assertIn('blue apple', subjects)
        self.assertIn('white sky', subjects)
        # Two describing words are not a thing to draw.
        self.assertNotIn('blue red', subjects)
        self.assertNotIn('red blue', subjects)

    def test_a_subject_already_learned_is_never_proposed_again(self):
        subjects = {p.subject for p in self.curriculum.proposals()}
        self.assertNotIn('red apple', subjects)
        self.assertNotIn('green tree', subjects)
        self.assertNotIn('blue sky', subjects,
                         'a phrase readers already grounded is held, not new')

    def test_the_caller_can_exclude_what_it_has_already_attempted(self):
        first = self.curriculum.choose()
        second = self.curriculum.choose(exclude=[first.subject])
        self.assertNotEqual(first.subject, second.subject)

    def test_a_thing_that_names_nothing_in_particular_ranks_last(self):
        ranked = [p for p in self.curriculum.proposals() if p.kind == 'composition']
        self.assertEqual(ranked, sorted(ranked, key=lambda p: (-p.coverage, -p.specificity,
                                                               -p.support, p.subject)))
        places = {p.subject: i for i, p in enumerate(ranked)}
        # 'sky' was named under two subjects, 'apple' under one, so 'apple' is
        # the more specific thing to be asked for.
        self.assertLess(places['white apple'], places['white sky'])

    def test_a_proposal_states_why_it_was_proposed(self):
        proposal = self.curriculum.choose()
        self.assertTrue(proposal.reason)
        for term in proposal.known_terms:
            self.assertIn(term, proposal.reason)

    def test_a_term_no_reader_has_named_is_offered_as_open_research(self):
        from concept_terms import Term
        self.index.propose('red apple', [Term('cultivar', 'description')])
        open_ones = [p for p in self.curriculum.proposals() if p.kind == 'open_candidate']
        self.assertIn('cultivar', {p.subject for p in open_ones})
        self.assertTrue(all(p.coverage == 0.0 for p in open_ones))

    def test_a_term_read_only_off_a_filing_category_is_not_a_subject(self):
        from concept_terms import Term
        self.index.propose('red apple', [Term('iso speed rating', 'category')])
        self.assertNotIn('iso speed rating',
                         {p.subject for p in self.curriculum.proposals()})

    def test_the_same_index_always_proposes_the_same_order(self):
        self.assertEqual([p.subject for p in self.curriculum.proposals()],
                         [p.subject for p in ResearchCurriculum(grounded_index()).proposals()])


if __name__ == '__main__':
    unittest.main()
