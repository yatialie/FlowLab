"""Small invariant tests. Synthetic defects are never used in recognition or published footage."""
import unittest
from score import *
class Rules(unittest.TestCase):
    def setUp(self):
        self.ref=coords(dict(np.load(LIB/'B01/motion.npz')),True)[:12]
        self.x=self.ref.copy()
        self.st=np.full((len(self.x),1),2)
        self.h=coords(dict(np.load(LIB/'H01/motion.npz')),False)[:12]
        self.hs=np.full((len(self.h),2),2)
    def measure(self):return body(self.ref,self.x,self.st)
    def test_identity_all_20(self):
        for c in read(LIB/'library.json')['cases']:
            b=c['view']=='body'
            ref=coords(verify_npz(LIB/c['id'],c['proof'],c['frames'],c['view'],True),b)
            r=(body if b else hands)(ref,ref,np.full((len(ref),1 if b else 2),2))
            self.assertEqual(r['score']['percent'],100)
            self.assertEqual(r['flagged'],0)
    def test_drop_beginning_and_end(self):
        self.x,self.st=align(12,self.ref[2:-1],self.st[2:-1],2)
        r=self.measure()
        self.assertEqual(r['score'],rate(135,180));self.assertEqual(r['status'],[3,0,9])
        self.assertEqual(r['pathAnchor'],2);self.assertEqual(r['alerts']['spike'],0)
    def test_no_duplicate_resampling(self):
        with self.assertRaises(AssertionError):align(12,self.x,self.st,1)
    def test_held_out_missing(self):
        self.st[:]=0
        r=self.measure()
        self.assertIsNone(r['pose']['mean']);self.assertEqual(r['score']['percent'],0)
    def test_translation(self):
        self.x+=[400,70,0]
        r=self.measure()
        self.assertEqual(r['score']['percent'],100);self.assertEqual(r['travel']['peak'],0)
    def test_route_and_slide(self):
        self.x[:,:,0]+=np.arange(len(self.x))[:,None]*30.
        r=self.measure()
        self.assertEqual(r['score']['percent'],100);self.assertEqual(r['travel']['peak'],330)
        self.assertGreater(r['slides'],15);self.assertEqual(r['alerts']['route'],5)
    def test_jump_and_length(self):
        self.x[6,6,0]+=350.
        r=self.measure()
        self.assertIn('spike',r['rows'][6]['flags']);self.assertIn('stretch',r['rows'][6]['flags'])
        self.assertEqual(r['score']['hit'],179)
    def test_reject_nonfinite(self):
        self.x[1,4,0]=np.nan
        with self.assertRaises(AssertionError):self.measure()
    def test_hand_status(self):
        self.hs[3,1]=0;self.hs[4,1]=1
        r=hands(self.h,self.h,self.hs)
        self.assertEqual(r['score'],rate(115,120));self.assertEqual(r['status'],[1,1,22])
    def test_wrist_distinct(self):
        r=hands(self.h,self.h+[80,0,0],self.hs)
        self.assertEqual(r['score']['percent'],100);self.assertEqual(r['alerts']['wrist'],12)
    def test_strict_threshold(self):
        self.ref[:]=0.;self.x[:]=0.;self.x[:,1:,2]=100.
        self.assertEqual(self.measure()['score']['hit'],0)
        self.h[:]=0.;a=self.h.copy();a[:,:,1:,2]=20.
        self.assertEqual(hands(self.h,a,self.hs)['score']['hit'],0)
    def test_fast_ref_no_false_alarm(self):
        self.x[6]+=460
        self.assertEqual(body(self.x,self.x,self.st)['flagged'],0)
    def test_calibration(self):
        for i,name in enumerate(['Rifle','Pistol']):
            a=coords(dict(np.load(LIB/f'H0{i+1}/motion.npz')),False)
            x=np.load(LAB/'Hands/LensLab/QA'/(name+'-truth.npz'))['cm'][::2,:,[0,4,8,12,16,20]]*10
            self.assertLess(length(a-x).max(),.5)
    def test_wrong_identity_rejected(self):
        p=LIB/'B01';proof=read(p/'proof.json');proof['rgb']='mismatch'
        with self.assertRaises(AssertionError):verify_npz(p,proof,75,'body',True)
if __name__=='__main__':unittest.main(verbosity=2)

