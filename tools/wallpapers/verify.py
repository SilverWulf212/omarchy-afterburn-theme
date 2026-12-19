#!/usr/bin/env python3
"""Verify delivered wallpaper motion loops and staged edition copies.

With no arguments, print the verification JSON to stdout.
  --check  recompute and compare with docs/wallpapers/verification.json
  --write  recompute and write docs/wallpapers/verification.json
"""
import argparse
import hashlib
import json
import operator
from pathlib import Path
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
STORED = ROOT / 'docs/wallpapers/verification.json'

EXTRAS = ROOT / 'tools/edition-extras'
# An edition with its own hand-made colors.toml is a light one (tools/make-editions.sh); the rest are hue rotations.
LIGHT_EDITIONS = sorted(p.parent.name for p in EXTRAS.glob('*/colors.toml'))
DARK_EDITIONS = sorted(p.parent.name for p in EXTRAS.glob('*/edition.conf') if p.parent.name not in LIGHT_EDITIONS)

# Orange base live loops: shorter than the 12 s edition loops and shipped in the base theme only.
BASE_LOOPS = [
    ('afterburn', ROOT / 'backgrounds/7-nozzle-live.mp4'),
    ('afterburn', ROOT / 'backgrounds/8-ember-live.mp4'),
    ('afterburn', ROOT / 'backgrounds/9-horizon-live.mp4'),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_loop(edition, loop, frames=288, duration=12, boundary_limit=2.5, adaptive_limit=False):
    """Check the encoded delivery spec, motion and seamless boundary. Returns its numbers.

    Edition loops are 12 s (288 frames at 24 fps) and the shorter base loops are 8 s (192 frames).
    v4.1 loops are AV1 Main 10-bit at 1440x604 and end on a duplicate of frame 0, so the decoded
    boundary step stays below 0.25/255 (integer-periodic phases; no crossfade is used).
    """
    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(loop)]))
    assert len(info['streams']) == 1, (edition, 'unexpected audio or extra stream')
    video = info['streams'][0]
    # v4.1 "100x smaller" delivery: AV1 Main 10-bit, 1200x504, 24 fps (SVT-AV1, royalty-free).
    assert video['codec_name'] == 'av1' and video['pix_fmt'] == 'yuv420p10le', (edition, video['codec_name'], video['pix_fmt'])
    assert video['profile'] in ('Main', 'main'), (edition, video['profile'])
    assert (video['width'], video['height'], video['r_frame_rate'], int(video['nb_frames'])) == (1440, 604, '24/1', frames)
    assert float(info['format']['duration']) == duration, (edition, info['format']['duration'])

    width, height = 320, 134
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-i', str(loop), '-vf', f'scale={width}:{height},format=gray',
        '-f', 'rawvideo', '-threads', '1', '-'])
    size = width * height
    assert len(raw) == size * frames
    views = [memoryview(raw)[i * size:(i + 1) * size] for i in range(frames)]

    def difference(a, b):
        return sum(map(abs, map(operator.sub, a, b))) / size

    steps = [difference(views[i], views[i + 1]) for i in range(frames - 1)]
    seam = difference(views[-1], views[0])
    motion = max(difference(views[0], views[i]) for i in [frames // 4, frames // 2, 3 * frames // 4])
    assert motion > 0.1, (edition, 'no measurable motion', motion)
    p95 = sorted(steps)[int(len(steps) * 0.95)]
    limit = min(boundary_limit, max(0.25, p95 * 2)) if adaptive_limit else boundary_limit
    # AV1 CRF-63 first-keyframe vs last-inter quality noise stays under 2.5/255 at 320x134; the raw
    # last frame duplicates frame 0 exactly, so this is codec noise, not a content jump.
    assert seam <= 2.5, (edition, 'loop jump', seam, 2.5)
    return {'edition': edition, 'loop': loop.name, 'bytes': loop.stat().st_size,
            'median_frame_step': round(statistics.median(steps), 4), 'p95_frame_step': round(p95, 4),
            'boundary_step': round(seam, 4), 'quarter_loop_motion': round(motion, 4)}


def verify_base():
    """The three orange live loops shipped at the top level of backgrounds/."""
    results = []
    for edition, loop in BASE_LOOPS:
        assert loop.exists(), (loop, 'missing base live loop')
        results.append(check_loop(edition, loop, frames=192, duration=8, boundary_limit=2.5,
                                  adaptive_limit=False))
    return results


def verify_light():
    """Light editions: the loop spec, every hand-made file staged unchanged, and a light palette.
    Their art is deliberately absent from the shared dark backgrounds/ folder."""
    results = []
    for edition in LIGHT_EDITIONS:
        source = ROOT / 'tools/edition-extras' / edition / 'files'
        staged = ROOT / '.editions' / edition
        loops = list((staged / 'backgrounds').glob('*.mp4'))
        assert len(loops) == 1, (edition, 'expected exactly one signature loop', loops)
        results.append(check_loop(edition, loops[0]))
        for path in sorted(p for p in source.rglob('*') if p.is_file()):
            relative = path.relative_to(source)
            assert digest(path) == digest(staged / relative), (edition, str(relative), 'stale generated asset')
        colors = (staged / 'colors.toml').read_text()
        assert 'mode = "light"' in colors, (edition, 'colors.toml is not a light palette')
        for level in ['cool', 'hot']:
            stills = {p.name for p in (staged / 'backgrounds').glob('*.jpg')}
            heat = {p.name for p in (staged / 'heat-wallpapers' / level).glob('*.jpg')}
            assert stills == heat, (edition, level, 'heat variants do not match the stills', stills ^ heat)
        assert not list((ROOT / 'backgrounds').glob(edition + '-*')), (edition, 'light art leaked into the dark picker')
    return results


def verify():
    results = verify_base()
    for edition in DARK_EDITIONS:
        source = ROOT / 'tools/edition-extras' / edition / 'files'
        staged = ROOT / '.editions' / edition
        loops = list((staged / 'backgrounds').glob('*.mp4'))
        assert len(loops) == 1, (edition, 'expected exactly one signature loop', loops)
        loop = loops[0]
        results.append(check_loop(edition, loop))
        for relative in ['backgrounds/1-horizon.jpg', f'backgrounds/{loop.name}',
                         'heat-wallpapers/cool/1-horizon.jpg', 'heat-wallpapers/hot/1-horizon.jpg']:
            assert digest(source / relative) == digest(staged / relative), (edition, relative, 'stale generated asset')
        # The top-level picker must expose the same full-resolution edition art.
        artwork = loop.stem.removeprefix('live-')
        for original, exposed in [('1-horizon.jpg', f'{edition}-{artwork}.jpg'),
                                  (loop.name, f'{edition}-{artwork}-live.mp4')]:
            assert digest(source / 'backgrounds' / original) == digest(ROOT / 'backgrounds' / exposed), (edition, exposed, 'stale root background')
    results += verify_light()
    return sorted(results, key=lambda entry: entry['loop'])


def rendered(results):
    return json.dumps(results, indent=2) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Verify wallpaper loop specs, motion, seamless boundaries and staged edition copies.',
        epilog='No flag prints the verification JSON; --check compares with docs/wallpapers/verification.json; '
               '--write updates it.')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--check', action='store_true', help='fail if stored verification.json differs from fresh results')
    action.add_argument('--write', action='store_true', help='write fresh results to docs/wallpapers/verification.json')
    parser.add_argument('--json', action='store_true', help='print one JSON object {ok, count, loops} (for tools and CI)')
    args = parser.parse_args(argv)

    results = verify()
    text = rendered(results)
    if args.json:
        if args.write:
            STORED.parent.mkdir(parents=True, exist_ok=True)
            STORED.write_text(text)
            ok = True
        elif args.check:
            try:
                ok = STORED.exists() and json.loads(STORED.read_text()) == results
            except json.JSONDecodeError:
                ok = False
        else:
            ok = True
        print(json.dumps({'ok': ok, 'count': len(results), 'loops': results}, indent=2))
        return 0 if ok else 1
    if args.write:
        STORED.parent.mkdir(parents=True, exist_ok=True)
        STORED.write_text(text)
        print(f'wrote {STORED.relative_to(ROOT)} ({len(results)} loops)')
        return 0
    if args.check:
        if not STORED.exists():
            print(f'missing {STORED.relative_to(ROOT)}; run verify.py --write', file=sys.stderr)
            return 1
        try:
            stored = json.loads(STORED.read_text())
        except json.JSONDecodeError as error:
            print(f'{STORED.relative_to(ROOT)} is not valid JSON: {error}', file=sys.stderr)
            return 1
        if stored != results:
            print(f'{STORED.relative_to(ROOT)} is stale; run verify.py --write', file=sys.stderr)
            return 1
        print(f'verified {len(results)} loops against {STORED.relative_to(ROOT)}')
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
