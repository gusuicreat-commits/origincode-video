#!/usr/bin/env python3
"""Start a fresh shot design from a verified local take. No online requests."""
import sys
sys.dont_write_bytecode=True
import argparse, json, shutil, tempfile, subprocess
from pathlib import Path
import film, voice, credits

def prepare(story,target,revise=False,answer=None,keep_opening=False,opening_kind='canvas'):
    film.verify()
    story=story.resolve();base=story.parent
    target=target.resolve()
    film.ensure(not target.exists() and not target.is_relative_to(base),'目标须是尚不存在的独立目录。先用 retake.py 建新任务，再写署名，保留原任务。')
    m=json.loads(story.read_text(encoding='utf-8-sig'))
    film.check([m]);items=m['shots']
    film.ensure(revise or not answer or m['name']==answer[0], '改片名请用 --revise 建新任务')
    film.ensure(8<=len(items)<=12 and items[0].get('kind') in ('canvas','model','film'),'找不到完整的原分镜或开场')
    film.ensure(opening_kind in ('canvas','model'),'开场类型填 canvas 或 model')
    keep=revise or keep_opening
    if keep and items[0]['kind']=='film' and items[0].get('ai') is not False:
        film.opening.check(m,base)
    if not keep:
        m.pop('opening',None)
    voices=film.generate(items,base/'.live',record=False)
    cues=[{k:s[k] for k in ('kind','tap','count') if k in s} for s in items]
    # Carry through earlier cue timings even on a second retake.
    if (base/'复用.json').is_file():
        cues=json.loads(film.local(base,'复用.json').read_text(encoding='utf-8-sig'))['cues']
    lock=dict(name=m['name'],lines=[s['say'] for s in items],cues=cues,firstMode='scene')
    if keep_opening:
        lock.update(firstMode=film.opening.mode(m),firstShot=items[0],opening=m.get('opening'))
    result=[]
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        job=Path(tmp)/'new';job.mkdir()
        def copy(src, dest):
            dest.parent.mkdir(parents=True,exist_ok=True)
            film.ensure(not dest.exists() and dest.resolve().is_relative_to(job),'目标文件名冲突')
            shutil.copyfile(src,dest)
        if keep and items[0]['kind']=='film' and items[0].get('ai') is not False:
            for name in ('开场记录.json','开场六帧.jpg','开场提示词.txt','开场进度.json','开场生成记录.json'):
                if (base/name).is_file():copy(film.local(base,name),job/name)
        for v in set(voices):copy(v,job/'.live'/v.name)
        if (base/'.live'/voice.INDEX).is_file():
            copy(film.local(base,'.live/'+voice.INDEX),job/'.live'/voice.INDEX)
        # A finished mix is reusable only when every subtitle and every frame still matches.
        if not revise:
            lines=film.subtitle_lines(items)
            options=[p for p in base.iterdir() if p.is_dir() and not p.is_symlink() and
                     (p.name.startswith('预览') or p.name in ('声音','原混音')) and
                     (p/'试听.m4a').is_file() and (p/'时间轴.json').is_file()]
            for folder in sorted(options,key=lambda p:(p.name.startswith('预览'),(p/'时间轴.json').stat().st_mtime),reverse=True):
                try:
                    timeline=film.local(base,folder.name+'/时间轴.json')
                    old=json.loads(timeline.read_text(encoding='utf-8-sig'))
                    if old.get('meta',{}).get('name')!=m['name'] or [s['s'] for s in old['SUB']]!=lines:continue
                    mix=film.local(base,folder.name+'/试听.m4a')
                    if abs(float(film.probe(mix)['format']['duration'])-old['LEN'])>.04:continue
                except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError):
                    continue
                copy(mix,job/'原混音/试听.m4a')
                copy(timeline,job/'原混音/时间轴.json')
                print('已核对原混音字幕，来源',folder.name)
                break
        credits.transfer(base,job)
        # A new production must ask about credits again, including an explicit opt-out.
        for key in ('author','award','awardSource'):
            m.pop(key,None)
        if answer:
            m['name']=answer[0]
            credits.confirm(job,*answer)
        files={}
        for i,s in enumerate(items):
            o=dict(s) if revise else {k:s[k] for k in ('say','label','subtitleAt') if k in s}
            if i==0 and not keep:
                if opening_kind=='canvas':o.update(kind='canvas',file='scene.js')
                else:o.update(kind='model',objects=[],camera=[])
                result.append(o)
                continue
            if i==0 and keep_opening:
                o=dict(s)
            if s['kind']=='canvas':
                if revise or (not i and keep_opening):
                    src=film.local(base,s['file'])
                    key=film.drawing.validate(src)
                    if not i and keep_opening:lock['firstDrawing']=key
                    if src not in files:
                        rel=f'绘图/{i+1:02d}.js'
                        copy(src,job/rel);files[src]=rel
                    o['file']=files[src]
                else:o.update(kind='canvas',file=f'scene-{i+1:02d}.js')
            elif s['kind'] in ('screen','film'):
                o.update({k:s[k] for k in ('kind','ai','crop','clip','tap','note') if k in s})
                src=film.local(base,s['file'])
                if src not in files:
                    rel='开场.mp4' if i==0 and s.get('ai') else f'素材/{i+1:02d}-{src.name}'
                    copy(src,job/rel);files[src]=rel
                o['file']=files[src]
                if not revise and o['kind']=='screen':o['camera']=[]
            elif not revise and not (i==0 and keep_opening):o.update(kind='model',objects=[],camera=[])
            result.append(o)
        m['shots']=result
        if keep_opening:lock['firstShot']=result[0]
        credits.write(job/'film.json',m)
        if not revise:credits.write(job/'复用.json',lock)
        job.rename(target)
    print(f"已保留 {len(items)} 镜配音和项目素材。原任务未修改。新稿 {target/'film.json'}")
    if not answer:print('按已确认的署名、作品名和场次运行 credits.py。')
    if revise:print('改稿可调整台词与开场，按 plan 核对缺项。未复用旧混音和审片结论。')
    else:
        if keep:print('沿用原开场。')
        elif opening_kind=='canvas':print('第一镜默认 canvas，请在任务目录写 scene.js，按 references/canvas.md 定义 function draw(g,t,d)。可自行改用 model。')
        else:print('已选 model 开场，请为原旁白自行建模与设计运镜。')
        print('离线重拍。后续镜头的类型可按内容改选，造型、动画和运镜自主设计。保留台词顺序及真实演示。')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('old',type=Path,help='已完成的 film.json')
    ap.add_argument('new',type=Path,help='尚不存在的新任务目录')
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--revise',action='store_true',help='从原稿建可编辑副本，保留可复用的素材')
    group.add_argument('--keep-opening',action='store_true',help='明确要求原样保留原首镜时使用。默认重做场景动画')
    group.add_argument('--opening',choices=['canvas','model'],default='canvas',help='仅设置新重拍首镜的初始类型，仍可在分镜改选')
    credits.arguments(ap,required=False)
    a=ap.parse_args()
    try:prepare(a.old,a.new,a.revise,credits.answer(a),a.keep_opening,a.opening)
    except (ValueError,TypeError,KeyError,OSError) as e:sys.exit('请修正：'+str(e))
