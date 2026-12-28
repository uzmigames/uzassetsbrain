"""python Pipeline/rig/body_anim_stage.py BODY --out OUT --rig RIG.blend --name NAME [the other arguments of the stage of that body]
The stage of the clips for a new recipe: hexapod_anim_stage.py (BODY hexapod, serpent, dome_quadruped, hooked_serpent), winged_biped_anim_stage.py,
chain_quadruped_anim_stage.py or tailed_biped_anim_stage.py (BODY as the name of the file) as it is, with the clips
written by body_clips.py, without Blender. Where rig.uzsource of body_rig.py lies beside RIG.blend it is read in its place; without it Blender opens the .blend once to write it down.
--rig may be that rig.uzsource itself (rig.blend still lies beside it): then clips.json and anim-report.json name its hash, which engine_check.py --rom-rig rig.uzsource asks for.
A file of its own because the runner refuses a stage whose tool changed after it was opened: recipes that name the old stages go on as they are. The review frames are drawn by
clip_frames.py with UzCatalog, without Blender. Two of them write and draw in one call (--review), or in jobs of their own (`keys`, `fbx`, `shots`): `written` takes that apart. Docs/analysis/blender-free/13-clips.md."""
import importlib
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chain_quadruped_anim_stage as base  # noqa: E402
import rig_stage as common  # noqa: E402

OLD, NEW = HERE / 'chain_quadruped_anim_blender.py', HERE / 'body_clips.py'
BIPED = HERE / 'tailed_biped_anim_blender.py'
FRAMES, REVIEWS = HERE / 'clip_frames.py', {'hexapod_anim_review_blender.py': 'clips', 'winged_biped_review_blender.py': 'jobs'}
HEXAPOD = ('hexapod', 'serpent', 'dome_quadruped', 'hooked_serpent')
OTHERS = ('winged_biped', 'chain_quadruped', 'tailed_biped')
in_blender = common.blender


def ran(tool, args, log, minutes):
    """One of the new tools; a document beside the .blend that it is given is read in its place."""
    args = [str(a) for a in args]
    source = args.index('--blend' if '--blend' in args else '--rig') + 1
    document = Path(args[source]).with_suffix('.uzsource')
    args[source] = str(document if document.is_file() else args[source])
    argv, started = [sys.executable, str(tool), *args], time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(argv) + '\n')
        stream.flush()
        try:
            done = subprocess.run(argv, cwd=common.ROOT, stdout=stream, stderr=subprocess.STDOUT, timeout=minutes * 60, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        except subprocess.TimeoutExpired:
            raise common.Failed(f'{tool.name} {args[0]} timed out after {minutes} min')
    if done.returncode:
        raise common.Failed(f'{tool.name} {args[0]} failed: ' + ' | '.join(Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-4:]))
    return time.time() - started


def told(args, flag):
    return Path(args[args.index(flag) + 1])


def written(blend, script, args, log, minutes):
    """The writing of the clips and their review frames by the new tools, with the arguments that the stage has for the old ones; any other script as it was."""
    script, args = Path(script), [str(a) for a in args]
    if script.name in REVIEWS:
        return ran(FRAMES, [REVIEWS[script.name], *args], log, minutes)
    if script == BIPED and args[0] == 'shots':
        return ran(FRAMES, args, log, minutes)
    if script == BIPED and args[0] == 'fbx':
        return 0.                                          # `keys` wrote them
    if script == BIPED and args[0] == 'keys':
        out, name = told(args, '--out'), json.loads(told(args, '--clips').read_text(encoding='utf8'))['name']
        took = ran(NEW, ['apply', *args[1:], '--name', name], log, minutes)
        (out / 'readback.npz').replace(out / 'readback-all.npz')                               # the name under which the stage looks for it
        (out / 'readback.json').unlink()
        return took
    if script not in (OLD, BIPED):
        return in_blender(blend, script, args, log, minutes)
    if '--review' not in args:
        return ran(NEW, args, log, minutes)
    at = args.index('--review')
    folder, args = args[at + 1], args[:at] + args[at + 2:]
    took, names = ran(NEW, args, log, minutes), [c['name'] for c in json.loads(told(args, '--clips').read_text(encoding='utf8'))['clips']]
    return took + ran(FRAMES, ['clips', '--blend', told(args, '--out') / 'animations.uzsource', '--out', folder, '--clips', ','.join(names)], log, minutes)


def main(argv=None):
    body, *argv = sys.argv[1:] if argv is None else argv
    if body in HEXAPOD:
        import hexapod_anim_stage as stage
        argv += ['--body', body]
    elif body in OTHERS:
        stage = importlib.import_module(body + '_anim_stage')
    else:
        raise SystemExit(f'BODY is one of {", ".join((*HEXAPOD, *OTHERS))}, not {body}')
    common.blender = written
    given = next((k + 1 for k, a in enumerate(argv[:-1]) if a == '--rig' and argv[k + 1].lower().endswith('.uzsource')), None)
    if given is None:
        return stage.main(argv)
    document, blend = Path(argv[given]).resolve(), Path(argv[given]).resolve().with_suffix('.blend')
    if not document.is_file() or not blend.is_file():
        raise SystemExit(f'{document} is needed, with rig.blend beside it')
    argv[given] = str(blend)                             # the stage checks and names a .blend; `written` reads the document
    before = base.digest(document)
    code = stage.main(argv)
    if base.digest(document) != before:
        raise SystemExit(f'{document} changed during the stage')
    out = Path(argv[argv.index('--out') + 1]).resolve()
    for name in ('clips.json', 'anim-report.json'):
        if (out / name).is_file():
            report = json.loads((out / name).read_text(encoding='utf8'))
            report.update(rig_sha256=before, **({'rig': str(document)} if 'rig' in report else {}))
            (out / name).write_text(json.dumps(report, indent=1), encoding='utf8')
    return code


if __name__ == '__main__':
    raise SystemExit(main())
