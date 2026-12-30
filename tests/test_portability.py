"""Geometry, review selection and recovery fixtures without footage or GPU dependencies."""
import copy
from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import design, evidence, framing, visibility, render_node as node, review, shotcache


class Constraints(unittest.TestCase):
    def test_reference_topology(self):
        path=dict(id='curve',shape='tube',draw=[.2,.6])
        arm=dict(id='body',shape='group',follow=[dict(path='curve'),dict(target='port',during=[.6,.8])])
        port=dict(id='port',shape='group')
        design.attachments([arm,port,path])
        for replace in (dict(target='body'),dict(target='missing'),dict(path='port'),
                        dict(path='curve',during=[0,1]),dict(target='port',point=[1,2]),
                        dict(path='curve',target='port'),dict(path='curve',range=[0,1])):
            with self.assertRaises(ValueError):design.attachments([dict(arm,follow=[replace]),port,path])
        with self.assertRaisesRegex(ValueError,'循环'):design.attachments([arm,dict(port,parent='body'),path])
        with self.assertRaisesRegex(ValueError,'重叠'):design.attachments([dict(arm,follow=[dict(path='curve')]*2),port,path])

    def test_vertical_oblique_and_landscape(self):
        for aspect in (.57,1,16/9,2.2):
            box=[.48,.51,.16,.18]
            shot=dict(d=5,screenAspect=aspect,camera=[[0,.58,.54,.23,-20,11],[1,.52,.55,.21,22,-9]])
            saved=copy.deepcopy(shot)
            tight,padded,_=framing.fit(shot,box,range(150))
            self.assertEqual(shot,saved)
            self.assertTrue(tight<=padded<=1.45)
            for c in shot['camera']:c[3]=padded
            for j in range(150):
                for x,y in framing.corners(shot,box,j/150):
                    self.assertGreaterEqual(min(x*1080,y*608,(1-x)*1080,(1-y)*608),9.9999)
            for c in shot['camera']:c[3]=tight-.0011
            self.assertTrue(any(min(x,y,1-x,1-y)<0 for j in range(150) for x,y in framing.corners(shot,box,j/150)))

    def test_impossible_and_short_hold(self):
        f=dict(box=[.04,.02,.92,.96],during=[.94,.99])
        s=dict(kind='screen',screenAspect=630/510,d=175/30,camera=[[0,.5,.5,1.02,0,0],[1,.5,.5,1.02,0,0]],focus=[f])
        data=[dict(edges=[],focus=[['上',13]]) for j in range(31)]
        p=evidence.choose(s,data,21)
        self.assertIn(p['帧'],range(795,804))
        self.assertEqual(p['估计影响%'],26)
        self.assertEqual(p['投影边界'],[53,-107,1027,715])
        self.assertIn('1.381',visibility.inspect(s,data,21)[1][0])
        s['screenAspect']=.5
        self.assertIn('超过 1.45',visibility.inspect(s,data,21)[1][0])

    def test_blocked_motion_and_normal_fallback(self):
        s=dict(kind='model',objects=[{'id':'satellite'},{'id':'shield'}],focus=[{'id':'satellite'}],d=4,
               camera=[[0,1,2,3,0,0,0,40],[1,1,2,3,0,0,0,40]])
        d=[dict(motion={},loss={},frames={}) for j in range(31)]
        self.assertEqual(evidence.choose(s,d,1)['帧'],90)
        d[7]['motion']['0']=[0,'',74,1,0,66]
        v=evidence.choose(s,d,1)
        self.assertEqual(v['帧'],58)
        self.assertIn('shield',v['原因'])
        d[7]['frames']['0']=[100,-75,540,400]
        self.assertIn('视角',framing.model_advice(s,d,'0',[7]))
        d[7]['frames']['0']=[100,-750,540,400]
        self.assertIn('超过 65°',framing.model_advice(s,d,'0',[7]))


class Resume(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.src=self.root/'原始'
        self.src.write_bytes(bytes(range(256))*4000)
        self.token='a'*64
        self.dest=self.root/(self.token+'.mp4')

    def wire(self,dest):
        b=BytesIO()
        node.blob(b,self.src,self.token,node.offer(dest))
        b.seek(0)
        return node.recv(b),b.read()

    def test_two_interruptions_exact_prefix_and_job_isolation(self):
        for dest in (self.dest,self.root/'样图.jpg',self.root/'素材.input'):
            for pos,keep in [(0,262151),(262151,123455)]:
                h,payload=self.wire(dest)
                self.assertEqual(h['offset'],pos)
                with self.assertRaises(ConnectionError):node.receive(BytesIO(payload[:keep]),h,dest)
                self.assertFalse(shotcache.valid(dest))
                self.assertFalse(node.offer(self.root/'other'/dest.name))
                if dest==self.dest:self.assertEqual(node.resume_set(self.root)[self.token]['pos'],pos+keep)
            h,payload=self.wire(dest)
            self.assertEqual(len(payload),self.src.stat().st_size-385606)
            self.assertEqual(node.receive(BytesIO(payload),h,dest),385606)
            self.assertTrue(shotcache.valid(dest))
            self.assertEqual(review.digest(dest),review.digest(self.src))
            self.assertFalse(node.offer(dest))

    def test_bad_prefix_new_source_and_bad_tail(self):
        for change in ('bad','changed'):
            h,payload=self.wire(self.dest)
            with self.assertRaises(ConnectionError):node.receive(BytesIO(payload[:99]),h,self.dest)
            if change=='bad':
                part,_=node.partial(self.dest)
                part.write_bytes(b'!'*99)
            else:self.src.write_bytes(b'!'+self.src.read_bytes()[1:])
            h,payload=self.wire(self.dest)
            self.assertEqual(h['offset'],0)
            with self.assertRaises(ConnectionError):node.receive(BytesIO(payload[:-1]+b'!'),h,self.dest)
            self.assertFalse(node.offer(self.dest))
            self.assertFalse(self.dest.exists())

    def test_reject_bad_offsets(self):
        h,b=self.wire(self.dest)
        for n in (-1,1,True,1.1,len(b)+1):
            with self.assertRaises(ValueError):node.receive(BytesIO(b),dict(h,offset=n),self.dest)

