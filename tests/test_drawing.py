"""Media routing, evidence coverage and invalidation across the opening wipe."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import review,render_node,shotcache

class CanvasTest(unittest.TestCase):
    def test_worker_data_has_no_image_or_host_path(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            raw={'shots':[{'kind':'canvas','file':'scene.js'}]}
            p={'shots':[{'kind':'canvas','canvasSource':'function draw(){}'}],'meta':{'eventLogo':''}}
            self.assertEqual(render_node.media_inputs(raw,root,p,root),({},{}))

    def test_drawing_only_invalidates_its_own_segment_and_wipe(self):
        p=dict(HEAD=7.2,BODY=30,LEN=36,N=1080,nameAt=18,SUB=[],meta={},
               shots=[dict(kind='canvas',canvasSource=str(i),a=6*i,d=6) for i in range(3)])
        def tokens():
            return [item[-1] for item in shotcache.ranges(p,{},'test')]
        a=tokens()
        p['shots'][0]['canvasSource']='changed'
        self.assertEqual([i for i,(x,y) in enumerate(zip(a,tokens())) if x!=y],[1,2])

    def test_sparse_observations_and_blank(self):
        s=dict(kind='canvas',d=6,focus=[{'box':[0,.5,.4,.4]}])
        data=[dict(hash=i,blank=False,transparent=False,mask=[0]) for i in range(31)]
        self.assertEqual(review.observations(s,data),([],[]))
        data[6].update(clipped='示意',mask=[80])
        notes,hard=review.observations(s,data,start=7.2)
        self.assertFalse(hard)
        self.assertTrue(any('8.40' in x for x in notes))
        self.assertEqual(review.detail.choose(s,data,7.2)['帧'],252)
        for row in data:row['blank']=True
        self.assertTrue(review.observations(s,data)[1])

