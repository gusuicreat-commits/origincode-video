"""Data-only 3D shots. Validate before recording, not in the middle of a render."""
import json, math

def need(ok, message):
    if not ok: raise ValueError(message)

def num(a, low=-80, high=80):
    return type(a) in (int, float) and math.isfinite(a) and low<=a<=high

def vector(a, n, low=-80, high=80):
    return isinstance(a,list) and len(a)==n and all(num(x,low,high) for x in a)

def track(a,n,name,lo,hi,full=False):
    if not full and vector(a,n,lo,hi):return
    need(isinstance(a,list) and 2<=len(a)<=64, f"{name} 要有 2 到 64 个关键帧")
    t=-1
    for j,k in enumerate(a):
        need(isinstance(k,list) and len(k)==n+1 and num(k[0],0,1) and k[0]>t and vector(k[1:],n,lo,hi),
             f"{name} 第 {j+1} 帧填时间和 {n} 个数值，时间从 0 到 1 严格递增，值限 {lo} 到 {hi}")
        t=k[0]
    if full:need(a[0][0]==0 and a[-1][0]==1, f"{name} 要从 0 开始，到 1 结束")

def sample(keys,t,curve="smooth"):
    # Shape-preserving Hermite, identical to the WebGL sampler.
    if t<=keys[0][0]:return keys[0][1:]
    if t>=keys[-1][0]:return keys[-1][1:]
    i=next(i for i in range(len(keys)-1) if keys[i+1][0]>=t)
    a,b=keys[i:i+2];dt=b[0]-a[0];p=(t-a[0])/dt
    def slope(k,j):
        if k<=0 or k>=len(keys)-1:return 0.
        x,y,z=keys[k-1:k+2]
        u=(y[j]-x[j])/(y[0]-x[0]);v=(z[j]-y[j])/(z[0]-y[0])
        return 2*u*v/(u+v) if u*v>0 else 0.
    s=p*p*(3-2*p)
    if curve=='linear':s=p
    return [a[j]+(b[j]-a[j])*s+(dt*p*(1-p)*((1-p)*slope(i,j)-p*slope(i+1,j)) if curve=='smooth' else 0)
            for j in range(1,len(a))]

def camera(o,aspect=None):
    keys=o.get('camera');screen=o['kind']=='screen'
    curve=o.get('curve','smooth')
    need(curve in ('smooth','linear','ease'),"curve 选 smooth、linear 或 ease")
    track(keys,5 if screen else 7,'camera',-80,80,True)
    for k in keys:
        if screen:
            _,x,y,w,yaw,pitch=k
            need(num(x,0,1) and num(y,0,1) and num(w,.08,1.45) and abs(yaw)<=40 and abs(pitch)<=35,
                 "界面相机每帧写 [时间,中心横,中心纵,可视宽,水平角,俯仰角]，中心 0~1，可视宽 0.08~1.45，水平 ±40°，俯仰 ±35°")
        else:
            need(k[2]>.04 and 18<=k[-1]<=65,"三维相机每帧写 [时间,机位X,Y,Z,目标X,Y,Z,视角]，机位 Y 高于地面，视角 18~65 度")
    for t in sorted({i/40 for i in range(41)}|{k[0] for k in keys}|{.69}):
        a=sample(keys,t,curve)
        if not screen:
            need(math.dist(a[:3],a[3:6])>.18 and math.hypot(a[0]-a[3],a[2]-a[5])>.01,
                 f"camera 在 {t:.2f} 附近穿过目标或垂直翻转，请偏开视点")
        elif 'tap' in o and .58<=t<=.91:
            # Project the actual point at the planned angle, including perspective.
            x,y,w,yaw,pitch=a
            u=o['tap'][0]-x;v=(y-o['tap'][1])/aspect
            h=math.radians(yaw);p=math.radians(pitch)
            r=1350/760
            width=w-2*r*math.tan(math.radians(16.5))*(u*math.sin(h)*math.cos(p)+v*math.sin(p))
            need(width>0 and abs(u*math.cos(h))<.48*width and abs(v*math.cos(p)-u*math.sin(p)*math.sin(h))<.47*width/r,
                 f"{t:.2f} 处 tap 将出画。让相机在 0.58~0.91 对准标注，或删去 tap 和 note")

SHAPES={'box','sphere','cylinder','torus','tube','extrude','lathe','mesh','group','person'}
MATS={'red','ivory','steel','dark','gold','signal','light','blue'}
def piece(p,ids):
    need(isinstance(p,dict),"构件须为对象")
    s=p.get('shape')
    need(isinstance(s,str) and s in SHAPES,'shape 选 '+', '.join(sorted(SHAPES)))
    extra=set(p)-{'id','shape','parent','at','rot','scale','mat','size','points','faces','draw','pose','text','caption','window','follow'}
    need(not extra,'不认识的构件字段 '+str(sorted(extra)))
    if 'parent' in p:need(p['parent'] in ids,'parent 必须引用前面已声明的 id')
    if 'id' in p:
        name=p['id'];need(isinstance(name,str) and 1<=len(name)<=48 and name not in ids,'id 要简短且唯一');ids.add(name)
    need(p.get('mat','ivory') in MATS,'mat 选 '+', '.join(sorted(MATS)))
    for k,lo,hi in [('at',-80,80),('rot',-3600,3600),('scale',0,64)]:
        if k in p:
            if k=='scale' and num(p[k],0,64):continue
            track(p[k],3,k,lo,hi)
    if 'window' in p:need(vector(p['window'],2,0,1) and p['window'][0]<p['window'][1],'window 写 [开始,结束]，限 0~1')
    if 'text' in p:need(s=='box' and isinstance(p['text'],str) and 1<=len(p['text'])<=14,'text 只印在 box 正面，1~14 字')
    if 'caption' in p:need(isinstance(p['caption'],str) and 1<=len(p['caption'])<=9,'caption 需 1~9 字')
    if 'draw' in p:need(s=='tube' and vector(p['draw'],2,0,1) and p['draw'][0]<p['draw'][1],'draw 只用于 tube，填 [开始,结束]')
    count={'box':3,'sphere':1,'cylinder':3,'torus':2,'tube':1,'extrude':1}.get(s,0)
    size=p.get('size',[])
    need(vector(size,count,0,60) and (not count or min(size)>0 or
         (s=='cylinder' and max(size[:2])>0 and size[2]>0)),f"{s} 的 size 填 {count} 个有效尺寸。零项时省略，用 scale 缩放")
    if s=='torus':need(size[0]>size[1],'圆环主半径须大于管半径')
    if s=='person':need(p.get('pose','站') in ('站','抬头','低头','靠','走','走二'),'姿态不在现有人物库')
    if s in ('tube','extrude','lathe','mesh'):
        pts=p.get('points')
        n=2 if s in ('lathe','extrude') else 3
        need(isinstance(pts,list) and (2 if s in ('tube','lathe') else 3)<=len(pts)<=(4096 if s=='mesh' else 180)
             and all(vector(q,n) for q in pts),f"{s} 的 points 要用 {n} 维坐标数组")
        if s=='lathe':need(all(q[0]>=0 for q in pts),'旋转截面的半径不能为负')
        if s=='tube':need(all(a!=b for a,b in zip(pts,pts[1:])),'管道不能有连续重合点')
        if s=='mesh':
            faces=p.get('faces')
            need(isinstance(faces,list) and 1<=len(faces)<=8192 and all(isinstance(f,list) and len(f)==3 and
                 all(type(i)==int and 0<=i<len(pts) for i in f) and len(set(f))==3 for f in faces),'faces 每个三角面用三个不同的顶点序号，从 0 起')
    else:need('points' not in p,f'{s} 不使用 points')
    need('faces' not in p or s=='mesh','faces 只用于 mesh')
    need('pose' not in p or s=='person','pose 只用于 person')

def attachments(objects):
    """Follow references can point forward. Parents plus all links must form a DAG."""
    lookup={p['id']:i for i,p in enumerate(objects) if 'id' in p}
    deps=[[] for p in objects]
    for i,p in enumerate(objects):
        if 'parent' in p:deps[i].append(lookup[p['parent']])
        if 'follow' not in p:continue
        msg=f'构件 {i+1} 的 follow'
        links=p['follow']
        need(isinstance(links,list) and 1<=len(links)<=64,msg+' 填 1~64 段动作')
        last=-1
        for j,f in enumerate(links,1):
            name=msg+f' 第 {j} 段'
            need(isinstance(f,dict) and ('path' in f)!=('target' in f),name+' 选 path 或 target 之一')
            along='path' in f
            allowed={'path','range'} if along else {'target','point'}
            need(not set(f)-allowed-{'during','anchor'},name+' 字段有误，请检查路径与目标的参数')
            ref=f.get('path',f.get('target'))
            need(isinstance(ref,str) and ref in lookup,name+' 引用本镜已有的 id')
            dest=objects[lookup[ref]]
            deps[i].append(lookup[ref])
            if along:
                need(dest['shape']=='tube',name+' 的 path 要指向 tube')
                if 'range' in f:need('draw' not in dest and vector(f['range'],2,0,1),name+' 的 range 限未设 draw 的路径，填起止比例')
                if 'draw' in dest:need(f.get('during',dest['draw'])==dest['draw'],name+' 与 draw 共用时段，去掉 during 或使两者相同')
            for k in ('point','anchor'):
                if k in f:need(vector(f[k],3),name+' 的 '+k+' 填三个局部坐标')
            t=f.get('during',dest.get('draw',[0,1]) if along else [0,1])
            need(vector(t,2,0,1) and last<=t[0]<t[1],name+' 时段须在 0~1 内，按时间排列且不重叠')
            last=t[1]
    done=set()
    def visit(i,stack):
        if i in done:return
        need(i not in stack,f'构件 {i+1} 的 follow 与父子关系形成循环，请改用独立的参照物')
        for j in deps[i]:visit(j,stack|{i})
        done.add(i)
    for i in range(len(objects)):visit(i,set())

def model(o):
    objects=o.get('objects')
    need(isinstance(objects,list) and 1<=len(objects)<=256,"请自行建模。objects 需要 1~256 个构件")
    ids=set()
    for i,p in enumerate(objects):
        try:piece(p,ids)
        except (TypeError,ValueError) as e:raise ValueError(f"构件 {i+1}：{e}") from e
    need(any(p['shape']!='group' for p in objects),'不能只有空组')
    attachments(objects)
    camera(o)

def variety(shots):
    used={};scenes={};errors=[]
    for i,o in enumerate(shots,1):
        k=o['kind']
        if k in ('film','canvas'):continue
        path=tuple(tuple(round(x,3) for x in sample(o['camera'],t/8,o.get('curve','smooth'))) for t in range(9))
        if (k,path) in used and len(set(path))>1:
            errors.append(f"镜头 {i} 和 {used[k,path]} 的运镜相同，请按各自要展示的动作重新选机位、路径和停留")
        used[k,path]=i
        if k=='model':
            geom=json.dumps([{a:v for a,v in p.items() if a not in ('text','caption','id','mat','parent')} for p in o['objects']],sort_keys=True)
            if geom in scenes:errors.append(f"镜头 {i} 和 {scenes[geom]} 的三维结构与动作重复。请展示不同构造或让模型状态发生变化")
            scenes[geom]=i
    need(not errors,'\n'.join(errors))
