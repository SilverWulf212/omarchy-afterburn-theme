#!/usr/bin/env python3
"""Objective scoring harness for the Afterburn Omarchy theme Karpathy loop.

Usage: python3 score_theme.py [ROOT] [--json]

Gates: existing unit tests, tools tests, bash/lua/python syntax, TOML/JSON data.
Every check is a concrete capability/quality item. Counted pass total is the loop score.
Run against a git worktree; it never touches the live desktop or installed theme.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '.').resolve()
AS_JSON = '--json' in sys.argv
results = []
details = {}


def add(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)[:160]))


def run(argv, cwd=ROOT, timeout=240, env=None):
    try:
        return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        class R: returncode = 124; stdout = ''; stderr = 'timeout'
        return R()


def read(rel):
    p = ROOT / rel
    return p.read_text(errors='replace') if p.exists() else ''


def strip_code(text):
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    text = re.sub(r'`[^`]*`', '', text)
    return text


def is_ignored(path):
    return any(p in ('.git', '__pycache__', 'node_modules') for p in path.parts)


# ---- subprocess jobs (run concurrently) ----------------------------------------
def job_tests():
    r = run(['python3', '-m', 'unittest', 'discover', '-s', 'tests', '-q'], timeout=240)
    out = r.stderr + r.stdout
    m = re.search(r'Ran (\d+) tests?', out)
    return r.returncode, int(m.group(1)) if m else 0, out


def job_tools_tests():
    r = run(['python3', '-m', 'unittest', 'discover', '-s', 'tools/wallpapers', '-p', 'test_*.py', '-q'], timeout=120)
    return r.returncode, r.stderr + r.stdout


def job_verify():
    r = run(['python3', 'tools/wallpapers/verify.py'], timeout=180)
    return r.returncode, r.stdout, r.stderr


def job_verify_check():
    src = read('tools/wallpapers/verify.py')
    if '--check' not in src:
        return None, 'verify.py has no --check'
    r = run(['python3', 'tools/wallpapers/verify.py', '--check'], timeout=180)
    return r.returncode, (r.stdout + r.stderr).strip()[:200]


with ThreadPoolExecutor(max_workers=4) as ex:
    f_tests = ex.submit(job_tests)
    f_tools = ex.submit(job_tools_tests)
    f_verify = ex.submit(job_verify)
    f_vcheck = ex.submit(job_verify_check)

    # ---- syntax / data gates ----------------------------------------------------
    bash_files, lua_files, py_files, json_files, toml_files = [], [], [], [], []
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or is_ignored(p):
            continue
        rel = p.relative_to(ROOT)
        if p.suffix == '.lua':
            lua_files.append(p)
        elif p.suffix == '.py':
            py_files.append(p)
        elif p.suffix == '.json':
            json_files.append(p)
        elif p.suffix == '.toml':
            toml_files.append(p)
        elif p.suffix == '.sh' or (rel.parts and rel.parts[0] == 'extras' and p.parent.name in ('bin', 'lock', 'completions')):
            first = p.read_text(errors='replace').splitlines()[:1]
            if first and (first[0].startswith('#!') and ('bash' in first[0] or 'sh' in first[0])):
                bash_files.append(p)
        elif 'extras' in rel.parts and rel.name in ('afterburn-theme-set-hook',):
            bash_files.append(p)
    bash_bad = []
    for p in bash_files:
        r = run(['bash', '-n', str(p)], timeout=20)
        if r.returncode:
            bash_bad.append(p.relative_to(ROOT).as_posix())
    add('bash-syntax', not bash_bad, ', '.join(bash_bad[:3]) or f'{len(bash_files)} files')

    lua_bad = []
    lua_tool = shutil.which('luac') or shutil.which('luac5.4') or shutil.which('luac5.3')
    for p in lua_files:
        if not lua_tool:
            lua_bad.append('luac missing')
            break
        r = run([lua_tool, '-p', str(p)], timeout=20)
        if r.returncode:
            lua_bad.append(p.relative_to(ROOT).as_posix())
    add('lua-syntax', not lua_bad, ', '.join(lua_bad[:3]) or f'{len(lua_files)} files')

    py_bad = []
    for p in py_files:
        try:
            compile(p.read_text(), str(p), 'exec')
        except SyntaxError as e:
            py_bad.append(f'{p.relative_to(ROOT)}: {e.msg}')
    add('python-syntax', not py_bad, ', '.join(py_bad[:2]) or f'{len(py_files)} files')

    data_bad = []
    for p in toml_files:
        try:
            tomllib.loads(p.read_text())
        except Exception as e:
            data_bad.append(f'{p.relative_to(ROOT)}: {e}')
    for p in json_files:
        if 'docs/wallpapers' not in p.as_posix() and 'tests' not in p.as_posix() and 'extras' not in p.as_posix():
            continue
        try:
            json.loads(p.read_text())
        except Exception as e:
            data_bad.append(f'{p.relative_to(ROOT)}: {e}')
    add('data-valid', not data_bad, ', '.join(data_bad[:2]) or f'{len(toml_files)} toml, json valid')

    # ---- local markdown links ---------------------------------------------------
    md_files = list(ROOT.glob('*.md')) + list((ROOT / 'docs').rglob('*.md')) if (ROOT / 'docs').exists() else list(ROOT.glob('*.md'))
    md_files += list((ROOT / '.editions').glob('*.md')) if (ROOT / '.editions').exists() else []
    md_files += list((ROOT / 'tools').rglob('*.md')) if (ROOT / 'tools').exists() else []
    broken = []
    for p in md_files:
        text = strip_code(p.read_text(errors='replace'))
        for m in re.finditer(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)', text):
            t = m.group(1).strip('<>')
            if not t or t.startswith('#') or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', t):
                continue
            t = t.split('#', 1)[0].split('?', 1)[0]
            if t and not (p.parent / t).exists():
                broken.append(f'{p.relative_to(ROOT)} -> {t}')
    add('docs-links-ok', not broken, ', '.join(broken[:2]) or f'{len(md_files)} files')

    # ---- CI workflow checks -----------------------------------------------------
    wf = '\n'.join(p.read_text() for p in sorted((ROOT / '.github/workflows').glob('*.y*ml'))) if (ROOT / '.github/workflows').exists() else ''
    add('ci-bash-syntax', 'bash -n' in wf, 'bash -n in workflow')
    add('ci-lua-syntax', bool(re.search(r'luac?', wf) and re.search(r'\.lua|lua', wf) and re.search(r'\blua[cn]?5?\b|luac', wf)), 'workflow checks Lua syntax')
    add('ci-zsh-syntax', bool(re.search(r'zsh\s+-n', wf)), 'workflow checks zsh -n')
    add('ci-python-compile', bool(re.search(r'py_compile|compileall', wf)), 'workflow compiles python')
    add('ci-tools-tests', bool(re.search(r'tools/wallpapers|discover\s+-s\s+tools', wf)), 'workflow runs tools tests')
    add('ci-wallpaper-verify', bool(re.search(r'verify\.py', wf)), 'workflow runs verify.py')
    docs_tool = ROOT / 'tools/check-docs.py'
    docs_rc = run(['python3', str(docs_tool)], timeout=30).returncode if docs_tool.exists() else 1
    add('ci-docs-check', 'check-docs.py' in wf and docs_tool.exists() and docs_rc == 0, 'check-docs.py in workflow and passing')

    # ---- wallpaper verification -------------------------------------------------
    try:
        vj = json.loads(read('docs/wallpapers/verification.json'))
    except Exception:
        vj = []
    loops = vj if isinstance(vj, list) else vj.get('loops', []) if isinstance(vj, dict) else []
    by_loop = {e.get('loop'): e for e in loops if isinstance(e, dict)}
    base_names = ['7-nozzle-live.mp4', '8-ember-live.mp4', '9-horizon-live.mp4']
    ed_names = ['live-phosphor-path.mp4', 'live-midnight-ribbon.mp4', 'live-heat-shield.mp4',
                'live-crimson-turbine.mp4', 'live-resonance.mp4', 'live-spectral-veil.mp4']
    base_ok = all(n in by_loop and by_loop[n].get('quarter_loop_motion', 0) > 0.1
                  and by_loop[n].get('boundary_step', 9) <= 0.6 and by_loop[n].get('bytes', 9e9) < 3_000_000
                  for n in base_names)
    ed_ok = all(n in by_loop for n in ed_names)
    add('verify-base-loops', base_ok and ed_ok, f'{len(loops)} entries, base={base_ok}')

    vrc, vout, verr = f_verify.result()
    fresh_ok = False
    try:
        got = json.loads(vout) if vrc == 0 else None
        norm = lambda xs: sorted([{k: v for k, v in x.items()} for x in xs], key=lambda x: x.get('loop', ''))
        fresh_ok = got is not None and norm(got) == norm(loops)
    except Exception:
        fresh_ok = False
    add('verify-fresh', fresh_ok, 'verification.json matches verify.py' if fresh_ok else f'verify rc={vrc} or stale json')

    vsrc = read('tools/wallpapers/verify.py')
    docs_wp = read('docs/wallpapers/README.md')
    vr_help = run(['python3', 'tools/wallpapers/verify.py', '--help'], timeout=20)
    rc_check, check_detail = f_vcheck.result()
    verify_cli_ok = (vr_help.returncode == 0 and '--check' in vr_help.stdout and '--write' in vr_help.stdout
                     and rc_check == 0 and ('--check' in docs_wp or '--write' in docs_wp))
    add('verify-cli', verify_cli_ok, f'--check rc={rc_check}; {check_detail}')

    # ---- CLI / motion / docs checks --------------------------------------------
    ab = read('extras/bin/afterburn')
    tests_text = '\n'.join(p.read_text(errors='replace') for p in sorted((ROOT / 'tests').glob('*.py')))
    all_test_text = tests_text + '\n' + '\n'.join(p.read_text(errors='replace') for p in (ROOT / 'tools').rglob('test_*.py'))
    readme = read('README.md')
    changelog = read('CHANGELOG.md')

    live_ok = bool(re.search(r'^\s*live\)', ab, re.M) and re.search(r'afterburn live\b', ab)
                   and re.search(r'live on|"live"|live off', all_test_text))
    add('live-cli', live_ok, 'afterburn live on|off|next + tests')

    wallpapers_md = read('WALLPAPERS.md')
    motion_docs_ok = ('afterburn live' in (wallpapers_md + docs_wp)
                      and ('7-nozzle' in docs_wp or 'base live' in docs_wp.lower() or 'orange live' in docs_wp.lower())
                      and ('boundary' in docs_wp.lower() or 'verify' in docs_wp.lower()))
    add('motion-docs', motion_docs_ok, 'docs cover base loops + afterburn live')

    editions_doc_ok = ('five other editions' not in docs_wp and 'six' in docs_wp.lower()
                       and ('lite' in docs_wp.lower() or 'light' in docs_wp.lower()))
    add('docs-editions-count', editions_doc_ok, 'wallpaper docs count all six editions incl Lite')

    fb, fz = read('extras/afterburn-fail.bash'), read('extras/afterburn-fail.zsh')
    fail256_ok = all('COLORTERM' in t and '38;5;' in t for t in (fb, fz)) and ('256' in all_test_text or 'COLORTERM' in all_test_text)
    add('fail-256color', fail256_ok, 'bash+zsh 256-color fallback + tests')

    fail_new_ok = all('sparks' in t for t in (fb, fz)) and 'sparks' in all_test_text
    add('fail-new-style', fail_new_ok, 'sparks effect in bash+zsh + tests')

    install = read('extras/install.sh')
    nocolor_ok = all('NO_COLOR' in t for t in (install, ab)) and 'NO_COLOR' in all_test_text
    add('no-color', nocolor_ok, 'NO_COLOR in install.sh, afterburn, tests')

    version_file = ROOT / 'VERSION'
    ver_txt = version_file.read_text().strip() if version_file.exists() else ''
    version_src_ok = bool(re.search(r'^\s*version\|--version|-V', ab, re.M) or re.search(r'^\s*version\)', ab, re.M))
    version_run_ok = False
    if version_file.exists() and version_src_ok:
        with tempfile.TemporaryDirectory() as td:
            home = pathlib.Path(td)
            theme = home / '.config/omarchy/themes'
            theme.mkdir(parents=True)
            (theme / 'afterburn').symlink_to(ROOT)
            env = {'HOME': str(home), 'PATH': '/usr/bin:/bin', 'XDG_CONFIG_HOME': str(home / '.config'),
                   'XDG_STATE_HOME': str(home / '.local/state')}
            r = run(['bash', str(ROOT / 'extras/bin/afterburn'), 'version'], env=env, timeout=20)
            version_run_ok = r.returncode == 0 and ver_txt and ver_txt in (r.stdout + r.stderr)
    add('version', bool(re.fullmatch(r'\d+\.\d+\.\d+', ver_txt)) and version_src_ok and version_run_ok, f'VERSION={ver_txt!r}')

    completion_ok = bool(re.search(r'^\s*completion\)', ab, re.M) and 'complete ' in ab and '#compdef' in ab
                         and 'completion' in all_test_text)
    add('completion', completion_ok, 'afterburn completion bash|zsh + tests')

    # ---- edition palette contrast (AA) ------------------------------------------
    def lum(h):
        h = h.lstrip('#')
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (f(c) for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    def contrast(a, b):
        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)
    aa_bad = []
    for p in sorted([ROOT / 'colors.toml'] + list((ROOT / '.editions').glob('*/colors.toml'))):
        if not p.exists():
            continue
        d = tomllib.loads(p.read_text())
        bg = d.get('background', '#000000')
        for key in ('foreground', 'accent'):
            if key in d and contrast(d[key], bg) < 4.5:
                aa_bad.append(f'{p.parent.name}:{key}={contrast(d[key], bg):.2f}')
    add('edition-aa', not aa_bad, ', '.join(aa_bad) or 'all foreground/accent >= 4.5:1')

    # ---- theme-only border turn, respecting each edition's ROTATE default --------
    base_lua = read('hyprland.lua')
    glow_lua = read('extras/hyprland-glow.lua')
    base_spin = 'hl.animation({ leaf = "borderangle", enabled = true, speed = 100, bezier = "linear", style = "loop" })'
    spin_errors = []
    if base_spin not in base_lua or base_spin not in glow_lua:
        spin_errors.append('base/glow missing slow borderangle loop')
    spin_speeds = {'slow': '100', 'medium': '50', 'fast': '25'}
    for ed_conf in sorted((ROOT / 'tools/edition-extras').glob('*/edition.conf')):
        edition = ed_conf.parent.name
        lua_path = ROOT / '.editions' / edition / 'hyprland.lua'
        lua_text = lua_path.read_text() if lua_path.exists() else ''
        m_rot = re.search(r'^ROTATE=([a-z]+)\s*$', ed_conf.read_text(), re.M)
        rotate = m_rot.group(1) if m_rot else ''
        m_anim = re.search(r'^hl\.animation\(\{ leaf = "borderangle", enabled = (true|false)(?:, speed = (\d+))?', lua_text, re.M)
        if not lua_path.exists() or not m_anim:
            spin_errors.append(f'{edition}: no borderangle animation')
        elif rotate == 'off':
            if m_anim.group(1) != 'false' or m_anim.group(2) is not None:
                spin_errors.append(f'{edition}: ROTATE=off must disable spin')
        elif rotate not in spin_speeds:
            spin_errors.append(f'{edition}: bad ROTATE {rotate!r}')
        elif m_anim.group(1) != 'true' or m_anim.group(2) != spin_speeds[rotate]:
            spin_errors.append(f'{edition}: expected enabled speed {spin_speeds[rotate]}')
    add('theme-border-spin', not spin_errors,
        ', '.join(spin_errors[:2]) or 'base/glow slow loop; editions match ROTATE defaults')

    # ---- tests count / docs / changelog ----------------------------------------
    trc, tcount, tout = f_tests.result()
    add('tests-pass', trc == 0, f'{tcount} tests')
    add('tests-expanded', trc == 0 and tcount >= 340, f'{tcount} tests (need 340)')
    add('tools-tests-pass', f_tools.result()[0] == 0, 'tools/wallpapers tests')

    new_docs_ok = all(s in readme for s in ('afterburn live', 'afterburn completion', 'NO_COLOR', 'sparks'))
    add('docs-new-features', new_docs_ok, 'README documents live/version/completion/NO_COLOR/sparks')
    cl_ok = bool(re.search(r'^## 2\.0\.9\s+—\s+2026-12-15', changelog, re.M)) and ver_txt == '2.0.9'
    add('changelog-2.0.9', cl_ok, 'CHANGELOG 2.0.9 dated 2026-12-15 matches VERSION')

passed = sum(1 for _, ok, _ in results if ok)
total = len(results)
print(f'SCORE {passed}/{total} tests={tcount}')
for name, ok, detail in results:
    print(f'{"ok  " if ok else "MISS"} {name:22s} {detail}')
if AS_JSON:
    print(json.dumps({'passed': passed, 'total': total, 'tests': tcount,
                      'checks': [{'name': n, 'ok': o, 'detail': d} for n, o, d in results]}, indent=2))
