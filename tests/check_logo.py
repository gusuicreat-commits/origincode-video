"""Check two 1080x1920 frames after the header and end card have settled.

    python3 tests/check_logo.py body.jpg end.jpg

Uses the same FFmpeg dependency as the renderer. No project media is bundled.
"""
import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import film  # Also puts the private Windows FFmpeg directory on PATH.


# Full-frame coordinates of the two displayed icons, excluding the wordmark.
HEADER = (230, 234, 142)
ENDING = (415, 630, 250)


def closed(gray, icon):
    """Require a white bridge connected to both sides, with a hollow above it."""
    x, y, width = icon
    center = x + width // 2
    side = round(width * .066)
    bottom = y + round(width * 1.10)
    thickness = max(2, round(width * .016))
    left, right = center - side, center + side

    def row(n):
        return gray[n*1080 + left:n*1080 + right + 1]

    for b in range(bottom - 2*thickness, bottom + 3):
        bridge = [row(n) for n in range(b-thickness, b)]
        if any(min(r) < 155 for r in bridge):
            continue
        stem = [row(n) for n in range(b - side, b - thickness)]
        if (all(min(r[0], r[-1]) >= 155 for r in stem)
                and stem[0][side] < 110):
            return True
    return False


def read_gray(path):
    video = next(s for s in film.probe(path)['streams'] if s['codec_type'] == 'video')
    if (video['width'], video['height']) != (1080, 1920):
        raise ValueError(f'{path} 需要 1080×1920 的竖屏原帧')
    data = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-frames:v', '1',
        '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    if len(data) != 1080*1920:
        raise ValueError(f'{path} 没有解出完整的画面')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('body')
    parser.add_argument('end')
    args = parser.parse_args()
    failures = []
    for label, path, icon in [('顶部', args.body, HEADER), ('片尾', args.end, ENDING)]:
        if not closed(read_gray(path), icon):
            failures.append(label)
    if failures:
        sys.exit('、'.join(failures) + '未检测到闭合的标志底边，请检查原帧和模板')
    print('顶部、片尾的标志底边均已闭合')
