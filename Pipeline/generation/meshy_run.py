"""Stage high/source of the production recipes: one Meshy image-to-3D job from the stage's images, waited by terminal
status, downloaded, imported at the contract height and shown on a clay board next to its inputs.

  python Pipeline/generation/meshy_run.py --out DIR --name body --images FRONT.png [BACK.png SIDE.png ...]
         [--height-m 1.76] [--timeout-min 60] [--poll-s 20] [--glb EXISTING.glb] [--no-import]

Steps, each timed into DIR/high/report.json:
  1. Meshy: 2-4 images use multi-image-to-3d (2K geometry, primary view first), one image uses image-to-3d (4K).
     The journal DIR/meshy/manifest.json makes the submit idempotent: a rerun with the same name never submits twice
     (Pipeline/generation/meshy_session.py). The credential comes from MESHY_API_KEY or the root .env and is never
     printed. The job is polled every --poll-s until SUCCEEDED, FAILED or CANCELED, or --timeout-min.
  2. Download the GLB into DIR/meshy/<name>/.
  3. Pipeline/generation/part_high_import.py --figure, on the processor: one uniform scale to --height-m with
     the soles at z = 0, the hip-level centre at the origin and the face toward -Y; its objects keep their names; counts;
     DIR/high/<name>.blend and high.npz; clay renders next to each input image
     (DIR/review/clay-board-<view>.png, views named front/back/side/... in the order of --images) with the silhouette
     IoU of each pair in the report; closes of the head, hands and feet (DIR/review/clay-detail-*.png).
--glb skips Meshy (a repair of the import, or a test); --no-import stops after the download.
Exit 0 when the GLB, the .blend, the board and the closes exist; 1 when the job failed or timed out; 2 on bad input.
The shape itself is judged by the stage's reviewer panel against the inputs, not by this tool.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "generation-meshy-run",
  "stages": ["generation", "geometry"],
  "status": "candidate",
  "runtime": "System Python 3 (numpy, Pillow, OpenCV); Meshy API credential; UzToolbox; curl",
  "inputs": {"images": "1-4 PNG/JPEG views, primary first", "height_m": "contract height", "out": "attempt folder"},
  "outputs": {"glb": "DIR/meshy/<name>/model.glb", "high": "DIR/high/<name>.blend", "report": "DIR/high/report.json", "board": "DIR/review/clay-board-<view>.png", "closes": "DIR/review/clay-detail-*.png"},
  "effects": {"files": "writes DIR/meshy, DIR/high, DIR/review; spends Meshy credits once per name", "shared_app": false},
  "usage": "python Pipeline/generation/meshy_run.py --out DIR --name body --images FRONT.png BACK.png SIDE.png --height-m 1.76",
  "archetypes": ["humanoid"],
  "limits": ["Multi-image geometry is 2K at most (Meshy); a single image gives 4K", "The IoU is a framing check, not the geometry gate"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import meshy_session  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1] / 'panel'))
import now  # noqa: E402

IMPORT_SCRIPT = ROOT / 'Pipeline/generation/part_high_import.py'
CLOSES = {'head': (.925, .27), 'hands': (.5, .54), 'feet': (.07, .27)}          # height of the middle and size of the view, in heights of the figure
BOARD_GAP = 16
TERMINAL = ('SUCCEEDED', 'FAILED', 'CANCELED')
DEFAULT_VIEWS = ('front', 'back', 'side', 'three_quarter')


class Failed(Exception):
    pass


def wait_for(session, name, timeout_s, poll_s, sleep=time.sleep, clock=time.time):
    """Poll one task until a terminal status; returns the record. Raises Failed on timeout."""
    started = clock()
    while True:
        record = session.state['tasks'][name]
        if record.get('status') in TERMINAL:
            return record
        if record.get('status', '').startswith('SUBMIT'):
            raise Failed(f'Meshy submission state {record["status"]}: nothing to wait for')
        if clock() - started > timeout_s:
            raise Failed(f'Meshy task {record.get("id")} not finished after {timeout_s / 60:g} min (status {record.get("status")})')
        sleep(poll_s)
        record['next_poll_at'] = 0                       # poll now, whatever the server's Retry-After said last time
        session.poll()


def generate(out, name, images, timeout_min, poll_s, log):
    """Steps 1-2: submit (once per name), wait, download; returns (glb path, record)."""
    key = os.environ.pop('MESHY_API_KEY', '').strip() or meshy_session.read_dotenv_key('MESHY_API_KEY')
    if not key:
        raise Failed('no Meshy credential: MESHY_API_KEY in the environment or the root .env')
    folder = out / 'meshy'
    folder.mkdir(parents=True, exist_ok=True)
    session = meshy_session.MeshySession(key, folder, folder / 'manifest.json')
    relative = [str(Path(i).resolve().relative_to(ROOT)) for i in images]
    cmd = {'op': 'submit', 'name': name}
    cmd.update({'images': relative} if len(relative) > 1 else {'image': relative[0]})
    session.submit(cmd)
    record = wait_for(session, name, timeout_min * 60, poll_s)
    log(f'meshy {name}: {record["status"]} credits {record.get("consumed_credits")} error {record.get("task_error")}')
    if record['status'] != 'SUCCEEDED':
        raise Failed(f'Meshy task {record.get("id")} ended {record["status"]}: {record.get("task_error")}')
    session.download({'op': 'download', 'name': name})
    record = session.state['tasks'][name]
    glb = folder / name / 'model.glb'
    if not glb.is_file() or glb.stat().st_size == 0:
        raise Failed(f'download gave no GLB: {record.get("download_errors")}')
    return glb, record


def import_high(glb, out, name, images, views, height_m, timeout_min, log):
    """Step 3; returns the import report."""
    closes = [{'name': part, 'azimuth': 0, 'elevation': 0, 'width_m': size * height_m, 'at': [0, 0, middle * height_m]} for part, (middle, size) in CLOSES.items()]
    argv = [sys.executable, str(IMPORT_SCRIPT), '--glb', str(glb), '--out', str(out), '--figure', '--details', json.dumps(closes),
            '--name', name, '--height-m', str(height_m), '--images', *[str(i) for i in images], '--views', *views]
    said = out / 'high' / 'import.log'
    said.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with open(said, 'w', encoding='utf8', errors='replace') as stream:
        try:
            run = subprocess.run(argv, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, text=True, timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            raise Failed(f'The import timed out after {timeout_min} min ({said})')
    seconds = time.time() - started
    report = out / 'high' / 'import-report.json'
    if run.returncode != 0 or not report.exists():
        tail = said.read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'The import failed (exit {run.returncode}): ' + ' | '.join(tail))
    log(f'import: {seconds:.1f} s')
    return json.loads(report.read_text(encoding='utf8')), seconds


def board(image_path, render_path, out_path, shape=None):
    """Input image left, clay render right at the same height; returns the silhouette IoU of the image's figure and the mesh
    (`shape`, its mask; without it the figure of the render)."""
    import numpy as np
    from PIL import Image
    left, right = Image.open(image_path).convert('RGB'), Image.open(render_path).convert('RGB')
    h = right.height
    left = left.resize((round(left.width * h / left.height), h), Image.LANCZOS)
    sheet = Image.new('RGB', (left.width + right.width + BOARD_GAP, h), (40, 40, 40))
    sheet.paste(left, (0, 0))
    sheet.paste(right, (left.width + BOARD_GAP, 0))
    sheet.save(out_path)
    return silhouette_iou(figure_mask(image_path), figure_mask(render_path) if shape is None else shape)


def figure_mask(path, threshold=24):
    """Figure pixels on a plain background: colour distance to the row's background (the median of the left and right
    border columns) above the threshold, cleaned by a 3x3 majority. Unlike measure_figure.mask it keeps grey-on-grey
    figures (a clay render on a grey backdrop is not a contact shadow)."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(float)
    w = max(8, im.shape[1] // 40)
    background = np.median(np.concatenate([im[:, :w], im[:, -w:]], 1), 1)
    m = np.linalg.norm(im - background[:, None, :], axis=2) > threshold
    k = sum(np.roll(np.roll(m, dy, 0), dx, 1).astype(np.int8) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
    return k >= 5


def mesh_mask(co, tri, toward, height=1024):
    """The outline of a mesh seen straight from a side, filled: from its triangles, as a clay render has shades of its own backdrop."""
    import cv2
    import numpy as np
    seen = np.stack([co @ np.cross([0, 0, 1], toward), -co[:, 2]], 1)
    seen = (seen - seen.min(0)) * height / np.ptp(seen[:, 1])
    mask = np.zeros(np.ceil(seen.max(0)).astype(int)[::-1] + 1, np.uint8)
    for corners in np.round(seen).astype(np.int32)[tri]:
        cv2.fillConvexPoly(mask, corners, 1)
    return mask > 0


def silhouette_iou(a, b, height=1024):
    """IoU of two figure masks after each is cropped to its bounding box and scaled to the same height, centred:
    a shape comparison independent of each image's framing (the generated image is not on the render's framing)."""
    import numpy as np
    from PIL import Image

    def normalised(mask):
        ys, xs = np.where(mask)
        if len(ys) == 0:
            return None
        crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        width = max(1, round(crop.shape[1] * height / crop.shape[0]))
        return np.asarray(Image.fromarray((crop * 255).astype(np.uint8)).resize((width, height), Image.NEAREST)) > 127

    na, nb = normalised(a), normalised(b)
    if na is None or nb is None:
        return 0.0
    width = max(na.shape[1], nb.shape[1])
    canvas = []
    for m in (na, nb):
        pad = width - m.shape[1]
        canvas.append(np.pad(m, ((0, 0), (pad // 2, pad - pad // 2))))
    inter, union = np.logical_and(*canvas).sum(), np.logical_or(*canvas).sum()
    return float(inter / union) if union else 0.0


def boards(out, imported):
    """Step 3b: DIR/review/clay-board-<view>.png per rendered view, with the silhouette IoU per view."""
    import numpy as np
    from part_high_import import VIEWS
    ious = {}
    with np.load(imported['arrays']) as high:
        co, tri = high['V'].astype(float), high['T']
    for view, pair in imported.get('renders', {}).items():
        if not pair['image']:
            continue
        path = out / 'review' / f'clay-board-{view}.png'
        ious[view] = round(board(pair['image'], pair['render'], path, mesh_mask(co, tri, np.array(VIEWS[view]) / np.linalg.norm(VIEWS[view]))), 4)
    return ious


def read_height(path):
    """The character height from a creature's parts plan (top-level height_m, metres): creature data stays out of
    project-wide recipes."""
    height = json.loads(Path(path).read_text(encoding='utf-8'))['height_m']
    if isinstance(height, bool) or not isinstance(height, (int, float)) or not 0.1 <= float(height) <= 20:
        raise ValueError(f'height_m must be a number of metres, got {height!r}')
    return float(height)


def repair_input(repair_dir, name, out):
    """A repair attempt (the out folder a2, a3...) may change the images only through an explicit record
    <repair_dir>/<name>-a<N>.json holding the failed check, the change, the new images (paths relative to the creature,
    inside its Concept/) and their view names. The registered references stay unchanged; the report keeps the record."""
    match = re.fullmatch(r'a(\d+)', Path(out).name)
    if not repair_dir or not match or int(match.group(1)) < 2:
        return None
    path = Path(repair_dir) / f'{name}-a{match.group(1)}.json'
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    for key in ('failed_check', 'change', 'images', 'views'):
        if not data.get(key):
            raise ValueError(f'repair record {path.name} needs a non-empty {key!r}')
    creature = Path(repair_dir).resolve().parents[1]
    images = [(creature / i).resolve() for i in data['images']]
    if any(not i.is_relative_to(creature / 'Concept') or not i.is_file() for i in images):
        raise ValueError(f'repair record {path.name}: images must exist inside the creature Concept/')
    record = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
              'failed_check': data['failed_check'], 'change': data['change']}
    return images, list(data['views']), record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', default='body')
    parser.add_argument('--images', nargs='+', required=True, help='1-4 views, primary first')
    parser.add_argument('--views', nargs='+', help='names of the views, in the order of --images (default front back side three_quarter)')
    parser.add_argument('--height-m', type=float, default=1.76)
    parser.add_argument('--height-from', help="creature parts plan JSON whose top-level height_m overrides --height-m")
    parser.add_argument('--timeout-min', type=float, default=60)
    parser.add_argument('--import-timeout-min', type=float, default=30)
    parser.add_argument('--poll-s', type=float, default=20)
    parser.add_argument('--glb', help='existing GLB: skip Meshy')
    parser.add_argument('--no-import', action='store_true')
    parser.add_argument('--repair-dir', help='folder of repair records <name>-a<N>.json read on attempt 2 or later')
    a = parser.parse_args(argv)
    if a.height_from:
        try:
            a.height_m = read_height(a.height_from)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'INVALID: --height-from: {exc}')
            return 2
    out = Path(a.out).resolve()
    images = [Path(i).resolve() for i in a.images]
    views = list(a.views or DEFAULT_VIEWS[:len(images)])
    try:
        repair = repair_input(a.repair_dir, a.name, out)
    except (OSError, ValueError, TypeError) as exc:
        print(f'INVALID: --repair-dir: {exc}')
        return 2
    if repair:
        images, views, repair = repair
    if not 1 <= len(images) <= 4 or any(not i.is_file() for i in images) or len(views) != len(images):
        print('INVALID: 1-4 existing images, and one view name per image')
        return 2
    try:
        meshy_session.valid_name(a.name)
    except ValueError:
        print('INVALID: the task name uses letters, digits, _ or -')
        return 2
    (out / 'high').mkdir(parents=True, exist_ok=True)
    now.sign(out, 'high', f'the high of {a.name} is brought in' if a.glb else f'Meshy makes the high of {a.name}')
    lines, timings, report = [], {}, {'status': 'fail', 'name': a.name, 'inputs': [str(i) for i in images], 'views': views, 'height_m': a.height_m}
    if repair:
        report['repair_input'] = repair

    def log(text):
        lines.append(text)
        print(text, flush=True)

    try:
        if a.glb:
            glb = Path(a.glb).resolve()
            if not glb.is_file():
                print(f'INVALID: {glb} is not a file')
                return 2
            report['meshy'] = {'skipped': True, 'glb': str(glb)}
        else:
            started = time.time()
            glb, record = generate(out, a.name, images, a.timeout_min, a.poll_s, log)
            timings['meshy_s'] = round(time.time() - started, 1)
            report['meshy'] = {k: record.get(k) for k in ('id', 'endpoint', 'status', 'consumed_credits', 'settings', 'references', 'files')}
            report['meshy']['glb'] = str(glb)
        if a.no_import:
            report['status'] = 'pass'
        else:
            imported, timings['import_s'] = import_high(glb, out, a.name, images, views, a.height_m, a.import_timeout_min, log)
            report['high'] = imported
            report['silhouette_iou'] = boards(out, imported)
            log(f'silhouette IoU {report["silhouette_iou"]}')
            wanted = [out / 'high' / f'{a.name}.blend'] + [out / 'review' / f'clay-board-{v}.png' for v in views] + \
                     [out / 'review' / f'clay-detail-{p}.png' for p in CLOSES]
            missing = [str(p) for p in wanted if not p.is_file()]
            report['status'] = 'pass' if not missing else 'fail'
            report['failures'] = missing
    except Failed as exc:
        report['failures'] = [str(exc)]
    report['timings_s'] = timings
    report['log'] = lines
    (out / 'high' / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print(f'{report["status"].upper()}: {out / "high" / "report.json"}' + ('' if report['status'] == 'pass' else ': ' + '; '.join(report.get('failures', []))))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
