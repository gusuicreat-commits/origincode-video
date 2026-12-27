"""Build an isolated review packet and validate the independent shot-by-shot verdict."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ('样图.jpg', '运镜.jpg', '试听.m4a', '审片单.json', '审片说明.md')
REPLY = '审片意见.json'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for buf in iter(lambda: stream.read(1024*1024), b''):
            h.update(buf)
    return h.hexdigest()


def key(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def version(m, base, plan, audio, engine):
    # Include actual source bytes, output audio, geometry, captions, credits and engine,
    # but no personal paths, account details, camera rationale or prompt in the packet.
    media = {s['file']:digest(base/s['file']) for s in m['shots'] if 'file' in s}
    return key([m, plan, media, digest(audio), digest(ROOT/'series.json'),
                engine[0], engine[1] if engine[0]=='webkit' else 'shared'])


def longest(values):
    return max((len(list(g)) for ok,g in itertools.groupby(values) if ok), default=0)


def observations(shot, samples, subtitles=(), start=0):
    notes, hard = [], []
    if shot['kind']=='film':
        return notes, hard
    need(isinstance(samples,list) and len(samples)==31, '缺少取景检测数据，请重新预览')
    if shot['kind']=='screen':
        if longest([s>=40 for s in samples])>=4:
            notes.append(f'近正视特写一侧可能露出背景，最大约 {max(samples)} px，请对照横移终点与关键内容')
        return notes, hard
    parts = shot['objects']
    if not any(frame['visible'] for frame in samples):
        hard.append('整镜未检测到画幅内、地面上的模型，请核对父级、显隐、位置与机位')
    elif longest([not frame['visible'] for frame in samples])>=8:
        notes.append('超过约四分之一镜头连续看不到模型，请判断是否有意留空')
    if min(f['buried'] for f in samples)>0:
        notes.append('有构件一直位于地面下，请核实支点与连接')
    items = [p for p in parts if p['shape']!='group']
    if items and all(p.get('text') or p['shape']=='person' for p in items):
        notes.append('当前由字牌或配角组成，遮住文字后能否讲清项目特有关系？')
    if not any('draw' in p or 'window' in p or any(isinstance(p.get(k),list)
               and isinstance(p[k][0],list) for k in ('at','rot','scale')) for p in parts):
        notes.append('构件静止，请判断造型和摄影能否独立解释功能')
    for i, part in enumerate(parts):
        for kind, field in (('t','text'),('c','caption')):
            if field not in part:
                continue
            word = part[field]
            values = [frame['ink'].get(kind+str(i),0) for frame in samples]
            peak = max(values)
            span = longest([v>=24 for v in values])*shot['d']/31
            label = f'构件 {i+1}「{word}」'
            if not peak:
                notes.append(label+'未完整入画，可能被挡、背向、隐藏或标注冲突')
            elif peak<24 or span<.55:
                notes.append(label+f'最大约 {peak} px，连续可读约 {span:.1f} 秒，核对手机可读性')
            cues=[l for l in subtitles if len(word)>=2 and word in l['s']]
            audible=[v for j,v in enumerate(values) if any(l['b']<=start+shot['d']*j/30<l['e'] for l in cues)]
            if peak and audible and max(audible)<24:
                notes.append(label+'对应字幕出现时未见清晰文字，复核是否提前移出')
            elif peak and not any(values[-5:]) and 'window' not in part:
                notes.append(label+'收尾不再完整可见，确认关键信息已读完')
    return notes, hard


def packet(out, plan, samples, revision):
    dest = out/'审片'
    dest.mkdir(exist_ok=False)
    for file in EVIDENCE[:3]:
        shutil.copyfile(out/file, dest/file)
    shutil.copyfile(ROOT/'references/reviewer.md',dest/'审片说明.md')
    meta = plan['meta']
    form = {'类型':'', '片头片尾':'', '试听':'', '逐镜':[]}
    card = {'工程指纹':revision, '片名':meta['name'], '作者':meta.get('author','不署名'),
            '赛事':meta['badge'], '年份':meta['year'], '主办方':meta['organizer'],
            '标志':bool(meta['eventLogo']), '模拟':meta['simulated'], '逐镜':[]}
    need(len(samples)==len(plan['shots']), '逐镜检查数量不符')
    for i, (shot, frame) in enumerate(zip(plan['shots'],samples),1):
        a = plan['HEAD']+shot['a']
        b = a+shot['d']
        lines = [f"{l['b']:.2f} {l['s']}" for l in plan['SUB'] if a<=l['b']<b]
        notes, hard = observations(shot,frame,plan['SUB'],a)
        for msg in hard+notes:
            print(f'镜头 {i} 画面复核：{msg}')
        card['逐镜'].append({'镜号':i,'类型':shot['kind'],'起':round(a,3),'止':round(b,3),
                              '字幕':lines,'提醒':notes,'必须修复':hard})
        form['逐镜'].append({'镜号':i,'秒':None,'结论':'','所见':'','修改':''})
    save(dest/'审片单.json',card)
    form['版本'] = key([digest(dest/f) for f in EVIDENCE])
    save(dest/'空表.json',form)
    print(f'请交独立审片者逐镜看图、听音并填写意见：{dest}')


def judge(folder, expected=None):
    def load(file):
        p=folder/file
        need(p.is_file() and not p.is_symlink(), f'缺少 {file}，请先预览并完成独立审片')
        return json.loads(p.read_bytes())
    def words(text):
        return isinstance(text,str) and 6<=len(text.strip())<=380 and not any(x in text for x in ('【','】','待填写'))
    card, reply = load('审片单.json'), load(REPLY)
    need(isinstance(card,dict) and isinstance(reply,dict),'请使用空表结构填写')
    need(expected is None or card.get('工程指纹')==expected, '分镜、署名、赛事、素材、音轨或引擎有变，请重新预览并独立复审')
    need(reply.get('版本')==key([digest(folder/f) for f in EVIDENCE]), '审片意见与当前样图、运镜、试听或审片单不匹配，请重新审片')
    need(reply.get('类型') in ('独立AI','独立人工'), '请交另一位 AI 或独立人工审片，不能把自检写成独审')
    need(words(reply.get('试听')) and words(reply.get('片头片尾')), '请实际听音并核对片头片尾，分别写下观察结果')
    rows = reply.get('逐镜')
    need(isinstance(rows,list) and len(rows)==len(card['逐镜']) and 8<=len(rows)<=12, '审片意见漏镜或重复，请逐镜填全')
    fixes = []
    for i,(shot,row) in enumerate(zip(card['逐镜'],rows),1):
        need(isinstance(row,dict) and type(row.get('镜号')) is int and shot['镜号']==row['镜号']==i, f'请按顺序填写镜头 {i}')
        t = row.get('秒')
        need(type(t) in (int,float) and shot['起']<=t<shot['止'], f'镜头 {i} 请填写本镜内的全片秒数')
        need(row.get('结论') in ('通过','返工') and words(row.get('所见')),f'镜头 {i} 请填通过或返工，并写下具体画面依据')
        fixes.extend(f'镜头 {i}：{msg}' for msg in shot['必须修复'])
        if row['结论']=='返工':
            need(words(row.get('修改')), f'镜头 {i} 请写明如何修改')
            fixes.append(f"镜头 {i}，{t} 秒：{row['所见']} → {row['修改']}")
    need(not fixes, '需返工，修正后请重新预览与复审：\n'+'\n'.join(fixes))
    print(f"{reply['类型']}审片通过，共 {len(rows)} 镜。")
    return reply


if __name__=='__main__':
    ap=argparse.ArgumentParser(description='检查独立审片回执，按镜号列出返工意见')
    ap.add_argument('folder',type=Path)
    try:
        judge(ap.parse_args().folder)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit('请修正：'+str(exc))
