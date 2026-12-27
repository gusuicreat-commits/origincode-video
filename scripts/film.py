#!/usr/bin/env python3
"""Series renderer. User-confirmed credits and event settings live in the job."""
from pathlib import Path
import argparse, concurrent.futures, contextlib, functools, hashlib, http.server, json, math, os
import re, shutil, socket, subprocess as sp, sys, tempfile, threading, wave
sys.dont_write_bytecode=True
from voice import generate
import opening, design, camera_review, device, credits, review

DIR=Path(__file__).resolve().parent
ASSETS=DIR.parent/"assets"
if sys.platform == 'win32':
    # A private portable tool directory also works without editing PATH globally.
    tools=Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData'/'Local'))/'origincode-video'/'bin'
    if tools.is_dir():
        os.environ['PATH']+=os.pathsep+str(tools)
HEAD=7.2
FPS=30
def ensure(ok,msg):
    if not ok:raise ValueError(msg)
def run(*args,cwd=None,timeout=360):
    proc=sp.run(list(map(str,args)),cwd=cwd,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=timeout)
    msg=proc.stdout.decode(errors="replace")
    if proc.returncode and Path(args[0]).name=='swiftc':
        head=msg.splitlines()[:5]
        if any(w in msg for w in ['Operation not permitted','Permission denied','unable to open output file']):
            raise ValueError('Swift 模块缓存读写受限。按平台要求获取本机图形渲染所需权限，再重试原命令。请勿复制或修补 SDK。\n'+'\n'.join(head))
        raise ValueError('Swift 编译失败，请先查第一条错误。\n'+'\n'.join(head)+'\n'+msg[-400:])
    if proc.returncode:raise ValueError(Path(args[0]).name+" 执行失败\n"+msg[-1700:])
    return msg
def ff(*a,cwd=None):return run("ffmpeg","-nostdin","-y","-v","error",*a,cwd=cwd)
def probe(p):
    return json.loads(run("ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height,r_frame_rate,nb_frames,duration,sample_rate,codec_name","-of","json",p))
def check(values):
    for item in values:
        if isinstance(item,str):
            ensure(not re.search(r'[<>【】\x00-\x1f]|(?<![0-9])1[3-9][0-9]{9}(?![0-9])|sk-[a-zA-Z0-9_-]{12,}',item),"有占位符、手机号、密钥或不支持的字符，请检查输入")
        elif isinstance(item,dict):check(item.values())
        elif isinstance(item,list):check(item)
def text(x,n):return isinstance(x,str) and x.strip()==x and 1<=len(x)<=n
def array(x,m,n):return isinstance(x,list) and len(x)==m and all(text(t,n) for t in x)
def nums(x,m,limit=1):return isinstance(x,list) and len(x)==m and all(type(n) in [float,int] and 0<=n<=limit for n in x)
def local(base,name):
    ensure(text(name,240) and not Path(name).is_absolute(),"素材请放在任务目录里，用相对路径")
    f=(base/name).resolve()
    ensure(f.is_relative_to(base) and f.is_file(),"找不到任务目录内的素材 "+name)
    return f
def verify():
    manifest=DIR.parent/'series.json'
    entries=json.loads(manifest.read_text(encoding='utf-8-sig'))
    for name,digest in entries.items():
        p=DIR.parent/name
        ensure(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==digest,"母版文件缺失或有变动，请还原 "+name)
    ensure(all('assets/片头/%04d.jpg'%j in entries for j in range(1,226)),"赛事片头不完整")
def validate(m,base,action):
    ensure(isinstance(m,dict),"顶层应是一个对象")
    ev=credits.load(base,m)
    check([m])
    unknown=set(m)-set("name short summary subtitle features author award awardSource hook echo shots simulated opening".split())
    ensure(not unknown,"只填内容，不改母版。无法识别 "+str(sorted(unknown)))
    for k,n in [('name',10),('summary',16),('hook',9)]:
        ensure(text(m.get(k),n),f"{k} 请填 1 到 {n} 个字")
    for k,n in [('subtitle',10),('short',6),('author',22)]:
        if k in m:ensure(text(m[k],n),f"{k} 最长 {n} 个字，不用就删去此项")
    ensure(len(m.get('short',m['name']))<=6,'片尾请另填 2 至 6 字的 short')
    ensure(array(m.get('features'),3,8) and len(''.join(m['features']))<=19,'features 写三项，共不超过 19 字')
    ensure(array(m.get('echo'),2,9),"echo 写两句呼应开头的短句，每句最多 9 字")
    ensure(type(m.get("simulated")) is bool,"请核对数据，simulated 填 true 或 false")
    if m.get('award')=='获奖作品':ensure(text(m.get('awardSource'),200),"获奖作品须给出 awardSource 来源，否则删去 award")
    opening.prompt(m)
    shots=m.get('shots')
    ensure(isinstance(shots,list) and 8<=len(shots)<=12,'需要 8 至 12 个镜头，片头和片尾自动添加')
    issues=[];used={};streak=0;count=0;aspects={}
    if (base/'复用.json').exists():
        reuse=json.loads((base/'复用.json').read_text(encoding='utf-8-sig'))
        ensure(reuse['name']==m['name'] and reuse['opening']==m['opening'] and
               reuse['lines']==[x.get('say') if isinstance(x,dict) else None for x in shots],
               '重拍沿用已核对的原声与开场。请保留镜头数量、旁白和 opening，改稿请另建新任务。')
    for i,o in enumerate(shots):
        try:
            ensure(isinstance(o,dict),"需填写镜头对象")
            k=o.get("kind")
            options={'model':['objects','camera','curve'],'film':['file','clip','ai'],'screen':['file','clip','camera','curve','tap','note','crop']}
            ensure(isinstance(k,str) and k in options, "kind 选 model、screen、film。旧分镜请先运行 retake.py，并按 references/design.md 自己建模和设计运镜")
            ensure("voice" not in o,"系列版只用原工程专属音色，去掉 voice 字段")
            if k in ('screen','model'):
                options[k].append('cameraReason')
                if 'cameraReason' in o:
                    ensure(text(o['cameraReason'],120) and len(o['cameraReason'])>=6,
                           'cameraReason 用 6 至 120 字写明有意呼应的参照物与变化，无需呼应时删掉该字段')
            other=set(o)-set(options[k])-set(['say','label','kind','subtitleAt'])
            ensure(not other,"不支持 "+str(sorted(other)))
            if not i:
                ensure(k=="film" and o.get("ai") is True and o.get("file")=="开场.mp4","正文第一镜必须是本项目 AI 生成的真人视频，kind 填 film、ai 填 true、file 填开场.mp4")
                ensure("clip" not in o,"第一镜的 clip 自动计算，请删掉该字段")
            elif o.get("file")=="开场.mp4":raise ValueError("第一镜的真人视频不能重复使用")
            if i==len(shots)-1:ensure(k=='model',"末镜要回到人物或场景，呼应开头")
            if i==0 or i==len(shots)-1:ensure("label" not in o and "counter" not in o,"首尾文字由 hook 和 echo 生成，去掉多余标签")
            if k in ('screen','film'):streak+=1
            else:streak=0
            ensure(streak<=3,"连续平面素材过多，穿插能表现功能的三维场景")
            if k=='model':design.model(o)
            if "label" in o:ensure(text(o['label'],12),"label 最长 12 个字")
            lines=o.get('say')
            ensure(isinstance(lines,list) and 1<=len(lines)<=4 and all(text(z,18) and re.search(r'[\w\u3400-\u9fff]',z) for z in lines),"say 用 1 至 4 个短句，每句最多 18 字")
            if 'subtitleAt' in o:
                cuts=o['subtitleAt']
                ensure(len(lines)>1 and nums(cuts,len(lines)-1,12) and
                       all(b-a>=.46 for a,b in zip([0]+cuts,cuts)),
                       'subtitleAt 填旁白起点后各句换行秒数，数量比 say 少一，至少间隔 0.46 秒')
            line=''.join(lines)
            ensure(not re.search(r'[0-9]',line),'旁白中的数字用汉字写')
            if not m['simulated']:
                evidence=line+' '+str(o.get('source',''))+' '+str(o.get('label',''))
                ensure(not re.search(r'(?<!非)(?<!不是)模拟(?:数据|演示|账单|结果|数值|场景)|这(?:次|趟|组|是)模拟|演示数据|虚构数据',evidence),"旁白或来源写了模拟数据，请把 simulated 改为 true，成片会标出模拟演示")
            count+=len(re.sub(r'[\W_]','',line))
            if not i:
                if action in ('plan','record'):continue
                o['clip']=opening.check(m,base,action=='bind')
            if k in ('screen','film'):
                f=local(base,o.get("file"))
                info=probe(f)
                ensure(any(s['codec_type']=='video' for s in info['streams']),"素材中没有图像")
                if f.suffix.lower() in ('.mp4','.mov','.webm','.m4v'):
                    clip=o.get('clip')
                    ensure(nums(clip,2,1e6) and clip[0]+1<clip[1]<=float(info['format']['duration'])+.04,"视频需填有效的 clip 起止秒数")
                    a,b=clip
                else:
                    ensure(k=='screen' and f.suffix.lower() in ['.png','.jpg','.jpeg','.webp'] and "clip" not in o,"film 必须用实拍或生成视频，截图只供 screen 用")
                    a,b=0,1
                for x,y,j in used.get(f,[]):ensure(min(y,b)<=max(x,a),f"素材与镜头 {j} 重复")
                used.setdefault(f,[]).append((a,b,i+1))
                if k=='screen':
                    crop=o.get('crop',[0,0,1,1])
                    ensure(nums(crop,4) and min(crop[2:])>.04 and crop[0]+crop[2]<=1 and crop[1]+crop[3]<=1,"crop 用 [左,上,宽,高]，归一化后须在原图内")
                    v=next(stream for stream in info['streams'] if stream['codec_type']=='video')
                    if "tap" in o:ensure(nums(o['tap'],2),"tap 填裁剪后的归一化坐标 [横,纵]")
                    aspects[i+1]=v['width']*crop[2]/(v['height']*crop[3])
                    design.camera(o,aspects[i+1])
                    if "note" in o:ensure("tap" in o and text(o['note'],9),"note 需配合 tap，最多 9 字")
                else:ensure(type(o.get('ai')) is bool,"film 的 ai 填 true 或 false")
        except (ValueError,TypeError,KeyError) as e:issues.append(f"镜头 {i+1}：{e}")
    ensure(not issues,'\n'.join(issues))
    ensure(sum(o['kind']=='model' for o in shots)>=3,"至少三个由你建模的 model 镜头，最后一镜设计成呼应开场的场景")
    design.variety(shots)
    for note in camera_review.review(shots,aspects):
        print('审片提醒：'+note,flush=True)
    ensure(any(o['kind']=='screen' for o in shots),"至少一处来自项目的真实界面、实物照片或运行录屏")
    ensure(140<=count<=245,f"现在 {count} 字。建议约 190 至 215 字")
    print(f"脚本通过，{len(shots)} 个镜头，{count} 字。",flush=True)
    return ev


def captions(p,o,t,d):
    # Prefer actual pauses. Fall back to proportional boundaries for continuous speech.
    msg=run('ffmpeg','-hide_banner','-nostats','-i',p,'-af','silencedetect=noise=-37dB:d=0.08','-f','null','-')
    gaps=[(float(a)+float(b))*.5 for a,b in re.findall(r'silence_start: ([0-9.]+).*?silence_end: ([0-9.]+)',msg,re.S)]
    lines=[re.sub(' +',' ',re.sub(r'[，。？！、,.!？?：；…“”‘’]',' ',line)).strip() for line in o["say"]]
    points=[0.0]
    for j in range(len(lines)-1):
        expected=d*len(''.join(lines[:j+1]))/len(''.join(lines))
        candidates=[x for x in gaps if x>=points[-1]+.48 and abs(x-expected)<min(.6,d*.14) and x<d-.52]
        x=min(candidates,key=lambda x:abs(x-expected)) if candidates else expected
        points.append(min(d-.46*(len(lines)-j-1),max(points[-1]+.46,x)))
    if 'subtitleAt' in o:
        ensure(o['subtitleAt'][-1]<=d-.46,f"「{lines[-1]}」切换过晚，请在实际发声后 {d-.46:.2f} 秒内显示")
        points=[0.0]+o['subtitleAt']
    points.append(d+.15)
    return [dict(b=t+points[i],e=t+points[i+1],s=z) for i,z in enumerate(lines)]
def prep(m,base,tmp,ev,audio_only=False):
    items=m["shots"]
    remake=(base/'复用.json')
    raw=generate(items,base/".live",record=audio_only and not remake.exists())
    lens=[float(probe(p)['format']['duration']) for p in raw]
    ensure(all(.75<s<12 for s in lens),"有一段旁白时长异常，请检查音频")
    leads=[1.25]+[.45]*(len(raw)-1)
    def L(r):
        return sum(round(max(6.6 if not j else 3.6,v/r+leads[j]+.55)*30) for j,v in enumerate(lens))/30+16.2
    rate=min([r/100 for r in range(96,110)],key=lambda r:abs(L(r)-75)+abs(1-r)*20)
    ensure(69.95<=L(rate)<=80.05,f'预计 {L(rate):.1f} 秒，需要'+('精简' if L(rate)>80 else '增加')+'旁白，目标 70 至 80 秒')
    shots=[];subs=[];frames=0
    for i,(o,p,length,lead) in enumerate(zip(items,raw,lens,leads)):
        f=tmp/f'v{i}.wav'
        ff("-i",p,"-af",f'atempo={rate},loudnorm=I=-16:TP=-1.5:LRA=7',"-ac","1","-ar","48000",f)
        with wave.open(str(f)) as wav:duration=wav.getnframes()/wav.getframerate()
        n=round(max(6.6 if not i else 3.6,duration+lead+.55)*30)
        ensure(n<=(235 if i==0 else 276),f"镜头 {i+1} 时长 {n/30:.1f} 秒，请精简旁白")
        s={key:x for key,x in o.items() if key not in ['voice','source','say','file','clip','cameraReason']}
        s.update(a=frames/30,d=n/30,start=HEAD+frames/30+lead)
        caps=captions(f,o,s['start'],duration)
        subs.extend(caps)
        if "file" in o and not audio_only:
            src=local(base,o["file"])
            crop=''
            if 'crop' in o:
                x,y,w,h=o['crop']
                crop=f'crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},'
            if o['kind']=='screen':
                v=next(stream for stream in probe(src)['streams'] if stream['codec_type']=='video')
                box=o.get('crop',[0,0,1,1])
                s['screenAspect']=v['width']*box[2]/(v['height']*box[3])
            if 'clip' in o:
                a,b=o['clip'];want=n+(26 if i==0 else 0)
                speed=want/30/(b-a)
                ensure(.45<=speed<=1.65,f"镜头 {i+1} 素材长 {b-a:.2f} 秒，允许 {math.ceil(want/30/1.65*100)/100:.2f} 至 {math.floor(want/30/.45*100)/100:.2f} 秒，建议选约 {want/30:.1f} 秒的一段")
                path=tmp/'media'/str(i);path.mkdir(parents=True)
                geom="scale=1080:608:force_original_aspect_ratio=increase,crop=1080:608" if s['kind']=='film' else "scale='min(1920,iw)':-2"
                ff('-ss',a,'-t',b-a,'-i',src,'-an','-vf',f"setpts=(PTS-STARTPTS)*{speed},fps=30,{crop}{geom}",'-frames:v',want,'-q:v','2',path/'%04d.jpg')
                s['frames']=len(list(path.glob("*.jpg")))
                ensure(s['frames']>=want-5,f"镜头 {i+1} 可用帧不足")
            else:
                s['still']='p%d.png'%i
                ff('-i',src,'-map_metadata','-1','-frames:v','1','-vf',crop+"scale='min(2560,iw)':-2",tmp/s['still'])
        frames+=n;shots.append(s)
    meta={k:v for k,v in m.items() if k not in ('shots','awardSource','opening')}
    meta.update(badge=ev['event']+ev['category'], year=ev['year'], organizer=ev['organizer'],
                eventLogo=ev.get('logoHash',''))
    if ev['logo'] and not audio_only:
        logo=local(base,ev['logo'])
        ensure(hashlib.sha256(logo.read_bytes()).hexdigest()==ev['logoHash'],'赛事标志已变，请核对')
        ff('-i',logo,'-frames:v','1','-map_metadata','-1',tmp/'event-logo.png')
    plan=dict(HEAD=HEAD,nameAt=frames/30,BODY=(frames+348)/30,LEN=(frames+486)/30,N=frames+486,meta=meta,shots=shots,SUB=subs)
    ensure(70<=plan['LEN']<=80,'总时长临界，请微调一句旁白')
    if remake.exists():
        reuse=json.loads(remake.read_text(encoding='utf-8-sig'))
        plan['cueTrack']=reuse['cues']
    (tmp/'plan.json').write_text(json.dumps(plan,ensure_ascii=False),encoding='utf-8')
    print(f"全片 {plan['LEN']:.2f} 秒，共 {plan['N']} 帧，旁白调整至 {rate} 倍",flush=True)
    return plan
def mix(tmp,plan,base):
    if 'cueTrack' in plan and (base/'原混音/试听.m4a').is_file():
        track=json.loads(local(base,'原混音/时间轴.json').read_text(encoding='utf-8-sig'))
        if (all(track[k]==plan[k] for k in ('N','HEAD','nameAt','LEN'))
                and [[x[k] for k in ('a','d','start')] for x in track['shots']]==
                    [[x[k] for k in ('a','d','start')] for x in plan['shots']]
                and [x['s'] for x in track['SUB']]==[x['s'] for x in plan['SUB']]):
            sound=local(base,'原混音/试听.m4a')
            if abs(float(probe(sound)['format']['duration'])-plan['LEN'])<=.04:
                shutil.copyfile(sound,tmp/'sound.m4a')
                print('镜头、台词与发声时间一致，直接复用原混音。',flush=True)
                return
    if 'cueTrack' in plan:
        # Keep sound design independent of the new visuals for matched retakes.
        layers=[dict(a=s['a'],d=s['d'],**cue) for s,cue in zip(plan['shots'],plan['cueTrack'])]
        (tmp/'plan.json').write_text(json.dumps(dict(plan,shots=layers),ensure_ascii=False),encoding='utf-8')
    try:run('node',DIR/'mix.mjs',cwd=tmp)
    finally:
        if 'cueTrack' in plan:(tmp/'plan.json').write_text(json.dumps(plan,ensure_ascii=False),encoding='utf-8')
    k=len(plan['shots']);audio=[];part=[]
    for i,o in enumerate(plan['shots']):
        audio+=['-i',f'v{i}.wav']
        part.append(f"[{i}]aformat=channel_layouts=stereo,adelay={round(o['start']*1000)}:all=1[v{i}];")
    tracks=''.join(part)+''.join(f'[v{i}]' for i in range(k))
    filt=tracks+f"amix=inputs={k}:normalize=0,apad,atrim=0:{plan['LEN']},asplit[voice][sc];[{k}]volume=.62[bg];[bg][sc]sidechaincompress=threshold=0.03:ratio=4:attack=25:release=350[bed];[voice][bed]amix=inputs=2:normalize=0,alimiter=limit=.8:level=0,loudnorm=I=-14:TP=-1.5:LRA=11[out]"
    ff(*audio,'-i','bed.wav','-filter_complex',filt,'-map','[out]','-ar',48000,'-c:a','aac','-b:a','256k','-t',plan['LEN'],'sound.m4a',cwd=tmp)
@contextlib.contextmanager
def server(tmp):
    class Server(http.server.SimpleHTTPRequestHandler):
        extensions_map={**http.server.SimpleHTTPRequestHandler.extensions_map,
                        '.js':'text/javascript','.ttf':'font/ttf','.json':'application/json'}
        def translate_path(self,path):
            # Mount immutable assets read-only, including on Windows without symlink privileges.
            target=Path(super().translate_path(path))
            if target.is_relative_to(tmp) and not target.exists():
                fixed=(ASSETS/target.relative_to(tmp)).resolve()
                if fixed.is_relative_to(ASSETS) and fixed.is_file():
                    return str(fixed)
            return str(target)
        def handle(self):
            # WebKit can close an outstanding asset request when a frame batch finishes.
            with contextlib.suppress(ConnectionResetError,BrokenPipeError):
                super().handle()
        def log_message(self,*a):pass
        def end_headers(self):
            self.send_header('Cache-Control','no-store')
            super().end_headers()
        def list_directory(self,*a):return self.send_error(404)
        def send_head(self):
            p=Path(self.translate_path(self.path))
            if p.suffix.lower() not in ['.js','.html','.json','.png','.jpg','.bin','.ttf']:return self.send_error(404)
            return super().send_head()
    with http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Server,directory=str(tmp))) as srv:
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:yield srv.server_port
        finally:srv.shutdown();thread.join()
@contextlib.contextmanager
def renderer(tmp,port,engine):
    if engine[0]=='webkit':
        def swift(folder,frames):
            folder.mkdir()
            result=run(tmp/'render',folder,frames,port,engine[1],timeout=480)
            ensure(' 缺 0 ' in result,'出图未完成 '+result[-800:])
        yield swift
        return
    # Render one batch at a time, overlapping CPU encoding with the next GPU batch.
    lock=threading.Lock()
    with sp.Popen(['node',DIR/'render.mjs',*engine[1:],str(port)],stdin=sp.PIPE,
                  stdout=sp.PIPE,stderr=sp.STDOUT,encoding='utf-8',errors='replace') as proc:
        def readout(folder,frames):
            folder.mkdir()
            with lock:
                proc.stdin.write(json.dumps([str(folder),frames])+'\n')
                proc.stdin.flush()
                status=proc.stdout.readline().strip()
                ensure(status.startswith('OK '),status or '出图进程意外退出，请检查设备和浏览器')
                ensure(int(status[3:])==len(list(folder.glob('*.jpg'))),'出图片数异常')
        try:
            info=proc.stdout.readline().strip()
            ensure(info.startswith('WebGL 2:'),info or '浏览器启动失败')
            print(info,flush=True)
            yield readout
        finally:
            with contextlib.suppress(BrokenPipeError,OSError):proc.stdin.close()
            try:proc.wait(timeout=25)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait()
        ensure(proc.returncode==0,'浏览器退出异常 '+proc.stdout.read()[-450:])
def preview(tmp,plan,out,readout):
    pos=[2.5,6.34,*[HEAD+o['a']+o['d']*p for o in plan['shots'] for p in (.36,.8)],plan['BODY']-1.3,plan['LEN']-1.5]
    folder=tmp/'sample'
    readout(folder,','.join(str(round(t*30)) for t in pos))
    for i,f in enumerate(sorted(folder.glob('*.jpg'))):f.rename(folder/f's{i:02d}.jpg')
    ff('-i',folder/'s%02d.jpg','-vf',f'scale=324:576,tile=5x{math.ceil(len(pos)/5)}','-q:v','2','-frames:v','1',out/'样图.jpg')
    shutil.copy2(tmp/'sound.m4a',out/'试听.m4a')
    # Stage only, one row per shot. Show early, middle, action and end poses.
    frames=[round((HEAD+o['a']+o['d']*p)*30) for o in plan['shots'] for p in (.10,.40,.70,.90)]
    poses=tmp/'poses'
    readout(poses,','.join(map(str,frames)))
    for i,f in enumerate(sorted(poses.glob('*.jpg'))):f.rename(poses/f'k{i:02d}.jpg')
    ff('-i',poses/'k%02d.jpg','-vf',f'crop=1080:608:0:650,scale=480:270:flags=lanczos,tile=4x{len(plan["shots"])}','-q:v','2','-frames:v','1',out/'运镜.jpg')
    return json.loads((folder/'sight.json').read_bytes())

def finish(tmp,p,out,readout,draft=False):
    N=p['N'];span=90 if shutil.disk_usage(tmp).free<900*1024**2 else 180
    pieces=[(j,min(N,j+span)-1) for j in range(0,N,span)]
    def render(r):
        n,end=r;folder=tmp/f'frames{n}'
        readout(folder,f'{n}-{end}')
        ensure(len(list(folder.glob("*.jpg")))==end-n+1,'出图缺帧')
        ff('-framerate',30,'-start_number',n,'-i',folder/'%05d.jpg','-c:v','libx264','-threads',4,'-preset','medium','-crf',17,'-pix_fmt','yuv420p',tmp/f'seg{n}.mp4')
        shutil.rmtree(folder)
        print(f"画面 {n} 至 {end} / {N}",flush=True)
    workers=1 if shutil.disk_usage(tmp).free<280*1024**2 else 2
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:list(pool.map(render,pieces))
    (tmp/'list.txt').write_text(''.join(f"file 'seg{n}.mp4'\n" for n,_ in pieces),encoding='utf-8')
    if (tmp/'media').is_dir() and not (tmp/'media').is_symlink():shutil.rmtree(tmp/'media')
    ff('-f','concat','-safe',0,'-i','list.txt','-i','sound.m4a','-map','0:v','-map','1:a','-c','copy','-movflags','+faststart','master.mp4',cwd=tmp)
    for n,_ in pieces:(tmp/f'seg{n}.mp4').unlink()
    vid=tmp/'master.mp4'
    streams=probe(vid)['streams'];v,a=streams
    ensure((v['width'],v['height'],v['r_frame_rate'],v['codec_name'],a['codec_name'])==(1080,1920,'30/1','h264','aac'),"输出规格不符")
    ensure(int(v['nb_frames'])==N and abs(float(a['duration'])-N/30)<.08,"帧数或音画时长不符")
    ff('-xerror','-i',vid,'-f','null','-')
    audio=run("ffmpeg","-hide_banner","-nostats","-i",vid,"-vn","-af","ebur128=peak=true","-f","null","-")
    level=float(re.findall(r'I:\s*(-?\d+\.\d+)\s*LUFS',audio)[-1])
    ensure(-16<=level<=-12,f"音量不合格，{level} LUFS")
    check_motion(vid,p)
    target=out/('待审样片.mp4' if draft else '成片.mp4')
    os.replace(vid,target)
    print(f"视频通过技术校验，{N} 帧，{level} LUFS。{target}",flush=True)
def check_motion(vid,p):
    # Compare half-second samples of the stage only, excluding all outer text.
    n=160*90
    raw=sp.check_output(['ffmpeg','-v','error','-ss','7.2','-t',str(p['nameAt']),'-i',str(vid),'-an','-vf','fps=2,crop=1080:608:0:650,scale=160:90:flags=area,format=gray','-f','rawvideo','-'])
    scores=[sum(abs(x-y)>12 for x,y in zip(raw[i-n:i],raw[i:i+n]))/n for i in range(n,len(raw)-n+1,n)]
    frozen=sum(x<.01 for x in scores)
    ensure(len(scores)>80 and frozen<.29*len(scores),f'正文有 {frozen} 处近静止，请重选有动作的画面')
    print(f'主体每半秒采样，近静止 {frozen}/{len(scores)}',flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['doctor','plan','record','bind','check','preview','render'])
    parser.add_argument('story',type=Path,nargs='?')
    parser.add_argument('--engine',choices=('auto','chromium','classic'),default='auto')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--review',type=Path,help='独立审片目录，默认任务下的 预览/审片')
    parser.add_argument('--draft',action='store_true',help='仅导出待审样片，不代表通过独立审片')
    args=parser.parse_args()
    if (args.draft or args.review) and args.action!='render':parser.error('审片目录和待审选项仅供 render')
    if args.draft and args.review:parser.error('待审样片不使用审片结论')
    verify()
    for cmd in ('node','ffmpeg','ffprobe'):
        ensure(shutil.which(cmd),'找不到 '+cmd+'，请按安装说明配置，并重新打开终端。')
    if args.action=='doctor':
        print('母版校验通过。Python',sys.version.split()[0],'Node',run('node','-v').strip(),
              run('ffmpeg','-version').splitlines()[0].split(' Copyright')[0],flush=True)
        ensure('libx264' in run('ffmpeg','-hide_banner','-encoders'),'当前 FFmpeg 缺少 libx264，请安装完整版')
        pick=device.select(args.engine)
        if pick[0]=='chromium':
            print('浏览器',Path(pick[1]).name,flush=True)
            print(run('node',DIR/'render.mjs',*pick[1:],'--probe',timeout=80).strip())
        else:print('macOS WebKit / Swift，'+pick[1]+'。请用 preview 检查实际画面。')
        return
    if not args.story:parser.error('请提供任务目录中的 film.json')
    story=args.story.resolve()
    m=json.loads(story.read_text(encoding="utf-8-sig"));ev=validate(m,story.parent,args.action)
    if args.action=='plan':
        opening.brief(m,story.parent)
        return
    if args.action=='bind':return
    if args.action=='check':
        generate(m['shots'],story.parent/'.live')
        print("原工程声轨齐备，AI 开场视频对应，母版校验通过。")
        return
    if args.action in ('preview','render'):
        engine=device.select(args.engine)
        print('出图引擎：',engine[0],Path(engine[1]).name,flush=True)
        # Check loopback permission before preparing frame batches.
        try:
            with socket.socket() as probe_socket:
                probe_socket.bind(('127.0.0.1',0))
                probe_socket.listen(1)
        except PermissionError as e:
            raise ValueError('当前环境不允许本机回环服务。请按平台规则为这条命令申请本机浏览器与 127.0.0.1 端口权限后重试。') from e
    out=(args.out or story.parent/('预览' if args.action=='preview' else '出片')).resolve()
    if args.action=='preview':ensure(not (out/'审片').exists(),'此轮预览已存在，请换新的 --out 目录以保留审片记录')
    if args.action=='render':
        ensure(not (out/'待审样片.mp4').exists(),'待审样片已存在，请换新的 --out 目录')
        audit=(args.review or story.parent/'预览/审片').resolve()
        ensure(out!=audit.parent and out!=audit,'请使用独立的成片目录，不覆盖审片材料')
    out.mkdir(parents=True,exist_ok=True)
    if args.action=='render':ensure(not (out/'成片.mp4').exists(),"已有成片。换一个 --out 目录保留旧版。")
    with tempfile.TemporaryDirectory(dir=out,prefix='.render-') as d:
        tmp=Path(d)
        # Asset requests are resolved by the loopback server.
        p=prep(m,story.parent,tmp,ev,audio_only=args.action=='record')
        mix(tmp,p,story.parent)
        if args.action!='record':
            revision=review.version(m,story.parent,p,tmp/'sound.m4a',engine)
            if args.action=='render' and not args.draft:
                reviewed=review.judge(audit,revision)
                review.save(out/'审片意见.json',reviewed)
        review.save(out/'时间轴.json',p)
        if args.action=='record':
            shutil.copy2(tmp/'sound.m4a',out/'试听.m4a')
            print('原工程旁白和配乐已混合，录音可复用。')
            return
        if engine[0]=='webkit':
            run("swiftc","-Onone","-suppress-warnings",DIR/"render.swift","-o",tmp/"render")
        with server(tmp) as port,renderer(tmp,port,engine) as readout:
            samples=preview(tmp,p,out,readout)
            if args.action=='preview':
                review.packet(out,p,samples,revision)
            else:
                if args.draft:print('独审未完成，仅导出待审样片。')
                finish(tmp,p,out,readout,args.draft)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,sp.SubprocessError,KeyError,TypeError) as e:
        print("请修正："+str(e),file=sys.stderr);sys.exit(1)

