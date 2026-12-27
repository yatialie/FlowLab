"""CPU regression tests. All inputs here are synthetic and confined to the runtime result tree."""
import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from appearance import MAX_BYTES, parse, prepare, triangles
from contract import inspect, global_bones
from fixture_obj import model
from stage import LAB, WORK
from verify import controls, support_check


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        WORK.mkdir(exist_ok=True, parents=True)
        cls.scratch = tempfile.TemporaryDirectory(dir=WORK)
        cls.directory = Path(cls.scratch.name)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()


class Clip(Synthetic):
    def setUp(self):
        self.path = self.directory/'clip.json'
        self.ahp = self.path.with_name('Performance.ahp')
        self.names = json.loads((LAB/'Hands/AutoHands8/Assets/bones.json').read_text('utf-8-sig'))[::-1]
        self.poses = np.zeros((4,66,7), '<f4')
        self.poses[:,:,6] = 1
        self.poses[:,self.names.index('forearm_R'),0] = 10
        self.poses[:,self.names.index('wrist_R'),1] = 2
        self.poses[:,self.names.index('Index01_R'),2] = 3
        self.data = dict(version=1,frames=4,fps=24000/1001,status='partial',reasons=['synthetic'],
                         rig=dict(ahp='Performance.ahp',space='world'),
                         object=dict(shape='cylinder',size_cm=[5,6,7],color=[0,100,255],
                                     pose=[[0,0,0,0,0,0,1] for _ in range(4)],
                                     owner=['L','R','LR',None],visible=[True,True,True,False]),
                         hands=dict(L=[True,False,True,False],R=[False,True,True,False]),
                         controls=dict(wait_frames=[0,1,3]))
        self.raw = struct.pack('<4s3i4f', b'AHP1',1,4,66,self.data['fps'],46.,16/9,0)
        self.raw += b''.join(n.encode().ljust(32,b'\x00') for n in self.names)
        self.raw += b''.join(b'\x00'*4+frame.tobytes() for frame in self.poses)
        self.ahp.write_bytes(self.raw)

    def read(self):
        self.path.write_text(json.dumps(self.data),'utf-8')
        return inspect(self.path)

    def test_masks_quaternion_clock_and_unordered_bones(self):
        data,names,local,_,digests=self.read()
        self.assertEqual(names,self.names)
        self.assertEqual(data['frames'],4)
        self.assertEqual(len(digests),2)
        p=global_bones(local,names)
        np.testing.assert_allclose(p[0,names.index('Index01_R'),:3],[10,2,3])

    def test_claim_with_missing_hand_fails(self):
        self.data['hands']['R'][2]=False
        with self.assertRaisesRegex(ValueError,'owner'):
            self.read()

    def test_claim_with_missing_target_fails(self):
        self.data['object']['visible'][0]=False
        with self.assertRaisesRegex(ValueError,'owner'):
            self.read()

    def test_bad_gates(self):
        for gates in ([-1],[4],[2,1],[1,1],[True],[1.1]):
            self.data['controls']['wait_frames']=gates
            with self.subTest(gates=gates), self.assertRaisesRegex(ValueError,'Wait frames'):
                self.read()

    def test_support_evidence(self):
        self.data['support']=dict(normal=[0,0,1],offset_cm=-10,source='estimated')
        self.read()
        for change in (dict(source='invented'),dict(normal=[0,0,0]),dict(normal=[0,2,0]),dict(offset_cm=float('nan'))):
            self.data['support']=dict(normal=[0,0,1],offset_cm=-10,source='estimated') | change
            with self.subTest(change=change), self.assertRaisesRegex(ValueError,'[Ss]upport'):
                self.read()

    def test_invalid_pose(self):
        for value in (float('nan'),float('inf'),0):
            self.data['object']['pose'][1][-1]=value
            with self.assertRaisesRegex(ValueError,'pose'):
                self.read()

    def test_truncated_or_other_clock(self):
        for raw in (self.raw[:-1], self.raw[:16]+struct.pack('<f',30)+self.raw[20:], self.raw[:2]):
            self.ahp.write_bytes(raw)
            with self.assertRaisesRegex(ValueError,'AHP'):
                self.read()

    def test_rejected_does_not_require_an_ahp(self):
        self.data=dict(version=1,status='rejected',reasons=['insufficient evidence'])
        with self.assertRaisesRegex(ValueError,'insufficient evidence'):
            self.read()

    def test_no_external_clip_dependency(self):
        self.data['rig']['ahp']='../another.ahp'
        with self.assertRaisesRegex(ValueError,'adjacent'):
            self.read()

    def test_no_implicit_support(self):
        with self.assertRaisesRegex(ValueError,'Unexpected support'):
            support_check(None,{},None,[{'support_source':'estimated'}])

    def test_signed_box_and_cylinder_gaps(self):
        q=np.sqrt(.5)
        normal=[q,q,0]
        plane=dict(normal=normal,offset_cm=1,source='provided')
        xyz=np.array([[q,q,0,0,0,0,1],[0,0,0,0,0,0,1]])
        for shape,gap in [('box',-3*q),('cylinder',-np.sqrt(2.5))]:
            rows=[dict(visible='1',support_source='provided',support_clearance_cm=str(gap)),
                  dict(visible='0',support_source='provided',support_clearance_cm='')]
            result=support_check(plane,dict(shape=shape,size_cm=[2,4,6]),xyz,rows)
            self.assertEqual(result['below_by_over_1mm'],1)
            self.assertAlmostEqual(result['min_mm'],gap*10)

    def test_start_gate_and_owned_gate_are_separate(self):
        for has_gate,owner in ((False,'-'),(True,'-'),(True,'L')):
            steps = [('E','PLAYING',0), ('E_ignored','PLAYING',0), ('X','READY',0),
                     ('E','PLAYING',0), ('E_ignored','WAIT' if has_gate else 'PLAYING',1)]
            if has_gate:
                steps.append(('E','PLAYING',1))
            steps += [('-','PLAYING',2), ('-','DONE',3), ('E','PLAYING',0), ('R','READY',0)]
            rows = [dict(key=key, mode=mode, owner=owner, paused=str(int(i==1)), support_source='')
                    for i,(key,mode,f) in enumerate(steps)]
            data = dict(frames=4,controls=dict(wait_frames=[1] if has_gate else []))
            result = controls(data,rows,np.array([f for _,_,f in steps]))
            self.assertEqual(result['start_by_e'],'passed')
            self.assertEqual(result['midclip_continue'],'passed' if has_gate else 'not_tested')
            self.assertEqual(result['held_continue'],'passed' if owner=='L' else 'not_tested')


class Appearance(Synthetic):
    def test_tapered_notch(self):
        path=self.directory/'notched local.obj'
        path.write_bytes(model())
        meta,stream=prepare(path,[10,16,10])
        self.assertEqual(struct.unpack_from('<4sII',stream),(b'FLM1',22,40))
        self.assertEqual(meta['anisotropy'],4)
        self.assertTrue(meta['proxy_only'])
        points=np.frombuffer(stream,'<f4',offset=12,count=22*3).reshape(-1,3)
        np.testing.assert_allclose(np.ptp(points,axis=0),[1,1,1])
        np.testing.assert_allclose(points.min(axis=0),[-.5]*3)
        faces=np.frombuffer(stream,'<u4',offset=12+22*12).reshape(-1,3)
        self.assertLess(faces.max(),22)
        a,b,c=points[faces].transpose(1,0,2)
        self.assertGreater(np.linalg.norm(np.cross(b-a,c-a),axis=1).min(),0)

    def test_metadata_ignored_without_opening_external_resources(self):
        original=parse(model())[0]
        self.assertEqual(parse(b'mtllib missing-file.mtl\nusemtl unknown\n'+model())[0],original)

    def test_negative_and_slash_indices(self):
        raw=b'v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf -4 -3 -2\nf 1//2 2//3 4//4\nf 1 3 4\nf 2 3 4\n'
        self.assertEqual(parse(raw)[2:],(4,4))

    def test_refuse_bad_coordinates(self):
        for p in (b'v nan 1 2\n',b'v 1 inf 3\n',b'v 1e9 0 0\n',b'v 0 1 2 0\n'):
            with self.subTest(p=p), self.assertRaises(ValueError):
                parse(p+model())

    def test_reject_unknown_commands_and_bad_faces(self):
        for tail in (b'call another.obj',b'csh blocked',b'f 0 1 2',b'f 1 1 2',b'f 999999 3 2',
                     b'f 1/2/# 3 4', b'f 1 -99 2', b'v '+b'1'*5000, b'f '+b'1 '*33):
            with self.subTest(tail=tail[:20]), self.assertRaises(ValueError):
                parse(model()+tail+b'\n')

    def test_reject_crossed_polygon(self):
        with self.assertRaises(ValueError):
            triangles([0,1,2,3],[(0,0,0),(1,1,0),(0,1,0),(1,0,0)])

    def test_refuse_flat_or_oversized_mesh(self):
        with self.assertRaises(ValueError):
            parse(b'v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n'*4)
        with self.assertRaises(ValueError):
            parse(b'#'*(MAX_BYTES+1))


if __name__ == '__main__':
    unittest.main(verbosity=2)
