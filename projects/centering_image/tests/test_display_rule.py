# WARP2/projects/centering_image/tests/test_display_rule.py
# Used by: unittest and pytest discovery.
# Uses: experiment.py end to end with scripted readers; no network, no Ollama.
# Description: An image reaches the window only when every reader recognised it
#   at 100%; anything less is still generated, read, kept and trained on.
# User intention (Andrew, 2026-09-08): "it should not show an image unless the
#   reader says it is 100% and just retrain if it is not."
import json
import tempfile
import unittest
from pathlib import Path

from experiment import Config, Run
from small_model import small_picture_model
from readers import combine, fully_recognised
from spaces import list_spaces


class Reader:
    """A scripted reader with a fixed recognition score."""

    def __init__(self, name, score):
        self.name, self.score = name, score

    def read(self, image, tag):
        return {'name': self.name, 'score': self.score, 'observation': f'A {tag["name"]}.',
                'difference': 'none', 'basis': 'test fixture',
                'quality': dict(clarity=1, shape_accuracy=1, detail=1, artifact_free=1)}


class DisplayRuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def run_with(self, scores, tasks=1, attempts=1):
        run = Run(self.root, Config(tasks=tasks, attempts=attempts, epochs=1, side=4,
                                    search=False, subject='red apple'),
                  model=small_picture_model(),
                  readers=[Reader(f'r{i}', s) for i, s in enumerate(scores)])
        run.execute()
        events = [json.loads(line) for line in
                  (run.home / 'evidence.jsonl').read_text(encoding='utf-8').splitlines()]
        return run, [e for e in events if e['event'] == 'display_decision']

    def test_a_partly_recognised_attempt_is_not_shown(self):
        run, decisions = self.run_with([0.5, 0.5])
        self.assertTrue(decisions)
        self.assertFalse(any(d['shown'] for d in decisions))
        self.assertIsNone(run.snapshot['image'])
        self.assertIn('100%', run.snapshot['withheld'])
        self.assertIn('Retraining', run.snapshot['withheld'])

    def test_one_reader_short_of_full_recognition_is_still_not_shown(self):
        run, decisions = self.run_with([1, 0.9])
        self.assertFalse(any(d['shown'] for d in decisions))
        self.assertIsNone(run.snapshot['image'])

    def test_full_recognition_from_every_reader_is_shown(self):
        run, decisions = self.run_with([1, 1])
        self.assertTrue(any(d['shown'] for d in decisions))
        self.assertTrue(run.snapshot['image'])
        self.assertIsNone(run.snapshot['withheld'])
        images=list_spaces(self.root)[0]['images']
        self.assertTrue(all(fully_recognised(row['recognition']) for row in images))
        self.assertEqual(run.snapshot['image_approval']['image'],run.snapshot['image'])

    def test_an_unshown_attempt_is_kept_but_not_taught_as_the_subject(self):
        # Intention (2026-10-09, fix 3.5, check B6): the trainer teaches any
        # score above nought as "this is the subject", so a 0.5 attempt the
        # readers refused is kept as a record and not taught.
        run, _decisions = self.run_with([0.5, 0.5], attempts=2)
        self.assertTrue(list(run.home.glob('attempt_*.png')),
                        'the attempt is recorded evidence whether or not it is shown')
        self.assertFalse([e for e in run.block.examples if e['kind'] == 'attempt'],
                         'and a refused attempt is not taught as the subject')
        self.assertFalse(any(fully_recognised(row.get('recognition'))
                             for space in list_spaces(self.root) for row in space['images']))
        self.assertFalse(run.curriculum.subjects[next(iter(run.curriculum.subjects))]['qualified'])

    def test_invalid_or_errored_evidence_cannot_approve(self):
        for score in (True, float('nan'), float('inf'), 1.01, -1, '1'):
            with self.subTest(score=score):
                self.assertFalse(fully_recognised(dict(complete=True,minimum=score,explicit=True)))
                self.assertFalse(fully_recognised(combine([dict(score=score)],1)))
        self.assertFalse(fully_recognised(combine([dict(score=1,error='timeout')],1)))
        self.assertFalse(fully_recognised(combine([],0)))
        self.assertFalse(fully_recognised(combine([dict(score=1),dict(score=None)],1)))

    def test_caption_word_coverage_can_train_but_cannot_approve(self):
        from curriculum import judge, Curriculum
        rows=[dict(score=1,score_kind='derived'),
              dict(score=1,score_kind='explicit',quality=dict(clarity=1,shape_accuracy=1,detail=1,artifact_free=1))]
        evidence=combine(rows,2)
        self.assertEqual(evidence['score'],1)
        self.assertFalse(fully_recognised(evidence))
        self.assertFalse(judge(rows,Curriculum().standard(),2)['passed'])
        self.assertFalse(fully_recognised(dict(complete=True,minimum=1)))

    def test_reader_adapter_labels_caption_derivation(self):
        from unittest.mock import patch
        from io import BytesIO
        from readers import OllamaReader
        image=self.root/'input.png'
        from PIL import Image
        Image.new('RGB',(4,4),'red').save(image)
        # Intention (2026-10-09, fix 3.2): the caption is a description only;
        # the score is the reader's plain "yes" when no token chances are given.
        replies=iter(['Yes','A red apple.'])
        reply=lambda *a,**k: BytesIO(json.dumps({'message':{'content':next(replies)}}).encode())
        with patch('readers.urllib.request.urlopen',side_effect=reply):
            result=OllamaReader('moondream:latest').read(image,{'name':'red apple'})
        self.assertEqual(result['score'],1)
        self.assertEqual(result['score_kind'],'derived')
        self.assertFalse(fully_recognised(combine([result],1)))

    def test_a_reader_that_returned_no_score_is_never_treated_as_agreement(self):
        run, decisions = self.run_with([1, None])
        self.assertFalse(any(d['shown'] for d in decisions))
        self.assertIn('no usable score', run.snapshot['withheld'])


if __name__ == '__main__':
    unittest.main()
