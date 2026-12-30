"""Suggestions only. No mutation of geometry, cameras, declared timing or verdicts."""
import math
import design

R=1350/760
K=2*R*math.tan(math.radians(16.5))

def projection(shot,box,t):
    x,y,w,h=box
    u,v,width,yaw,pitch=design.sample(shot['camera'],t,shot.get('curve','smooth'))
    cy,sy=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
    cp,sp=math.cos(math.radians(pitch)),math.sin(math.radians(pitch))
    # Each corner has image coordinates .5+(x',y')/(width-z').
    pts=[]
    for xx,yy in ((x,y),(x+w,y),(x+w,y+h),(x,y+h)):
        dx,dy=xx-u,(v-yy)/shot['screenAspect']
        pts.append((dx*cy,-(dy*cp-dx*sy*sp)*R,K*(dx*sy*cp+dy*sp)))
    return width,pts


def corners(shot,box,t):
    w,pts=projection(shot,box,t)
    if any(w<=z for x,y,z in pts):return []
    return [(.5+x/(w-z),.5+y/(w-z)) for x,y,z in pts]


def fit(shot,box,ticks):
    """Smallest constant width at actual poses. Round up, never round into a cut."""
    n=round(shot['d']*30)
    rows=[projection(shot,box,j/n) for j in ticks]
    def required(margin):
        xlim=.5-margin/1080
        ylim=.5-margin/608
        return max(.08,math.ceil(1000*max(z+max(abs(x)/xlim,abs(y)/ylim)
                           for _,pts in rows for x,y,z in pts))/1000)
    tight,safe=required(0),required(10)
    width=min(w for w,_ in rows)
    return tight,safe,min(100,100*width/tight)


def advice(shot,box,ticks):
    if not ticks or not shot.get('camera') or not shot.get('screenAspect'):return ''
    tight,safe,scale=fit(shot,box,ticks)
    x,y,w,h=box
    center=f'({x+w/2:.3f}, {y+h/2:.3f})'
    if tight>1.45:
        return f'。保持原中心和角度需宽 {tight:g}，超过 1.45。可向 {center} 取景或分时展示'
    edge=f'，留边 10 px 约需 {safe:g}' if safe<=1.45 else '，留边可考虑移中心'
    return (f'。原中心与角度下，本时段可视宽至少 {tight:g}{edge}。'
            f'仅加宽时字高最小约为原来的 {scale:.1f}%（中心估计），也可向 {center} 取景或分时展示')


def model_advice(shot,data,idx,span):
    if not shot.get('camera'):return ''
    need=[]
    for j in span:
        rect=data[j].get('frames',{}).get(idx)
        if rect is None:continue
        a,b,c,d=rect
        m=max(1-a/540,1-b/304,c/540-1,d/304-1)
        if m<=1:continue
        angle=design.sample(shot['camera'],j/30,shot.get('curve','smooth'))[-1]
        need.append((2*math.degrees(math.atan(m*math.tan(math.radians(angle/2)))),m))
    if not need:return ''
    fov=math.ceil(max(x for x,_ in need)*10)/10
    if fov>65:return f'。按采样轮廓保持原机位和朝向估计需 {fov:g}°，超过 65°，可调整目标或分时展示'
    return f'。按采样轮廓可试在切边时将视角扩至约 {fov:g}°，最差一帧尺寸约余 {100/max(m for _,m in need):.0f}%，也可移动目标点'

