# WARP3/projects/centering_image/tests/test_curriculum.py
# Pathway   : WARP3/projects/centering_image/tests/test_curriculum.py
# Used by   :
# Uses      :
# Description:
# User intention

"""Progression, retention and real training-loop integration with scripted readers."""
import tempfile
import unittest
from pathlib import Path
from curriculum import Curriculum, judge, DIMENSIONS
from generator import form_tag
from experiment import Config, Run


class CurriculumTests(unittest.TestCase):
    def test_distinct_passes_raise_and_old_subjects_return(self):
        curriculum = Curriculum()
        for subject in ('apple', 'boat', 'cat'):
            curriculum.finish(form_tag(subject), True, curriculum.standard(), now=0)
        self.assertEqual(curriculum.level, 1)
        self.assertIsNotNone(curriculum.due(now=1))
        self.assertGreater(curriculum.standard()['detail'], 0.3)
        same = Curriculum()
        for _ in range(5):
            same.finish(form_tag('apple'), True, same.standard(), now=0)
        self.assertEqual(same.level, 0)

    def test_review_spacing_regression_and_persistence(self):
        c = Curriculum(review_every=1)
        tag = form_tag('apple')
        row = c.finish(tag, True, c.standard(), now=0)
        self.assertEqual(row['next_review_at'], 3600)
        row = c.finish(tag, True, c.standard(), review=True, now=3600)
        self.assertEqual(row['next_review_at'], 10800)
        row = c.finish(tag, False, c.standard(), review=True, now=10800)
        self.assertFalse(row['qualified'])
        self.assertEqual(row['regressions'], 1)
        self.assertEqual(row['next_review_at'], 11700)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'curriculum.json'
            c.save(path)
            self.assertEqual(Curriculum.load(path).payload(), c.payload())

    def test_recognition_cannot_hide_bad_or_missing_quality(self):
        rows = [dict(name='caption', score=1), dict(name='judge', score=1, quality=dict.fromkeys(DIMENSIONS, 1))]
        standard = Curriculum().standard()
        self.assertTrue(judge(rows, standard, 2)['passed'])
        rows[1]['quality']['detail'] = 0.1
        result = judge(rows, standard, 2)
        self.assertFalse(result['passed'])
        self.assertEqual(result['training_score'], 0.1)
        rows[1]['quality'] = None
        self.assertFalse(judge(rows, standard, 2)['passed'])

    def test_failed_review_updates_model_and_survives_resume(self):
        class Reader:
            def __init__(self, name):
                self.name = name

            def read(self, image, tag):
                return dict(name=self.name, score=1, quality=dict.fromkeys(DIMENSIONS, 0.1))

        with tempfile.TemporaryDirectory() as tmp:
            config = Config(tasks=1, attempts=1, epochs=1, side=4, search=False, review_every=1)
            run = Run(tmp, config, readers=[Reader('one'), Reader('two')])
            tag = form_tag('apple')
            run.curriculum.finish(tag, True, run.curriculum.standard(), now=0)
            result = run.execute()
            self.assertEqual(result[0]['tag']['name'], 'apple')
            self.assertEqual(run.snapshot['task_kind'], 'review')
            self.assertEqual(result[0]['outcome'], 'retry_queued')
            self.assertGreater(run.block.rounds, 0)
            restored = Run(tmp, config, readers=[], resume=run.home / run.snapshot['checkpoint'])
            self.assertEqual(restored.curriculum.payload(), run.curriculum.payload())
            self.assertEqual(restored.curriculum.subjects[tag['tag_id']]['regressions'], 1)
