"""Checks for projected evidence. A heuristic cannot infer a director's intent."""
from collections import Counter, defaultdict
from itertools import groupby
import design


def validate(shot):
    if 'focus' not in shot:
        return
    model = shot['kind'] == 'model'
    ids = {p['id'] for p in shot.get('objects', []) if 'id' in p}
    items = shot['focus']
    design.need(isinstance(items, list) and 1 <= len(items) <= 6, 'focus 写 1 到 6 项，未指定重点时可省略')
    for n, f in enumerate(items, 1):
        name = f'focus 第 {n} 项'
        fields = {'id', 'result', 'touch'} if model else {'box'}
        design.need(isinstance(f, dict) and not set(f)-fields-{'during'}, name+' 可用字段 '+', '.join(sorted(fields|{'during'})))
        window = f.get('during', [0, 1])
        design.need(design.vector(window, 2, 0, 1) and window[0] < window[1], name+' 的 during 填 [开始比例,结束比例]，限 0 到 1')
        if model:
            for key in ('id','result'):
                if key=='id' or key in f:
                    design.need(isinstance(f.get(key),str) and f[key] in ids, name+' 的 '+key+' 要引用本镜已有的构件或分组 id')
            design.need(f.get('result')!=f['id'], name+' 主体和结果不能引用同一个 id')
            design.need(type(f.get('touch',False)) is bool and (not f.get('touch') or 'result' in f),
                        name+' 仅物理接触时写 touch 为 true 并指定 result')
        else:
            box = f.get('box')
            design.need(design.vector(box, 4, 0, 1) and min(box[2:])>0 and max(box[0]+box[2],box[1]+box[3])<=1.000001,
                        name+' 的 box 写裁剪后画面内关键内容的 [左,上,宽,高]，均为比例')


def runs(indices):
    return [[i for _, i in g] for _,g in groupby(enumerate(indices), lambda p:p[1]-p[0])]


def longest(indices):
    return max(runs(indices),key=len,default=[])


def label(shot,i):
    p = shot['objects'][int(i)]
    return str(p.get('id') or p.get('text') or f'构件{int(i)+1}')


def source(shot,x):
    return label(shot,x) if isinstance(x,int) else x


def clipped_percent(corners):
    """Area outside the stage, clipping the projected quadrilateral on all four sides."""
    def area(poly):
        return abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1])))*.5
    full=area(corners)
    if full<1e-12:
        return 100
    poly=corners
    for axis,limit,direction in ((0,0,1),(0,1,-1),(1,0,1),(1,1,-1)):
        inside=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            left=direction*(a[axis]-limit)
            right=direction*(b[axis]-limit)
            if (left<0)!=(right<0):
                t=left/(left-right)
                inside.append(tuple(x+(y-x)*t for x,y in zip(a,b)))
            if right>=0:
                inside.append(b)
        poly=inside
        if not poly:
            return 100
    return max(0,min(100,round(100*(1-area(poly)/full))))


def screen_corners(shot, box, t):
    """Mirror screenFrame's target, yaw, pitch and perspective."""
    import math
    x,y,w,h=box
    u,v,width,yaw,pitch=design.sample(shot['camera'],t,shot.get('curve','smooth'))
    cy,sy=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    cp,sp=math.cos(math.radians(pitch)),math.sin(math.radians(pitch))
    aspect_view=1350/760
    pts=[]
    for xx,yy in ((x,y),(x+w,y),(x+w,y+h),(x,y+h)):
        dx,dy=xx-u,(v-yy)/shot['screenAspect']
        den=width-2*aspect_view*math.tan(math.radians(16.5))*(dx*sy*cp+dy*sp)
        if den<=0:
            return []
        pts.append((.5+dx*cy/den,.5-(dy*cp-dx*sy*sp)*aspect_view/den))
    return pts


def shot_bounds(shot, focus):
    """Inspect authored screen regions at each output frame, including short holds."""
    import math
    if not shot.get('screenAspect') or not shot.get('camera'):
        return []
    a,b=focus.get('during',[0,1])
    n=round(shot['d']*30)
    ticks=range(max(0,math.ceil(n*a-1e-7)),min(n,math.floor(n*b+1e-7)+1))
    return [(j,clipped_percent(screen_corners(shot,focus['box'],j/n))) for j in ticks]


def inspect(shot, data, start=0):
    """31 matched poses, with 6 content samples for moving source footage."""
    notes, blockers = [], []
    if not data or not isinstance(data[0],dict) or not ('motion' in data[0] or 'edges' in data[0]):
        return notes,blockers
    def when(indices):
        def sec(k):
            return f"{start+shot['d']*k/30:.2f}"
        return sec(indices[0])+('–'+sec(indices[-1]) if len(indices)>1 else '')+' 秒'
    def indices_for(f):
        a,b=f.get('during',[0,1])
        return [j for j in range(31) if a<=j/30<=b]
    if shot['kind']=='screen':
        risks=defaultdict(list)
        for j,d in enumerate(data):
            for side,key,loss,h in d['edges']:
                risks[side,key].append((j,loss,h))
        ranked=[]
        for (side,key),points in risks.items():
            span=longest(sorted({j for j,_,_ in points}))
            samples=[(pct,h) for j,pct,h in points if j in span]
            # Only warn on sustained cuts, or on a large cut in a sampled video frame.
            if not samples or (len(span)<3 and not ('frames' in shot and max(h for _,h in samples)>=32)):
                continue
            pct,height=max(samples)
            weight=height*min(8,len(span)+1)*(1.4 if side in ('左','右') else 1)
            l,t,r,b=(int(v)/10 for v in key.split(','))
            ranked.append((weight,side,f'画面裁切 · {when(span)}，{side}边可能切掉约 {pct}% 的一组字符，裁后素材横 {l:g}–{r:g}%、纵 {t:g}–{b:g}%。核对数值和单位是否完整'))
        seen=Counter()
        for _,side,msg in sorted(ranked,reverse=True):
            if seen[side]<3 and len(notes)<4:
                notes.append(msg)
                seen[side]+=1
        for n,f in enumerate(shot.get('focus',[])):
            js=indices_for(f)
            trajectory=shot_bounds(shot,f)
            if trajectory:
                first,final=trajectory[0][0],trajectory[-1][0]
                period=f'{start+first/30:.2f}–{start+final/30:.2f} 秒'
                floor=min(loss for _,loss in trajectory)
                if len(trajectory)>=3 and floor>=15:
                    blockers.append(f'画面裁切 · 重点区域 {n+1} · {period}，连续 {len(trajectory)} 帧都至少有 {floor}% 面积在画外。按完整内容重新核对构图和阅读时段')
                    continue
                if len(js)<3:
                    notes.append(f'重点区域 {n+1} · {period}，仅 {len(trajectory)} 帧。已逐帧检查边界，需核对阅读时间和叠字遮挡')
            if not js:
                if not trajectory:
                    notes.append(f'重点区域 {n+1} 时段过短，采样未覆盖，需原速复核')
                continue
            rows=[(j,*data[j]['focus'][n]) for j in js]
            bad=longest([j for j,side,pct in rows if pct>=7])
            if not bad:
                continue
            by=Counter(side for j,side,pct in rows if j in bad).most_common(1)[0][0]
            # Full-rate geometry supersedes sparse edge estimates. Keep the
            # sample-based hard stop for titles or other overlay masks.
            edges={'左','右','上','下','出画'}
            masked=all(side not in edges for _,side,_ in rows)
            severe=len(js)>=3 and min(pct for _,_,pct in rows)>=15 and (not trajectory or masked)
            if severe or len(bad)>=2 or len(js)<3:
                (blockers if severe else notes).append(
                    f'重点区域 {n+1} · {when(bad)}，存在裁切或遮挡（{by}）。核对素材、取景和实际阅读时段，确保信息完整')
        return notes,blockers

    # Never infer motion from camera travel. Track world-space pose changes projected
    # through the same current view and pair changes with actual screen visibility.
    parts=shot['objects']
    ids={p['id']:str(i) for i,p in enumerate(parts) if 'id' in p}
    risks=[]
    for i,p in enumerate(parts):
        if not p.get('text'):
            continue
        groups=defaultdict(list)
        for j,d in enumerate(data):
            pct,by=d['loss'].get(str(i),(0,''))
            if pct>=8 and by not in ('出画','背向','转场','边缘','过小'):
                if by in ('左','右','上','下') and pct>90:
                    continue
                groups[by].append((j,pct))
        for by,pairs in groups.items():
            span=longest([j for j,_ in pairs])
            if len(span)<3:
                continue
            peak=max(v for j,v in pairs if j in span)
            who=source(shot,by)
            mode=f'画面裁切 · {who}边' if by in ('左','右','上','下') else f'物体遮挡 · {who}'
            risks.append((len(span)*peak, f"{mode} · {when(span)}，构件 {i+1}「{p['text']}」局部受影响，最高约 {peak}%，核对有效阅读时间"))
    notes.extend(s for _,s in sorted(risks,reverse=True)[:4])
    # Optional artist-selected subjects. Hide/reveal and purposeful motion outside
    # a declared interval are free. Missing samples do not create a false pass.
    watches=shot.get('focus',[])
    def clear(v):
        return bool(v and v[0]<80 and v[2]<75 and v[5]>=8)
    for n,f in enumerate(watches):
        js=indices_for(f)
        if not js:
            notes.append(f'动作 {n+1} 时段过短，采样未覆盖，需原速复核')
            continue
        if len(js)<3:
            notes.append(f'动作 {n+1} · {when(js)}，有效取样不足三处，需核对完整动作与结果')
        actor=ids[f['id']]
        result=ids.get(f.get('result'))
        spans={}
        for k in (actor,result):
            if k is None:
                continue
            vals=[(j,data[j]['motion'].get(k)) for j in js]
            spans[k]=[j for j,v in vals if clear(v)]
            cut=longest([j for j,v in vals if v and v[0]>=18])
            cover=longest([j for j,v in vals if v and v[2]>=32 and v[3] not in ('边缘','转场')])
            name=label(shot,k)
            if not spans[k]:
                severe=len(js)>=3 and all(v is None or v[0]==100 or v[2]==100 for _,v in vals)
                (blockers if severe else notes).append(f'动作表达 · {when(js)}，重点 {name} 未获得可辨样本，核对显隐、尺寸、遮挡和相机')
            elif len(cover)>=3:
                obstacle=Counter(data[j]['motion'][k][3] for j in cover).most_common(1)[0][0]
                notes.append(f'物体遮挡 · {when(cover)}，{name} 被 {source(shot,obstacle)} 遮住一部分，确认关键变化仍可见')
            elif len(cut)>=3:
                notes.append(f'画面裁切 · {when(cut)}，{name} 部分离开画幅，核对是否遗漏关键信息')
        if not result:
            continue
        moves=[j for j in js if data[j]['motion'].get(actor,[0]*6)[4]>=1]
        shown=[j for j in moves if j in spans[actor]]
        after=[j for j in spans[result] if not shown or j>=shown[0]]
        pair=f"{f['id']} → {f['result']}"
        if not shown:
            notes.append(f'动作表达 · {when(js)}，{pair} 未采到清晰的主体位移或形变。若由显隐或摄影揭示变化，复核前后状态')
        elif len(longest(after))*shot['d']/31<.38:
            notes.append(f'动作表达 · {when(js)}，{pair} 先后关系或结果停留不清，请对照动作后的画面')
        if f.get('touch'):
            gaps=[data[j]['contacts'][str(n)] for j in js if j in spans[actor] and j in spans[result] and str(n) in data[j]['contacts']]
            if not gaps or min(gaps)>12:
                msg=f'最近投影仍相隔 {min(gaps)} px' if gaps else '未同时清晰出现'
                notes.append(f'动作表达 · {when(js)}，{pair} {msg}，请核对接触点与结果是否对应')
    active=defaultdict(list)
    for j,d in enumerate(data):
        for k,v in d['motion'].items():
            if v[4]>=1:
                active[k].append((j,clear(v)))
    if active:
        missing=[k for k,points in active.items() if len(points)>=3 and not any(ok for _,ok in points)]
        if missing:
            notes.append('动作表达 · '+ '、'.join(label(shot,k) for k in missing[:3])+' 变化时未见清晰样本，请核对动作是否在画外、过小或被挡')
    elif not watches and any(d['motion'] for d in data):
        notes.append('动作表达 · 未检测到可辨的构件运动，确认显隐或运镜本身能让人看到前后变化')
    return notes,blockers
