"""Local mathematical and synthetic regression checks. No clip-specific fixtures."""
import unittest
import cv2
import numpy as np
from scipy.spatial.transform import Rotation
from geometry import triangulate,project,ray,hand_points,support_estimate
from events import classify
from stereo import stereo_prop,vertices
from silhouette import seed,detect


def cameras(n):
    return [dict(n=n,fps=30.,size=np.array([1280.,720.]),F=890.,
                 T=np.array([0.,y,0.]),R=Rotation.from_euler('z',-np.arctan2(y,110.)).as_matrix())
            for y in (-26.,26.)]


def projected(views,points):
    rows=[]
    for v in views:
        uv=project(v,points)
        hull=cv2.convexHull(uv.astype('f')).reshape(-1,2).astype(float)
        rows.append(dict(center=.5*(uv.max(0)+uv.min(0)),size=np.ptp(uv,axis=0),
                         hull=hull,edge=False))
    return rows


class Projection(unittest.TestCase):
    def test_invalid_finite_padding(self):
        vs=cameras(4)
        for v in vs:
            v.update(obs=np.zeros((4,2),bool),valid=np.zeros((4,2),bool),
                     xyz=np.zeros((4,2,21,3)),uv=np.zeros((4,2,21,2)))
        for fill in (0.,10.,np.nan):
            for v in vs:
                v['xyz'].fill(fill)
            for group in (vs[:1],vs):
                p,seen=hand_points(group)
                self.assertFalse(np.isfinite(p).any())
                self.assertFalse(seen.any())
        vs[1]['valid'][0,0]=True
        vs[1]['xyz'][0,0]=.5
        p,seen=hand_points(vs)
        self.assertEqual(np.isfinite(p).all((2,3)).sum(),1)
        self.assertFalse(seen.any())

    def test_no_false_release_when_tracking_lost(self):
        n=30
        v=cameras(n)[0]
        uv=np.tile(np.array([300.,250.]),(n,2,21,1))
        obs=np.ones((n,2),bool)
        obs[15:]=False
        v.update(uv=uv,obs=obs,touch=np.ones((n,2)))
        hand=np.zeros((n,21,3))
        hand[~obs[:,0]]=np.nan
        shape=np.array([16.,8.,3.])
        p=np.zeros((n,3))
        m=np.repeat(np.eye(3)[None],n,axis=0)
        rect=dict(center=np.array([300.,250.]),size=np.array([75.,65.]),
                  hull=np.array([[260.,215.],[340.,215.],[340.,280.],[260.,280.]]))
        phase,_=classify([v],[[rect]*n],0,hand,p,m,shape,'box')
        self.assertTrue((phase[:15]==2).all())
        self.assertTrue((phase[15:]==-1).all())
        self.assertNotIn(3,phase)
        v['touch'].fill(0)
        phase,_=classify([v],[[rect]*n],0,hand,p,m,shape,'box')
        self.assertFalse(np.isin(phase,[2,3]).any())

    def test_no_support_without_observation(self):
        n=25
        p=np.tile(np.array([0.,0.,42.]),(n,1))
        m=np.repeat(np.eye(3)[None],n,axis=0)
        size=np.array([16.,8.,4.])
        phase=np.zeros((2,n),int)
        self.assertIsNone(support_estimate(p,m,np.zeros(n,bool),phase,size,'box',30.))
        plane=support_estimate(p,m,np.ones(n,bool),phase,size,'box',30.)
        self.assertAlmostEqual(plane['offset_cm'],40.)
        self.assertIsNone(support_estimate(p,m,np.ones(n,bool),phase+2,size,'box',30.))

    def test_calibration(self):
        views=cameras(1)
        xyz=np.array([[95.,3.,4.],[150.,-11.,-15.]])
        uv=[project(v,xyz) for v in views]
        p,ok=triangulate(views,*uv,.01)
        self.assertTrue(ok.all())
        np.testing.assert_allclose(p,xyz,atol=1.e-5)
        for a,u in zip(views,uv):
            v=ray(a,u)
            np.testing.assert_allclose(np.cross(xyz-a['T'],v),0,atol=1.e-5)
        p,ok=triangulate(views,uv[0],uv[1]+[0.,70.],1.)
        self.assertFalse(ok.any())

    def test_extent_and_half_turn(self):
        n=39
        vs=cameras(n)
        size=np.array([22.,11.,1.7])
        model=vertices(size,'box')
        t=np.linspace(0,np.pi,n)
        pos=np.c_[110.+2*np.sin(t),-5.+4*np.cos(t),7.*np.sin(t)]
        true=Rotation.from_euler('z',t).as_matrix()
        tracks=list(zip(*(projected(vs,model@m.T+p) for m,p in zip(true,pos))))
        p,r,ok,hist=stereo_prop(vs,tracks,size,'box')
        self.assertGreater(ok.mean(),.96)
        self.assertLess(np.max(np.linalg.norm(p-pos,axis=1)),.15)
        self.assertLess((r[0,:,0]@r[-1,:,0]),-.97)
        self.assertLess(np.max(np.linalg.norm(r[:, :, 0]-true[:,:,0],axis=1)),.03)

    def test_cylinder(self):
        size=np.array([8.,8.,16.])
        vs=cameras(1)
        p0=np.array([105.,6.,7.])
        rot=Rotation.from_euler('y',.32).as_matrix()
        tracks=[[r] for r in projected(vs,vertices(size,'cylinder')@rot.T+p0)]
        p,r,ok,_=stereo_prop(vs,tracks,size,'cylinder')
        self.assertTrue(ok[0])
        self.assertLess(np.linalg.norm(p[0]-p0),.2)
        self.assertGreater(abs(r[0,:,2]@rot[:,2]),.995)

    def test_no_object(self):
        vs=cameras(5)
        p,_,ok,_=stereo_prop(vs,[[None]*5,[None]*5],np.array([23.,9.,7.]),'box')
        self.assertFalse(ok.any())
        self.assertFalse(np.isfinite(p).any())

    def test_neutral_boundary(self):
        a=np.full((160,240,3),180,np.uint8)
        a[30:110,0:48]=48
        mask=seed(a,(0,26,50,89))
        hit=detect(a,mask,np.array([25.,70.]),np.array([50.,89.]),0)
        self.assertTrue(hit['edge'])
        self.assertLess(np.linalg.norm(hit['center']-[24.,70.]),2.)


if __name__=='__main__':
    unittest.main()
