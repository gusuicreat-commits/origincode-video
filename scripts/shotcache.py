"""Cache short proofs and independently encoded shots. No creative decisions here."""
import concurrent.futures as futures
import json
import math
from pathlib import Path
import shutil
import sys
from time import monotonic

import review


def ranges(p, media, renderer):
    """Every input visible at a cut is included. The intro blends into shot 1,
    and shot 1 continues behind the red wipe at the beginning of shot 2."""
    shots = p['shots']
    base = review.key([review.digest(review.ROOT/'series.json'), renderer, p['meta'],
                       p['HEAD'],p['LEN'],p['BODY'],p['nameAt'],len(shots)])
    cuts = [0,round((p['HEAD']-.3)*30)]
    cuts += [round((p['HEAD']+s['a'])*30) for s in shots[1:]]
    cuts += [round((p['HEAD']+p['nameAt'])*30),p['N']]
    for n,(start,end) in enumerate(zip(cuts,cuts[1:])):
        overlap = [s for s in p['SUB'] if s['b']*30 < end and s['e']*30 > start]
        visible = [n-1] if 1<=n<=len(shots) else []
        if n==2:
            visible.append(0)
        inputs = [(i,shots[i],media.get(str(i))) for i in visible]
        token = review.key([base,n,start,end,inputs,overlap])
        yield (n,start,end,token)


def valid(path):
    try:
        stamp = path.with_suffix(path.suffix+'.sha256')
        return (not path.is_symlink() and path.is_file() and path.stat().st_size>0
                and not stamp.is_symlink() and stamp.read_text('ascii')==review.digest(path))
    except (OSError,UnicodeError):
        return False


def install(source,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    source.replace(dest)
    stamp = dest.with_suffix(dest.suffix+'.sha256')
    if stamp.is_symlink():
        raise ValueError('缓存校验文件不能是链接')
    stamp.write_text(review.digest(dest),encoding='ascii')


def pictures(p):
    full = [2.5,6.34,*[p['HEAD']+s['a']+s['d']*r for s in p['shots'] for r in (.36,.8)],
            p['BODY']-1.3,p['LEN']-1.5]
    poses = [p['HEAD']+s['a']+s['d']*r for s in p['shots'] for r in (.1,.4,.7,.9)]
    return [[round(t*30) for t in row] for row in (full,poses)]


def proof(parts,tmp,p,cache,readout,ff):
    full,poses = pictures(p)
    frames = sorted(set(full+poses))
    paths = {}
    for _,start,end,token in parts:
        for n in frames:
            if start<=n<end:
                paths[n]=cache/(token+'-'+str(n)+'.jpg')
    sight = cache/(review.key([k for _,_,_,k in parts])+'.json')
    dirty = [n for n in frames if not valid(paths[n])]
    if not dirty and not valid(sight):
        dirty = frames[:1]
    if dirty:
        sample=tmp/'sample'
        readout(sample,','.join(map(str,dirty)))
        for n in dirty:
            install(sample/f'{n:05d}.jpg',paths[n])
        install(sample/'sight.json',sight)
    for pos,seq,fmt in (('样图',full,f'scale=324:576,tile=5x{math.ceil(len(full)/5)}'),
                        ('运镜',poses,f'crop=1080:608:0:650,scale=480:270:flags=lanczos,tile=4x{len(p["shots"])}')):
        for i,n in enumerate(seq):
            shutil.copyfile(paths[n],tmp/f'{pos}{i:02d}.jpg')
        ff('-i',tmp/(pos+'%02d.jpg'),'-vf',fmt,'-q:v','2','-frames:v','1',tmp/(pos+'.jpg'))
    print(f'排版检查共 {len(frames)} 帧，本次出图 {len(dirty)} 帧，复用 {len(frames)-len(dirty)} 帧。',flush=True)
    return json.loads(sight.read_bytes()),len(dirty)


def render(film,tmp,p,cache,media,engine,quick,emit,client_has=()):
    started=monotonic()
    if cache.is_symlink():
        raise ValueError('缓存目录不能是链接')
    cache.mkdir(exist_ok=True,parents=True)
    if engine[0]=='webkit':
        film.run('swiftc','-Onone','-suppress-warnings',film.DIR/'render.swift','-o',tmp/'render')
    with film.server(tmp) as port,film.renderer(tmp,port,engine) as readout:
        gpu=getattr(readout,'gpu',engine[1] if engine[0]=='webkit' else '')
        signature=(sys.platform,engine[0],gpu,getattr(readout,'version',''))
        parts=list(ranges(p,media,signature))
        samples,count=proof(parts,tmp,p,cache,readout,film.ff)
        stats=dict(device=gpu,signature=signature,proofFrames=count,redrawn=[],frames=0,parts=[])
        if not quick:
            def encode(piece):
                n,start,end,token=piece
                dest=cache/(token+'.mp4')
                if token in client_has:
                    return 0
                if valid(dest):
                    emit(token,dest)
                    return 0
                folder=tmp/f'frames{n}'
                readout(folder,f'{start}-{end-1}')
                film.ensure(len(list(folder.glob('*.jpg')))==end-start,'出图缺帧')
                target=tmp/(token+'.mp4')
                film.ff('-framerate',30,'-start_number',start,'-i',folder/'%05d.jpg','-frames:v',end-start,
                        '-c:v','libx264','-threads',4,'-preset','medium','-crf',17,'-pix_fmt','yuv420p',target)
                shutil.rmtree(folder)
                install(target,dest)
                emit(token,dest)
                return end-start
            workers=1 if shutil.disk_usage(tmp).free<400*1024**2 else 2
            with futures.ThreadPoolExecutor(max_workers=workers) as pool:
                for item,size in zip(parts,pool.map(encode,parts)):
                    n,start,end,token=item
                    stats['parts'].append(token)
                    if size:
                        stats['redrawn'].append(n)
                        stats['frames']+=size
                    print(f"区段 {n} / {len(parts)-1}，帧 {start}–{end-1}，"+('新渲染' if size else '复用'),flush=True)
    stats['seconds']=round(monotonic()-started,2)
    stats['totalFrames']=p['N']
    return samples,stats


def assemble(tmp,cache,stats):
    lines=[]
    for i,token in enumerate(stats['parts']):
        path=cache/(token+'.mp4')
        if not valid(path):
            raise ValueError(f'第 {i} 段缓存缺失或损坏，请重试预览，仅补未通过校验的段')
        name=f'seg{i}.mp4'
        shutil.copyfile(path,tmp/name)
        lines.append(f"file '{name}'\n")
    (tmp/'list.txt').write_text(''.join(lines),encoding='utf-8')
    print(f"整片共 {stats['totalFrames']} 帧，新渲染 {stats['frames']} 帧，复用 {stats['totalFrames']-stats['frames']} 帧。",flush=True)
