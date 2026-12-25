"""Claude Code PreToolUse hook: a production character is written only inside its open attempt, through the runner.

Registered in .claude/settings.json for Bash, PowerShell, Write, Edit, MultiEdit, NotebookEdit and the Blender MCP
code tool. A production character is a Creatures/<Family>/<Name> whose Project/production.json exists. The hook
refuses:
  - Write/Edit of any production.json, of any file the runner registered, and of any file inside a production
    character's Project/ that is not inside the open attempt folder;
  - a shell segment whose program writes (Blender, Unreal, copy/move/remove, redirection, python or node scripts
    other than the guarded tools) and that targets a production Project/ path outside the open attempt, or that
    runs after a `cd` into such a path;
  - running `codex ... exec` directly, anywhere (Codex sessions go through Pipeline/mcp/codex_run.py);
  - a foreground wait: a shell loop that sleeps, or a single sleep over 60 s, unless the call runs in the background
    (a long job gets a completion notice while the agent works the other lane; one creature lost 2 hours to
    foreground poll loops);
  - Blender MCP code that names a production Project/ path outside the open attempt and saves or exports.
The guarded tools authorize themselves with the runner (part_high_stage.py refuses any --out other than the exact
open source attempt of its --piece, which it only reads). The animation, export, ragdoll and Unreal tools may name a
registered file as the value of an input option (READ_OPTIONS), where they only read it; what they write (--out, a
redirection, any other argument) is refused as before. Read-only commands and everything outside production
characters pass. Scripts that compute their destination
cannot be seen here; the runner's artifact hashes catch any change to a registered file.
This hook runs before every command, so the hash of a reference file is kept (KEPT) and taken again only when the size or
the date of the file changes; every rule above is still decided anew each time, and the runner itself never uses KEPT.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
GUARDED = ('pipeline/production/run.py', 'pipeline/mcp/codex_run.py',
           'pipeline/generation/part_high_stage.py',
           'pipeline/production/occurrences.py')    # writes only Docs/occurrences.jsonl; reads (hashes) artifacts
ANIMATION = ('--rig', '--basecolor')
READ_OPTIONS = {                                    # per tool, the options whose value it only reads; checked in its code before it is listed
    'pipeline/rig/hexapod_anim_stage.py': ANIMATION, 'pipeline/rig/winged_biped_anim_stage.py': ANIMATION,
    'pipeline/rig/tailed_biped_anim_stage.py': ANIMATION, 'pipeline/rig/chain_quadruped_anim_stage.py': ('--rig',),
    'pipeline/engine/engine_export_stage.py': ('--rig', '--basecolor', '--normal', '--orm', '--emissive', '--opacity', '--animations', '--high',
                                               '--spp', '--contract'),
    'pipeline/engine/engine_check.py': ('--source', '--delivered-fbx', '--rest', '--maps', '--texture-manifest', '--rom-rig', '--clips'),
    'pipeline/engine/ragdoll_bodies.py': ('--rig',),
    'pipeline/engine/ue_creature_live.py': ('--bodies', '--clips', '--source', '--rig-report')}
READERS = {'ls', 'cat', 'head', 'tail', 'grep', 'rg', 'find', 'git', 'wc', 'file', 'stat', 'echo', 'diff', 'du', 'cd',
           'get-childitem', 'get-content', 'select-string', 'test-path', 'get-item', 'resolve-path', 'sha256sum', 'md5sum',
           'cygpath', 'dir', 'type', 'more', 'less', 'sort', 'uniq', 'jq', 'printf', 'true', 'pwd', 'date', 'which', 'where'}
KEPT = Path(__file__).resolve().parent / '__pycache__' / 'guard-hashes.json'
SEGMENTS = re.compile(r'&&|\|\||;|\n|\||\$\(|`')
BLOCKS = re.compile(r'&&|\|\||;|\n|\||\$\(|`|\{|\}|\(|\)')
LOOP = re.compile(r'^(while|until|for|foreach|do)\b|\bdo$', re.I)
MAX_SLEEP_S = 60
BLENDER_WRITE = re.compile(r'save_as_mainfile|save_mainfile|export_scene|export_mesh|\.save\(|\.write|shutil|os\.remove|unlink', re.I)


def norm(text):
    return str(text).replace('\\', '/').lower().rstrip('/')


def productions(root=ROOT):
    """Per production character: its Project/ path, open attempt folders and registered files (normalised)."""
    out = []
    for state in (root / 'Creatures').glob('*/*/Project/production.json'):
        project = norm(state.parent.relative_to(root))
        info = {'project': project, 'open': [], 'registered': set()}
        try:
            events = json.loads(state.read_text(encoding='utf8'))['events']
        except (OSError, ValueError, KeyError):
            out.append(info)
            continue
        last = {}
        for e in events:
            key = (e.get('piece'), e.get('stage'))
            if e['action'] == 'open':
                last[key] = norm(e['data']['dir'])
            elif e['action'] in ('result', 'invalidated') and key in last:
                last.pop(key)
            if e['action'] == 'result':
                for items in e['data'].get('artifacts', {}).values():
                    info['registered'] |= {norm(f['path']) for f in items}
            if e['action'] == 'init':
                creature = state.parent.parent.relative_to(root)
                info['registered'] |= {norm(creature / path) for path in e['data'].get('refs', {}).values()}
            if e['action'] == 'references' and e['data'].get('passed'):
                creature = state.parent.parent.relative_to(root)
                info['registered'] |= {norm(creature / path) for path in e['data'].get('hashes', {})}
        info['open'] = list(last.values())
        # An old open event is not a capability when its references are missing or stale.
        try:
            from run import Production, Invalid, Blocked
            readiness = Production(state.parent.parent).reference_status()
            if not readiness['ready']:
                info['open'] = []
                info['blocked'] = readiness['reason']
        except (OSError, ValueError, KeyError, Invalid, Blocked) as exc:
            info['open'] = []
            info['blocked'] = f'cannot validate production references: {exc}'
        out.append(info)
    return out


def remembering(kept, kind, take):
    """take(path), a hash of one file, asked again only when the size or the date of the file changed. kept: {key: [size, date, hash]}."""
    def ask(path):
        info = os.stat(path)
        key, state = f'{kind}|{os.path.abspath(path)}', [info.st_size, info.st_mtime_ns]
        found = kept.get(key)
        if not (isinstance(found, list) and found[:2] == state and len(found) == 3):
            found = kept[key] = [*state, take(path)]
        return found[2]
    return ask


def productions_quickly():
    """productions() with the hashes of unchanged reference files taken from KEPT."""
    import run
    try:
        from Pipeline.production import reference_gate                      # the order run.py imports it in
    except ModuleNotFoundError:
        import reference_gate
    try:
        kept = json.loads(KEPT.read_text(encoding='utf8'))
        kept = kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
        kept = {}
    before = dict(kept)
    run.sha256 = remembering(kept, 'file', run.sha256)
    reference_gate.sha = remembering(kept, 'file', reference_gate.sha)
    reference_gate.pixels_sha = remembering(kept, 'pixels', reference_gate.pixels_sha)
    infos = productions()
    if kept != before:
        part = KEPT.with_suffix(f'.{os.getpid()}.tmp')
        try:
            KEPT.parent.mkdir(exist_ok=True)
            part.write_text(json.dumps(kept), encoding='utf8')
            os.replace(part, KEPT)
        except OSError:                                                     # another session writes it now: the next call does
            part.unlink(missing_ok=True)
    return infos


def relative(path, cwd):
    """Normalised repo-relative form of a path written in a command or a tool call."""
    p = Path(path)
    if not p.is_absolute():
        p = Path(cwd) / p
    try:
        return norm(p.resolve().relative_to(ROOT))
    except (ValueError, OSError):
        text = norm(p)
        anchor = text.find('creatures/')
        return text[anchor:] if anchor >= 0 else text


def writable(path, infos):
    """None when a repo-relative path may be written, else the reason."""
    if path.endswith('/production.json') or path == 'production.json':
        return 'production.json is written only by Pipeline/production/run.py; never edit it'
    if path.rsplit('/', 1)[-1] in ('production.writer.json', '.production-ownership.lock'):
        return 'production ownership records are managed only by the production writers; never edit or delete them'
    for info in infos:
        if path in info['registered']:
            return f'{path} is a registered artifact or reference; preserve it and create a new version'
        if path == info['project'] or path.startswith(info['project'] + '/'):
            if any(path == d or path.startswith(d + '/') for d in info['open']):
                return None
            return (f'{info["project"]} belongs to a production character: write only inside the open attempt folder '
                    f'({", ".join(info["open"]) or info.get("blocked", "none open: run.py status")}) '
                    'and finish with run.py submit')
    return None


def program_of(tokens):
    tokens = [t for t in tokens if t not in ('&', 'call', 'start', 'sudo')]
    while tokens and re.match(r'^\w+=', tokens[0]):
        tokens = tokens[1:]
    if not tokens:
        return '', []
    name = norm(tokens[0]).rsplit('/', 1)[-1]
    return re.sub(r'\.(exe|cmd|bat|ps1)$', '', name), tokens[1:]


def without_inputs(program, args, cwd):
    """The arguments of a listed project tool without the values of its input options; None for every other command."""
    if not re.fullmatch(r'python[\d.]*|py', program) or not args:
        return None
    options = READ_OPTIONS.get(relative(args[0], cwd))
    if options is None:
        return None
    return [a for i, a in enumerate(args) if not (i > 1 and args[i - 1] in options and not a.startswith('-'))]


HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(.*?)^\s*\2\s*$", re.S | re.M)
HERESTRING = re.compile(r"@(['\"])\r?\n.*?^\1@", re.S | re.M)


def strip_data(command):
    """Heredoc and PowerShell here-string bodies are data fed to a program, not commands (unless a shell reads them)."""
    def body(match):
        before = command[:match.start()].split('\n')[-1]
        feeds_shell = re.search(r'\b(bash|sh|zsh|pwsh|powershell|cmd)(\.exe)?\s*(-s\s*)?$', before.strip())
        return match.group(0) if feeds_shell else match.group(0)[:match.start(3) - match.start()]
    return HERESTRING.sub("''", HEREDOC.sub(body, command))


def seconds_of(program, args):
    """Seconds a sleep-like command waits, or None when the segment is not one."""
    try:
        if program == 'sleep' and args:
            text = args[0].lower()
            unit = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}.get(text[-1])
            return float(text[:-1]) * unit if unit else float(text)
        if program == 'start-sleep' and args:
            flag = args[0].lower() if args[0].startswith('-') else '-seconds'
            value = float(args[1] if args[0].startswith('-') else args[0])
            return value / 1000 if flag.startswith(('-m', '-ms')) else value
        if program == 'timeout' and len(args) >= 2 and args[0].lower() == '/t':
            return float(args[1])
    except (ValueError, IndexError):
        return 0.0
    return None


def wait_reason(command):
    """A foreground shell wait: a loop that sleeps, or one sleep over MAX_SLEEP_S."""
    loop, sleeps = False, []
    for segment in BLOCKS.split(command):
        text = segment.strip()
        if not text:
            continue
        loop = loop or bool(LOOP.search(text))
        tokens = text.replace('\\', '/').split()
        while tokens and tokens[0].lower() in ('do', 'then', 'else', '{', '}'):
            tokens = tokens[1:]
        program, args = program_of(tokens)
        seconds = seconds_of(program, args)
        if seconds is not None:
            sleeps.append(seconds)
    if sleeps and loop:
        return ('a foreground wait loop: run the job in the background (Bash run_in_background, a Monitor) and work the '
                "other lane until its completion notice; never sit in a sleep loop (Deliver, don't wander)")
    if sleeps and max(sleeps) > MAX_SLEEP_S:
        return (f'a foreground sleep over {MAX_SLEEP_S} s: run the job in the background and work the other lane until '
                "its completion notice (Deliver, don't wander)")
    return None


def shell_reason(command, cwd, infos, background=False):
    cwd = Path(cwd or ROOT)
    command = strip_data(command)
    if not background:
        reason = wait_reason(command)
        if reason:
            return reason
    for segment in SEGMENTS.split(command):
        text = segment.strip()
        if not text:
            continue
        try:
            tokens = shlex.split(text.replace('\\', '/'), posix=True)     # Windows paths: keep separators
        except ValueError:
            tokens = text.replace('\\', '/').split()
        program, args = program_of(tokens)
        if program == 'codex' and 'exec' in args:
            return ('running `codex exec` directly is not allowed: open Codex sessions with Pipeline/mcp/codex_run.py '
                    '(production stages launch them through Pipeline/production/run.py)')
        if program in ('cd', 'set-location', 'pushd') and args:
            cwd = Path(args[-1]) if Path(args[-1]).is_absolute() else cwd / args[-1]
            continue
        if not infos:
            continue
        script = norm(args[0]) if args else ''
        guarded = any(script.endswith(g) for g in GUARDED)
        redirect = re.findall(r'(?<![0-9&])>>?\s*("[^"]+"|\'[^\']+\'|\S+)', text)
        writes = (program not in READERS and not guarded) or bool(redirect)
        if program == 'sed' and '-i' not in args and not redirect:
            writes = False
        if not writes:
            continue
        others = without_inputs(program, args, cwd)
        if others is not None:
            args, text = others, ' '.join(others)
        targets = [t for t in args + [r.strip('"\'') for r in redirect] if re.search(r'[\\/]', t) or t.endswith(('.json', '.blend', '.png', '.spp', '.fbx'))]
        here = relative('.', cwd)
        embedded = re.findall(r'creatures/[^\s\'"`,;()]+', norm(text))     # paths inside code strings (node -e, python -c)
        candidates = [relative(t, cwd) for t in targets] + embedded + [here]
        for path in candidates:
            if path == here and not any(here == i['project'] or here.startswith(i['project'] + '/') for i in infos):
                continue
            reason = writable(path, infos)
            if reason:
                return f'this command writes into a production character outside the runner: {reason}'
    return None


def decide(payload, infos):
    """Reason to deny, or None."""
    tool, data = payload.get('tool_name', ''), payload.get('tool_input') or {}
    cwd = payload.get('cwd') or str(ROOT)
    if tool in ('Write', 'Edit', 'NotebookEdit', 'MultiEdit'):
        path = data.get('file_path') or data.get('notebook_path') or ''
        return writable(relative(path, cwd), infos) if path else None
    if tool in ('Bash', 'PowerShell'):
        return shell_reason(data.get('command', ''), cwd, infos, background=bool(data.get('run_in_background')))
    if tool.startswith('mcp__blender__'):
        code = json.dumps(data)
        if not BLENDER_WRITE.search(code):
            return None
        for info in infos:
            for match in re.finditer(r'[A-Za-z]:[\\/]+[^"\'\s]*|creatures[\\/][^"\'\s]*', code, re.I):
                path = relative(match.group(0).replace('\\\\', '/'), cwd)
                if path.startswith(info['project']):
                    reason = writable(path, infos)
                    if reason:
                        return f'Blender MCP code may not save or export here: {reason}'
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read() or '{}')
    except json.JSONDecodeError:
        return 0
    reason = decide(payload, productions_quickly())
    if reason:
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                                 'permissionDecisionReason': 'PRODUCTION GUARD: ' + reason}}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
