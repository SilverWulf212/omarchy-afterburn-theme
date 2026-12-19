#!/usr/bin/env python3
"""Validate the repository documentation.

Checks:
  - local Markdown links in README, docs/, tools/ and edition docs resolve
  - every config key advertised by extras/bin/afterburn is documented in README
  - every edition in .editions/ is covered by the README and wallpaper docs
  - the 2.0.9 capabilities (live, version, completion, NO_COLOR, sparks) are documented
  - the 3.0 capabilities (afterburn editions, MOTION, QUICKSTART.md, previews) are documented
"""
import json
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IGNORED = {'.git', '__pycache__', 'node_modules'}


def read(rel):
    path = ROOT / rel
    return path.read_text(errors='replace') if path.exists() else ''


def markdown_files():
    files = sorted(ROOT.glob('*.md'))
    for folder in ('docs', 'tools', 'extras', '.editions'):
        base = ROOT / folder
        if base.exists():
            files += sorted(base.rglob('*.md'))
    return sorted({p for p in files if p.is_file() and not any(part in IGNORED for part in p.parts)})


def strip_code(text):
    """Drop fenced blocks, then inline code spans, so examples are not parsed as links."""
    kept, in_fence = [], False
    for line in text.splitlines():
        if re.match(r'^\s*(```|~~~)', line):
            in_fence = not in_fence
            kept.append('')
            continue
        kept.append('' if in_fence else line)
    text = '\n'.join(kept)
    return re.sub(r'(`+).*?\1', '', text, flags=re.S)


def check_links(arguments):
    count = 0
    for path in markdown_files():
        rel = path.relative_to(ROOT).as_posix()
        text = strip_code(path.read_text(errors='replace'))
        for match in re.finditer(r'!?\[[^\]]*\]\(([^)]+)\)', text):
            raw = match.group(1).strip()
            if raw.startswith('<') and '>' in raw:
                target = raw[1:raw.index('>')]
            else:
                target = raw.split()[0] if raw.split() else ''
            if not target or target.startswith('#') or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target):
                continue
            target = urllib.parse.unquote(target.split('#', 1)[0].split('?', 1)[0])
            if not target:
                continue
            count += 1
            if not (path.parent / target).exists():
                line = text.count('\n', 0, match.start()) + 1
                arguments.append(f'{rel}:{line}: broken local link -> {target}')
    return count


def check_settings(arguments):
    script = read('extras/bin/afterburn')
    match = re.search(r'^KEYS="([^"]+)"', script, re.M)
    if not match:
        arguments.append('extras/bin/afterburn: could not find KEYS= list')
        return []
    keys = match.group(1).split()
    readme = read('README.md')
    for key in keys:
        if not re.search(rf'\b{re.escape(key)}\b', readme):
            arguments.append(f'README.md: missing settings key {key} documented by extras/bin/afterburn')
    return keys


def check_editions(arguments):
    editions = sorted(p.name for p in (ROOT / '.editions').iterdir()
                      if p.is_dir() and (p / 'colors.toml').exists()) if (ROOT / '.editions').exists() else []
    if not editions:
        arguments.append('.editions/: no edition directories found')
        return editions
    docs = {
        'README.md': read('README.md').lower(),
        'WALLPAPERS.md': read('WALLPAPERS.md').lower(),
        '.editions/README.md': read('.editions/README.md').lower(),
        'docs/wallpapers/README.md': read('docs/wallpapers/README.md').lower(),
    }
    for edition in editions:
        for doc, text in docs.items():
            if not re.search(rf'\b{re.escape(edition)}\b', text):
                arguments.append(f'{doc}: missing edition {edition}')
    return editions


def check_capabilities(arguments):
    readme = read('README.md')
    required = {
        'afterburn live': 'live on|off|next command',
        'afterburn version': 'version command',
        'afterburn completion': 'bash/zsh completion command',
        'NO_COLOR': 'NO_COLOR environment variable support',
        'sparks': 'sparks fail-flash style',
        'afterburn editions': 'editions command',
        'MOTION': 'reduced-motion setting',
        'docs/QUICKSTART.md': 'quickstart link',
    }
    for needle, label in required.items():
        if needle not in readme:
            arguments.append(f'README.md: missing {label} ({needle})')
    wallpapers = read('docs/wallpapers/README.md')
    for needle, label in {
        'afterburn live': 'live wallpaper command',
        'verify.py --check': 'verification --check mode',
        'verify.py --write': 'verification --write mode',
        '7-nozzle-live.mp4': 'base orange live loop coverage',
        'Lite': 'Lite edition coverage',
    }.items():
        if needle not in wallpapers:
            arguments.append(f'docs/wallpapers/README.md: missing {label} ({needle})')
    if 'afterburn live' not in read('WALLPAPERS.md'):
        arguments.append('WALLPAPERS.md: missing afterburn live reference')
    quick = read('docs/QUICKSTART.md')
    for needle, label in {
        '## Install': 'Install section',
        'First 60 seconds': 'first-run section',
        'afterburn status': 'status command',
        'afterburn doctor': 'doctor command',
        '## Editions': 'Editions section',
        'afterburn editions': 'editions command',
        'MOTION=reduced': 'reduced motion',
        '## Everyday': 'Everyday section',
        'afterburn level': 'level command',
        'afterburn live': 'live command',
        '## Undo': 'Undo section',
        'uninstall.sh': 'uninstall command',
    }.items():
        if needle not in quick:
            arguments.append(f'docs/QUICKSTART.md: missing {label} ({needle})')
    if len(quick.splitlines()) > 130:
        arguments.append(f'docs/QUICKSTART.md: too long ({len(quick.splitlines())} lines, max 130)')
    previews = ROOT / 'previews/previews.json'
    try:
        items = json.loads(previews.read_text()).get('previews', []) if previews.exists() else []
    except json.JSONDecodeError:
        items = []
    if len(items) != 7:
        arguments.append(f'previews/previews.json: expected 7 preview entries, found {len(items)}')
    for item in items:
        if not (ROOT / 'previews' / (item.get('name', '') + '.png')).is_file():
            arguments.append(f"previews/{item.get('name')}.png: missing preview image")
    if 'make-previews.py' not in read('previews/README.md'):
        arguments.append('previews/README.md: missing make-previews.py rebuild command')


def main():
    arguments = []
    link_count = check_links(arguments)
    keys = check_settings(arguments)
    editions = check_editions(arguments)
    check_capabilities(arguments)
    if arguments:
        for problem in arguments:
            print(f'check-docs: {problem}', file=sys.stderr)
        print(f'check-docs: FAILED ({len(arguments)} problems)', file=sys.stderr)
        return 1
    print(f'check-docs: OK ({len(markdown_files())} markdown files, {link_count} local links, '
          f'{len(keys)} settings keys, {len(editions)} editions)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
