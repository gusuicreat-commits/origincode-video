"""Build the shot brief and verify the downloaded AI footage. No network or charging here."""
import hashlib, json, subprocess as sp
from pathlib import Path

def prompt(m):
    scene=m.get('opening')
    if not isinstance(scene,str) or not 20<=len(scene)<=580:
        raise ValueError('opening 请写 20 到 580 字的真人场景，包括地点、人物、一个具体动作和结果。')
    return ('5秒写实真人短片，横屏16:9。'+scene.strip()+
            '脸部位于画面上半部，留出下方空间后期加字幕。真实纪实摄影，柔和自然光，正常肤色，真实衣料和皮肤纹理。'
            '无对白，无配乐，无屏幕文字，无字幕，无品牌标志，不切镜，不要动画。')

def digest(b):return hashlib.sha256(b).hexdigest()
def brief(m,base):
    text=prompt(m)
    (base/'开场提示词.txt').write_text(text,encoding='utf8')
    if (base/'开场.mp4').exists():
        try:
            check(m,base)
            print('开场原片与记录匹配，直接复用，无需生成或重复绑定。')
        except ValueError as exc:
            print('已有开场，请核对来源和绑定，勿重复提交。',exc)
    else:
        print('缺少开场，已写好开场提示词。先核对下载与生成记录，确需生成时按入口授权规则处理。')
    return text

def check(m,base,bind=False):
    src=base/'开场.mp4'
    if not src.is_file() or src.is_symlink():
        raise ValueError('缺少开场.mp4。先核对已有结果，按真人开场流程取得原片，再运行 bind。')
    q=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
                       'stream=width,height,duration:format=duration','-of','json',src])
    info=json.loads(q)
    if not info.get('streams'):raise ValueError('开场视频无画面')
    v=info['streams'][0]
    w,h=v['width'],v['height']
    length=float(v.get('duration') or info['format']['duration'])
    if w<1120 or h<630 or not 1.66<=w/h<=1.90 or not 4.80<=length<=12.0:
        raise ValueError(f'实际开场为 {w}×{h}、{length:.2f} 秒，请用约 5 秒的高清横屏下载原件，勿录制网页。')
    evidence={'provider':'即梦','model':'即梦视频模型 1.0','input':digest(prompt(m).encode()),
              'sha256':digest(src.read_bytes()),'size':[w,h],'duration':length}
    rec=base/'开场记录.json'
    if bind:
        if rec.is_file():
            before=json.loads(rec.read_text(encoding='utf-8-sig'))
            if before.get('input')!=evidence['input'] and before.get('sha256')==evidence['sha256']:
                raise ValueError('开场描述已变但视频没换。请还原对应描述或选用本次新生成的原片。')
        raw=sp.check_output(['ffmpeg','-v','error','-i',src,'-an','-vf','fps=4,scale=160:90:flags=area,format=gray','-f','rawvideo','-'])
        n=160*90
        changes=[sum(abs(a-b)>9 for a,b in zip(raw[i:i+n],raw[i+n:i+2*n]))/n for i in range(0,len(raw)-n,n)]
        if not changes or sum(x>.009 for x in changes)<len(changes)*.5:
            raise ValueError('开场接近静止，请核对是否下成了图片或空视频。')
        sp.run(['ffmpeg','-v','error','-y','-i',src,'-an','-vf',f'fps={6/length},scale=512:288,tile=2x3','-frames:v','1','-q:v','2',base/'开场六帧.jpg'],check=True)
        rec.write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        print('已绑定生成短片，请审看开场六帧.jpg 中的真人、动作和场景。')
    elif not rec.is_file() or json.loads(rec.read_text(encoding='utf-8-sig'))!=evidence:
        raise ValueError('开场记录、提示词与视频不对应。确认本项目生成结果后再执行 bind。')
    return [0,round(min(5.18,length),3)]

