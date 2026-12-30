"""Choose a risk moment without parsing prose. All rendered views come from the actual MP4."""
import math
from pathlib import Path
import tempfile
import framing
import visibility


def choose(shot,data,start):
    n=round(shot['d']*30)
    base=round(start*30)
    risks=[]
    def put(rank,j,what,loss=None,box=None,rect=None):
        j=max(0,min(n-1,j))
        row={'原因':what,'帧':base+j,'秒':round((base+j)/30,3)}
        if loss is not None:row['估计影响%']=loss
        if box is not None:
            row['原图区域']=box
            pts=framing.corners(shot,box,j/n)
            if pts:
                xs,ys=zip(*pts)
                rect=[round(min(xs)*1080),round(min(ys)*608),round(max(xs)*1080),round(max(ys)*608)]
        if rect is not None:row['投影边界']=rect
        risks.append((rank,row))
    def tick(j):return min(n-1,round(n*j/30))
    def during(f,j):
        a,b=f.get('during',[0,1])
        return a<=j/30<=b
    if shot['kind']=='screen' and shot.get('screenAspect') and shot.get('camera'):
        for i,f in enumerate(shot.get('focus',[])):
            vals=visibility.shot_bounds(shot,f)
            if not vals:continue
            peak=max(v for _,v in vals)
            worst=[k for k,v in vals if v==peak]
            k=worst[len(worst)//2]
            if peak:
                put((500 if len(vals)>=3 and min(v for _,v in vals)>=15 else 300)+peak,k,
                    f'重点 {i+1} 出画',peak,f['box'])
            elif len(vals)*30<3*n:
                put(100,k,f'重点 {i+1} 短时展示',0,f['box'])
            for j,d in enumerate(data or []):
                if not isinstance(d,dict) or not during(f,j):continue
                side,v=d['focus'][i]
                if v>=7 and side not in ('左','右','上','下','出画'):
                    put(300+v,tick(j),f'重点 {i+1} 受{side}影响',v,f['box'])
        for j,d in enumerate(data or []):
            if not isinstance(d,dict):continue
            for side,key,v,h in d.get('edges',[]):
                a,b,c,e=(int(x)/1000 for x in key.split(','))
                if 0<=a<c<=1 and 0<=b<e<=1:
                    put(130+v+min(35,h/3),tick(j),side+'侧疑似切字',v,[a,b,round(c-a,4),round(e-b,4)])
    if shot['kind']=='canvas':
        for j,row in enumerate(data or []):
            for key,reason in [('covered','包装可能遮字'),('clipped','文字可能出画'),('small','复核阅读尺寸')]:
                if row.get(key):put(70 if key=='small' else 150,tick(j),reason+' · '+row[key])
            for i,f in enumerate(shot.get('focus',[])):
                if during(f,j) and row['mask'][i]>=12:
                    loss=row['mask'][i]
                    x,y,w,h=f['box']
                    put(190+loss,tick(j),f'重点 {i+1} 与包装交叠',loss,rect=[round(x*1080),round(y*608),round((x+w)*1080),round((y+h)*608)])
    if shot['kind']=='model':
        ids={p['id']:str(i) for i,p in enumerate(shot['objects']) if 'id' in p}
        watch=shot.get('focus',[])
        for j,d in enumerate(data or []):
            rects=d.get('frames',{})
            for k,(loss,who) in d.get('loss',{}).items():
                if loss>=8 and who not in ('背向','出画','过小','转场','边缘'):
                    put(170+min(75,loss),tick(j),f'印字 {visibility.label(shot,k)} · {visibility.source(shot,who)}',loss,rect=rects.get('t'+k))
            for i,f in enumerate(watch):
                if not during(f,j):continue
                for name in [f['id']]+([f['result']] if f.get('result') else []):
                    k=ids[name]
                    v=d.get('motion',{}).get(k)
                    if not v:continue
                    if v[0]>=7 or (v[2]>=20 and v[3] not in ('边缘','转场')):
                        cut=v[0]>=v[2] or v[3] in ('边缘','转场')
                        pct=v[0] if cut else v[2]
                        mode='出画' if cut else '遮挡 · '+str(visibility.source(shot,v[3]))
                        put(300+pct,tick(j),name+' '+mode,pct,rect=rects.get(k))
                    elif v[4]>=1:
                        put(60+min(30,v[4]/5),tick(j),name+' 动作变化',rect=rects.get(k))
        for i,f in enumerate(watch):
            if not f.get('touch'):continue
            # Nearest projected gap, not the largest separation during approach.
            gaps=[(d['contacts'][str(i)],j) for j,d in enumerate(data or []) if during(f,j) and str(i) in d.get('contacts',{})]
            if gaps:
                gap,j=min(gaps)
                put(280 if gap>12 else 110,tick(j),f"{f['id']} 与 {f['result']} 最近投影间隔 {gap} px")
        for p in shot['objects']:
            for link in p.get('follow',[]):
                ref=shot['objects'][int(ids[link['path']])] if 'path' in link else {}
                a,b=link.get('during',ref.get('draw',[0,1]))
                put(105,round((a+b)*n/2),'联动时段 · '+link.get('path',link.get('target')))
    if not risks:put(0,round(n*.50),'常规中段')
    row=max(risks,key=lambda p:p[0])[1]
    second=.94 if row['帧']-base<.82*n else .5
    row['对照帧']=base+min(n-1,round(n*second))
    row['对照秒']=round(row['对照帧']/30,3)
    return row


def selections(plan,samples):
    return [choose(s,d,plan['HEAD']+s['a']) for s,d in zip(plan['shots'],samples)]


def boards(out,plan,ff,samples,stage):
    """No extra imaging dependency. One decode, two sheets, optional cropped reference."""
    picks=selections(plan,samples)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp=Path(folder)
        wanted=sorted({x[k] for x in picks for k in ('帧','对照帧')})
        select='+'.join(f'eq(n\\,{n})' for n in wanted)
        ff('-i',out/'待审样片.mp4','-an','-vf',f'select={select},crop=1080:608:0:650,setpts=N/(30*TB)',
           '-start_number','0',tmp/'f%03d.png')
        for i,(item,s) in enumerate(zip(picks,plan['shots'])):
            main,other=(tmp/f'f{wanted.index(item[k]):03d}.png' for k in ('帧','对照帧'))
            inputs=['-i',main,'-i',other]
            if '原图区域' in item:
                a,b,w,h=item['原图区域']
                src=stage/f'p{i}.png'
                if 'frames' in s:
                    j=min(s['frames'],item['帧']-round((plan['HEAD']+s['a'])*30)+1)
                    src=stage/'media'/str(i)/f'{j:04d}.jpg'
                inputs.extend(['-i',src])
                # Only the declared rectangle or detected glyph group, never a raw source file.
                crop=f"format=gbrp,crop=ceil(iw*{w}):ceil(ih*{h}):floor(iw*{a}):floor(ih*{b})"
                chain=(f'[2:v]{crop},scale=568:344:force_original_aspect_ratio=decrease:flags=lanczos,'
                       'pad=600:372:(ow-iw)/2:(oh-ih)/2:color=0x342b15,setsar=1,format=rgb24[ref];'
                       '[0:v]scale=660:372:flags=lanczos,setsar=1,format=rgb24[a];'
                       '[1:v]scale=660:372:flags=lanczos,setsar=1,format=rgb24[b];[ref][a][b]hstack=inputs=3')
            else:
                chain='[0:v][1:v]hstack,scale=1920:540:flags=lanczos'
            ff(*inputs,'-filter_complex',chain+',pad=iw:ih+6:0:0:color=0x192024,setsar=1',
               '-frames:v','1',tmp/f'row{i}.png')
        half=(len(picks)+1)//2
        for k,name in enumerate(('细节上.jpg','细节下.jpg')):
            rows=range(k*half,min(len(picks),(k+1)*half))
            inputs=[arg for i in rows for arg in ('-i',tmp/f'row{i}.png')]
            ff(*inputs,'-filter_complex',f'vstack=inputs={len(rows)}','-frames:v','1','-q:v','2',out/name)
    return picks
