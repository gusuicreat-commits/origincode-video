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


def signature(data):
    # Compare only properties preserved by film.prep, including the creative work.
    keys = ("kind", "label", "camera", "objects", "note", "tap", "crop", "curve")
    return [{k: s.get(k) for k in keys} for s in data["shots"]]


def jobs(root):
    tasks, outputs = [], []
    for folder in locations(root):
        f, vid, t = folder/"film.json", folder/"成片.mp4", folder/"时间轴.json"
        try:
            if f.is_file() and not f.is_symlink():
                j = read(f)
                if (folder/"开场记录.json").is_file() and (folder/".live").is_dir():
                    tasks.append((f, j["name"], signature(j)))
            if vid.is_file() and not vid.is_symlink() and vid.stat().st_size and t.is_file() and not t.is_symlink():
                plan = read(t)
                outputs.append((vid.stat().st_mtime, vid, plan["meta"]["name"], signature(plan), plan["LEN"]))
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            continue
    count = 0
    for _, vid, name, shots, length in sorted(outputs, key=lambda x:x[0], reverse=True):
        for f, title, track in tasks:
            if title != name or shots != track:
                continue
            print(f"{name} | {len(shots)} 镜 | {length} 秒 | {f.relative_to(root)} → {vid.relative_to(root)}")
            count += 1
            if count == 3:
                break
        if count == 3:
            break
    if count:
        print("按成片时间倒序。核对功能后选最新匹配工程，交给 retake.py 校验，读取新稿即可。")
    else:
        print("两层内未匹配到成片。若项目另有制作目录，请在该处再查并核对已有素材。")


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
