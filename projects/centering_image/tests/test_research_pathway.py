# WARP2/projects/centering_image/tests/test_research_pathway.py
# Used by: unittest and pytest discovery.
# Uses: experiment.py end to end with scripted readers and a search stub fed by
#       tests/fixtures/commons_metadata.json; no network and no Ollama.
# Description: A whole run researches a new subject before attempting it, grounds
#   concepts from what the readers said, chooses the next subject from those
#   concepts, and publishes all of it for the interface window.
# User intention (Andrew, 2026-09-08): "getting the image generation system
#   working and training on being able to produce new kinds of images from
#   research", and "it should be the generation system in the user interface
#   window" — so the proof is that the run does it and the window is told.
import json
import tempfile
import unittest
from pathlib import Path

from experiment import Config, Run, SUBJECTS
from small_model import small_picture_model

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'commons_metadata.json'


class Reader:
    """A scripted reader that describes the subject in front of it.

    Intention: a reader that says the same sentence about every image would
    ground every concept under every subject, and the curriculum would then
    have no combination to make. A real reader describes what it is shown, so
    this one does too.
    """

    def __init__(self, name, setting, score=1):
        self.name, self.setting, self.score = name, setting, score

    def read(self, image, tag):
        observation = f"A {tag['name']} {self.setting}."
        return {'name': self.name, 'score': self.score, 'observation': observation,
                'difference': 'none', 'basis': 'test fixture',
                'quality': dict(clarity=1, shape_accuracy=1, detail=1, artifact_free=1)}


class StubSearch:
    """Real captured Commons text, no network; unknown subjects simply find nothing."""

    def __init__(self, real):
        self.real, self.queries = real, []

    def fetch(self, tag, destination):
        self.queries.append(tag['name'])
        return [{'image_path': f'/tmp/{i}.png', 'url': 'https://upload.wikimedia.org/x.png',
                 'source_page': 'https://commons.wikimedia.org/wiki/x', 'title': row['title'],
                 'attribution': {'ObjectName': {'value': row['object_name']},
                                 'ImageDescription': {'value': row['description']},
                                 'Categories': {'value': row['categories']}},
                 'query': tag['name']}
                for i, row in enumerate(self.real.get(tag['name'], []))]


class ResearchPathwayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.real = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.search = StubSearch(self.real)
        self.readers = [Reader('one', 'on a white background'),
                        Reader('two', 'lit from one side')]

    def run_tasks(self, tasks, subject=''):
        run = Run(self.root, Config(tasks=tasks, attempts=1, epochs=1, side=4, seed=7,
                                    subject=subject),
                  model=small_picture_model(), readers=self.readers, search=self.search)
        outcomes = run.execute()
        events = [json.loads(line) for line in
                  (run.home / 'evidence.jsonl').read_text(encoding='utf-8').splitlines()]
        return run, outcomes, events

    def test_a_new_subject_is_researched_before_its_first_attempt(self):
        run, outcomes, events = self.run_tasks(1, subject='red apple')
        researched = [e for e in events if e['event'] == 'subject_researched']
        self.assertEqual(len(researched), 1)
        first_attempt = next(i for i, e in enumerate(events) if e['event'] == 'reader_response')
        self.assertLess(events.index(researched[0]), first_attempt)
        self.assertEqual(researched[0]['subject'], outcomes[0]['tag']['name'])
        self.assertEqual(researched[0]['reference_count'], 3)
        self.assertGreater(len(researched[0]['proposed']), 40)

    def test_research_proposes_far_more_than_the_readers_ever_ground(self):
        run, _outcomes, _events = self.run_tasks(1, subject='red apple')
        self.assertGreater(len(run.concepts.candidates), len(run.concepts.concepts()))
        self.assertFalse(run.concepts.is_concept('iso speed rating'))

    def test_what_the_readers_said_is_what_grounds_concepts(self):
        run, outcomes, events = self.run_tasks(1, subject='red apple')
        self.assertTrue(run.concepts.concepts())
        self.assertIn('apple', run.concepts.concepts())
        self.assertIn('background', run.concepts.concepts())
        self.assertTrue([e for e in events if e['event'] == 'concepts_grounded'])

    def test_every_grounded_concept_gets_its_pair(self):
        run, _outcomes, _events = self.run_tasks(1, subject='red apple')
        self.assertEqual(run.seeding.population_state()['pairs'],
                         len(run.concepts.concepts()))

    def test_the_next_subject_comes_from_research_not_the_written_list(self):
        run, outcomes, events = self.run_tasks(3)
        chosen = [e for e in events if e['event'] == 'subject_from_research']
        self.assertTrue(chosen, 'research must choose once it has grounded concepts')
        names = [o['tag']['name'] for o in outcomes]
        self.assertTrue(any(name not in SUBJECTS for name in names),
                        f'no subject came from research: {names}')
        for event in chosen:
            self.assertTrue(event['reason'])

    def test_the_window_is_told_what_research_did(self):
        run, _outcomes, _events = self.run_tasks(2)
        snapshot = run.snapshot
        self.assertIn('concepts', snapshot)
        self.assertGreater(snapshot['concepts']['grounded'], 0)
        self.assertEqual(snapshot['concepts']['population_pairs'],
                         len(run.concepts.concepts()))
        self.assertTrue(snapshot['chosen_reason'])
        self.assertIsInstance(snapshot['proposals'], list)

    def test_concepts_travel_with_the_checkpoint(self):
        run, _outcomes, _events = self.run_tasks(1, subject='red apple')
        saved = run.home / run.snapshot['checkpoint'] / 'concepts.json'
        self.assertTrue(saved.is_file())
        from concept_index import ConceptIndex
        self.assertEqual(ConceptIndex.load(saved).concepts(), run.concepts.concepts())
        resumed=Run(self.root,Config(side=4),readers=self.readers,resume=saved.parent)
        self.assertEqual(resumed.seeding.population_state()['pairs'],len(run.concepts.concepts()))

    def test_requested_subject_is_researched_before_generation(self):
        from spaces import send
        send(self.root,'request',subject='red apple')
        run,outcomes,events=self.run_tasks(1)
        self.assertEqual(outcomes[0]['tag']['name'],'red apple')
        self.assertEqual(self.search.queries,['red apple'])
        names=[e['event'] for e in events]
        self.assertLess(names.index('subject_researched'),names.index('attempt'))

    def test_a_subject_is_queried_once_and_recovery_reuses_it(self):
        run, outcomes, _events = self.run_tasks(2)
        self.assertEqual(len(self.search.queries), len(set(self.search.queries)))


if __name__ == '__main__':
    unittest.main()
