"""Optional private Mac -> Windows visual renderer. Only explicit local bindings.
The node receives the visual plan, including drawing source, referenced images/videos and event logo.
No project tree, narration cache, prompt, API credential or shell code is packed."""
import sys
import base64, zlib, hashlib
from contextlib import contextmanager
sys.dont_write_bytecode=True
from pathlib import Path
import concurrent.futures
import json
import os
import re
import shutil
import subprocess as sp
import tempfile
import time
import review
import shotcache

ROOT=Path(__file__).resolve().parents[1]
BOARDS=('样图.jpg','运镜.jpg')
LIMIT=8*1024*1024
NEED=review.need


def config(start):
    if sys.platform!='darwin':
        return None
    directory=Path.home()/'Library/Application Support/origincode-video/render-nodes'
    if not directory.is_dir():
        return None
    for base in (start.resolve(),*start.resolve().parents):
        f=directory/(review.key(str(base))+'.json')
        if f.is_file():
            data=json.loads(f.read_bytes())
            NEED(not f.is_symlink() and Path(data['project']).resolve()==base,'远程出图配置的项目不符')
            NEED(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}',data['host']),'请检查 SSH 主机别名')
            NEED(Path(data['sshConfig']).is_absolute() and Path(data['sshConfig']).is_file(),'找不到配置的 SSH 文件')
            NEED(re.fullmatch(r'[A-Za-z0-9 ._-]{2,80}',data['gpu']),'请检查目标显卡')
            return data
    return None


def send(stream,obj):
    stream.write(json.dumps(obj,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')+b'\n')
    stream.flush()


def recv(stream):
    line=stream.readline(LIMIT)
    if not line or not line.endswith(b'\n'):
        raise ConnectionError('节点通信中断，请检查 SSH 与节点上的 Skill 版本')
    return json.loads(line)


BLOCK=256*1024
MAX_BYTES=4*1024**3


def prefix(path,size):
    h=hashlib.sha256()
    with path.open('rb') as src:
        while size:
            buf=src.read(min(BLOCK,size))
            if not buf:return None
            size-=len(buf)
            h.update(buf)
    return h.hexdigest()


def partial(dest):
    # Neither peer may supply a path. Only data in this job's private cache is eligible.
    part=dest.with_name(dest.name+'.partial')
    meta=dest.with_name(dest.name+'.resume')
    for f in (part,meta):
        NEED(not f.is_symlink() and (not f.exists() or (f.is_file() and f.stat().st_nlink==1)),
             '续传缓存须为本任务的普通文件')
    return part,meta


def offer(dest):
    part,meta=partial(dest)
    if not part.exists() or not meta.exists():return {}
    try:
        if meta.stat().st_size>256:return {}
        sha,length=json.loads(meta.read_bytes())
        pos=part.stat().st_size
        if (not isinstance(sha,str) or not re.fullmatch('[a-f0-9]{64}',sha)
                or type(length)!=int or not 0<pos<=length<=MAX_BYTES):return {}
        return dict(sha=sha,length=length,pos=pos,prefix=review.digest(part))
    except (OSError,ValueError,TypeError):
        return {}


def resume_set(cache):
    files={name:cache/name for name in BOARDS}
    for part in cache.glob('*.mp4.partial'):
        if re.fullmatch('[0-9a-f]{64}',part.name[:-12]):
            dest=part.with_suffix('')
            files[dest.stem]=dest
    return {k:v for k,dest in files.items() if (v:=offer(dest))}


def blob(stream,path,token,resume=None):
    sha=review.digest(path)
    length=path.stat().st_size
    pos=0
    if isinstance(resume,dict) and resume.get('sha')==sha and resume.get('length')==length:
        n=resume.get('pos')
        if type(n)==int and 0<n<=length and prefix(path,n)==resume.get('prefix'):
            pos=n
    send(stream,dict(file=token,sha=sha,length=length,offset=pos))
    with path.open('rb') as src:
        src.seek(pos)
        while buf:=src.read(BLOCK):
            view=memoryview(buf)
            while view:
                written=stream.write(view)
                if not written:raise ConnectionError('节点写入中断')
                view=view[written:]
    stream.flush()
    return pos


def receive(stream,header,dest):
    size=header['length']
    pos=header.get('offset',0)
    sha=header['sha']
    NEED(type(size) is int and 0<size<=MAX_BYTES and type(pos) is int and 0<=pos<=size,'远程文件大小或续传位置异常')
    NEED(isinstance(sha,str) and re.fullmatch('[a-f0-9]{64}',sha),'远程文件摘要异常')
    part,meta=partial(dest)
    if pos:
        have=offer(dest)
        NEED(have.get('sha')==sha and have['length']==size and have['pos']==pos,'本地断点已改变，请重试同一任务')
        print(f'续传已核对的前 {pos} / {size} 字节。',flush=True)
    else:
        # Discard a stale prefix before recording the new content identity.
        part.unlink(missing_ok=True)
        review.save(meta,[sha,size])
    left=size-pos
    read=getattr(stream,'read1',stream.read)
    with part.open('ab' if pos else 'xb') as f:
        while left:
            b=read(min(left,BLOCK))
            if not b:
                raise ConnectionError(f'传输中断，已保存 {size-left} / {size} 字节')
            f.write(b)
            left-=len(b)
    if part.stat().st_size!=size or review.digest(part)!=sha:
        part.unlink(missing_ok=True)
        meta.unlink(missing_ok=True)
        raise ConnectionError('传输校验失败，已移除损坏的断点')
    shotcache.install(part,dest)
    meta.unlink(missing_ok=True)
    return pos


def media_inputs(m,base,p,tmp):
    paths={}
    media={}
    for i,(raw,shot) in enumerate(zip(m['shots'],p['shots'])):
        if 'file' not in raw or raw.get('kind')=='canvas':
            continue
        src=(tmp/f'p{i}.png') if 'still' in shot else (base/raw['file']).resolve()
        NEED(src.is_file() and not src.is_symlink() and
             (src.is_relative_to(base) or src.is_relative_to(tmp)),'画面素材路径无效')
        token=review.digest(src)
        paths[token]=src
        media[str(i)]=dict(sha=token,clip=raw.get('clip'),crop=raw.get('crop'))
    if p['meta']['eventLogo']:
        src=tmp/'event-logo.png'
        media['logo']=review.digest(src)
        paths[media['logo']]=src
    return paths,media


def ssh(cfg):
    return ['ssh','-T','-o','BatchMode=yes','-o','ConnectTimeout=65','-o','ServerAliveInterval=15',
            '-o','ServerAliveCountMax=4','-F',cfg['sshConfig'],cfg['host'],
            r'python -B -X utf8 -u "%USERPROFILE%\.codex\skills\origincode-video\scripts\render_node.py"']


def dispatch(cfg,action,base=None,tmp=None,p=None,cache=None,media=None,paths=None):
    request=dict(action=action,series=review.digest(ROOT/'series.json'),gpu=cfg['gpu'])
    if base:
        request['job']=review.key([str(base),cfg['project']])
    if p:
        request.update(plan=p,media=media)
    print('专用渲染节点，必须使用',cfg['gpu'],'，不回退本机出图。',flush=True)
    # Reconnect only the read/render operation. Keep verified parts across disconnects.
    elapsed=time.monotonic()
    savings={}
    for retry in range(4):
        if p:
            request['resume']=resume_set(cache)
            request['have']=[f.stem for f in cache.glob('*.mp4') if re.fullmatch('[0-9a-f]{64}',f.stem) and shotcache.valid(f)]
        try:
            with sp.Popen(ssh(cfg),stdin=sp.PIPE,stdout=sp.PIPE) as proc:
                try:
                    send(proc.stdin,request)
                    while True:
                        msg=recv(proc.stdout)
                        if 'error' in msg:
                            raise ValueError('渲染节点：'+msg['error'])
                        if 'need' in msg:
                            token=msg['need']
                            NEED(token in paths,'节点请求了未声明的文件')
                            savings['up',token]=blob(proc.stdin,paths[token],token,msg.get('resume'))
                        elif 'file' in msg:
                            token=msg['file']
                            if token in BOARDS:
                                savings['down',token]=receive(proc.stdout,msg,cache/token)
                                shutil.copyfile(cache/token,tmp/token)
                            else:
                                NEED(re.fullmatch('[0-9a-f]{64}',token),'区段编号异常')
                                savings['down',token]=receive(proc.stdout,msg,cache/(token+'.mp4'))
                        elif 'done' in msg:
                            break
                        else:
                            raise ValueError('节点响应无效')
                    proc.stdin.close()
                    NEED(proc.wait(timeout=40)==0,'远程渲染结束异常')
                    if not p:
                        return
                    stats=msg['done']
                    NEED(cfg['gpu'].lower() in stats['device'].lower(),'没有得到指定显卡的出图凭据')
                    stats['transfer']=dict(reconnects=retry,resumedFiles=sum(1 for x in savings.values() if x),
                                           skippedBytes=sum(savings.values()))
                    stats['remoteTotalSeconds']=round(time.monotonic()-elapsed,2)
                    print('已校验远端画面。节点绘制与编码',stats['seconds'],'秒，含连接与传输',stats['remoteTotalSeconds'],'秒。',flush=True)
                    expected=[part[3] for part in shotcache.ranges(p,media,stats['signature'])]
                    NEED(stats['parts']==([] if action=='proof' else expected),'渲染区段与分镜不符')
                    packed=base64.b64decode(msg['samples'],validate=True)
                    unpack=zlib.decompressobj()
                    raw=unpack.decompress(packed, LIMIT)
                    NEED(unpack.eof and not unpack.unused_data,'取景数据过长或不完整')
                    return json.loads(raw),stats
                finally:
                    if proc.poll() is None:
                        proc.kill()
        except (ConnectionError,BrokenPipeError) as exc:
            if retry==3:
                raise ValueError('重连失败。已保留完整区段和未完成文件，恢复连接后重跑原命令。'+str(exc)) from exc
            print(f'{exc}。准备第 {retry+1} 次重连，核对断点并复用已完成区段。',flush=True)
            time.sleep(2**(retry+1))


@contextmanager
def render_slot():
    """Lease the Windows visual stage only. File transfers remain independent."""
    if sys.platform!='win32':
        yield
        return
    import ctypes as c
    from ctypes import wintypes as w
    kernel=c.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateMutexW
    create.argtypes=[c.c_void_p,w.BOOL,w.LPCWSTR]
    create.restype=w.HANDLE
    wait=kernel.WaitForSingleObject
    wait.argtypes=[w.HANDLE,w.DWORD]
    wait.restype=w.DWORD
    kernel.ReleaseMutex.argtypes=kernel.CloseHandle.argtypes=[w.HANDLE]
    handle=create(None,False,'Local\\OrigincodeVideoRenderSlot')
    if not handle:
        raise c.WinError(c.get_last_error())
    try:
        status=wait(handle,0)
        if status==258: # WAIT_TIMEOUT
            print('渲染节点正在出图，排队等候同一张显卡。',flush=True)
            status=wait(handle,1800000)
        # WAIT_ABANDONED also grants ownership after a crashed worker.
        NEED(status in (0,128),'等待渲染节点超时或失败，请检查节点并重试同一任务')
        try:
            yield
        finally:
            kernel.ReleaseMutex(handle)
    finally:
        kernel.CloseHandle(handle)


def worker(inp,out):
    import film
    a=recv(inp)
    film.verify()
    NEED(a['series']==review.digest(ROOT/'series.json'),'两端 Skill 版本不一致，先同步再出图')
    action=a['action']
    NEED(action in ('doctor','proof','preview','purge'),'节点不支持此动作')
    if action!='doctor':
        NEED(re.fullmatch('[a-f0-9]{64}',a['job']),'任务编号无效')
        root=Path(tempfile.gettempdir())/('ocv-cache-'+a['job'][:32])
        NEED(not root.is_symlink() and root.resolve().parent==Path(tempfile.gettempdir()).resolve(),'节点缓存路径异常')
        if action=='purge':
            if root.is_dir():
                NEED((root/'.owner').read_text('ascii')==a['job'],'不能清理其他任务')
                shutil.rmtree(root)
            send(out,dict(done=True))
            return
    os.environ['ORIGINCODE_GPU']=a['gpu']
    def select():
        load=''
        if sys.platform=='win32' and ('5070' in a['gpu'] or 'nvidia' in a['gpu'].lower()):
            load=film.run('nvidia-smi','--query-gpu=name,utilization.gpu,memory.used,memory.total','--format=csv,noheader')
            NEED(a['gpu'].lower() in load.lower(),'未找到目标 NVIDIA 显卡的负载')
        return film.device.select('chromium'),load
    if action=='doctor':
        engine,load=select()
        print(film.run('node',film.DIR/'render.mjs',*engine[1:],'--probe',timeout=80).strip(),flush=True)
        print('渲染节点母版与本机一致，预检通过。',flush=True)
        send(out,dict(done=True))
        return
    if root.exists():
        NEED((root/'.owner').read_text('ascii')==a['job'],'同名缓存不属于本次任务')
    else:
        root.mkdir()
        (root/'.owner').write_text(a['job'],encoding='ascii')
    p,media=a['plan'],a['media']
    def source(token):
        NEED(re.fullmatch('[a-f0-9]{64}',token),'画面文件摘要无效')
        path=root/(token+'.input')
        if not path.is_file() or path.is_symlink() or review.digest(path)!=token:
            send(out,dict(need=token,resume=offer(path)))
            h=recv(inp)
            NEED(h['file']==h['sha']==token,'素材与声明不符')
            receive(inp,h,path)
        return path
    with tempfile.TemporaryDirectory(dir=root) as stage:
        tmp=Path(stage)
        if 'logo' in media:
            shutil.copyfile(source(media['logo']),tmp/'event-logo.png')
        for i,s in enumerate(p['shots']):
            if str(i) not in media:
                continue
            spec=media[str(i)]
            src=source(spec['sha'])
            if 'frames' in s:
                count=film.prepare_clip(src,tmp,i,s,spec['clip'],spec['crop'])
                NEED(count>=s['frames'],'远程解码帧数偏少，请核对两端 FFmpeg 版本')
            else:
                NEED(s.get('still')==f'p{i}.png','静帧路径异常')
                shutil.copyfile(src,tmp/f'p{i}.png')
        review.save(tmp/'plan.json',p)
        # Serialize transfers, but overlap them with drawing the next shot.
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as queue:
            sends=[]
            def emit(token,path):
                sends.append(queue.submit(blob,out,path,token,a.get('resume',{}).get(token)))
            wait_start=time.monotonic()
            with render_slot():
                queue_seconds=round(time.monotonic()-wait_start,2)
                engine,load=select()
                samples,stats=shotcache.render(film,tmp,p,root,media,engine,action=='proof',emit,set(a['have']))
            stats['queueSeconds']=queue_seconds
            for future in sends:
                future.result()
        for name in BOARDS:
            blob(out,tmp/name,name,a.get("resume",{}).get(name))
        stats['loadBefore']=load.strip()
        raw=json.dumps(samples,separators=(',',':'),ensure_ascii=False).encode('utf8')
        NEED(len(raw)<LIMIT,'取景数据过长')
        send(out,dict(done=stats,samples=base64.b64encode(zlib.compress(raw)).decode('ascii')))


if __name__=='__main__':
    channel=sys.stdout.buffer
    # Retain the text wrapper so its binary stream stays open on Windows.
    original=sys.stdout
    sys.stdout=sys.stderr
    try:
        worker(sys.stdin.buffer,channel)
    except Exception as exc:
        send(channel,dict(error=str(exc)[:900]))
        sys.exit(1)
