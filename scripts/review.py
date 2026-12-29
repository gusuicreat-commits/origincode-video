"""Build an isolated review packet and validate the independent shot-by-shot verdict."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import sys
import visibility

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ('样图.jpg', '运镜.jpg', '试听.m4a', '细节上.jpg', '细节下.jpg', '待审样片.mp4')
EVIDENCE = MEDIA + ('审片单.json', '审片说明.md')
REPLY = '审片意见.json'


class Pending(ValueError):
    """Evidence unavailable. No automatic rework or final release."""


class Rework(ValueError):
    """Specific defects reported, even if other checks remain pending."""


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
    notes,hard=visibility.inspect(shot,samples,start)
    if shot['kind']=='screen':
        samples=[d['gap'] if isinstance(d,dict) else d for d in samples]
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


def diagnose(plan,samples,out):
    rows=[]
    need(len(samples)==len(plan['shots']),'取景检测数据不完整')
    for i,(shot,data) in enumerate(zip(plan['shots'],samples),1):
        notes,hard=observations(shot,data,plan['SUB'],plan['HEAD']+shot['a'])
        if hard or notes:
            rows.append({'镜号':i,'提醒':notes,'必须修复':hard})
            for msg in hard+notes:
                print(f'镜头 {i} '+('必须修复' if msg in hard else '仅供复核')+'：'+msg)
    save(out/'快检.json',rows)
    if any(row['必须修复'] for row in rows):
        raise ValueError('快检有明确缺陷，查看快检.json 与运镜图，先修复再预览')


def detail_boards(out,plan,ff):
    """Two images, two readable action instants per shot, decoded from the actual draft."""
    half=(len(plan['shots'])+1)//2
    for index,name in enumerate(('细节上.jpg','细节下.jpg')):
        items=plan['shots'][index*half:(index+1)*half]
        frames=[round((plan['HEAD']+s['a']+s['d']*r)*30) for s in items for r in (.50,.94)]
        select='+'.join(f'eq(n\\,{n})' for n in frames)
        ff('-i',out/'待审样片.mp4','-an','-vf',f'select={select},crop=1080:608:0:650,scale=720:406:flags=lanczos,tile=2x{len(items)}',
           '-frames:v','1','-q:v','2',out/name)


def packet(out, plan, samples, revision):
    dest = out/'审片'
    dest.mkdir(exist_ok=False)
    for file in MEDIA:
        shutil.copyfile(out/file, dest/file)
    shutil.copyfile(ROOT/'references/reviewer.md',dest/'审片说明.md')
    meta = plan['meta']
    form = {'类型':'', '片头片尾':'', '听审':'', '试听':'', '连续播放':'', '播放观察':'', '逐镜':[]}
    half=(len(samples)+1)//2
    card = {'工程指纹':revision,'母版版本':digest(ROOT/'series.json'), '细节图':f'上图第 1–{half} 镜，下图第 {half+1}–{len(samples)} 镜。每行中段、收尾。', '片名':meta['name'], '作者':meta.get('author','不署名'),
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
        form['逐镜'].append({'镜号':i,'秒':round(round((a+shot['d']*.50)*30)/30,3),'结论':'','所见':'','修改':''})
    save(dest/'审片单.json',card)
    form['版本'] = key([digest(dest/f) for f in EVIDENCE])
    save(dest/'空表.json',form)
    print(f'请交独立审片者逐镜看图、听音并连续观看样片。未核验的项目填待核验。目录 {dest}')


def evidence(folder):
    for f in EVIDENCE:
        need((folder/f).is_file() and not (folder/f).is_symlink(), f'缺少审片材料 {f}，请重新预览')
    return key([digest(folder/f) for f in EVIDENCE])


def judge(folder, expected=None):
    def load(file):
        p=folder/file
        need(p.is_file() and not p.is_symlink(), f'缺少 {file}，请先预览并完成独立审片')
        return json.loads(p.read_bytes())
    def words(text):
        return isinstance(text,str) and 6<=len(text.strip())<=380 and not any(x in text for x in ('【','】','待填写'))
    card, reply = load('审片单.json'), load(REPLY)
    need(isinstance(card,dict) and isinstance(reply,dict),'请使用空表结构填写')
    if expected is None and card.get('母版版本')!=digest(ROOT/'series.json'):
        print('本审片单来自旧版，仅核对历史记录。新制作请用 retake.py 另建任务并重新自检，保留旧回执。',flush=True)
    need(expected is None or card.get('工程指纹')==expected, '分镜、署名、赛事、素材、音轨或引擎有变，请重新预览并独立复审')
    need(reply.get('版本')==evidence(folder), '审片意见与当前样片、样图、运镜、试听或审片单不匹配，请重新审片')
    need(reply.get('类型') in ('独立AI','独立人工'), '请交另一位 AI 或独立人工审片，不能把自检写成独审')
    need(words(reply.get('片头片尾')), '请写明片头片尾的核对结果或缺口')
    pending, fixes = [], []
    for field,detail in [('听审','试听'),('连续播放','播放观察')]:
        status, note = reply.get(field), reply.get(detail)
        need(status in ('通过','待核验','返工') and words(note),f'{field}填通过、待核验或返工，{detail}写具体依据或能力缺口')
        if status=='待核验':
            pending.append(f'{field}：{note}')
        elif status=='返工':
            fixes.append(f'{field}：{note}')
        else:
            # Reject contradictory self-reports. Text cannot prove sensory access.
            negative = (r'(?:无法|尚未|不能|未能|不具备|没有|未)(?:实际|直接|完整|连续|原速|进行|做过|做|经|全程|人工|逐句|亲自|真实|正常|对音频){0,4}'
                        r'(?:听(?:到(?:声音|音频|旁白|台词)|审|音|过|取|清|完)|播放|观看|核实|核验|验证|感知|收听|审听|试听)'
                        r'|听不到(?:声音|音频|台词|旁白|任何)|看不到连续|待核验|仅[凭用靠据]?(?:做了)?(?:转写|抽帧|波形|字幕|识别|静帧|采样|ASR)')
            need(not re.search(negative,note,re.I),f'{field}与{detail}不符，不能确认请填待核验')
    rows = reply.get('逐镜')
    need(isinstance(rows,list) and len(rows)==len(card['逐镜']) and 8<=len(rows)<=12, '审片意见漏镜或重复，请逐镜填全')
    for i,(shot,row) in enumerate(zip(card['逐镜'],rows),1):
        need(isinstance(row,dict) and type(row.get('镜号')) is int and shot['镜号']==row['镜号']==i, f'请按顺序填写镜头 {i}')
        t = row.get('秒')
        need(type(t) in (int,float) and shot['起']<=t<shot['止'], f'镜头 {i} 请填写本镜内的全片秒数')
        need(row.get('结论') in ('通过','待核验','返工') and words(row.get('所见')),f'镜头 {i} 请填通过、待核验或返工，并写下具体画面依据或缺口')
        fixes.extend(f'镜头 {i}：{msg}' for msg in shot['必须修复'])
        if row['结论']=='待核验':
            pending.append(f"镜头 {i}：{row['所见']}")
        elif row['结论']=='返工':
            need(words(row.get('修改')), f'镜头 {i} 请写明如何修改')
            fixes.append(f"镜头 {i}，{t} 秒：{row['所见']} → {row['修改']}")
    missing = '\n待核验（不算返工）\n'+'\n'.join(pending) if pending else ''
    if fixes:
        raise Rework('需返工，仅修正具体问题后重新预览与复审\n'+'\n'.join(fixes)+missing)
    if pending:
        raise Pending('只交待审样片和审片包。请补核同一版本，无需重制。'+missing)
    print(f"{reply['类型']}审片通过，共 {len(rows)} 镜。")
    return reply


def release(folder, out, tmp, expected, audio):
    reply=judge(folder,expected)
    need(digest(folder/'试听.m4a')==digest(audio),'混音与本轮工程不匹配，请重新预览')
    # Do not regenerate different frames after approval. Publish the exact audited bytes.
    for file in MEDIA:
        shutil.copyfile(folder/file,tmp/file)
    need(reply['版本']==key([digest((tmp if f in MEDIA else folder)/f) for f in EVIDENCE]),
         '审片文件在导出时发生变化，请复核')
    for file in MEDIA[:-1]:
        (tmp/file).replace(out/file)
    save(out/'审片意见.json',reply)
    (tmp/'待审样片.mp4').replace(out/'成片.mp4')
    print('已原样导出独审通过的视频，文件校验一致。',out/'成片.mp4')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description='检查独立审片回执，按镜号列出返工意见')
    ap.add_argument('folder',type=Path)
    try:
        judge(ap.parse_args().folder)
    except (Rework,Pending) as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(2 if isinstance(exc,Rework) else 3)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit('请修正：'+str(exc))
