"""Synthetic scorer checks. No real film, hand track, motion or event labels."""
import unittest

from qa_common import np
from s3_metrics import compare_position, controls, displacement, one_to_one, support, tracking
from s3_origin import check_calibration, insertion, sha


class S3Tests(unittest.TestCase):
    def setUp(self):
        self.n=8
        self.p=np.zeros((self.n,3))
        self.p[3:5,2]=5.
        self.q=np.tile(np.eye(3),(self.n,1,1))
        self.valid=np.ones(self.n,bool)
        self.held=np.zeros(self.n,bool)
        self.held[2:6]=True

    def check_prop(self):
        return support(self.p,self.q,self.held,self.valid,3.8)

    def test_support(self):
        self.assertTrue(self.check_prop()["completeSupportCycle"])

    def test_hidden_suspension(self):
        self.p[-1,2]=.2
        self.valid[-1]=False
        report=self.check_prop()
        self.assertFalse(report["completeSupportCycle"])
        self.assertTrue(report["unsupportedWhileHidden"])

    def test_wrong_table_position(self):
        self.p[:,0]=90
        self.assertFalse(self.check_prop()["freeSupportOK"])

    def test_no_lift(self):
        self.p[:]=0
        self.assertFalse(self.check_prop()["completeSupportCycle"])

    def test_missing_rotation(self):
        self.q[1,1,2]=np.nan
        with self.assertRaises(ValueError):
            self.check_prop()

    def test_table_crossing(self):
        self.p[4,2]=-.25
        self.assertEqual(self.check_prop()["belowTable"],[[4,4]])

    def test_free_wrist_anchors(self):
        delta=np.array([3.,4.,0.])
        a=dict(cup=self.p,wrist=self.p,source=np.arange(self.n),eye=self.p,valid=self.valid,held=self.held)
        b=dict(a,cup=self.p+delta,wrist=self.p+delta)
        self.assertTrue(compare_position(a,b,delta)["wholeTranslation"])
        b["wrist"]=self.p+self.held[:,None]*delta
        self.assertEqual(compare_position(a,b,delta)["state"],"符合")
        self.valid[:2]=False
        self.assertEqual(compare_position(a,b,delta)["state"],"不可评分")

    def test_event_matching(self):
        single=[(10,"R","cup","grip")]
        tokens=[(i,"R","cup","grip") for i in (7,8,9)]
        self.assertEqual(one_to_one(single,tokens,30)["hits"],1)
        self.assertEqual(one_to_one(single,tokens[:1],30)["hits"],0)
        self.assertEqual(one_to_one(single,tokens[:1],60)["hits"],1)
        self.assertEqual(one_to_one(single,[(10,"L","cup","grip")],30)["hits"],0)
        self.assertIsNone(one_to_one([],[],30)["f1"])
        self.assertEqual(one_to_one([],tokens,30)["extra"],3)

    def test_fixed_offset(self):
        b=self.p+np.array([2.,-8.,1.])
        self.assertEqual(displacement(self.p,b,self.valid)["max"],0)
        b[0]=np.nan
        self.assertEqual(displacement(self.p,b,self.valid)["count"],0)

    def test_tip_limit_and_missing(self):
        ref=np.zeros((self.n,21,3))
        pred=ref.copy()
        pred[0,4,0]=2
        pred[1,8]=np.nan
        report=tracking(ref,pred,np.ones((self.n,21),bool),np.full(self.n,2))
        self.assertEqual(report["projected"],dict(expected=40,solved=39,hits=38,rate=.95))

    def test_unexpected_key_transition(self):
        base=dict(key="-",mode="READY",paused="0",take="0",view="0",source_frame="0")
        rows=[dict(base,frame=i) for i in range(2)]
        rows[1]["mode"]="LIFT"
        self.assertEqual(controls(rows)["unexpected"],[1])
        rows[1]["key"]="E"
        self.assertEqual(controls(rows)["unexpected"],[])

    def test_unapproved_source_change(self):
        origin="first\nsecond\n"
        expected=(sha("hook"),sha("second"))
        self.assertTrue(insertion(origin,"first\nhook\nsecond\n",expected))
        self.assertFalse(insertion(origin,"changed\nhook\nsecond\n",expected))

    def test_non_camera_metadata(self):
        with self.assertRaises(ValueError):
            check_calibration({"events":[]}, "A",None,None)


if __name__=="__main__":
    unittest.main(verbosity=2)
