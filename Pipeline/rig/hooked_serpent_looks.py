"""python Pipeline/rig/hooked_serpent_looks.py --rig RIG --poses poses.json --out DIR [--only pose,pose]
Looks at the posed low that the two views of the range of motion hide, the region in frame, coloured by what each part is, drawn by UzCatalog without Blender: DIR/<pose>-<view>.png, their names in
DIR/looks.json. DIR/posed.npz for hooked_serpent_measures.py: T, part, names, kind, top, groups, W, parent and the posed points as pose_<name>.
RIG: rig.uzsource or rig.blend with one mesh <Name>_Low, its face attribute UV_region and its text part_names. POSES: as body_rom.py takes them."""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene'), str(HERE.parent / 'creature')]
import body_clips  # noqa: E402
import body_rig  # noqa: E402
import body_rom  # noqa: E402
import check_views as cv  # noqa: E402
import toolbox  # noqa: E402

SIZE = (1500, 1100)
COLOUR = {'plate': (.16, .17, .20), 'skin': (.72, .58, .54), 'flesh': (.62, .10, .10), 'lining': (.35, .05, .10), 'tooth': (.90, .84, .62), 'hook': (.55, .42, .26)}       # linear
WORDS = (('tooth', ('tooth', 'teeth')), ('hook', ('hook', 'spike', 'tip', 'claw')), ('lining', ('mouth', 'lining', 'palate')), ('flesh', ('flap', 'gum', 'flesh', 'throat')),
         ('plate', ('shield', 'plate', 'slab', 'roof', 'skull', 'scale', 'tile')), ('skin', ('skin', 'body', 'mandible', 'jaw', 'arm', 'neck', 'belly', 'flank', 'tube')))
VIEW = {'top': (0, 89.9), 'back': (150, 35), 'front': (0, 8), 'mouth': (28, -4), 'low': (70, 8), 'other': (-65, 12), 'side': (90, 0), 'quarter': (40, 20)}                 # azimuth, elevation
LOOKS = {'rest': ['quarter'], 'gape': ['mouth:head', 'front:head'], 'bite': ['mouth:head', 'front:head'], 'coil_left': ['top', 'quarter', 'other'], 'coil_right': ['top', 'back'],
         'raised': ['quarter', 'low', 'back', 'side:neck'], 'arch_up': ['low'], 'hooks_forward': ['side:front'], 'hooks_back': ['side:front']}


def kinds(names):
    """What each part is, by the first word that its name holds; without one it is skin."""
    return [next((k for k, words in WORDS if any(w in n.lower() for w in words)), 'skin') for n in names]


def regions(names, parents):
    """The bones of the regions that a look may frame."""
    def link(n, parent):
        return int(n[5:7]) if n.startswith('body_') else int(parent[5:7]) if n.startswith('hook_') else 99

    head = [n == 'head' or n.startswith(('mandible', 'flap')) for n in names]
    links = [link(*pair) for pair in zip(names, parents)]
    return {'head': np.flatnonzero(head), 'neck': np.flatnonzero([h or k <= 10 for h, k in zip(head, links)]), 'front': np.flatnonzero([k <= 8 for k in links])}


def framed(points, view):
    """[azimuth, elevation, centre, width] of a look without perspective that holds the points."""
    azimuth, elevation = VIEW[view]
    a, e = np.radians([azimuth, elevation])
    eye = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    axes = np.stack([*body_rom.axes_of(eye), eye])
    flat = points @ axes.T
    low, high = flat.min(0), flat.max(0)
    return [azimuth, elevation, (low + high) / 2 @ axes, float(max(high[0] - low[0], (high[1] - low[1]) * SIZE[0] / SIZE[1])) * 1.08]


def drawn(out, body, posed, colour, looks):
    """`posed`: {pose: (points, moves)}; `colour`: the number of the colour of every triangle; `looks`: [(pose, view, view of the camera)]."""
    linear = np.array(list(COLOUR.values()))
    palette = np.round(np.where(linear <= .0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - .055) * 255).astype(np.uint8)[None, :, ::-1]
    picture = cv2.imencode('.png', np.repeat(np.repeat(palette, 4, 0), 4, 1))[1].tobytes()
    uv = np.stack([(np.repeat(colour, 3) + .5) / len(COLOUR), np.full(body.T.size, .5)], 1).astype(np.float32)
    clay = {'name': 'Parts', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': .6}}
    faces, shots = np.arange(body.T.size, dtype=np.uint32), []
    with cv.drawn(out) as draw:
        for pose in dict.fromkeys(p for p, *_ in looks):
            cv.write(draw.work / f'{pose}.glb', *cv.unshadowed({**body.attributes(*posed[pose]), 'TEXCOORD_0': uv}, faces), clay, [picture])
        for pose, name, view in looks:
            shots.append((draw.work / f'{pose}.glb', cv.seen_from(view, (None, None), SIZE[0] / SIZE[1]), out / f'{pose}-{name}.png'))
        draw(shots, *SIZE)


def run(rig, poses, out, only=None):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with toolbox.working(out / 'rig') as work:
        scene, mesh = body_clips.open_rig(rig, work)
    _, T, part, names = body_rig.the_low({'meshes': [mesh]})
    body = body_rom.Body(scene, mesh)
    parents = [body.names[p] if p >= 0 else '' for p in body.parent]
    region, kind = regions(body.names, parents), kinds(names)
    posed = {pose: body.moved(turns, pose) for pose, turns in poses.items() if not only or pose in only}
    posed = {pose: (body.skin(moves), moves) for pose, moves in posed.items()}
    looks = []
    for pose, (co, _) in posed.items():
        for name, _, where in (look.partition(':') for look in LOOKS.get(pose, [])):
            looks.append((pose, name, framed(co[np.isin(body.owner, region[where])] if where else co, name)))
    np.savez(out / 'posed.npz', T=T, part=part, names=np.array(names), kind=np.array(kind), top=body.owner, groups=np.array(body.names), W=body.weights.astype(np.float32), parent=np.array(parents),
             **{'pose_' + k: co.astype(np.float32) for k, (co, _) in posed.items()})
    if looks:
        drawn(out, body, posed, np.array([list(COLOUR).index(k) for k in kind])[part], looks)
    made = [f'{pose}-{name}' for pose, name, _ in looks]
    (out / 'looks.json').write_text(json.dumps(made), encoding='utf8')
    return made


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--rig', required=True)
    p.add_argument('--poses', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--only', help='comma-separated poses')
    a = p.parse_args(argv)
    try:
        made = run(a.rig, json.loads(Path(a.poses).read_text(encoding='utf8'))['poses'], a.out, a.only and a.only.split(','))
    except (body_rom.Refused, body_clips.Refused, body_rig.Refused) as why:
        raise SystemExit(f'LOOKS refused: {why}')
    print('LOOKS', len(made))


if __name__ == '__main__':
    main()
