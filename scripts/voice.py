"""Live voice bridge. The job sees WAV files only, never a credential."""
import json, subprocess as sp, sys, wave
from pathlib import Path

LIVE=Path(__file__).with_name("live.mjs")
def generate(items,folder,record=False):
    if folder.is_symlink():
        raise ValueError("配音目录请用任务目录内的普通文件夹")
    args=['node',LIVE,'record' if record else 'cached',folder]
    # The model receives narration only. No project files, paths or screenshots.
    proc=sp.run(args,input=json.dumps([''.join(s['say']) for s in items],ensure_ascii=False),
                text=True,stdout=sp.PIPE,timeout=420)
    if proc.returncode:
        raise ValueError('原工程的配音流程未完成，请按上方提示处理。保留 .live 以便续录。')
    out=[Path(p) for p in json.loads(proc.stdout)]
    if len(out)!=len(items):raise ValueError('旁白数量与镜头数不符')
    for i,p in enumerate(out,1):
        if p.resolve().parent!=folder.resolve() or p.is_symlink():
            raise ValueError(f'镜头 {i} 的配音文件路径异常')
        try:
            with wave.open(str(p)) as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,24000):
                    raise ValueError('配音采样规格不对')
                size=w.getnframes()
                if len(w.readframes(size))!=size*2:raise ValueError('录音不完整')
        except (OSError,ValueError,wave.Error,EOFError) as e:
            raise ValueError(f'镜头 {i} 缓存无效，移开该段文件再补录。{e}')
    return out
if __name__=='__main__':
    sys.exit(sp.run(['node',LIVE,'doctor']).returncode)
