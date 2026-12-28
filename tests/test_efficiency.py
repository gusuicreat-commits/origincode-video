"""Offline tests for dependency tracking, corruption, review and remote isolation."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import film
import review
import render_node
import shotcache


class EfficiencyTest(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp=Path(temp.name).resolve()
        self.plan={'HEAD':7.2,'BODY':70.4,'N':2250,'LEN':75,'meta':{'name':'演示'},
                   'nameAt':58.8,'SUB':[{'b':15.5,'e':16.3,'s':'一'}],
                   'shots':[{'kind':'model','a':i*5.88,'d':5.88,'camera':[[0,i],[1,i+1]]} for i in range(10)]}
        self.media={'0':{'sha':'opening'},'6':{'sha':'screen'}}
        self.renderer=('win32','chromium','5070','1')
        self.first=self.parts()

    def parts(self):
        return list(shotcache.ranges(self.plan,self.media,self.renderer))

    def changed(self):
        return [n for n,(before,after) in enumerate(zip(self.first,self.parts())) if before!=after]

    def test_no_gaps_and_one_change(self):
        parts=self.parts()
        self.assertEqual([f for _,a,b,_ in parts for f in range(a,b)],list(range(self.plan['N'])))
        self.assertEqual(self.changed(),[])
        self.plan['shots'][5]['objects']=[{'shape':'box'}]
        self.assertEqual(self.changed(),[6])
        self.plan['shots'][6]['camera'][0][1]=1.5
        self.assertEqual(self.changed(),[6,7])

    def test_wipe_and_footage(self):
        self.media['0']['sha']='different'
        self.assertEqual(self.changed(),[1,2])
        self.media['6']['sha']='replacement'
        self.assertEqual(self.changed(),[1,2,7])

    def test_subtitle_boundary_and_all_frames(self):
        self.plan['SUB'][0]['s']='二'
        self.assertEqual(self.changed(),[2])
        self.plan['SUB'][0]['e']=19.1
        self.assertEqual(self.changed(),[2,3])
        self.plan['meta']['author']='甲'
        self.assertEqual(len(self.changed()),12)
        del self.plan['meta']['author']
        self.renderer=('darwin','chromium','other','1')
        self.assertEqual(len(self.changed()),12)

    def test_cached_proof_only_repaints_changed_frames(self):
        seen=[]
        def simulate(path,spec):
            path.mkdir()
            shotcache.review.save(path/'sight.json',[{}]*10)
            numbers=spec.split(',')
            seen.append(len(numbers))
            for n in numbers:(path/f'{int(n):05d}.jpg').write_bytes(str(n).encode())
        def proof():
            with TemporaryDirectory(dir=self.tmp) as d:
                return shotcache.proof(self.parts(),Path(d),self.plan,self.tmp,simulate,lambda *_:None)[1]
        self.assertEqual(proof(),64)
        self.assertEqual(proof(),0)
        self.plan['shots'][6]['camera'][0][0]=.07
        self.assertEqual(proof(),6)
        self.assertEqual(seen,[64,6])
        current=self.parts()[7][-1]
        next(self.tmp.glob(current+'-*.jpg')).write_bytes(b'changed')
        self.assertEqual(proof(),1)

    def test_corrupt_segment_never_accepted(self):
        f=self.tmp/'in.mp4'
        f.write_bytes(b'video')
        cache=self.tmp/'cache'
        key='f'*64
        target=cache/(key+'.mp4')
        shotcache.install(f,target)
        self.assertTrue(shotcache.valid(target))
        target.write_bytes(b'change')
        with self.assertRaisesRegex(ValueError,'损坏'):
            shotcache.assemble(self.tmp,cache,{'parts':[key]})

    def test_only_visual_inputs_are_selected(self):
        base=self.tmp/'original';base.mkdir()
        for name in ['开场.mp4','secret.txt','voice.json','旁白.wav']:
            (base/name).write_bytes(name.encode())
        (self.tmp/'p1.png').write_bytes(b'processed')
        m={'shots':[dict(file='开场.mp4',clip=[0,5]),dict(file='图.png'),{}]}
        p={'meta':{'eventLogo':''},'shots':[dict(frames=100),dict(still='p1.png'),{}]}
        selected,meta=render_node.media_inputs(m,base,p,self.tmp)
        self.assertEqual({x.name for x in selected.values()},{'开场.mp4','p1.png'})
        self.assertEqual(list(meta),['0','1'])
        self.assertNotIn(str(self.tmp),json.dumps(meta))

    def test_review_details_are_versioned(self):
        for file in review.EVIDENCE:
            (self.tmp/file).write_bytes(b'original')
        v=review.evidence(self.tmp)
        (self.tmp/'细节下.jpg').write_bytes(b'new image')
        self.assertNotEqual(review.evidence(self.tmp),v)

    def test_scope_is_explicit(self):
        project=self.tmp/'example'
        project.mkdir()
        with patch.object(render_node.sys,'platform','darwin'),patch.object(Path,'home',return_value=self.tmp):
            folder=self.tmp/'Library/Application Support/origincode-video/render-nodes'
            folder.mkdir(parents=True)
            cfg=self.tmp/'config';cfg.touch()
            n=folder/(review.key(str(project.resolve()))+'.json')
            review.save(n,dict(project=str(project),host='node',gpu='5070',sshConfig=str(cfg)))
            self.assertIsNone(render_node.config(self.tmp/'other'))
            self.assertEqual(render_node.config(project/'outputs')['host'],'node')
            data=json.loads(n.read_bytes())
            data['host']='-bad'
            review.save(n,data)
            with self.assertRaisesRegex(ValueError,'别名'):
                render_node.config(project)
