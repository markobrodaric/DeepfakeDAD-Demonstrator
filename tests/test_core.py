import csv
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from pathlib import Path
import cv2
import numpy as np
from deepfakedad.adapters.base import FaceScore, sigmoid
from deepfakedad.adapters.demo import DemoAdapter
from deepfakedad.model_manager import extract_source
from deepfakedad.pipeline import RunningScore, select_faces, sample_indices, analyse_video
from deepfakedad.settings import SAMPLE
from deepfakedad import settings


class CoreTests(unittest.TestCase):
    def test_running_mean_max(self):
        r=RunningScore()
        self.assertIsNone(r.display)
        self.assertEqual(r.add([FaceScore(1),FaceScore(3)]),(3,sigmoid(3)))
        self.assertEqual(r.add([]),(None,None))
        r.add([FaceScore(-1)])
        self.assertEqual(r.count,2)
        self.assertAlmostEqual(r.raw,1)
        self.assertAlmostEqual(r.display,sigmoid(1))
        self.assertNotAlmostEqual(r.display,(sigmoid(3)+sigmoid(-1))/2)

    def test_default_clip_preferences(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); prefs=root/'preferences.json'; sample=root/'sample.mp4'; bundled=root/'default.mp4'; own=root/'my video.mov'
            sample.touch(); own.touch()
            with patch.multiple(settings,DATA=root,MODELS=root/'models',RESULTS=root/'results',SAMPLE=sample,BUNDLED_DEFAULT=bundled,PREFERENCES=prefs):
                self.assertEqual(settings.default_video(),sample)
                bundled.touch()
                self.assertEqual(settings.default_video(),bundled)
                settings.save_default_video(own)
                self.assertEqual(settings.default_video().resolve(), own.resolve())
                own.unlink()
                self.assertEqual(settings.default_video(),bundled)
                settings.save_default_video(None)
                self.assertFalse(prefs.exists())
                self.assertEqual(settings.default_video(),bundled)

    def test_face_selection(self):
        rgb=np.zeros((100,100,3),np.uint8)
        b,c=select_faces(rgb,[[10,10,50,50],[0,0,10,10],[],[20,20,60,40]],224)
        self.assertEqual(len(b),2)
        self.assertEqual(c[0].shape,(224,224,3))

    def test_sampling(self):
        self.assertEqual(len(sample_indices(120,"Research (32 frames)")),32)
        self.assertEqual(sample_indices(2,"Research (32 frames)"),{0,1})

    def test_archive_extraction(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d); z=d/'a.zip'; target=d/'target'; target.mkdir()
            with zipfile.ZipFile(z,'w') as f:
                f.writestr('repo/models/architecture/HCSINet.py','# ok')
                f.writestr('repo/models/../../evil.py','bad')
                f.writestr('repo/main.py','not needed')
            extract_source(z,target)
            self.assertTrue((target/'models/architecture/HCSINet.py').is_file())
            self.assertFalse((d/'evil.py').exists())
            self.assertFalse((target/'main.py').exists())

    def test_sample_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            result=analyse_video(SAMPLE,DemoAdapter('CPU',lambda x:None,lambda:False),'Research (32 frames)',Path(d)/'result')
            s=result.summary
            self.assertEqual(s['status'],'completed')
            self.assertEqual(s['processed_frames'],120)
            self.assertEqual(s['sampled_frames'],32)
            self.assertGreater(s['valid_frames'],0)
            self.assertTrue(s['simulation'])
            self.assertTrue(result.video.is_file())
            with (result.directory/'frames.csv').open(newline='',encoding='utf-8') as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),120)
            raws=[float(r['frame_raw']) for r in rows if r['frame_raw']]
            self.assertAlmostEqual(float(np.mean(raws)),s['final_raw_score'])
            self.assertAlmostEqual(s['final_display_score'],sigmoid(s['final_raw_score']))
            for row in rows:
                if row['frame_raw']: self.assertAlmostEqual(float(row['frame_display']),sigmoid(float(row['frame_raw'])))
                if row['cumulative_raw']: self.assertAlmostEqual(float(row['cumulative_display']),sigmoid(float(row['cumulative_raw'])))
            self.assertAlmostEqual(float(rows[-1]['cumulative_raw']),s['final_raw_score'])
            cap=cv2.VideoCapture(str(result.video)); ok,frame=cap.read(); cap.release()
            self.assertTrue(ok)
            self.assertEqual(frame.shape[0],s['video_height']+226)

    def test_no_faces(self):
        class Empty:
            name='Empty'; device='CPU'; simulation=True; image_size=224; metadata={}
            def detect(self,x): return []
            def predict(self,*args): raise AssertionError('Should not infer without faces')
        with tempfile.TemporaryDirectory() as d:
            r=analyse_video(SAMPLE,Empty(),'Research (32 frames)',Path(d)/'r')
            self.assertIsNone(r.summary['final_raw_score'])
            self.assertIsNone(r.summary['final_display_score'])
            self.assertEqual(r.summary['valid_frames'],0)

    def test_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            r=analyse_video(SAMPLE,DemoAdapter('CPU',lambda x:None,lambda:False),'Every frame',Path(d)/'r',cancelled=lambda:True)
            self.assertEqual(r.summary['status'],'stopped')
            self.assertEqual(r.summary['processed_frames'],0)

if __name__=='__main__': unittest.main()
