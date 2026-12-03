# WARP3/projects/centering_image/tests/test_spaces.py
# Used by: unittest discovery.
# Uses: real runner/model/block with scripted readers, spaces.py and GUI.
# Description: Verify continuous learning, image-specific feedback, requests and separate subject pace.
# User intention: Never stop choosing new things; provide individual image spaces, feedback and speed.
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import tkinter as tk
from generator import form_tag
from small_model import small_picture_model
from experiment import Run,Config
from spaces import send,pending,list_spaces,update_space,read_space
from test_training import Reader,Search


class SpacesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state=Path(self.tmp.name)

    def test_continuous_advances_until_explicit_stop(self):
        class ThreeThenStop(Run):
            def update(inner,message=None,**fields):
                super().update(message,**fields)
                if fields.get('subjects_completed',0)>=3:(inner.home/'stop.request').touch()
        run=ThreeThenStop(self.state,Config(tasks=0,attempts=1,search=False,epochs=1,side=4),
                         model=small_picture_model(),readers=[Reader('one',1),Reader('two',1)],search=Search())
        outcomes=run.execute()
        self.assertEqual(len(outcomes),3)
        self.assertEqual(len({o['tag']['tag_id'] for o in outcomes}),3)
        self.assertEqual(run.snapshot['status'],'stopped')
        self.assertEqual(len(list_spaces(self.state)),3)

    def test_request_priority_and_independent_paces(self):
        send(self.state,'request',subject='blue moon',pace_seconds=4)
        send(self.state,'request',subject='red apple',pace_seconds=8)
        run=Run(self.state,Config(tasks=1,side=4),model=small_picture_model(),readers=[Reader('one'),Reader('two')])
        run.service()
        self.assertEqual(run.next_subject(['automatic subject'])[0],'blue moon')
        self.assertEqual(read_space(self.state,form_tag('blue moon')['tag_id'])['pace_seconds'],4)
        self.assertEqual(read_space(self.state,form_tag('red apple')['tag_id'])['pace_seconds'],8)
        self.assertEqual(list(pending(self.state)),[])

    def test_requests_in_one_windows_clock_tick_keep_arrival_order(self):
        with patch('spaces.time.time_ns',return_value=123), \
             patch('spaces.time.perf_counter_ns',side_effect=[100,101]):
            send(self.state,'request',subject='first')
            send(self.state,'request',subject='second')
        self.assertEqual([row['subject'] for _,row in pending(self.state)],['first','second'])

    def test_feedback_trains_exact_selected_image_and_persists(self):
        run=Run(self.state,Config(tasks=1,epochs=1,side=4),model=small_picture_model(),readers=[Reader('one'),Reader('two')])
        tag=form_tag('red apple')
        image=run.home/'image.png'
        sample=run.model.generate(tag,image,3)
        run.space_image(tag,image,sample)
        example=run.block.add(tag,image,0.9,[],sample)
        send(self.state,'feedback',image_path=str(image),score=0.1,text='The shape is wrong.')
        run.service()
        self.assertEqual(example['score'],0.1)
        self.assertGreater(example['presentations'],0)
        self.assertEqual(example['human_feedback'][-1]['text'],'The shape is wrong.')
        self.assertEqual(run.requests[0][0],'red apple')
        self.assertTrue((run.home/run.snapshot['checkpoint']/'block.json').is_file())

    def test_gui_keeps_reviewed_image_when_new_image_arrives(self):
        from gui import Observer
        from PIL import Image
        tag=form_tag('red apple')
        first=self.state/'first.png';second=self.state/'second.png'
        Image.new('RGB',(20,20),'red').save(first)
        Image.new('RGB',(20,20),'green').save(second)
        update_space(self.state,tag,image={'path':str(first),'kind':'attempt','score':0.2})
        root=tk.Tk();app=Observer(root,self.state)
        try:
            root.update_idletasks()
            app.refresh_spaces(list_spaces(self.state))
            app.space_list.selection_set(0);app.select_space()
            self.assertEqual(app.space_image_selected,str(first))
            self.assertIsNone(app.space_picture, 'legacy images lack complete reader approval')
            update_space(self.state,tag,image={'path':str(second),'kind':'attempt','score':0.4})
            app.refresh_spaces(list_spaces(self.state))
            self.assertEqual(app.space_image_selected,str(first))
            app.rating.set('20');app.feedback_text.set('Wrong color');app.submit_feedback()
            messages=list(pending(self.state))
            self.assertEqual(messages[0][1]['image_path'],str(first))
            update_space(self.state,tag,image={'path':str(first),
                'recognition':dict(complete=False,minimum=1.0)})
            app.refresh_spaces(list_spaces(self.state))
            self.assertIsNone(app.space_picture, 'one perfect reader cannot replace missing evidence')
            update_space(self.state,tag,image={'path':str(first),
                'recognition':dict(complete=True,minimum=1.0,explicit=True)})
            app.refresh_spaces(list_spaces(self.state))
            self.assertIsNotNone(app.space_picture)
            app.history_combo.current(1);app.select_space_image()
            self.assertIsNone(app.space_picture, 'approval is specific to the selected image')
        finally:app.close()


if __name__=='__main__':unittest.main()
