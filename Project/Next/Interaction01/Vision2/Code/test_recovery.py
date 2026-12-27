"""Synthetic clips, in memory, with no dependence on local recordings."""
from unittest.mock import patch,Mock
import unittest
import numpy as np
import cv2
from geometry import bridge
from silhouette import track
from slender import track_line
from recovery import recover


def sequence(frames,roi,detector=track):
    h,w=frames[0].shape[:2]
    v=dict(size=np.array([w,h]),n=len(frames),video='memory',fps=30.,roi=roi,
           uv=np.full((len(frames),2,21,2),np.nan),cuts=np.zeros(len(frames),bool))
    with patch('cv2.VideoCapture') as video:
        def capture(_):
            cap=Mock()
            cap.read.side_effect=[(True,frame) for frame in frames]
            return cap
        video.side_effect=capture
        return detector(v)


class Recovery(unittest.TestCase):
    def test_blank_all_frames(self):
        frames=[np.full((180,260,3),v,np.uint8) for v in range(8)]
        for f in (track,track_line):
            self.assertFalse(any(sequence(frames,[30,32,100,80],f)))

    def test_delayed_init_dark_motion(self):
        frames=[]
        for i in range(16):
            image=np.full((180,260,3),16,np.uint8)
            if i>1:
                x=64+3*i
                image[60:122,x:x+72]=31
                image[66:80,x+21:x+43]=19
            frames.append(image)
        rows=sequence(frames,[58,54,94,74])
        self.assertFalse(any(rows[:2]))
        self.assertTrue(all(rows[3:]))
        self.assertGreater(rows[-1]['center'][0]-rows[3]['center'][0],28.)
        self.assertIn('recovery',rows[-1])

    def test_multicolour_keyframe(self):
        frames=[]
        for i in range(20):
            frame=np.full((160,250,3),92,np.uint8)
            if i not in (8,9,10):
                x=41+i*2
                frame[40:110,x:x+88]=[110,24,166]
                frame[45:105,x+30:x+76]=[14,230,250]
                frame[48:68,x+15:x+46]=[163,92,67]
            frames.append(frame)
        rows=sequence(frames,[34,36,103,82],recover)
        self.assertTrue(rows[7])
        self.assertFalse(any(rows[8:11]))
        self.assertTrue(rows[-1])
        self.assertLess(np.linalg.norm(rows[-1]['center']-[123,75]),5.)

    def test_thin_no_first_frame(self):
        frames=[]
        for i in range(8):
            frame=np.full((190,280,3),63,np.uint8)
            if i:
                cv2.line(frame,(31+i,80),(170+i,117),(30,30,30),7)
            frames.append(frame)
        rows=sequence(frames,[23,70,155,59],track_line)
        self.assertIsNone(rows[0])
        self.assertTrue(rows[-1])
        self.assertGreater(rows[-1]['line']/rows[-1]['diameter'],6.)

    def test_single_flash_does_not_initialize(self):
        frames=[np.full((145,230,3),25,np.uint8) for _ in range(12)]
        frames[5][15:95,40:109]=120
        self.assertFalse(any(sequence(frames,[36,12,78,89],recover)))

    @staticmethod
    def gap(missing,delta,angle=0):
        t=np.arange(2+missing)/30
        p=np.full((len(t),3),np.nan)
        p[0]=[80.,0.,0.]
        p[-1]=[80.,delta,0.]
        r=np.full((len(t),3,3),np.nan)
        r[0]=np.eye(3)
        r[-1]=cv2.Rodrigues(np.array([angle,0.,0.]))[0]
        bridge(t,p,r,.16)
        return p

    def test_missing_duration(self):
        # Four absent 30 Hz frames occupy 133 ms although endpoints are 167 ms apart.
        self.assertTrue(np.isfinite(self.gap(4,3.)).all())
        self.assertTrue(np.isnan(self.gap(5,3.)[1:-1]).all())

    def test_projection_conflict(self):
        t=np.arange(4)/30.
        p=np.array([[100.,0.,0.],[np.nan]*3,[np.nan]*3,[100.,.5,0.]])
        m=np.repeat(np.eye(3)[None],4,axis=0)
        cam=dict(T=np.zeros(3),R=np.eye(3),F=600.,size=np.array([800,600]),cuts=np.zeros(4,bool))
        observed=dict(edge=False,flow=False,center=np.array([120.,110.]),size=np.array([90.,50.]),score=.8)
        diag=[{} for _ in t]
        bridge(t,p,m,.16,[cam],[[observed]*4],diagnostics=diag)
        self.assertTrue(np.isnan(p[1:3]).all())
        self.assertEqual(diag[1]['gap']['refused'],'projection conflict')

    def test_nonphysical_jump(self):
        self.assertTrue(np.isnan(self.gap(4,130.)[1:-1]).all())
        self.assertTrue(np.isnan(self.gap(1,.5,2.9)[1:-1]).all())


if __name__=='__main__':
    unittest.main()
