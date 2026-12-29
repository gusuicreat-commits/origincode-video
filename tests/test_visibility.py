"""Regression tests for visibility, intentional reveals and independent review."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import visibility
import review


def projected():
    return dict(visible=True,buried=0,ink={'t0':32},loss={},motion={},contacts={})


def card():
    return dict(kind='model',d=6,objects=[dict(id='name',shape='box',text='结果'),dict(id='tool',shape='sphere',at=[[0,0,1,0],[1,1,1,0]])])


class Visibility(unittest.TestCase):
    def test_focus_has_to_reference_the_projected_scene(self):
        m=card()
        visibility.validate(m)
        for entry in ({'id':'unknown'},{'id':'name','result':'name'},{'id':'tool','touch':True},
                      {'id':'name','during':[.6,.5]},{'box':[.1,.1,.3,.2]}):
            with self.assertRaises(ValueError):
                visibility.validate(dict(m,focus=[entry]))
        with self.assertRaises(ValueError):
            visibility.validate(dict(kind='screen',focus=[{'box':[.7,.2,.35,.4]}]))
        visibility.validate(dict(kind='screen',focus=[{'box':[.7,.2,.3,.4]}]))

    def test_partial_text_occlusion_not_hidden_by_readable_peak(self):
        rows=[projected() for _ in range(31)]
        for row in rows[6:14]:
            row['loss']['0']=[18,1]
        n,b=review.observations(card(),rows,start=7)
        self.assertFalse(b)
        self.assertTrue(any('物体遮挡' in s and 'tool' in s and '结果' in s and '8.20' in s for s in n))
        for row in rows[7:14]:
            row['loss'].clear()
        self.assertFalse(review.observations(card(),rows)[0])

    def test_motion_and_contact_must_share_time(self):
        m=dict(card(),focus=[dict(id='tool',result='name',touch=True,during=[.2,.9])])
        visibility.validate(m)
        rows=[projected() for _ in range(31)]
        for j,d in enumerate(rows):
            d['motion']={'0':[0,'',0,'',0,160],'1':[0,'',0,'',5 if j>10 else 0,40]}
            d['contacts']={'0':40}
        n,b=visibility.inspect(m,rows)
        self.assertTrue(any('相隔 40' in s for s in n))
        self.assertFalse(b)
        rows[14]['contacts']['0']=0
        self.assertEqual(visibility.inspect(m,rows),([],[]))
        for d in rows:
            d['motion']['1'][4]=0
        n,b=visibility.inspect(m,rows)
        self.assertTrue(any('未采到' in s for s in n))
        self.assertFalse(b)

    def test_offscreen_effect_is_not_proof_of_an_action(self):
        m=dict(card(),focus=[dict(id='tool',result='name',during=[.2,.7])])
        rows=[projected() for _ in range(31)]
        for j,d in enumerate(rows):
            d['motion']={'0':[100,'出画',100,'边缘',0,14] if j<=21 else [0,'',0,'',0,160],
                         '1':[0,'',0,'',8,40]}
        n,b=review.observations(m,rows)
        self.assertTrue(any('重点 name' in s for s in b))
        m['focus'][0]['during']=[.8,1]
        self.assertEqual(visibility.inspect(m,rows),([],[]))

    def test_hold_versus_deliberate_flyby(self):
        m={'kind':'screen','d':6,'focus':[{'box':[.52,.2,.2,.1],'during':[.4,.6]}]}
        rows=[dict(gap=0,edges=[],focus=[['',0]]) for _ in range(31)]
        for j in range(12,19):
            rows[j].update(edges=[['右','515,255,695,315',31,40]],focus=[['右',31]])
        n,b=review.observations(m,rows)
        self.assertTrue(any('右边' in s for s in n))
        self.assertTrue(any('重点区域' in s for s in b))
        rows[13:19]=rows[:6]
        self.assertEqual(review.observations(m,rows),([],[]))

    def test_short_window_and_opposite_edges(self):
        # One of the 31 standard probes falls inside this 9-frame reveal.
        shot={'kind':'screen','d':175/30,'screenAspect':630/510,
              'focus':[{'box':[.04,.02,.92,.96],'during':[.94,.99]}],
              'camera':[[0,.5,.5,1.02,0,0],[1,.5,.5,1.02,0,0]]}
        samples=[dict(gap=0,edges=[],focus=[['上',13]]) for _ in range(31)]
        n,b=review.observations(shot,samples)
        self.assertTrue(any('9 帧' in x and '26%' in x for x in b))
        shot['focus'][0]['box']=[.3,.25,.4,.5]
        n,b=review.observations(shot,[dict(gap=0,edges=[],focus=[['',0]]) for _ in range(31)])
        self.assertFalse(b)
        self.assertTrue(any('仅 9 帧' in x for x in n))
        shot['focus'][0]['during']=[.002,.003]
        n,b=review.observations(shot,samples)
        self.assertFalse(b)
        self.assertTrue(any('未覆盖' in x for x in n))

    def test_moving_camera_keeps_deliberate_reveal(self):
        shot={'d':5,'screenAspect':16/9,'camera':[[0,.1,.3,.2,12,-3],[1,.5,.5,1.1,-10,5]],
              'kind':'screen','focus':[{'box':[.45,.42,.1,.2]}]}
        losses=visibility.shot_bounds(shot,shot['focus'][0])
        self.assertEqual(len(losses),150)
        self.assertEqual(losses[0][1],100)
        self.assertEqual(losses[-1][1],0)
        n,b=review.observations(shot,[dict(gap=0,edges=[],focus=[['',0]]) for _ in range(31)])
        self.assertFalse(b)

    def test_oblique_area_and_separate_overlay_gate(self):
        # A diamond has only two small triangles outside the view. An axis-aligned
        # bounding rectangle would overestimate the loss and ban this framing.
        corners=[(-.1,.5),(.5,0),(1.1,.5),(.5,1)]
        self.assertEqual(visibility.clipped_percent(corners),3)
        self.assertEqual(visibility.clipped_percent([(2,1),(3,1),(3,2),(2,2)]),100)
        shot={'d':4,'screenAspect':16/9,'camera':[[0,.5,.5,1.05,15,0],[1,.5,.5,1.05,-15,0]],
              'kind':'screen','focus':[{'box':[.44,.35,.2,.2]}]}
        rows=[dict(gap=0,edges=[],focus=[['左',20]]) for _ in range(31)]
        self.assertFalse(review.observations(shot,rows)[1])
        for r in rows:
            r['focus']=[['标题',20]]
        self.assertTrue(review.observations(shot,rows)[1])

    def test_same_edge_multiple_readings(self):
        rows=[dict(gap=0,edges=[],focus=[]) for _ in range(31)]
        for j in range(9,18):
            rows[j]['edges']=[['右','575,190,710,240',30,44],['右','575,280,705,340',32,45]]
        n,b=review.observations({'kind':'screen','d':6},rows)
        self.assertTrue(any('19–24%' in s for s in n) and any('28–34%' in s for s in n))
        self.assertFalse(b)

    def test_candidate_detection_uses_actual_pixels(self):
        js="""
          import {readFileSync} from 'node:fs';
          const m=await import('data:text/javascript;base64,'+readFileSync('assets/visibility.js').toString('base64'));
          const w=200,h=88,p=new Uint8Array(w*h*4);
          for(const x of [98,110,122,134])for(let u=0;u<8;u++)for(let y=32;y<=49;y++)
            if(u<2||u>5||y<34||y>47)p[(w*y+x+u)*4]=240;
          const r=m.regions(p,w,h);
          const hints=m.edgeHints(r,([a,b,c,d])=>[a*1600,b*608,c*1600,d*608],[]);
          console.log(JSON.stringify([r.length,hints,m.cut([800,100,900,200],[[860,100,950,220,'大字']])]));
        """
        count,hints,overlay=json.loads(subprocess.check_output(
            ['node','--input-type=module','-e',js],cwd=ROOT))
        self.assertEqual(count,1)
        self.assertEqual(hints[0][0],'右')
        self.assertEqual(overlay,['大字',40])


if __name__=='__main__':
    unittest.main()
