"""Review movements in camera space. Never edit a shot or choose its successor."""
from dataclasses import dataclass
from itertools import combinations
from math import dist, hypot, log, log1p, radians, tan
from design import sample

ASPECT = 1350 / 760
STEPS = 48
LABELS = {'model': '三维', 'screen': '界面'}


def diff(a, b):
    return tuple(y-x for x, y in zip(a, b))


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def unit(v):
    length = max(hypot(*v), 1e-10)
    return tuple(x/length for x in v)


def frame(c):
    # Basis used by a Y-up lookAt camera, in world coordinates.
    front = unit(diff(c[3:6], c[:3]))
    x, y, z = front
    right = unit((z, 0, -x))
    up = (y*right[2], z*right[0]-x*right[2], -y*right[0])
    height = max(.001, 2*dist(c[:3], c[3:6])*tan(radians(c[6]/2)))
    return front, right, up, height


def step(a, b, screen, aspect):
    # Log change in framing, travel in viewport units, then signed angle changes.
    # A scene translation, a unit conversion or extra keys should not hide a repeat.
    if screen:
        w = (a[2]+b[2])/2
        return (log(b[2]/a[2]), (b[0]-a[0])/w, (a[1]-b[1])*ASPECT/(aspect*w),
                radians(b[3]-a[3]), radians(b[4]-a[4]))
    f, r, u, h = frame(a)
    g, s, v, k = frame(b)
    # Measure radial motion around a shared local target. Just changing how far
    # along a fixed viewing ray lookAt lies does not zoom the rendered image.
    pivot = tuple((x+y)/2 for x, y in zip(a[3:6], b[3:6]))
    ratio = max(.001, dist(b[:3], pivot))/max(.001, dist(a[:3], pivot))
    z = log(ratio*tan(radians(b[6]/2))/tan(radians(a[6]/2)))
    aim = diff(a[3:6], b[3:6])
    right = unit(tuple(x+y for x, y in zip(r, s)))
    up = unit(tuple(x+y for x, y in zip(u, v)))
    return (z, 2*dot(aim, right)/((h+k)*ASPECT), 2*dot(aim, up)/(h+k),
            dot(diff(f, g), right), dot(diff(f, g), up))


@dataclass
class Move:
    number: int
    trace: tuple
    net: tuple
    travel: float
    zoom: int
    reason: str

    @property
    def moving(self):
        return self.travel >= .12 and hypot(*self.trace) >= .025


def measure(n, shot, aspect=ASPECT):
    poses = [sample(shot['camera'], j/STEPS, shot.get('curve', 'smooth'))
             for j in range(STEPS+1)]
    screen = shot['kind']=='screen'
    parts = [step(a,b,screen,aspect) for a,b in zip(poses,poses[1:])]
    # Aggregate local displacements so a little jitter or a different number
    # of keyframes has little influence on the result.
    bins = [tuple(map(sum,zip(*parts[j:j+3]))) for j in range(0,STEPS,3)]
    trace = tuple(x for row in bins for x in row)
    net = tuple(map(sum,zip(*bins)))
    travel = sum(hypot(*row) for row in bins)
    zoom = 0
    # Test the scale channel independently: adding a pan to a strong pullback
    # should not mask its repeated close-to-wide progression. A return trip,
    # a tiny framing correction or predominantly lateral travel are different.
    change = abs(net[0])
    one_way = change >= .78*sum(abs(r[0]) for r in bins)
    central = change >= max(log1p(.20), .66*travel)
    substantial = change >= max(log1p(.40), .50*travel)
    if one_way and (central or substantial):
        zoom = 1 if net[0] > 0 else -1
    return Move(n, trace, net, travel, zoom, shot.get('cameraReason',''))


def similar(a, b):
    # Compare the entire signed path over time, including holds and reversals.
    shape = dot(unit(a.trace),unit(b.trace))
    if a.zoom and a.zoom == b.zoom:
        return '取景反复拉远' if a.zoom>0 else '取景反复推近'
    if shape >= .86:
        return '路径与停顿节奏相近'
    if (hypot(*a.net) >= .84*a.travel and hypot(*b.net) >= .84*b.travel
            and dot(unit(a.net),unit(b.net)) >= .94):
        return '主要运动方向相近'
    return ''


def review(shots, aspects=None):
    """Find mutually similar groups within each medium, even across cutaways."""
    problems, notes = [], []
    for kind, label in LABELS.items():
        moves = [measure(i,s,(aspects or {}).get(i,ASPECT))
                 for i,s in enumerate(shots,1) if s['kind']==kind]
        active = [m for m in moves if m.moving]
        pairs = {(a.number,b.number):similar(a,b) for a,b in combinations(active,2)}
        # Films contain at most 12 shots. Use complete groups, never chain two
        # dissimilar paths together through an intermediate one.
        covered = []
        for size in range(len(active),1,-1):
            for group in combinations(active,size):
                ids = tuple(m.number for m in group)
                if any(set(ids) <= previous for previous in covered):
                    continue
                reasons = [pairs[p] for p in combinations(ids,2)]
                if not all(reasons):
                    continue
                if size == 2:
                    a,b = group
                    if (dot(unit(a.trace),unit(b.trace)) < .975 or
                            min(a.travel,b.travel) < .78*max(a.travel,b.travel)):
                        continue
                cause = reasons[0] if len(set(reasons))==1 else '运动走向与节奏相近'
                block = f"{label}镜头 {'、'.join(map(str,ids))} {cause}"
                unmarked = [m for m in group if not m.reason]
                # Two shots may deliberately rhyme. Flag an isolated near-copy
                # for review, and stop repeated patterns that dominate a sequence.
                positions = [j for j,m in enumerate(moves) if m in unmarked]
                run = any(c-a==2 for a,c in zip(positions,positions[2:]))
                if len(unmarked)>=3 and (2*len(unmarked)>len(moves) or run):
                    problems.append(block)
                elif size==2 or len(unmarked)<size:
                    notes.append(block + ('，已注明对照目的' if len(unmarked)<size else '，请连看两镜确认有意呼应'))
                else:
                    notes.append(block+'，请连看确认')
                covered.append(set(ids))
    if problems:
        raise ValueError('运镜重复：'+'。'.join(problems)+'。按各镜要看清的动作重新安排观察方式，'
                         '只改坐标小数、关键帧数或收尾停顿仍可能重复。自由设计，无指定路径。'
                         '确需对照时只在对应镜头的 cameraReason 写明参照物和变化，详见 references/design.md。')
    return notes
