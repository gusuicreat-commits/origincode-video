"""Validate a job-local Canvas drawing without executing it in the host process."""
import hashlib
import re
import subprocess


def source(path):
    if path.suffix.lower() != '.js' or path.stat().st_size > 262144:
        raise ValueError('canvas 的 file 指向本任务内的 UTF-8 .js 文件，单镜最多 256 KiB')
    code = path.read_text(encoding='utf-8-sig')
    if not re.search(r'\bdraw\b', code):
        raise ValueError('请在单文件中定义 function draw(g,t,d)，详见 references/canvas.md')
    if re.search(r'sk-[A-Za-z0-9_-]{16,}', code):
        raise ValueError('二维绘图脚本中疑似含有私密令牌，请移除')
    return code


def validate(path):
    code = source(path)
    try:
        proc = subprocess.run(['node', '--input-type=commonjs', '--check'],
                              input=('"use strict";\n'+code).encode(), capture_output=True, timeout=8)
    except subprocess.TimeoutExpired as e:
        raise ValueError('二维脚本语法检查超时，请简化文件') from e
    if proc.returncode:
        lines = proc.stderr.decode('utf8', errors='replace').splitlines()
        cause = next((s for s in lines if 'SyntaxError' in s), '请检查括号与字符串')
        m = re.search(r':(\d+)', lines[0] if lines else '')
        loc = '第 '+str(max(1,int(m[1])-1))+' 行' if m else ''
        raise ValueError(f'{path.name} {loc}脚本语法错误，{cause[:180]}')
    return hashlib.sha256(code.encode()).hexdigest()


def observations(shot, samples, start):
    notes, hard = [], []
    if len({row['hash'] for row in samples}) == 1:
        notes.append('动作表达 · 31 个采样点未见变化，核对是否有意定格及时间参数 t')
    if all(r['blank'] for r in samples):
        hard.append('二维场景全程仅有单色或透明画面，请检查 draw 的绘制范围和时间')
    if any(r['transparent'] for r in samples):
        notes.append('二维画面有透明背景，已衬黑底，核对是否需要自己铺底')
    for field, msg in [('clipped','绘制文字出画'),('covered','绘制文字可能被母版遮挡'),
                       ('small','小字在手机上可能难辨')]:
        hits = [(j,r[field]) for j,r in enumerate(samples) if r.get(field)]
        if hits:
            j,word=hits[len(hits)//2]
            notes.append(f'{msg} · 约 {start+j*shot["d"]/30:.2f} 秒「{word}」，请核对是否影响关键内容')
    for i, f in enumerate(shot.get('focus',[])):
        lo,hi = f.get('during',[0,1])
        hits = [(j,r['mask'][i]) for j,r in enumerate(samples) if lo<=j/30<=hi]
        if hits:
            j,v=max(hits,key=lambda x:x[1])
            if v>=12:
                notes.append(f'约 {start+j*shot["d"]/30:.2f} 秒，二维重点 {i+1} 约 {v}% 与包装重叠')
    return notes,hard

