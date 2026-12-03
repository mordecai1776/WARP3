# WARP3/projects/centering_image/tests/test_research_source.py
# Used by: unittest and pytest discovery.
# Uses: research_source.py, concept_index.py; tests/fixtures/commons_metadata.json
#       supplies real Commons text through a search stub, so no network is touched.
# Description: One research pass reads real reference text and proposes from it.
# User intention: Research runs because a subject is new, and it proposes only —
#   grounding needs a reader looking at an image.
import json
import unittest
from pathlib import Path

from concept_index import ConceptIndex
from generator import form_tag
from research_source import CommonsFacts, SubjectResearch, plain_title

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'commons_metadata.json'


class StubSearch:
    """Returns CommonsSearch-shaped results built from the real captured metadata."""

    def __init__(self, real, fail=False):
        self.real, self.fail, self.calls = real, fail, 0

    def fetch(self, tag, destination):
        self.calls += 1
        if self.fail:
            raise OSError('no network')
        rows = self.real.get(tag['name'], [])
        return [{'image_path': f'/tmp/{i}.png', 'url': 'https://upload.wikimedia.org/x.png',
                 'source_page': 'https://commons.wikimedia.org/wiki/x', 'title': row['title'],
                 'attribution': {'ObjectName': {'value': row['object_name']},
                                 'ImageDescription': {'value': row['description']},
                                 'Categories': {'value': row['categories']}},
                 'query': tag['name']}
                for i, row in enumerate(rows)]


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.real = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.search = StubSearch(self.real)
        self.research = SubjectResearch(search=self.search)
        self.index = ConceptIndex()

    def test_a_commons_file_name_becomes_the_words_it_was_given(self):
        self.assertEqual(plain_title('File:Red Apple.jpg'), 'Red Apple')
        self.assertEqual(plain_title('File:Butterfly Green-underside Blue 01.jpg'),
                         'Butterfly Green-underside Blue')
        self.assertEqual(plain_title('File:Wooden_table_and_chairs.JPEG'),
                         'Wooden table and chairs')

    def test_one_pass_proposes_and_admits_nothing(self):
        record = self.research.research(form_tag('red apple'), '/tmp/refs', self.index)
        self.assertEqual(record['reference_count'], 3)
        self.assertGreater(len(record['proposed']), 40)
        self.assertEqual(self.index.concepts(), [])
        self.assertEqual(record['coverage'], 0.0)

    def test_a_second_subject_reports_what_it_already_holds(self):
        self.research.research(form_tag('red apple'), '/tmp/refs', self.index)
        # read(), not ground(): the run absorbs readings this way, because a
        # reader can name something research never read.
        self.index.read('red apple', 'A red apple with a green leaf on a white plate.')
        record = self.research.research(form_tag('green tree'), '/tmp/refs', self.index)
        self.assertIn('green', record['already_known'])
        self.assertGreater(record['coverage'], 0.0)

    def test_a_failed_download_is_kept_rather_than_hidden(self):
        rows = CommonsFacts().references([
            {'error': 'Reference image exceeds 8 MB', 'url': 'https://x/y.png',
             'title': 'File:Huge.png'},
            {'image_path': '/tmp/a.png', 'title': 'File:Fine.png', 'attribution': {}}])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['error'], 'Reference image exceeds 8 MB')
        self.assertEqual(rows[1]['title'], 'Fine')

    def test_research_that_fails_raises_rather_than_reporting_a_full_pass(self):
        failing = SubjectResearch(search=StubSearch(self.real, fail=True))
        with self.assertRaises(OSError):
            failing.research(form_tag('red apple'), '/tmp/refs', self.index)


if __name__ == '__main__':
    unittest.main()
