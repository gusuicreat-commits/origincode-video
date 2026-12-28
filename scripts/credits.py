"""Freeze the user's title, ordered byline and event for one local production."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unicodedata

DEFAULT = Path(__file__).resolve().parent.parent / 'assets/event.json'
QUESTION = ('请先问用户「作品全名叫什么？片头片尾按什么顺序署名（可写团队名或不署名）？'
            '请一并核对赛事、年份与作品类别。」收到答复后用 credits.py 确认。')


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(p):
    need(p.is_file() and not p.is_symlink(), '缺少普通文件 '+p.name)
    a = json.loads(p.read_bytes())
    need(isinstance(a, dict), p.name+' 须为 JSON 对象')
    return a


def clean(x, n, title, empty=False):
    need(isinstance(x, str) and x.strip() == x and (empty or x)
         and len(x) <= n and not re.search(r'[<>【】\x00-\x1f]|(?<!\d)1[3-9]\d{9}(?!\d)|sk-[a-zA-Z0-9_-]{12,}', x),
         f'{title}请用不超过 {n} 字的单行文本，去掉占位符和首尾空格')
    need(not any(unicodedata.category(ch) in ('Cc','Cf','Cs','Zl','Zp') or ch in '\u034f\ufe0e\ufe0f' for ch in x),
         f'{title}含不可见字符，请按用户答复重新输入可见文字')
    return x


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def write(p, value):
    need(not p.is_symlink(), '请使用普通文件 '+p.name)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=p.parent, delete=False) as tmp:
        json.dump(value, tmp, ensure_ascii=False, indent=2)
        tmp.write('\n')
    Path(tmp.name).replace(p)


def event(base):
    data = read(base/'event.json')
    need(set(data) == set(read(DEFAULT)), 'event.json 需要 event、year、organizer、logo、category 五项，请对照 assets/event.json')
    clean(data['event'], 18, '赛事名')
    clean(data['organizer'], 18, '主办方', True)
    need(type(data['year']) is int and 1000 <= data['year'] <= 9999, 'year 请填四位年份数字')
    need(data['category'] in ('参赛作品', '获奖作品', '展示作品'), 'category 选参赛作品、获奖作品或展示作品')
    logo = clean(data['logo'], 120, '赛事标志', True)
    if logo:
        p = base/logo
        need(not Path(logo).is_absolute() and not re.search(r'[:\\]', logo) and '..' not in Path(logo).parts
             and p.resolve().is_relative_to(base.resolve()) and p.suffix.lower()=='.png'
             and p.is_file() and not p.is_symlink() and p.stat().st_size <= 8*1024*1024,
             'logo 请给出任务目录内的 PNG 相对路径，文件不超过 8 MB')
        raw = p.read_bytes()
        need(raw.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR')
             and all(1 <= int.from_bytes(raw[i:i+4],'big') <= 4096 for i in (16,20)),
             '请使用宽高不超过 4096 的有效 PNG 标志')
        data['logoHash'] = hashlib.sha256(raw).hexdigest()
    return data


def identity(name, authors, source, ev, literal=False):
    need(type(literal) is bool and (not literal or authors), '照原字显示须提供作者，不能同时不署名')
    clean(name, 10, '作品名')
    need(name not in ('待定','未填写','作品名称','项目名称'), '请确认正式作品名')
    need(isinstance(authors, list), QUESTION)
    authors = [unicodedata.normalize('NFC', clean(a, 22, '作者或团队名')) for a in authors]
    for a in authors:
        visible = ''.join(unicodedata.normalize('NFKC', a).split())
        need(literal or visible not in ('不署名','匿名','未知','待定','作者','未填写','无'),
             f'请确认「{a}」是照原字显示、换个署名还是不署名。明确照写加 --literal-author，明确不署名用 --anonymous')
    clean('　'.join(authors), 22, '署名合计', True)
    if ev['category'] == '获奖作品':
        clean(source, 200, '获奖依据')
    else:
        need(source == '', '仅获奖作品填写获奖依据')
    fields = {'name': name, 'authors': authors, 'awardSource': source, 'eventHash': digest(ev)}
    if literal:
        fields['literalAuthor'] = True
    return dict(fields, approval=digest(fields))


def confirm(base, name, authors, source='', literal=False):
    base.mkdir(parents=True, exist_ok=True)
    p = base/'event.json'
    if not p.exists() and not p.is_symlink():
        shutil.copyfile(DEFAULT, p)
    ev = event(base)
    data = identity(name, authors, source, ev, literal)
    write(base/'credits.json', data)
    print('已记录', name, '　'.join(authors) or '不署名', ev['event'], ev['year'], ev['category'], ev['organizer'])


def load(base, story):
    p = base/'credits.json'
    need(p.is_file(), QUESTION)
    q, ev = read(p), event(base)
    need(q == identity(q.get('name'), q.get('authors'), q.get('awardSource'), ev, q.get('literalAuthor',False)),
         '作品名、署名、赛事、类别或标志已变，请重新核对后运行 credits.py')
    name, author = q['name'], '　'.join(q['authors'])
    need(name == story.get('name'), 'film.json 的 name 与已确认的作品名不一致，请核实正式名称及旁白')
    need(story.get('author',author) == author, '作者与确认的署名顺序不符，请删除 film.json 的旧 author 字段')
    need(story.get('award',ev['category']) == ev['category'] and story.get('awardSource',q['awardSource']) == q['awardSource'],
         '旧稿奖项信息与确认记录不符，请核实并移除旧 award、awardSource 字段')
    for k in ('author','award','awardSource'):
        story.pop(k,None)
    if author:
        story['author'] = author
    if q['awardSource']:
        story['awardSource'] = q['awardSource']
    story['award'] = ev['category']
    return ev


def transfer(base, job):
    if (base/'event.json').exists():
        ev = event(base)
        shutil.copyfile(base/'event.json', job/'event.json')
        if ev['logo']:
            to = job/ev['logo']
            need(not to.exists(), '赛事标志路径冲突')
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(base/ev['logo'], to)


def arguments(cli, required=True):
    cli.add_argument('--name', required=required)
    who = cli.add_mutually_exclusive_group(required=required)
    who.add_argument('--author', action='append', help='按用户给的顺序，每人一次，也可填团队名')
    who.add_argument('--anonymous', action='store_true', help='用户明确不署名')
    cli.add_argument('--literal-author', action='store_true', help='用户已明确指定照原字显示所填署名')
    cli.add_argument('--award-source', default='')


def answer(a):
    if not (a.name or a.author or a.anonymous or a.literal_author or a.award_source):
        return None
    need(a.name and (a.author or a.anonymous), QUESTION)
    need(not (a.anonymous and a.literal_author), '照原字显示与不署名只能选一种')
    return (a.name, a.author or [], a.award_source, a.literal_author)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=QUESTION)
    cli.add_argument('job', type=Path)
    arguments(cli)
    a = cli.parse_args()
    try:
        confirm(a.job.resolve(), *answer(a))
    except (ValueError, OSError, TypeError) as e:
        sys.exit('请修正：'+str(e))
