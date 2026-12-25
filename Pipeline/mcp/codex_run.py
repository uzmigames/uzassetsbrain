"""Open a Codex session, the only allowed way: the Claude Code hook refuses running Codex directly.

  python Pipeline/mcp/codex_run.py --scope <open attempt folder> --piece 00-Body --stage low_uv
      --prompt _tmp/walker-low/codex/prompt.md [--image REF.png ...] [--image-gen]

--scope is the folder the session may write. For a production character (Project/production.json) the stage must be
the runner's open stage, the scope must be inside its open attempt folder, and each attempt gets one session,
reserved in the production log before the launch; Codex then runs with the attempt folder as its writable workspace
and the prompt and log are kept there. A character without production state is refused. A folder
that belongs to no character (_tmp) keeps the log next to the prompt and obeys the same launch timeout.
Every launch defaults to 30 minutes (--timeout-min, maximum 180), limited further by the production deadline.
This launch limit does not implement the shared cumulative blocker budget; restarting never resets that budget.
Put every task of the stage in one prompt. Exit: Codex's exit code, 1 when refused, 2 on invalid input, 124 on timeout.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "mcp-codex-run",
  "stages": ["generation", "fit", "low_uv", "bake", "rig"],
  "status": "candidate",
  "runtime": "System Python 3; codex CLI on PATH",
  "inputs": {"scope": "folder the session may write", "piece_stage": "--piece/--stage inside a route", "prompt": "the stage brief (all its tasks in one prompt)"},
  "outputs": {"log": "codex-<time>.log in the open attempt (production) or next to the prompt (no character)", "production": "reserves the session in the production log"},
  "effects": {"files": "the log and the route sheet; the Codex session writes what its prompt allows", "shared_app": false},
  "usage": "python Pipeline/mcp/codex_run.py --scope PROJECT/PIECE --piece P --stage S --prompt _tmp/JOB/codex/prompt.md [--image REF.png] [--image-gen]",
  "archetypes": [],
  "limits": ["One session per production attempt, reserved in the production log", "Every launch has a timeout; the total time lost on one blocker is the producer's to count"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
sys.path.insert(0, str(ROOT / 'Pipeline/production'))
from run import kill_tree, locate  # noqa: E402
from directives import load as load_directives, save_snapshot  # noqa: E402


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix() if Path(path).resolve().is_relative_to(ROOT) else str(path)


def command(images, image_gen, model=None, effort=None):
    cmd = [shutil.which('codex') or 'codex', 'exec', '-c', 'windows.sandbox="unelevated"']   # npm installs codex.CMD
    if image_gen:
        cmd += ['-c', 'model_provider="openai"']    # image_gen exists only on the openai provider
    if model:
        cmd += ['-c', f'model={json.dumps(model)}']          # another model of the configured provider
    if effort:
        cmd += ['-c', f'model_reasoning_effort={json.dumps(effort)}']
    for image in images:
        cmd += ['-i', str(Path(image).resolve())]
    return cmd + ['-s', 'workspace-write', '--skip-git-repo-check', '-']


def timeout_minutes(value):
    try:
        minutes = float(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError('timeout must be finite, positive and at most 180 minutes') from None
    if not math.isfinite(minutes) or not 0 < minutes <= 180:
        raise argparse.ArgumentTypeError('timeout must be finite, positive and at most 180 minutes')
    return minutes


def launch_deadline(minutes, stage_deadline=None):
    deadline = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    if stage_deadline:
        deadline = min(deadline, datetime.fromisoformat(stage_deadline))
    return deadline


def run_session(argv, *, input, stdout, stderr, cwd, timeout):
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr, cwd=cwd,
                            start_new_session=os.name != 'nt')
    try:
        proc.communicate(input=input, timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        return subprocess.CompletedProcess(argv, 124)
    except BaseException:
        kill_tree(proc)
        raise
    finally:
        if proc.stdin is not None:
            proc.stdin.close()
    return subprocess.CompletedProcess(argv, proc.returncode)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--scope', required=True, help='folder the session may write')
    parser.add_argument('--piece')
    parser.add_argument('--stage')
    parser.add_argument('--prompt', required=True)
    parser.add_argument('--image', action='append', default=[])
    parser.add_argument('--image-gen', action='store_true', help='use the openai provider (built-in image_gen)')
    parser.add_argument('--model', help='model of the configured provider (default: the Codex configuration)')
    parser.add_argument('--reasoning-effort', help='reasoning effort for --model (default: the Codex configuration)')
    parser.add_argument('--timeout-min', type=timeout_minutes, default=30.0,
                        help='launch timeout in minutes, positive and at most 180 (default: 30)')
    parser.add_argument('--reference-prep', action='store_true',
                        help='images and reference records only, scoped inside a creature Concept folder or the '
                             'private concepts/ workspace; no 3D stage')
    args = parser.parse_args(argv)
    prompt = Path(args.prompt).resolve()
    if not prompt.exists():
        print(json.dumps({'error': f'prompt missing: {prompt}'}))
        return 2
    scope = (ROOT / args.scope if not Path(args.scope).is_absolute() else Path(args.scope)).resolve()
    try:
        directives, hashes = load_directives()
    except (OSError, ValueError) as exc:
        print(json.dumps({'refused': f'cannot load mandatory directives: {exc}'}))
        return 1
    state, route_path = locate(scope)
    try:
        creature_scope = scope.relative_to((ROOT / 'Creatures').resolve()).parts
    except ValueError:
        creature_scope = ()
    if state == 'legacy' and len(creature_scope) >= 2:
        state = 'missing'
        route_path = ROOT / 'Creatures' / creature_scope[0] / creature_scope[1] / 'Project/production.json'
    reference_prep = args.reference_prep
    if reference_prep:
        try:
            relative = scope.relative_to((ROOT / 'Creatures').resolve())
        except ValueError:
            relative = Path('.')
        in_concepts = scope.is_relative_to((ROOT / 'concepts').resolve())    # private concept workspace
        if (not (in_concepts or (len(relative.parts) >= 3 and relative.parts[2] == 'Concept'))
                or not args.image_gen or args.piece or args.stage):
            print(json.dumps({'refused': '--reference-prep requires --image-gen, a scope inside '
                              'Creatures/<Family>/<Name>/Concept or concepts/, and no --piece/--stage'}))
            return 1
        directives += ('\n\nREFERENCE PREPARATION ONLY: create reference images and their prompts/records '
                       'inside the allowed Concept folder. Preserve existing canonical images. '
                       'No 3D generation, base creation, Project writes, stage execution or approvals. '
                       'The producer submits the complete package through run.py references.\n\n'
                       + (ROOT / 'Docs/Manual/03-conceito-e-referencias.md').read_text(encoding='utf-8'))
    if state == 'missing' and not reference_prep:
        print(json.dumps({'refused': f'no production state: start the character with Pipeline/production/run.py init ({route_path})'}))
        return 1
    stamp = datetime.now(timezone.utc).astimezone()
    log = prompt.parent / f'log-{stamp:%Y%m%d-%H%M%S}.txt'
    cwd = ROOT
    stage_deadline = None
    if reference_prep:
        scope.mkdir(parents=True, exist_ok=True)
        cwd = scope
        log = scope / f'codex-references-{stamp:%Y%m%d-%H%M%S}.log'
    elif state == 'production':
        sys.path.insert(0, str(ROOT / 'Pipeline/production'))
        import run as production
        if not (args.piece and args.stage):
            print(json.dumps({'error': '--piece and --stage are required for a production character'}))
            return 2
        try:
            p = production.Production(route_path.parent.parent)
            p.can(args.piece, args.stage)
            attempt = p.attempt_dir(args.piece, args.stage, p.open_lane(args.piece, args.stage)[2]['attempt']).resolve()
            if not scope.is_relative_to(attempt):
                raise production.Blocked(f'the scope must be inside the open attempt {rel(attempt)}, not {rel(scope)}')
            stage_deadline = p.state(args.piece, args.stage)['deadline']
            if not stage_deadline or datetime.fromisoformat(stage_deadline) <= datetime.now(timezone.utc):
                raise production.Blocked('production stage has no remaining launch time')
            p.reserve_codex(args.piece, args.stage)          # one session per attempt, recorded before the launch
        except (production.Blocked, production.Invalid) as exc:
            print(json.dumps({'refused': str(exc)}))
            return 1
        log = attempt / f'codex-{stamp:%Y%m%d-%H%M%S}.log'
        shutil.copyfile(prompt, attempt / f'codex-{stamp:%Y%m%d-%H%M%S}-prompt.md')
        cwd = attempt                                          # codex workspace-write: writes only inside the attempt
    deadline = launch_deadline(args.timeout_min, stage_deadline)
    seconds = (deadline - datetime.now(timezone.utc)).total_seconds()
    timebox = (f'LAUNCH TIMEBOX: at most {seconds:.3f} seconds; deadline {deadline.isoformat()}. '
               'Stop and report before this deadline. Never restart or rename a task to reset the shared blocker budget. '
               'This launch timeout does not enforce cumulative blocker accounting.\n')
    effective = directives + '\n\n' + timebox + '\n--- SCOPED TASK ---\n' + prompt.read_text(encoding='utf-8')
    save_snapshot(log.parent, directives, hashes, prefix=log.stem + '-directives')
    log.with_suffix('.prompt.md').write_text(effective, encoding='utf-8', newline='')
    with log.open('wb') as out:
        out.write(timebox.encode('utf-8'))
        out.flush()
        remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
        if remaining <= 0:
            print(json.dumps({'refused': 'launch deadline expired before process start', 'log': str(log)}))
            return 1
        run = run_session(command(args.image, args.image_gen, args.model, args.reasoning_effort), input=effective.encode('utf-8'), stdout=out,
                          stderr=subprocess.STDOUT, cwd=cwd, timeout=remaining)
        if run.returncode == 124:
            out.write(b'\nSTOP: launch timed out; launched process tree terminated. Report blocker before further work.\n')
    print(json.dumps({'exit': run.returncode, 'log': str(log), 'deadline': deadline.isoformat(),
                      'timed_out': run.returncode == 124}))
    return run.returncode


if __name__ == '__main__':
    sys.exit(main())
