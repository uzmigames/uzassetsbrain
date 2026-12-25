"""Stage body/concept_rest of the humanoid route: the canonical character redrawn on the base's rest-pose renders
(front, back, side) by one Codex image job, from the fixed prompt template Pipeline/production/prompts/concept-rest-pose.md.

  python Pipeline/production/concept_rest.py --out DIR --character Walker --ref CANONICAL.png
         --rest-front F.png --rest-back B.png --rest-side S.png [--timeout-min 40] [--dry-run]

Writes DIR/codex/prompt.md (the template filled), launches Pipeline/mcp/codex_run.py --image-gen with the four images
attached (inside a runner stage: with the stage's piece and stage, so the session is reserved in the production log),
then checks DIR/images/{front,back,side}.png (PNG, at least 1000 px on the short side) and writes
DIR/images/receipt.json (sizes, sha256, seconds, status). --dry-run writes the prompt and stops.
Exit 0 when the three images exist, 1 when the job failed or an image is missing, 2 on invalid input.
Measured on the clothed humanoid concept set: one Codex image job of 14 images took 15.9 min; three images should
take a few minutes. The built-in tool returns 1254 x 1254 and exposes no size parameter.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "production-concept-rest",
  "stages": ["generation"],
  "status": "candidate",
  "runtime": "System Python 3; codex CLI with the openai provider (image_gen) through Pipeline/mcp/codex_run.py",
  "inputs": {"ref": "canonical concept PNG", "rest_renders": "the base stage's front, back and side renders", "character": "name for the prompt"},
  "outputs": {"images": "DIR/images/{front,back,side}.png", "refs": "DIR/images/refs.json (written by Codex)", "receipt": "DIR/images/receipt.json", "prompt": "DIR/codex/prompt.md"},
  "effects": {"files": "writes DIR/codex and DIR/images; one Codex session", "shared_app": false},
  "usage": "python Pipeline/production/concept_rest.py --out DIR --character NAME --ref REF.png --rest-front F.png --rest-back B.png --rest-side S.png",
  "archetypes": ["humanoid"],
  "limits": ["The tool checks that the images exist and are large enough; whether they match the concept and the pose is the stage's reviewer panel",
             "Image size is the generator's native square (1254 px measured)"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
TEMPLATE = ROOT / 'Pipeline/production/prompts/concept-rest-pose.md'
CODEX = ROOT / 'Pipeline/mcp/codex_run.py'
VIEWS = ('front', 'back', 'side')
MIN_SIDE_PX = 1000


def png_size(path):
    """(width, height) of a PNG from its header, or None when the file is not a PNG."""
    with open(path, 'rb') as stream:
        head = stream.read(24)
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n' or head[12:16] != b'IHDR':
        return None
    return struct.unpack('>II', head[16:24])


def render_prompt(out, character):
    text = TEMPLATE.read_text(encoding='utf8')
    return text.replace('{out}', str(out).replace('\\', '/')).replace('{character}', character)


def check_outputs(out):
    """The receipt's image checks: every view present, a PNG, at least MIN_SIDE_PX on its short side."""
    images, failures = {}, []
    for view in VIEWS:
        path = out / 'images' / f'{view}.png'
        if not path.is_file() or path.stat().st_size == 0:
            failures.append(f'{view}: missing')
            continue
        size = png_size(path)
        if size is None:
            failures.append(f'{view}: not a PNG')
            continue
        if min(size) < MIN_SIDE_PX:
            failures.append(f'{view}: {size[0]}x{size[1]} is below {MIN_SIDE_PX} px')
        with open(path, 'rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        images[view] = {'path': str(path), 'pixel_size': list(size), 'sha256': digest, 'bytes': path.stat().st_size}
    return images, failures


def launch(out, prompt, images, timeout_min):
    """One Codex image session; inside a runner stage the piece and stage come from the runner's environment."""
    argv = [sys.executable, str(CODEX), '--scope', str(out), '--prompt', str(prompt), '--image-gen']
    stage = os.environ.get('UZ_PRODUCTION_STAGE')
    if stage:
        _, piece, stage_id, _ = stage.split('|')
        argv += ['--piece', piece, '--stage', stage_id]
    for image in images:
        argv += ['--image', str(image)]
    started = time.time()
    try:
        run = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=timeout_min * 60)
        return run.returncode, run.stdout[-4000:] + run.stderr[-4000:], time.time() - started, False
    except subprocess.TimeoutExpired:
        return None, f'Codex timed out after {timeout_min} min', time.time() - started, True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--character', required=True)
    parser.add_argument('--ref', required=True)
    parser.add_argument('--rest-front', required=True)
    parser.add_argument('--rest-back', required=True)
    parser.add_argument('--rest-side', required=True)
    parser.add_argument('--timeout-min', type=float, default=40)
    parser.add_argument('--dry-run', action='store_true', help='write the prompt only')
    a = parser.parse_args(argv)
    out = Path(a.out).resolve()
    inputs = [Path(p).resolve() for p in (a.ref, a.rest_front, a.rest_back, a.rest_side)]
    for path in inputs:
        if not path.is_file() or png_size(path) is None:
            print(f'INVALID: {path} is not a PNG')
            return 2
    (out / 'codex').mkdir(parents=True, exist_ok=True)
    (out / 'images').mkdir(parents=True, exist_ok=True)
    prompt = out / 'codex' / 'prompt.md'
    prompt.write_text(render_prompt(out, a.character), encoding='utf8')
    if a.dry_run:
        print(f'DRY RUN: prompt written to {prompt}')
        return 0
    code, log, seconds, timed_out = launch(out, prompt, inputs, a.timeout_min)
    (out / 'codex' / 'launch.log').write_text(log, encoding='utf8')
    images, failures = check_outputs(out)
    if timed_out:
        failures.insert(0, f'Codex timed out after {a.timeout_min} min (infrastructure failure)')
    elif code != 0:
        failures.insert(0, f'Codex exited {code}: see {out / "codex" / "launch.log"}')
    receipt = {'status': 'pass' if not failures else 'fail', 'failures': failures, 'images': images,
               'inputs': {k: {'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for k, p in zip(('ref', 'front', 'back', 'side'), inputs)},
               'timings_s': {'codex_s': round(seconds, 1)}, 'character': a.character, 'template': str(TEMPLATE.relative_to(ROOT))}
    (out / 'images' / 'receipt.json').write_text(json.dumps(receipt, indent=1), encoding='utf8')
    print(f'{receipt["status"].upper()}: {out / "images" / "receipt.json"}' + ('' if not failures else ': ' + '; '.join(failures)))
    return 0 if not failures else 1


if __name__ == '__main__':
    sys.exit(main())
