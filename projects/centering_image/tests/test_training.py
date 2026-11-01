# WARP2/projects/centering_image/tests/test_training.py
# Used by: unittest discovery.
# Uses: the real native model and training block; scripted readers isolate control flow.
# Description: Verify learning, replay weighting, checkpoint continuity and bounded curriculum paths.
# User intention: Prove model updates and recovery behavior rather than just draw a GUI.
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from PIL import Image
from generator import form_tag
from small_model import small_picture_model
from trainer import TrainingBlock
from experiment import Run, Config


class Reader:
    """Scripted test reader; never registered as a real vision model."""
    def __init__(self, name, score=0):
        self.name, self.score = name, score
    def read(self, image, tag):
        Image.open(image).verify()
        return {'name':self.name, 'score':self.score, 'observation':'TEST FIXTURE',
                'quality':dict(clarity=1,shape_accuracy=1,detail=1,artifact_free=1)}


class Search:
    """Count recovery calls with no network dependencies."""
    def __init__(self):
        self.calls=0
    def fetch(self, tag, path):
        self.calls+=1
        return []


class TrainingTests(unittest.TestCase):
    """Loss measurements and all-example replay must survive across saved checkpoints."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.tag=form_tag('red apple')
        self.model=small_picture_model()

    def test_reference_loss_falls_and_checkpoint_restores(self):
        path=self.root/'reference.png'
        Image.new('RGB',(4,4),'red').save(path)
        block=TrainingBlock(self.model.model_id)
        example=block.add(self.tag,path,1,[],kind='reference')
        initial=self.model.loss_example(example)
        for _ in range(5):
            receipt=block.train(self.model)
            self.assertLess(receipt[0]['loss_after'],receipt[0]['loss_before'])
        self.assertLess(self.model.loss_example(example),initial)
        self.model.save(self.root/'model.json')
        block.save(self.root/'block.json')
        loaded=small_picture_model.load(self.root/'model.json')
        self.assertAlmostEqual(loaded.loss_example(example),self.model.loss_example(example),places=5)
        self.assertEqual(TrainingBlock.load(self.root/'block.json').examples[0]['trained_mass'],5)

    def test_failure_loss_changes_and_all_examples_replay(self):
        block=TrainingBlock(self.model.model_id)
        for seed in (1,2):
            path=self.root/f'{seed}.png'
            sample=self.model.generate(self.tag,path,seed)
            block.add(self.tag,path,0,[],sample)
        before=[self.model.loss_example(e) for e in block.examples]
        receipt=block.train(self.model)
        self.assertEqual(len(receipt),2)
        self.assertTrue(all(e['presentations']==1 for e in block.examples))
        self.assertTrue(any(r['loss_before'] != r['loss_after'] for r in receipt))
        weights=block.weights(self.model)
        self.assertAlmostEqual(sum(weights),1)
        self.assertTrue(all(w>0 for w in weights))
        self.assertEqual(len(block.examples[0]['loss_history']),1)

    def test_weight_follows_measured_loss_not_reuse_count(self):
        block=TrainingBlock(self.model.model_id)
        for color in ('red','gray'):
            path=self.root/f'{color}.png'
            Image.new('RGB',(4,4),color).save(path)
            block.add(self.tag,path,1,[],kind='reference')
        block.examples[0]['presentations']=1000
        weights=block.weights(self.model)
        self.assertGreater(weights[0],weights[1])

    def test_a_new_subject_is_searched_once_by_research_and_recovery_reuses_it(self):
        # Intention: research fetches a subject's references before its first
        # attempt, so recovery verifies those same references instead of paying
        # for the same query twice. Both tasks here are the one subject — the
        # second is its review — so exactly one search is correct.
        search=Search()
        run=Run(self.root,Config(tasks=2,attempts=2,stagnation=1,recovery_attempts=1,epochs=1,side=4,seed=7),
                model=self.model,readers=[Reader('one'),Reader('two')],search=search)
        outcomes=run.execute()
        self.assertEqual(len(outcomes),2)
        self.assertTrue(all(o['outcome']=='retry_queued' for o in outcomes))
        self.assertEqual(len({o['tag']['name'] for o in outcomes}),1)
        self.assertEqual(search.calls,1)
        self.assertLessEqual(run.snapshot['attempt'],6)
        self.assertEqual(run.snapshot['status'],'completed')
        self.assertTrue((run.home/run.snapshot['checkpoint']/'block.json').is_file())

    def test_pass_requires_fresh_model_output_and_all_readers(self):
        run=Run(self.root,Config(tasks=2,attempts=1,epochs=1,side=4,search=False),
                model=self.model,readers=[Reader('one',1),Reader('two',1)],search=Search())
        outcomes=run.execute()
        self.assertTrue(all(o['outcome']=='passed' for o in outcomes))
        self.assertEqual(len(list(run.home.glob('verify_*.png'))),2)
        run2=Run(self.root,Config(tasks=1,attempts=1,epochs=1,side=4,search=False),
                 model=self.model,readers=[Reader('one',1),Reader('two',0)],search=Search())
        self.assertEqual(run2.execute()[0]['outcome'],'retry_queued')

    def test_stop_saves_without_generating(self):
        run=Run(self.root,Config(side=4),model=self.model,readers=[Reader('one'),Reader('two')])
        (run.home/'stop.request').touch()
        run.execute()
        self.assertEqual(run.snapshot['status'],'stopped')
        self.assertEqual(run.snapshot['attempt'],0)


if __name__=='__main__':
    unittest.main()
