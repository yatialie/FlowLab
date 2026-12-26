"""Independent temporal tests. The generated tracks are not UE or actor measurements."""
import unittest
import numpy as np
from cycle import cycle,filtered_xyz
from s3_pair import cylinder_evidence


def sequence(fps=30):
    t=np.arange(fps*3.)/fps
    phase=np.clip(np.minimum((t-.96)/.5,(2.1-t)/.5),0,1)
    xyz=np.stack([3*phase,-12*phase,6*phase],axis=-1)
    return dict(t=t,xyz=xyz,near=(t>=.51)&(t<2.63),touch=(t>=.6)&(t<2.43),
                wrap=(t>=.68)&(t<2.31),seen=np.ones_like(t,bool),
                coherent=(phase>0),observed=np.ones_like(t,bool))


def names(result):
    return [name for frame in result['notes'] for name in frame]


class Cases(unittest.TestCase):
    def test_contact_on_one_side_does_not_grasp(self):
        radius=4.
        pts=np.zeros((1,21,3))
        pts[:,:,0]=radius+.7
        pts[:,:,2]=-2.5
        center=np.zeros((1,3))
        valid=np.ones(1,bool)
        _,_,touch,wrap,_=cylinder_evidence(pts,center,radius,valid)
        self.assertTrue(touch[0])
        self.assertFalse(wrap[0])
        pts[:,3:5,0]=-radius-.7
        self.assertTrue(cylinder_evidence(pts,center,radius,valid)[3][0])

    def test_missing_opposing_tip_is_unknown(self):
        pts=np.full((1,21,3),np.nan)
        pts[:,:3]=0.
        center=np.zeros((1,3))
        valid=np.ones(1,bool)
        known,_,touch,wrap,_=cylinder_evidence(pts,center,5.,valid)
        self.assertFalse(known[0] or touch[0] or wrap[0])

    def test_far_above_rim_and_deep_penetration(self):
        pts=np.zeros((2,21,3))
        pts[0,:,0]=4.
        pts[0,:,2]=10.
        pts[1,:,0]=.5
        center=np.zeros((2,3))
        valid=np.ones(2,bool)
        _,_,touch,wrap,_=cylinder_evidence(pts,center,4.,valid)
        self.assertFalse(touch.any() or wrap.any())

    def test_complete(self):
        for fps in [24,30,60]:
            result=cycle(**sequence(fps))
            self.assertEqual(names(result),['approach','touch_candidate','stable_grip_candidate',
                             'lift_candidate','set_down_candidate','release_candidate','withdraw_candidate'])

    def test_brush_only(self):
        d=sequence()
        d['wrap'][:]=False
        d['xyz'][:]=0
        self.assertEqual(names(cycle(**d)),['approach','touch_candidate'])

    def test_pass(self):
        d=sequence()
        d['touch'][:]=False
        self.assertEqual(names(cycle(**d)),['approach'])

    def test_slide(self):
        d=sequence()
        d['xyz'][:,2]=0
        self.assertNotIn('lift_candidate',names(cycle(**d)))

    def test_moving_object_no_coherence(self):
        d=sequence()
        d['coherent'][:]=False
        self.assertNotIn('lift_candidate',names(cycle(**d)))

    def test_gap_never_release(self):
        d=sequence()
        d['seen'][44:]=False
        result=cycle(**d)
        self.assertTrue((result['phase'][44:]==-1).all())
        self.assertIn('tracking_lost',names(result))
        self.assertNotIn('release_candidate',names(result))

    def test_short_gap_preserves(self):
        d=sequence()
        d['seen'][44:46]=False
        result=cycle(**d)
        self.assertTrue(result['inferred'][44:46].all())
        self.assertTrue((result['phase'][44:46]==2).all())

    def test_missing_metric_support(self):
        d=sequence()
        d['observed'][:]=False
        result=cycle(**d)
        self.assertNotIn('lift_candidate',names(result))
        self.assertNotIn('set_down_candidate',names(result))

    def test_not_initially_resting(self):
        d=sequence()
        for k in ('touch','near','wrap'):
            d[k][:]=True
        result=cycle(**d)
        self.assertIn('hold_at_first_observation',names(result))
        self.assertNotIn('lift_candidate',names(result))

    def test_late_contact_confirmation(self):
        d=sequence()
        d['touch'] &= d['t']>1.07
        d['wrap'] &= d['t']>1.10
        result=cycle(**d)
        self.assertIn('lift_candidate',names(result))
        self.assertIn('set_down_candidate',names(result))

    def test_no_contact_when_support_known(self):
        d=sequence()
        d['near'] &= d['t']>1.08
        d['touch'] &= d['t']>1.10
        d['wrap'] &= d['t']>1.12
        self.assertNotIn('lift_candidate',names(cycle(**d)))

    def test_bridge_metric(self):
        d=sequence()
        d['xyz'][31:33]=np.nan
        d['xyz'][42:52]=np.nan
        ans=filtered_xyz(d['t'],d['xyz'])
        self.assertTrue(np.isfinite(ans[31:33]).all())
        self.assertTrue(np.isnan(ans[42:52]).all())


if __name__=='__main__':
    unittest.main(verbosity=2)
