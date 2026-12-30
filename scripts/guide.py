"""Short, read-only lookups for project evidence, cue times and directing notes."""
import argparse
import json
import re
import sys
from pathlib import Path

TOPICS = dict(art="art-direction", camera="cinematography", motion="animation")
REFS = Path(__file__).resolve().parents[1] / "references"


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def locations(root):
    # Read direct projects and one level of grouped production folders.
    skip = {"node_modules", "dist", "build", "vendor", "venv", "target"}
    def children(folder):
        for p in folder.iterdir():
            if not p.name.startswith(".") and p.name not in skip and not p.is_symlink() and p.is_dir():
                yield p
    yield root
    for folder in children(root):
        yield folder
        try:
            yield from children(folder)
        except OSError:
            continue


def signature(data,base=None):
    # Compare only properties preserved by film.prep, including the creative work.
    keys = ("kind", "label", "camera", "objects", "note", "tap", "crop", "curve")
    rows=[{k: s.get(k) for k in keys} for s in data["shots"]]
    for row,shot in zip(rows,data['shots']):
        if row['kind']=='canvas':
            if base is None:
                row['canvasSource']=shot.get('canvasSource')
            else:
                p=(base/shot.get('file','')).resolve()
                if p.is_relative_to(base.resolve()) and p.is_file() and p.stat().st_size<=262144:
                    row['canvasSource']=p.read_text(encoding='utf-8-sig')
    return rows


def jobs(root):
    tasks, outputs = [], []
    def match(directory):
        t = directory/"时间轴.json"
        if not t.is_file() or t.is_symlink():
            return
        for name in ("成片.mp4","待审样片.mp4"):
            vid = directory/name
            if vid.is_file() and not vid.is_symlink() and vid.stat().st_size:
                plan = read(t)
                outputs.append((vid.stat().st_mtime, vid, plan["meta"]["name"], signature(plan), plan["LEN"]))
    for folder in locations(root):
        f = folder/"film.json"
        try:
            if f.is_file() and not f.is_symlink():
                j = read(f)
                first=(j.get('shots') or [{}])[0]
                ready=(first.get('kind') in ('canvas','model') or
                       first.get('kind')=='film' and (first.get('ai') is False or (folder/"开场记录.json").is_file()))
                if ready and (folder/".live").is_dir():
                    tasks.append((f, j["name"], signature(j,folder)))
                    for preview in folder.glob('预览*'):
                        if preview.is_dir() and not preview.is_symlink():
                            match(preview)
            match(folder)
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            continue
    seen = set()
    for _, vid, name, shots, length in sorted(outputs, key=lambda x:x[0], reverse=True):
        for f, title, track in tasks:
            if title != name or shots != track or f in seen:
                continue
            status = '待审，仅供复用素材' if vid.name=='待审样片.mp4' else '成片'
            print(f"{name} | {status} | {len(shots)} 镜 | {length:.2f} 秒 | {f.relative_to(root)} → {vid.relative_to(root)}")
            seen.add(f)
            if len(seen) == 3:
                break
        if len(seen) == 3:
            break
    if seen:
        print("按视频时间倒序。每次制作均用 retake.py 从匹配工程另建任务，自主重做画面，新片重新独审。即便署名相同也不能接着审旧片、改动旧回执或直接交旧片。仅明确要求续做或补审时例外。")
    else:
        print("两层内未匹配到成片或待审样片。若另有制作目录，请在该处再查并核对已有素材。")


def timing(p):
    data = read(p/"时间轴.json" if p.is_dir() else p)
    print(f"全片 {data['LEN']} 秒。每行是镜号、画面起止、各句开始秒和字幕。")
    for i, shot in enumerate(data["shots"], 1):
        a = data["HEAD"] + shot["a"]
        b = a + shot["d"]
        subs = [f"{s['b']:.2f} {s['s']}" for s in data["SUB"] if a <= s["b"] < b]
        print(f"{i:02d} {shot['kind']} {a:.2f}–{b:.2f} | " + " / ".join(subs))


def section(topic, index):
    raw = (REFS/(TOPICS[topic]+".md")).read_text(encoding="utf-8")
    parts = re.split(r"(?m)(?=^## )", raw)[1:]
    if not index:
        print("\n".join(f"{i} {part.splitlines()[0][3:]}" for i,part in enumerate(parts,1)))
    elif index.isdecimal() and 1 <= int(index) <= len(parts):
        print(parts[int(index)-1].strip())
    else:
        raise ValueError(f"章节号请填 1 到 {len(parts)}，省略可查看目录。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["jobs", "time", *TOPICS])
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    try:
        if args.mode == "jobs":
            jobs(Path(args.value or ".").resolve())
        elif args.mode == "time":
            timing(Path(args.value or "."))
        else:
            section(args.mode, args.value)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit("请核对路径、文件格式或章节号。" + str(exc))
