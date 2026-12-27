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
        for name in review.EVIDENCE[:3]:
            (self.base/name).write_bytes(b'offline-test')
        plan={'HEAD':7.2,'shots':[{'a':i*6,'d':6,'kind':'film'} for i in range(8)],'SUB':[],
              'meta':dict(name='演示',badge='展示作品',year=2026,organizer='',eventLogo='',simulated=False)}
        review.packet(self.base,plan,[None]*8,'test')
        packet=self.base/'审片'
        r=json.loads((packet/'空表.json').read_bytes())
        r.update(类型='独立人工',片头片尾='测试夹具的片头片尾',试听='离线测试的混音夹具')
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


if __name__=='__main__':
    unittest.main()
