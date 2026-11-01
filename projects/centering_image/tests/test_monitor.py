# WARP2/projects/centering_image/tests/test_monitor.py
# Used by: unittest discovery.
# Uses: monitor.py, gui.py, tempfile, unittest, tkinter.
# Description: Exercise publication, bad/stale state, image containment and real Tk rendering.
# User intention: The GUI must show actual activity and explain unavailable information.
import json
import sys
import tempfile
import unittest
from pathlib import Path

from monitor import publish, read_snapshot, image_path, STATE


def example():
    """Explicit test evidence, kept out of the real project run directory."""
    return dict(run_id='test_run', task='TEST FIXTURE: a circle above a square',
                message='TEST FIXTURE: combining reader observations', status='running',
                stage='deriving', attempt=3, checkpoint='test-003',
                readers=[{'name': 'Test shape reader', 'observation': 'Two shapes found',
                          'difference': 'Circle is below the square', 'raw': {'relation': 'below'}}],
                metrics={'reader_acceptance': 0.6, 'independent_accuracy': 0.25},
                history=[{'reader_acceptance': 0.2}, {'reader_acceptance': 0.6, 'independent_accuracy': 0.25}],
                events=[{'time': '12:00:00', 'stage': 'reading', 'message': 'TEST FIXTURE: response received'}])


class MonitorTests(unittest.TestCase):
    """Verify that the observer cannot turn missing or invalid evidence into success."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.state = Path(self.temporary.name)
        self.run = self.state / 'test_run'

    def test_empty_is_not_training(self):
        self.assertEqual(read_snapshot(self.state)['health'], 'empty')
        self.assertEqual(STATE.parent.parent.name, 'WARP2')

    def test_publish_read_and_stale(self):
        payload = example()
        publish(self.run, payload)
        self.assertEqual(read_snapshot(self.state)['data']['attempt'], 3)
        self.assertNotIn('updated_at', payload)
        path = self.run / 'monitor.json'
        recorded = json.loads(path.read_text())
        recorded['updated_at'] = '2000-01-01T00:00:00+00:00'
        path.write_text(json.dumps(recorded))
        self.assertEqual(read_snapshot(self.state)['health'], 'stale')
        recorded['status'] = 'paused'
        path.write_text(json.dumps(recorded))
        self.assertEqual(read_snapshot(self.state)['health'], 'stale')
        recorded['status'] = 'completed'
        path.write_text(json.dumps(recorded))
        self.assertEqual(read_snapshot(self.state)['health'], 'completed')

    def test_invalid_update_preserves_previous_snapshot(self):
        publish(self.run, example())
        before = (self.run / 'monitor.json').read_bytes()
        bad = example()
        bad['metrics']['independent_accuracy'] = float('nan')
        with self.assertRaises(ValueError):
            publish(self.run, bad)
        self.assertEqual((self.run / 'monitor.json').read_bytes(), before)

    def test_corrupt_and_missing_selected_run(self):
        publish(self.run, example())
        (self.run / 'monitor.json').write_text('{broken')
        self.assertEqual(read_snapshot(self.state)['health'], 'error')
        self.assertEqual(read_snapshot(self.state, 'missing')['health'], 'error')

    def test_image_is_contained(self):
        self.run.mkdir()
        outside = self.state / 'outside.png'
        outside.write_bytes(b'test')
        with self.assertRaises(ValueError):
            image_path(self.run, '../outside.png')

    def test_real_window_states(self):
        import tkinter as tk
        from gui import Observer
        from PIL import Image
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tkinter display/library unavailable in test environment")
        app = Observer(root, self.state)
        try:
            root.update()
            app.render(read_snapshot(self.state))
            self.assertIn('START A TRAINING RUN', app.health.cget('text'))
            publish(self.run, example())
            Image.new('RGB', (80, 60), '#65dcc0').save(self.run / 'image.png')
            payload = example()
            payload['image'] = 'image.png'
            payload['image_approval'] = dict(image='image.png', complete=True, minimum=1.0, explicit=True)
            publish(self.run, payload)
            app.render(read_snapshot(self.state))
            root.update_idletasks()
            self.assertIsNotNone(app.picture)
            self.assertEqual(app.values['Independent accuracy'].cget('text'), '25.0%')
            app.reader_tree.selection_set('0')
            app.show_reader()
            self.assertIn('below', app.reader_detail.get('1.0', 'end'))
            for tab in app.book.tabs():
                app.book.select(tab)
                root.update_idletasks()
            app.selected = 'test_run'
            app.run.set('test_run')
            app.choose()
            self.assertEqual(app.selected, 'test_run')
            (self.run / 'monitor.json').write_text('{broken')
            app.render(read_snapshot(self.state))
            self.assertEqual(app.health.cget('text'), 'STATUS UNAVAILABLE')
            self.assertIsNone(app.picture)
            self.assertEqual(app.values['Independent accuracy'].cget('text'), 'Not measured')
        finally:
            app.close()

    def test_the_window_shows_research_and_withholds_an_unrecognised_image(self):
        # Intention (Andrew, 2026-09-08): the research side of the generation
        # system is in this window, and an image is shown only at 100%. Both
        # are rendered from what the run published, so this exercises the real
        # widgets against a real snapshot rather than trusting the code reads.
        import tkinter as tk
        from gui import Observer
        from PIL import Image
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tkinter display/library unavailable in test environment")
        app = Observer(root, self.state)
        try:
            self.run.mkdir(exist_ok=True)
            Image.new('RGB', (80, 60), '#65dcc0').save(self.run / 'image.png')
            payload = example()
            payload.update(
                image=None,
                withheld='Not shown: every reader must recognise this at 100%. '
                         'Lowest reader recognition was 55%. Retraining on it.',
                chosen_reason="'blue' describes and 'apple' is named",
                research={'subject': 'blue apple', 'references': 3, 'proposed': 124,
                          'already_known': ['blue', 'apple'], 'coverage': 0.5,
                          'titles': ['Blue Apple'], 'errors': []},
                concepts={'grounded': 9, 'candidates': 676, 'subjects': 8,
                          'population_pairs': 9, 'newest': ['blue', 'apple'],
                          'for_subject': ['blue', 'apple']},
                proposals=[{'subject': 'blue apple', 'kind': 'composition', 'support': 2,
                            'coverage': 1.0, 'reason': 'never combined'}])
            publish(self.run, payload)
            app.render(read_snapshot(self.state))
            root.update_idletasks()
            self.assertIsNone(app.picture, 'an unrecognised image is not shown')
            self.assertIn(payload['task'],app.target.cget('text'))
            self.assertTrue(any(payload['task'] in app.preview.itemcget(item,'text')
                                for item in app.preview.find_all()
                                if app.preview.type(item)=='text'))
            self.assertIn('blue', app.research_reason.cget('text'))
            self.assertIn('124', app.research_text.get('1.0', 'end'))
            self.assertIn('676', app.concept_text.get('1.0', 'end'))
            self.assertEqual(len(app.proposal_tree.get_children()), 1)

            payload.update(image='image.png', withheld=None,
                           image_approval=dict(image='image.png', complete=True, minimum=1.0, explicit=True))
            publish(self.run, payload)
            app.render(read_snapshot(self.state))
            root.update_idletasks()
            self.assertIsNotNone(app.picture, 'a fully recognised image is shown')
            for approval in (None, dict(image='another.png',complete=True,minimum=1.0),
                             dict(image='image.png',complete=False,minimum=1.0)):
                payload['image_approval']=approval
                publish(self.run,payload)
                app.render(read_snapshot(self.state))
                self.assertIsNone(app.picture, 'legacy, unrelated or incomplete approval cannot display')
        finally:
            app.close()


if __name__ == '__main__':
    unittest.main()
