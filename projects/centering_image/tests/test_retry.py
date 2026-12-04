# WARP3/projects/centering_image/tests/test_retry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/test_retry.py
#  Used by   : nothing yet; written for its work unit
#  Uses      : tempfile
#              unittest
#              pathlib
#              unittest.mock
#              file_io
#              curriculum
#              experiment
#              generator
#  Description:
#    Regression tests for file locks and persistent 100%-reader training
#    queues.
#  User intention:
#    bring a test up to a rule it was made before (from: practice)
# ============================================================================
"""Regression tests for file locks and persistent 100%-reader training queues."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from file_io import replace
from curriculum import Curriculum, DIMENSIONS, judge
from experiment import Config, Run
from generator import form_tag


class RetryTests(unittest.TestCase):
    def test_transient_windows_lock_retries_atomic_replace(self):
        with patch('file_io.os.replace',side_effect=[PermissionError('locked'),None]) as operation, patch('file_io.time.sleep'):
            replace('source','destination')
            self.assertEqual(operation.call_count,2)

    def test_persistent_monitor_lock_does_not_abort_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Run(tmp,Config(side=4),readers=[])
            with patch('experiment.publish',side_effect=PermissionError('locked')):
                run.update('Still training')
            self.assertIn('monitor_publish_delayed',(run.home/'evidence.jsonl').read_text())

    def test_99_percent_cannot_pass_at_any_level(self):
        for level in (0,10):
            standard=Curriculum(level=level).standard()
            rows=[dict(score=1,quality=dict.fromkeys(DIMENSIONS,1)),dict(score=.99)]
            self.assertFalse(judge(rows,standard,2)['passed'])
            rows[1]['score']=1
            self.assertTrue(judge(rows,standard,2)['passed'])

    def test_unfinished_queue_retries_then_passes(self):
        class Reader:
            def __init__(self,name):self.name=name; self.calls=0
            def read(self,image,tag):
                self.calls+=1
                return dict(name=self.name,score=.99 if self.calls==1 else 1,quality=dict.fromkeys(DIMENSIONS,1))
        with tempfile.TemporaryDirectory() as tmp:
            run=Run(tmp,Config(tasks=2,attempts=1,epochs=1,side=4,search=False),readers=[Reader('a'),Reader('b')])
            outcomes=run.execute()
            self.assertEqual([o['outcome'] for o in outcomes],['retry_queued','passed'])
            self.assertEqual(outcomes[0]['tag'],outcomes[1]['tag'])
            self.assertGreater(run.block.rounds,0)
            checkpoint=run.home/run.snapshot['checkpoint']
            saved=Curriculum.load(checkpoint/'curriculum.json')
            self.assertTrue(saved.subjects[outcomes[0]['tag']['tag_id']]['qualified'])

    def test_old_lower_threshold_passes_need_reassessment(self):
        c=Curriculum()
        c.finish(form_tag('apple'),True,c.standard())
        old=c.payload(); old.pop('recognition_target')
        restored=Curriculum(**old)
        self.assertFalse(next(iter(restored.subjects.values()))['qualified'])
