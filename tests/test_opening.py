"""Offline checks for first-shot sources and cross-version retakes."""
from pathlib import Path
from unittest.mock import patch
import contextlib, io, sys, tempfile, unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import film, credits, guide, opening, retake


class OpeningTest(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root=Path(root.name).resolve()
        self.base=self.root/'take'
        self.buf=io.StringIO()
        capture=contextlib.redirect_stdout(self.buf)
        capture.__enter__()
        self.addCleanup(capture.__exit__,None,None,None)
        credits.confirm(self.base,'演示',[])
        shots=[]
        for n in range(8):
            pos=[n+1,3,6,0,1,0,40]
            shots.append(dict(kind='model',say=['打开文件以后还要逐一核实','确认每个条目的位置'],
                              objects=[dict(shape='box',size=[1,1,1],at=[0,1,n])],
                              camera=[[0,*pos],[1,*pos]]))
        shots[3]=dict(kind='screen',say=shots[3]['say'],file='screen.png',
                      camera=[[0,.5,.5,1,0,0],[1,.5,.5,1,0,0]])
        (self.base/'screen.png').write_bytes(b'screen')
        self.data=dict(name='演示',summary='整理资料',hook='要检查几遍',features=['打开','核实','定位'],
                       echo=['反复核实','一次定位'],simulated=True,shots=shots)
        stub=patch.object(film,'probe',return_value=dict(format=dict(duration=12),
                       streams=[dict(codec_type='video',width=1920,height=1080)]))
        stub.start()
        self.addCleanup(stub.stop)

    def test_scene_checks_geometry_and_never_needs_footage(self):
        with patch.object(opening,'check',side_effect=AssertionError),patch.object(opening,'prompt',side_effect=AssertionError):
            film.validate(self.data,self.base,'plan')
            opening.brief(self.data,self.base)
            film.validate(self.data,self.base,'preview')
            self.assertFalse(list(self.base.glob('开场*')))
            self.data['shots'][0]['objects']=[]
            with self.assertRaisesRegex(ValueError,'镜头 1.*objects'):
                film.validate(self.data,self.base,'plan')

    def test_live_trims_and_never_relabels_a_bound_generation(self):
        shot=self.data['shots'][0]
        shot.clear()
        shot.update(kind='film',file='take.mov',ai=False,say=['打开文件以后还要逐一核实','确认每个条目的位置'])
        (self.base/'take.mov').write_bytes(b'footage')
        with patch.object(opening,'check',side_effect=AssertionError):
            film.validate(self.data,self.base,'preview')
            self.assertEqual(shot['clip'],[0,7.45])
            shot['clip']=[2,8]
            film.validate(self.data,self.base,'plan')
            self.assertEqual(shot['clip'],[2,8])
            credits.write(self.base/'开场记录.json',dict(sha256=opening.digest(b'footage')))
            with self.assertRaisesRegex(ValueError,'不可标为实拍'):
                film.validate(self.data,self.base,'plan')

    def test_old_film_still_needs_receipt_and_new_retake_drops_it(self):
        shot=self.data['shots'][0]
        self.data['shots'][0]=dict(kind='film',file='开场.mp4',ai=True,say=shot['say'])
        self.data['opening']='工作人员在工作室里整理材料，反复翻找遗漏的一页。'
        film.validate(self.data,self.base,'plan')
        with self.assertRaisesRegex(ValueError,'缺少开场'):
            film.validate(self.data,self.base,'check')
        old=self.base/'film.json'
        credits.write(old,self.data)
        with patch.object(film,'generate',return_value=[]):
            target=self.root/'new'
            retake.prepare(old,target,answer=('演示',[],'',False))
            fresh=credits.read(target/'film.json')
            self.assertNotIn('opening',fresh)
            self.assertFalse(list(target.glob('开场*')))
            self.assertEqual(fresh['shots'][0],dict(kind='canvas',say=shot['say'],file='scene.js'))
            fresh['shots'][0]=shot
            for x,y in zip(fresh['shots'],self.data['shots']):
                if x.get('camera')==[]:x.update({k:y[k] for k in ('objects','camera') if k in y})
            film.validate(fresh,target,'check')
            fresh['shots'][0]['say']=['换了台词']
            with self.assertRaisesRegex(ValueError,'离线重拍'):
                film.validate(fresh,target,'plan')

    def test_discovery_and_explicit_keep_of_a_scene(self):
        old=self.base/'film.json'
        credits.write(old,self.data)
        (self.base/'.live').mkdir()
        d=self.base/'预览'
        d.mkdir()
        credits.write(d/'时间轴.json',dict(LEN=75,meta={'name':'演示'},shots=self.data['shots']))
        (d/'待审样片.mp4').write_bytes(b'preview')
        guide.jobs(self.root)
        self.assertIn('待审，仅供复用素材',self.buf.getvalue())
        with patch.object(film,'generate',return_value=[]):
            target=self.root/'keep'
            retake.prepare(old,target,keep_opening=True)
            self.assertEqual(credits.read(target/'film.json')['shots'][0],self.data['shots'][0])

    def pencil(self,index=0):
        old=self.data['shots'][index]
        name='draw'+str(index)+'.js'
        self.data['shots'][index]=dict(say=old['say'],kind='canvas',file=name,
              focus=[{'box':[.2,.4,.1,.2],'during':[.1,.98]}])
        path=self.base/name
        path.write_text('function draw(g,t,d){g.fillRect(t,'+str(index)+',100,100)}')
        return path

    def test_drawn_scene_no_model_quota_and_source_guards(self):
        for i in (0,1,2,4,5,6,7): last=self.pencil(i)
        film.validate(self.data,self.base,'plan')
        self.assertEqual(opening.mode(self.data),'scene')
        last.write_text('function draw( {')
        with self.assertRaisesRegex(ValueError,'镜头 8.*脚本语法'):film.validate(self.data,self.base,'plan')
        last.write_bytes((self.base/'draw0.js').read_bytes())
        with self.assertRaisesRegex(ValueError,'镜头 8.*源码相同'):film.validate(self.data,self.base,'plan')
        self.data['shots'][7]['file']='../outside.js'
        (self.root/'outside.js').write_text('function draw(){}')
        with self.assertRaisesRegex(ValueError,'镜头 8.*目录'):film.validate(self.data,self.base,'plan')

    def test_retake_keeps_drawing_only_when_requested(self):
        ink=self.pencil()
        old=self.base/'film.json'
        credits.write(old,self.data)
        (self.base/'.live').mkdir()
        with patch.object(film,'generate',return_value=[]):
            keep=self.root/'keep'
            retake.prepare(old,keep,keep_opening=True,answer=('演示',[],'',False))
            m=credits.read(keep/'film.json')
            copy=keep/m['shots'][0]['file']
            self.assertEqual(copy.read_bytes(),ink.read_bytes())
            for a,b in zip(m['shots'][1:],self.data['shots'][1:]):
                for k in ['objects','camera']:
                    if k in b:a[k]=b[k]
            film.validate(m,keep,'plan')
            copy.write_text('function draw(g,t,d){g.fillRect(0,t,10,10)}')
            with self.assertRaisesRegex(ValueError,'还原首镜'):film.validate(m,keep,'plan')
            auto=self.root/'new'
            retake.prepare(old,auto)
            self.assertEqual(credits.read(auto/'film.json')['shots'][0]['file'],'scene.js')
            self.assertFalse((auto/'scene.js').exists())
            other=self.root/'model'
            retake.prepare(old,other,opening_kind='model')
            self.assertEqual(credits.read(other/'film.json')['shots'][0]['kind'],'model')
