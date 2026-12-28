"""Validate series narration, including exact offline transfers of a previously recorded job."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import wave

LIVE = Path(__file__).with_name("live.mjs")
INDEX = 'series-cache.json'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def generate(items, folder, record=False, index=False, limit=0):
    if type(limit) is not int or not 0 <= limit <= 12 or (limit and not record):
        raise ValueError('仅 record 可传入本次配音授权上限，范围为 0 至 12 段')
    if folder.is_symlink():
        raise ValueError("配音目录请用任务目录内的普通文件夹")
    lines = [''.join(s['say']) for s in items]
    payload = json.dumps(lines, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    receipt = folder/INDEX
    if receipt.is_symlink():
        raise ValueError("请用任务目录中的原声索引文件")
    portable = not (index or record) and receipt.is_file()
    if portable:
        # Offline consistency check, not proof of authorship. Use only trusted local jobs.
        table = json.loads(receipt.read_bytes())
        if (not isinstance(table, dict) or table.get('v') != 1 or
                table.get('lines') != digest(payload) or not isinstance(table.get('files'), list)):
            raise ValueError('台词或录音顺序有变，请在有原音色的电脑重新 record。')
        out = []
        for i, entry in enumerate(table['files'], 1):
            if not isinstance(entry, dict) or not re.fullmatch(r'[0-9a-f]{24}\.wav', entry.get('name', '')):
                raise ValueError(f'镜头 {i} 的原声索引异常')
            p = folder/entry['name']
            if p.is_symlink() or not p.is_file() or digest(p.read_bytes()) != entry.get('sha256'):
                raise ValueError(f'镜头 {i} 的原声缺失或有变，请恢复原缓存或由录音机重新 record。')
            out.append(p)
    else:
        # Only the original voice client may record or create the initial transfer index.
        args = ['node', LIVE, 'record' if record else 'cached', folder, str(limit)]
        proc = sp.run(args, input=payload, stdout=sp.PIPE, timeout=420)
        if proc.returncode:
            raise ValueError('原工程的配音流程未完成，请按上方提示处理。保留 .live 以便续录。')
        out = [Path(p) for p in json.loads(proc.stdout)]
    if len(out) != len(items):
        raise ValueError('旁白数量与镜头数不符')
    for i, p in enumerate(out, 1):
        if p.resolve().parent != folder.resolve() or p.is_symlink():
            raise ValueError(f'镜头 {i} 的配音文件路径异常')
        try:
            with wave.open(str(p)) as w:
                if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 24000):
                    raise ValueError('配音采样规格不对')
                size = w.getnframes()
                if len(w.readframes(size)) != size*2:
                    raise ValueError('录音不完整')
        except (OSError, ValueError, wave.Error, EOFError) as e:
            raise ValueError(f'镜头 {i} 缓存无效，移开该段文件再补录。{e}')
    if index or record:
        from tempfile import NamedTemporaryFile
        content = dict(v=1, lines=digest(payload),
                       files=[dict(name=p.name, sha256=digest(p.read_bytes())) for p in out])
        with NamedTemporaryFile('w', encoding='utf-8', dir=folder, delete=False) as tmp:
            json.dump(content, tmp, indent=2)
        Path(tmp.name).replace(receipt)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--index', type=Path, help='为旧版 film.json 的已核对配音建立离线校验记录')
    story = parser.parse_args().index
    if story is None:
        sys.exit(sp.run(['node', LIVE, 'doctor']).returncode)
    try:
        story = story.resolve()
        shots = json.loads(story.read_bytes())['shots']
        generate(shots, story.parent/'.live', index=True)
        print(f'已核对 {len(shots)} 段原声，可随任务目录离线复用。')
    except (OSError, KeyError, ValueError, TypeError, sp.SubprocessError) as exc:
        sys.exit('请修正：'+str(exc))
