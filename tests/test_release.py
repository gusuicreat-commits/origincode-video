"""Offline production checks. No recordings, accounts, GPU or network required."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import credits
import review
import film
import guide
import retake
import voice
from unittest.mock import patch


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.enterContextCompat(contextlib.redirect_stdout(io.StringIO()))

    def enterContextCompat(self, manager):
        manager.__enter__()
        self.addCleanup(manager.__exit__,None,None,None)

    def test_missing_answer_and_disagreement(self):
        with self.assertRaisesRegex(ValueError,'先问用户'):
            credits.load(self.base, {'name':'演示'})
        credits.confirm(self.base,'演示',['乙','甲'])
        for bad in [{'name':'另一作品'}, {'name':'演示','author':'甲　乙'}]:
            with self.assertRaises(ValueError):
                credits.load(self.base,bad)
        script={'name':'演示'}
        credits.load(self.base,script)
        self.assertEqual(script['author'],'乙　甲')

    def test_anonymous_and_award(self):
        credits.confirm(self.base,'演示',[])
        script={'name':'演示'}
        credits.load(self.base,script)
        self.assertNotIn('author',script)
        ev=credits.read(credits.DEFAULT)
        ev.update(category='获奖作品', year=2030)
        credits.write(self.base/'event.json',ev)
        with self.assertRaises(ValueError):
            credits.confirm(self.base,'演示',[])
        credits.confirm(self.base,'演示',[],'测试用依据')
        self.assertEqual(credits.load(self.base,{'name':'演示'})['category'],'获奖作品')

    def test_event_version_and_logo(self):
        ev=credits.read(credits.DEFAULT)
        ev.update(event='演示专场',logo='../outside.png')
        credits.write(self.base/'event.json',ev)
        with self.assertRaises(ValueError):
            credits.confirm(self.base,'演示',['团队'])
        ev['logo']=''
        credits.write(self.base/'event.json',ev)
        credits.confirm(self.base,'演示',['团队'])
        ev['year']+=1
        credits.write(self.base/'event.json',ev)
        with self.assertRaisesRegex(ValueError,'重新核对'):
            credits.load(self.base,{'name':'演示'})

    def test_artistic_flags_and_empty_stage(self):
        shot={'kind':'model','d':5,'objects':[{'shape':'box','text':'开'}]}
        frames=[{'visible':True,'buried':0,'ink':{'t0':8}} for _ in range(31)]
        notes, blockers=review.observations(shot,frames)
        self.assertFalse(blockers)
        self.assertTrue(any('8 px' in n for n in notes))
        for f in frames:
            f['visible']=False
        self.assertTrue(review.observations(shot,frames)[1])
        self.assertTrue(review.observations({'kind':'screen'},[0]*10+[85]*21)[0])

    def sample(self):
        for name in review.MEDIA:
            (self.base/name).write_bytes(name.encode('utf-8')+b'-offline-test')
        plan={'HEAD':7.2,'shots':[{'a':i*6,'d':6,'kind':'film'} for i in range(8)],'SUB':[],
              'meta':dict(name='演示',badge='展示作品',year=2026,organizer='',eventLogo='',simulated=False)}
        review.packet(self.base,plan,[None]*8,'test')
        packet=self.base/'审片'
        r=json.loads((packet/'空表.json').read_bytes())
        r.update(类型='独立人工',片头片尾='测试夹具的片头片尾',听审='通过',试听='离线测试的混音夹具',
                 连续播放='通过',播放观察='离线测试的转场与节奏夹具')
        for i,item in enumerate(r['逐镜']):
            item.update(秒=8+i*6,结论='通过',所见=f'离线检查第{i+1}镜的测试数据')
        return packet,r

    def test_revision_and_complete_coverage(self):
        packet,r=self.sample()
        with self.assertRaises(ValueError):
            review.judge(packet,'test')
        review.save(packet/review.REPLY,r)
        self.assertEqual(review.judge(packet,'test'),r)
        with self.assertRaisesRegex(ValueError,'重新预览'):
            review.judge(packet,'changed')
        r['逐镜'].pop()
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(ValueError,'漏镜'):
            review.judge(packet,'test')

    def test_return_to_editor_and_changed_media(self):
        packet,r=self.sample()
        for i in (1,6):
            r['逐镜'][i].update(结论='返工',修改='请将关键字段留在画面内')
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(ValueError,'(?s)镜头 2.*镜头 7'):
            review.judge(packet,'test')
        (packet/'试听.m4a').write_bytes(b'wrong audio')
        with self.assertRaisesRegex(ValueError,'不匹配'):
            review.judge(packet,'test')

    def test_adjust_subtitles_preserves_duration(self):
        shot={'say':['前一句。','后一句。'],'subtitleAt':[2.77]}
        with patch.object(film,'run',return_value=''):
            caps=film.captions('example.wav',shot,14.25,5.0)
            self.assertAlmostEqual(caps[1]['b'],17.02)
            self.assertEqual(caps[0]['e'],caps[1]['b'])
            self.assertAlmostEqual(caps[-1]['e'],19.4)
            shot['subtitleAt']=[4.9]
            with self.assertRaisesRegex(ValueError,'切换过晚'):
                film.captions('example.wav',shot,14.25,5.0)

    def test_changed_credits_require_confirmation(self):
        credits.confirm(self.base,'演示',['甲','乙'])
        data=credits.read(self.base/'credits.json')
        data['authors'].reverse()
        credits.write(self.base/'credits.json',data)
        with self.assertRaisesRegex(ValueError,'重新核对'):
            credits.load(self.base,{'name':'演示'})

    def test_self_review_wrong_time_and_repeated_number(self):
        packet,r=self.sample()
        for edit in ({'类型':'自检'},{'秒':70},{'镜号':1}):
            copy=json.loads(json.dumps(r))
            (copy if '类型' in edit else copy['逐镜'][1]).update(edit)
            review.save(packet/review.REPLY,copy)
            with self.assertRaises(ValueError):
                review.judge(packet,'test')

    def test_pending_is_not_a_rework_or_approval(self):
        packet,r=self.sample()
        r.update(试听='本地无法听到声音，尚未核实任何台词')
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(ValueError,'不符'):
            review.judge(packet,'test')
        r.update(听审='待核验',连续播放='待核验',播放观察='只能核对样图和抽帧内容')
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(review.Pending,'(?s)听审.*连续播放'):
            review.release(packet,self.base,self.base,'test',self.base/'试听.m4a')
        self.assertFalse((self.base/'成片.mp4').exists())
        r['逐镜'][6].update(结论='返工',修改='请让关键信息在画幅内保持可读')
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(review.Rework,'(?s)镜头 7.*待核验'):
            review.judge(packet,'test')

    def test_missing_video_and_partial_review(self):
        packet,r=self.sample()
        r['逐镜'][3]['结论']='待核验'
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(review.Pending,'镜头 4'):
            review.judge(packet,'test')
        r['逐镜'][3]['结论']='通过'
        r['播放观察']='仅凭抽帧判断转场完整'
        review.save(packet/review.REPLY,r)
        with self.assertRaisesRegex(ValueError,'不符'):
            review.judge(packet,'test')
        (packet/'待审样片.mp4').unlink()
        with self.assertRaisesRegex(ValueError,'缺少审片材料'):
            review.judge(packet,'test')

    def test_promotion_matches_audited_video(self):
        packet,r=self.sample()
        r['试听']='旁白说出示例，背景没有听到爆音'
        review.save(packet/review.REPLY,r)
        out,tmp=self.base/'out', self.base/'tmp'
        out.mkdir()
        tmp.mkdir()
        review.release(packet,out,tmp,'test',self.base/'试听.m4a')
        self.assertEqual(review.digest(out/'成片.mp4'),review.digest(packet/'待审样片.mp4'))
        (packet/'待审样片.mp4').write_bytes(b'other')
        with self.assertRaisesRegex(ValueError,'不匹配'):
            review.judge(packet,'test')

    def test_placeholder_is_an_explicit_decision(self):
        for name in ('未知','未 知','未\u200b知','未知\ufeff','未知\u2060'):
            with self.assertRaises(ValueError):
                credits.confirm(self.base,'演示',[name])
        with self.assertRaisesRegex(ValueError,'不可见'):
            credits.confirm(self.base,'演示',['未知\u200b'],literal=True)
        with self.assertRaises(ValueError):
            credits.confirm(self.base,'演示',[],literal=True)
        credits.confirm(self.base,'演示',['未知'],literal=True)
        m={'name':'演示'}
        credits.load(self.base,m)
        self.assertEqual(m['author'],'未知')
        data=credits.read(self.base/'credits.json')
        self.assertTrue(data.pop('literalAuthor'))
        credits.write(self.base/'credits.json',data)
        with self.assertRaises(ValueError):
            credits.load(self.base,{'name':'演示'})

    def test_retake_or_revision_and_draft_discovery(self):
        src=self.base/'old'
        src.mkdir()
        (src/'.live').mkdir()
        (src/'开场.mp4').write_bytes(b'example')
        (src/'开场记录.json').write_text('{}')
        items=[dict(kind='film',file='开场.mp4',say=['首镜'])]+[dict(kind='model',camera=[[1]],objects=[{}],say=['旧稿']) for _ in range(7)]
        m=dict(name='演示',opening='旧开场',shots=items,author='旧署名',award='展示作品',awardSource='')
        f=src/'film.json'
        credits.write(f,m)
        preview=src/'预览2'
        preview.mkdir()
        credits.write(preview/'时间轴.json',dict(LEN=75,shots=items,meta={'name':'演示'}))
        (preview/'待审样片.mp4').write_bytes(b'draft')
        with contextlib.redirect_stdout(io.StringIO()) as messages:
            guide.jobs(self.base)
        self.assertIn('待审，仅供复用素材',messages.getvalue())
        dst=self.base/'new'
        with patch.object(film.opening,'check'),patch.object(film,'generate',return_value=[]):
            with self.assertRaisesRegex(ValueError,'照原字'):
                retake.prepare(f,dst,answer=('演示',['未知'],'',False))
            self.assertFalse(dst.exists())
            for is_edit in (False,True):
                target=self.base/str(is_edit)
                retake.prepare(f,target,is_edit,answer=('演示',['未知'],'',True))
                fresh=credits.read(target/'film.json')
                self.assertNotIn('award',fresh)
                self.assertNotIn('author',fresh)
                self.assertEqual((target/'复用.json').exists(),not is_edit)
                self.assertEqual(bool(fresh['shots'][1]['objects']),is_edit)
                credits.load(target,fresh)
                self.assertEqual(fresh['author'],'未知')
        self.assertEqual(credits.read(f),m)

    def test_record_limit_is_zero_by_default(self):
        shots=[dict(say=['示例'])]*8
        with patch.object(voice.sp,'run') as node:
            node.return_value.returncode=1
            for limit in (0,1):
                with self.assertRaises(ValueError):
                    voice.generate(shots,self.base,record=True,**({'limit':limit} if limit else {}))
                self.assertEqual(node.call_args.args[0][-1],str(limit))
            with self.assertRaises(ValueError):
                voice.generate(shots,self.base,limit=1)


if __name__=='__main__':
    unittest.main()
