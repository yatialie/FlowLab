"""Deterministic geometric controls, independent of any video time references."""
import unittest
import numpy as np

from events import classify
from metric import metric_signals
from pair import intersect


def fixture(action='move',gap=slice(0,0),fps=30):
    t=np.arange(fps*3)/fps
    n=len(t)
    bottom=np.zeros((n,3))
    axis=np.tile([0.,0.,1.],(n,1))
    if action in ('move','already'):
        bottom[:,2]=8*np.clip(np.minimum((t-.9)/.35,(2.15-t)/.35),0,1)
    # Cylinder sidewall radius=4 cm and approximate finger pad=0.7 cm.
    # Only tips and wrist are used. This tests temporal logic, not anatomy.
    hand=np.tile([0.,0.,8.],(n,21,1))
    theta=np.array([0,2.5,3.1,3.5,4.2])
    ring=np.column_stack([np.cos(theta),np.sin(theta),np.zeros(5)])
    offset=12*np.clip(np.maximum((.55-t)/.3,(t-2.45)/.25),0,1)
    if action=='already':
        offset[:]=0
        bottom[:,2]=6
    if action=='pass':
        offset+=2
    hand+=bottom[:,None]
    hand[:,0]=bottom+[6,0,5]
    hand[:,4::4]+=(offset+4.7)[:,None,None]*ring
    if action=='single':
        hand[:,8::4]+=ring[1:]*3.
    hand[gap]=np.nan
    return t,hand,bottom,axis


def solve(action='move',gap=slice(0,0),floor=0,fps=30):
    s=metric_signals(*fixture(action,gap,fps),4,12,floor)
    phases,weights,notes,bridge=classify(s)
    times={name:[i for i,row in enumerate(notes) if name in row] for name in set(sum(notes,[]))}
    return times,phases,bridge


class Controls(unittest.TestCase):
    def test_through(self):
        times,phase,_=solve('pass')
        self.assertIn('approach',times)
        self.assertNotIn('touch_candidate',times)
        self.assertFalse((phase==2).any())
        self.assertNotIn('lift_candidate',times)

    def test_touch_only(self):
        times,phase,_=solve('single')
        self.assertIn('touch_candidate',times)
        self.assertFalse((phase==2).any())
        self.assertNotIn('lift_candidate',times)

    def test_no_movement(self):
        times,_,_=solve('still')
        self.assertIn('stable_grip_candidate',times)
        self.assertNotIn('lift_candidate',times)
        self.assertNotIn('set_down_candidate',times)
        self.assertIn('release_candidate',times)

    def test_short_occlusion(self):
        times,phase,bridge=solve(gap=slice(42,44))
        self.assertTrue(bridge[42:44].all())
        self.assertTrue((phase[42:44]==2).all())
        self.assertEqual(len(times['stable_grip_candidate']),1)
        self.assertEqual(len(times['release_candidate']),1)

    def test_lost(self):
        times,phase,bridge=solve(gap=slice(42,54))
        self.assertFalse(bridge.any())
        self.assertTrue((phase[42:54]==-1).all())
        self.assertIn('tracking_lost',times)
        self.assertIn('hold_after_gap',times)
        self.assertTrue(all(x>54 for x in times.get('release_candidate',[])))

    def test_full(self):
        for fps in (24,30,60):
            names=['approach','touch_candidate','stable_grip_candidate','lift_candidate',
                   'set_down_candidate','release_candidate']
            times,phase,_=solve(fps=fps)
            self.assertEqual([len(times[x]) for x in names],[1]*6)
            stages=[times[x][0] for x in names]
            self.assertTrue(np.all(np.diff(stages)>0))
            self.assertLessEqual(abs(times['lift_candidate'][0]/fps-.9),.12)
            self.assertLessEqual(abs(times['set_down_candidate'][0]/fps-2.15),.08)

    def test_unobserved_support(self):
        times,_,_=solve(floor=None)
        self.assertIn('stable_grip_candidate',times)
        self.assertNotIn('lift_candidate',times)
        self.assertNotIn('set_down_candidate',times)

    def test_already_held(self):
        times,phase,_=solve('already')
        self.assertTrue((phase==2).all())
        self.assertIn('hold_at_first_observation',times)
        self.assertNotIn('lift_candidate',times)

    def test_wrong_timestamps(self):
        s=metric_signals(*fixture(),4,12,0)
        s.t[9]=s.t[8]
        with self.assertRaises(ValueError):
            classify(s)

    def test_rays(self):
        class Camera:
            size=np.array([100,100])
            obs=np.array([True,True,False])
            def __init__(self,offset):
                self.pos=np.tile([offset,0.,0.],(3,1))
                q=np.array([[0.,0.,15.],[0.,0.,1e5],[0.,0.,15.]])[:,None]
                rays=q-self.pos[:,None]
                self.ray=rays/np.linalg.norm(rays,axis=-1,keepdims=True)
                self.uv=self.project(q)
            def project(self,p):
                q=p-self.pos[:,None]
                return q[...,:2]/q[...,2:].clip(1e-5)*50+50
        points,_=intersect(Camera(-4.),Camera(4.))
        np.testing.assert_allclose(points[0,0],[0.,0.,15.],atol=1e-4)
        self.assertTrue(np.isnan(points[1:]).all())


if __name__=='__main__':
    unittest.main(verbosity=2)
