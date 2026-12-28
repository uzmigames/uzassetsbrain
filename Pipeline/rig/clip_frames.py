"""Review frames of clips, drawn by UzCatalog without a window and without Blender: the arguments, names and frames of hexapod_anim_review_blender.py (`clips`) and winged_biped_review_blender.py (`jobs`) and the `shots` of tailed_biped_anim_blender.py.

  python Pipeline/rig/clip_frames.py clips --blend animations.uzsource --out DIR --clips a,b [--tiles 8 | --every 1] [--views side,three_quarter] [--basecolor MAP.png] [--size 640x480]
         [--zoom 1.75] [--level 0.38] [--travel | --fixed]
  python Pipeline/rig/clip_frames.py jobs --rig RIG.uzsource --arrays clips.npz --out DIR --jobs jobs.json [--basecolor MAP.png] [--size 640x480]
  python Pipeline/rig/clip_frames.py shots --rig RIG.uzsource --job job.json --out DIR [--basecolor MAP.png]

clips: the document that body_clips.py writes, with clips.json beside it. --travel moves the actor along the way of the clip, --fixed: the camera takes in the whole movement and stands still. It goes after a
body that leaves the middle of the picture; under a body that hangs from its root the ground goes down.
jobs: [{clip, view, frames, span, middle}], poses out of the arrays <clip>__turn, __shift and __place; the camera stands still beside the actor and the ground goes by under it.
shots: bodies that are posed already, job.json as tailed_biped_anim_blender.py tells it: {poses: NPZ, colour: NPY of a colour a vertex, size, ground, shots: [{key, frame, out, at, from, scale, ground}]}. Without a
picture every triangle takes the colour of its first corner. A camera that looks level or from below gets no ground: it would hide the body.
Writes DIR/<clip>-<view>-<frame>.png (shots: the names of the job). UzCatalog draws one picture a start, so up to SHEET frames stand side by side in one: every frame is laid into the plane of the picture as its own camera sees it, with
its ground cut to the frame and its shadow as a flat copy of the body on it. Several of these run side by side on parts of a set. Limits and measures: Docs/analysis/blender-free/13-clips.md."""
import argparse
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scene'), str(HERE.parent / 'creature'), str(HERE.parents[1])]
import body_clips  # noqa: E402
import body_rom  # noqa: E402
import check_views as cv  # noqa: E402
import toolbox  # noqa: E402
from Pipeline.engine.engine_samples import standing  # noqa: E402

SHEET, MOST = 16, 2_500_000                                # frames and triangles in one picture
BATCH = 16                                                 # pictures that lie on the disk before they are drawn, all in one turn on the card: whoever waits behind others for every few pictures waits most of the time
ROUND = 4                                                  # of them side by side: a start is mostly reading the file
GAP = 24                                                   # pixels round a frame, for the triangles that stand over its edge
MAP, STRIP = 2048, 64                                      # pixels of the painted colour; below it a strip with the colours of the ground and of the shadow
SUN = np.array([-1., 1, -1])                               # the way the shadow falls in the scene, measured on the old frames
HALF_PIXEL = np.array([-.5, 0])                            # the catalogue draws half a pixel further to the right than the old frames
DEEP = .004                                                # frame widths that the ground lies behind its place, the shadow half of it: nothing flickers, and a foot in the ground is still cut off
PAINT, ROUGH = {'clips': .42, 'jobs': .79, 'shots': .79}, .5             # the painted colour under the light of the catalogue, as near to the old frames as one factor brings it
CLAY = (.72, .68, .62)
# {view: azimuth, elevation, and what glows without light in values of 255: the dark and the light squares, the shadow on them, the sky}
CLIPS = {'side': (90., 8, (67, 73, 55, 118)), 'three_quarter': (40., 14, (73, 79, 59, 118)), 'front': (0., 10, (69, 75, 57, 118)), 'back': (150., 16, (74, 81, 60, 118)), 'top': (90., 60, (96, 104, 77, 118))}
JOBS = {'side': (90., 6, (97, 102, 78, 150)), 'three_quarter': (38., 16, (112, 118, 90, 150)), 'front': (0., 8, (101, 106, 81, 150)), 'back': (150., 18, (115, 120, 96, 150)), 'top': (90., 70, (149, 153, 130, 150))}
SHOT = {'shot': (90., 6, (149, 162, 113, 203))}            # its direction comes with every shot
STEP, MARGIN = .75, .12                                    # of the jobs: a square of the ground, and the room round the figure, in metres


def basis(azimuth, elevation):
    """Rows: to the right of the picture, up in it, toward the camera."""
    a, e = math.radians(azimuth), math.radians(elevation)
    right, toward = np.array([math.cos(a), math.sin(a), 0]), np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
    return np.stack([right, np.cross(toward, right), toward])


def cut(polygons, axis, sign, limit):
    """Polygons (n, corners, 3), rows padded with a corner twice, cut where sign * value[axis] is over `limit`; those of which nothing is left are gone."""
    if not len(polygons):
        return polygons
    far = sign * polygons[..., axis] - limit
    ahead, far_ahead = np.roll(polygons, -1, 1), np.roll(far, -1, 1)
    inside, crossing = far <= 0, (far <= 0) != (far_ahead <= 0)
    with np.errstate(divide='ignore', invalid='ignore'):
        share = np.where(crossing, far / (far - far_ahead), 0)[..., None]
    out = np.stack([polygons, polygons + share * (ahead - polygons)], 2).reshape(len(polygons), -1, 3)
    good = np.stack([inside, crossing], 2).reshape(len(polygons), -1)
    order = np.argsort(~good, 1, kind='stable')
    count = good.sum(1)
    out = np.take_along_axis(out, order[..., None], 1)[:, :max(int(count.max()), 1)]
    late = np.arange(out.shape[1])[None] >= count[:, None]
    return np.where(late[..., None], out[:, :1], out)[count > 2]


def chequers(axes, centre, width, height, ground):
    """The squares of the ground that this frame shows, cut to it: [(polygons of the dark ones), (of the light ones)], as right, up, toward the camera, metres from its middle.
    ground: step, height of the ground, the turn and the place that carry a point of the scene onto the pattern, how far the pattern reaches."""
    step, level, yaw, at, reach = (ground[k] for k in ('step', 'level', 'yaw', 'at', 'reach'))
    turn = np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]])
    corners = np.array([[x * width / 2, y * height / 2] for x in (-1, 1) for y in (-1, 1)])
    deep = (level - centre[2] - corners[:, 1] * axes[1, 2]) / axes[2, 2]
    seen = (centre + corners @ axes[:2] + deep[:, None] * axes[2])[:, :2] @ turn.T + at
    low, high = (np.clip(np.floor(v / step), *((-reach / step, reach / step) if reach else (-1e6, 1e6))).astype(int) for v in (seen.min(0), seen.max(0) + step))
    i, j = (v.ravel() for v in np.meshgrid(np.arange(low[0], high[0]), np.arange(low[1], high[1])))
    square = np.stack([np.stack([i + a, j + b], 1) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], 1) * step
    flat = (square - at) @ turn                            # back into the scene
    p = (np.concatenate([flat, np.full((*flat.shape[:2], 1), level)], 2) - centre) @ axes.T
    out = []
    for light in (0, 1):
        q = p[(i + j) % 2 == light]
        for axis, half in ((0, width / 2), (1, height / 2)):
            for sign in (1, -1):
                q = cut(q, axis, sign, half)
        out.append(q)
    return out


class Figure:
    """The body as points for the card: one for every corner that differs, posed with the skin."""
    def __init__(self, scene, mesh):
        self.body = body = body_rom.Body(scene, mesh)
        corners = body.T.ravel()
        normals = body.normals
        if normals is None:                                # smooth ones
            face = np.repeat(np.cross(body.V[body.T[:, 1]] - body.V[body.T[:, 0]], body.V[body.T[:, 2]] - body.V[body.T[:, 0]]), 3, 0)
            normals = np.stack([np.bincount(corners, face[:, k], len(body.V)) for k in range(3)], 1)[corners]
        normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-20)
        uv = np.asarray(mesh['uv'][0]['values'], np.float64) if mesh.get('uv') else np.full((len(corners), 2), .5)
        uv = uv - np.repeat(np.floor(uv.reshape(-1, 3, 2).mean(1)), 3, 0)                      # every triangle into the first tile
        _, first, of = np.unique(np.column_stack([corners, np.round(normals * 512), np.round(uv * 65536)]).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        self.point, self.normal, self.triangles = corners[first], normals[first], of.reshape(-1, 3)
        self.uv = np.stack([uv[first, 0], (1 - uv[first, 1]) * MAP / (MAP + STRIP)], 1)
        self.home = np.c_[body.V, np.ones(len(body.V))]

    def posed(self, moves):
        """(the vertices, the points, their normals)."""
        m = (self.body.weights @ moves[:, :3].reshape(len(moves), 12)).reshape(-1, 3, 4)
        co = np.einsum('nij,nj->ni', m, self.home)
        linear = m[..., :3]
        cofactor = np.cross(linear[:, [1, 2, 0]], linear[:, [2, 0, 1]])                        # turns a normal as the inverse transpose does, without dividing
        return co, co[self.point], np.einsum('nij,nj->ni', cofactor[self.point], self.normal)


def painted(path, views):
    """The three textures of a picture: the painted colour over a black strip, the greys that glow in that strip, and metal for the strip: black metal throws no light back."""
    if path:
        colour = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if colour is None:
            raise SystemExit(f'{path} cannot be read')
        colour = cv2.resize(colour, (MAP, MAP), interpolation=cv2.INTER_AREA)
    else:
        colour = np.full((MAP, MAP, 3), np.round(np.array(CLAY[::-1]) * 255), np.uint8)
    greys = np.array([v[2] for v in views.values()], np.uint8).ravel()
    glow, metal = (np.zeros(((MAP + STRIP) // 8, 8 * n, 3), np.uint8) for n in (len(greys), 1))
    glow[MAP // 8:] = np.repeat(greys, 8)[None, :, None]
    metal[:MAP // 8], metal[MAP // 8:] = (0, round(ROUGH * 255), 0), (255, 255, 0)             # blue: metal, green: rough
    return [cv2.imencode('.png', a, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes() for a in (np.vstack([colour, np.zeros((STRIP, MAP, 3), np.uint8)]), glow, metal)]


def spot(k, view, views):
    """Where grey `k` of a view lies in the strip."""
    return (4 * list(views).index(view) + k + .5) / (4 * len(views)), (MAP + STRIP / 2) / (MAP + STRIP)


def drawn(shots):
    """Every (GLB, --from, PNG, width, height) of the list, in one turn on the graphics card."""
    def one(shot):
        model, frame, out, width, height = shot
        cv.fbx.run([cv.CATALOG, '--screenshot', out, '--model', model, '--size', f'{width}x{height}', '--from', frame], f'UzCatalog {out}')
        if not out.is_file():
            raise RuntimeError(f'UzCatalog wrote no {out}')
    cv.gpu_turn.take(every=.2)
    try:
        with ThreadPoolExecutor(ROUND) as pool:
            list(pool.map(one, shots))
    finally:
        cv.gpu_turn.give()


class Frames:
    """Collects frames, lays them side by side and cuts the picture of the catalogue up again."""
    def __init__(self, figure, work, basecolor, views, paint, width, height):
        self.figure, self.work, self.size, self.texture, self.views = figure, work, (width, height), painted(basecolor, views), views
        self.sheet = min(SHEET, max(1, MOST // (2 * len(figure.triangles))))
        self.columns = max(1, round(math.sqrt(self.sheet)))
        self.held, self.sheets, self.count = [], [], 0
        self.material = {'name': 'Review', 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': [paint] * 3 + [1], 'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 2}},
                         'emissiveTexture': {'index': 1}, 'emissiveFactor': [1, 1, 1]}

    def add(self, file, posed, view, centre, width, ground, axes=None):
        """One frame: the camera of `view` looks at `centre`, `width` metres across the picture; `axes` in place of its direction; without `ground` neither ground nor shadow."""
        axes = basis(*self.views[view][:2]) if axes is None else axes
        w, h = self.size
        co, points, normals = posed
        height, scale = width * h / w, 1 / width            # one unit is the width of a frame
        flat, out = (points - centre) @ axes.T, []
        room = np.array([width / 2, height / 2]) + GAP * width / w

        def inside(p, only=None):
            p, edge = p[:, :2], room - GAP * width / w                                         # bit 16: over the gap; 1 to 8: past one side of the frame
            code = np.uint8(16) * (np.abs(p) > room).any(1)
            for k, past in enumerate((p[:, 0] < -edge[0], p[:, 0] > edge[0], p[:, 1] < -edge[1], p[:, 1] > edge[1])):
                code |= np.uint8(1 << k) * past
            if only is not None:
                code[~only] |= 16
            a, b, c = code[self.figure.triangles.T]
            return self.figure.triangles[((a | b | c) & 16 | a & b & c) == 0]
        out.append((flat, normals @ axes.T, self.figure.uv, inside(flat)))
        if ground:
            over = points[:, 2] - ground['level']
            shade = (points + SUN * over[:, None] - centre) @ axes.T - (0, 0, DEEP / 2 * width)
            out.append((shade, np.tile(axes @ (0, 0, 1), (len(shade), 1)), np.tile(spot(2, view, self.views), (len(shade), 1)), inside(shade, over > 0)))
        for k, squares in enumerate(chequers(axes, centre, width, height, ground) if ground else ()):
            if len(squares):
                n, c = squares.shape[:2]
                fans = np.stack([np.zeros(c - 2, int), np.arange(1, c - 1), np.arange(2, c)], 1)
                out.append((squares.reshape(-1, 3) - (0, 0, DEEP * width), np.tile(axes @ (0, 0, 1), (n * c, 1)), np.tile(spot(k, view, self.views), (n * c, 1)), (fans[None] + np.arange(n)[:, None, None] * c).reshape(-1, 3)))
        behind = np.array([[x * width / 2, y * height / 2, min(float(p[..., 2].min()) for p, _, _, _ in out) - width] for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        out.append((behind, np.tile((0., 0, 1), (4, 1)), np.tile(spot(3, view, self.views), (4, 1)), np.array([[0, 1, 2], [0, 2, 3]])))
        base, rows = 0, []
        for p, n, uv, t in out:
            rows.append(((p * scale).astype(np.float32), n.astype(np.float32), uv.astype(np.float32), (t + base).astype(np.uint32)))
            base += len(p)
        self.held.append((Path(file), *(np.concatenate(c) for c in zip(*rows))))
        if len(self.held) == self.sheet:
            self.lay()

    def lay(self):
        """The frames that are held as one GLB."""
        w, h = self.size
        columns = min(self.columns, len(self.held))
        lines = -(-len(self.held) // columns)
        wide, high = columns * (w + 2 * GAP), lines * (h + 2 * GAP)
        at, normals, uv, triangles, places, base = [], [], [], [], [], 0
        for k, (file, p, n, t, faces) in enumerate(self.held):
            x, y = k % columns * (w + 2 * GAP) + GAP, k // columns * (h + 2 * GAP) + GAP
            at.append(p + np.array(((x + w / 2 - wide / 2 + HALF_PIXEL[0]) / w, (high / 2 - y - h / 2 + HALF_PIXEL[1]) / w, 0), np.float32))
            normals.append(n)
            uv.append(t)
            triangles.append(faces + np.uint32(base))
            places.append((file, x, y))
            base += len(p)
        n = np.concatenate(normals)
        attributes = {'POSITION': np.concatenate(at), 'NORMAL': n / np.maximum(np.sqrt(np.einsum('ij,ij->i', n, n))[:, None], 1e-20), 'TEXCOORD_0': np.concatenate(uv)}
        model = self.work / f'sheet-{self.count}.glb'
        cv.write(model, *cv.unshadowed(attributes, np.concatenate(triangles).ravel()), self.material, self.texture)
        self.sheets.append((model, wide, high, places))
        self.count += 1
        self.held = []
        if len(self.sheets) == BATCH:
            self.develop()

    def develop(self):
        """The GLBs that are there, drawn and cut up."""
        w, h = self.size
        drawn([(m, f'0,0,0,0,0,{high / w / 2 / cv.HALF:.7g}', m.with_suffix('.png'), wide, high) for m, wide, high, _ in self.sheets])
        for model, _, _, places in self.sheets:
            picture = cv2.imread(str(model.with_suffix('.png')))
            for file, x, y in places:
                cv2.imencode('.png', picture[y:y + h, x:x + w], [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tofile(str(file))
            model.unlink()
            model.with_suffix('.png').unlink()
        self.sheets = []

    def end(self):
        if self.held:
            self.lay()
        if self.sheets:
            self.develop()


def turned(yaw, x, y):
    m = np.eye(4)
    m[:2, :2], m[:2, 3] = [[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]], (x, y)
    return m


def of_clips(a, scene, figure, frames_of, records):
    """The cameras of hexapod_anim_review_blender.py."""
    body, w, h = figure.body, *frames_of.size
    back, made = np.linalg.inv(body.rest), {c['name']: c for c in scene['clips']}
    held = np.array([b.get('deform', True) for b in scene['bones']])
    low, high = body.V.min(0), body.V.max(0)
    size, middle_y, length = float((high - low).max()), float((low[1] + high[1]) / 2), np.array(body.length)
    for name in a.clips.split(','):
        clip = records[name]
        last = clip['frames'] - (1 if clip['loop'] else 0)
        frames = list(range(0, last + 1, a.every)) if a.every else sorted({int(round(v)) for v in np.linspace(0, last, a.tiles)})
        world = standing(body, made[name], [0, *frames])
        heads = world[..., :3, 3][:, held]
        middle = heads[:, :, :2].mean(1)
        start, deepest = middle[0], float(heads[1:, :, 2].min())
        deep = -.02 if clip.get('gait') == 'swim' else -.2                        # share of its height below the root from which a clip hangs or swims: the ground goes under it
        down = deepest - .15 * size if deepest < deep * size else 0.
        buried = bool((clip.get('solve') or {}).get('through_the_ground'))        # it comes out of the ground or goes into it: the ground stays, and hides it
        down = 0. if buried else down
        still, width, centre = a.fixed or deepest < -.2 * size and not a.travel, size * a.zoom, None
        if still:                                                                 # a body that hangs is seen whole only from a camera that stands still
            tails = heads + world[..., :3, 1][:, held] * length[held][:, None]
            seen = np.concatenate([heads, tails], 1)[1:]
            if buried:                                                            # only what is over the ground, where the actor then is
                seen = [np.c_[p[:, 0], p[:, 1] - clip['travel_cm'][f] / 100, p[:, 2]][p[:, 2] > 0] for f, p in zip(frames, seen)]
            seen = np.concatenate(list(seen))
            lo, hi = seen.min(0) - .13 * size, seen.max(0) + .13 * size
            centre, width = (lo + hi) / 2, float(max(hi[1] - lo[1], hi[0] - lo[0], (hi[2] - lo[2]) * w / h))
        for f, bones, mid in zip(frames, world[1:], middle[1:]):
            t, turn, speed = f / clip['fps'], math.radians(clip['turn_rate_deg_s'] or 0), clip['speed_cm_s'] / 100
            x = y = yaw = 0.
            if a.travel or buried:
                yaw = turn * t
                x, y = (speed / turn * (1 - math.cos(yaw)), -speed / turn * math.sin(yaw)) if turn else (0., -speed * t)
                y -= (clip['travel_cm'][f] if clip['travel_cm'] else 0) / 100
            actor = turned(yaw, x, y)
            off = (actor[:2, :2] @ mid + actor[:2, 3]) - start - (x, y)
            off = off * max(0., 1 - .1 * size / max(float(np.linalg.norm(off)), 1e-9))
            posed = figure.posed(actor @ bones @ back)
            for view in a.views.split(','):
                at = centre if still else np.array([x + off[0], y + off[1] + middle_y, size * a.level + down * .6])
                frames_of.add(a.out / f'{name}-{view}-{f:03d}.png', posed, view, at, width, {'step': size / 2, 'level': down, 'yaw': 0., 'at': np.zeros(2), 'reach': 6 * size})


def of_jobs(a, scene, figure, frames_of):
    """The cameras of winged_biped_review_blender.py."""
    body, (w, h) = figure.body, frames_of.size
    heads, data = body.rest[:, :3, 3], np.load(a.arrays)

    def moves(turn, shift):
        """The arrays hold the bones in the order of bones.json, each in the axes of the world at rest and carried by its parent."""
        own, out = np.tile(np.eye(4), (len(heads), 1, 1)), np.zeros((len(heads), 4, 4))
        own[:, :3, :3] = body_clips.matrices(turn / np.linalg.norm(turn, axis=-1, keepdims=True))
        for k, i in enumerate(body.order):
            own[k, :3, 3] = heads[i] + shift[k] - own[k, :3, :3] @ heads[i]
            out[i] = own[k] if body.parent[i] < 0 else out[body.parent[i]] @ own[k]
        return out
    for job in json.loads(Path(a.jobs).read_text(encoding='utf8')):
        clip, frames, axes = job['clip'], job['frames'], basis(*JOBS[job['view']][:2])
        turn, shift, place = (data[f'{clip}__{k}'] for k in ('turn', 'shift', 'place'))
        shown = {f: figure.posed(moves(np.asarray(turn[f], float), np.asarray(shift[f], float))) for f in frames}
        if job.get('middle'):
            middle, span = np.array(job['middle'], float), job['span']
        else:                                                                     # the camera takes in all of these frames
            flat = np.concatenate([co for co, _, _ in shown.values()])
            lo, hi, flat = flat.min(0), flat.max(0), flat @ axes[:2].T
            low, high, middle = flat.min(0), flat.max(0), (lo + hi) / 2
            middle = middle + ((low + high) / 2 - middle @ axes[:2].T) @ axes[:2]
            span = max(high[0] - low[0], (high[1] - low[1]) * w / h) + 2 * MARGIN
        for f in frames:
            x, y, z, yaw = (float(v) for v in place[f])
            frames_of.add(a.out / f"{clip}-{job['view']}-{f:03d}.png", shown[f], job['view'], middle, span, {'step': STEP, 'level': -z, 'yaw': yaw, 'at': np.array([x, y]), 'reach': None})


def coloured(mesh, colours, target):
    """The mesh with a UV into a palette of these colours (a vertex, linear), which is written as a picture; every triangle one colour."""
    c = np.clip(np.asarray(colours, float)[:, :3], 0, 1)
    c = np.round(np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055) * 31).astype(int)
    kinds, of = np.unique(c, axis=0, return_inverse=True)
    side = math.ceil(math.sqrt(len(kinds)))
    picture = np.zeros((side * side, 3), np.uint8)
    picture[:len(kinds)] = np.round(kinds[:, ::-1] * 255 / 31)
    cell = max(1, MAP // side)
    cv2.imencode('.png', picture.reshape(side, side, 3).repeat(cell, 0).repeat(cell, 1))[1].tofile(str(target))
    first = of.ravel()[np.asarray(mesh['triangles']).reshape(-1, 3)[:, 0]]
    uv = np.stack([(first % side + .5) / side, 1 - (first // side + .5) / side], 1)
    return {**mesh, 'uv': [{**(mesh.get('uv') or [{'name': 'UVMap'}])[0], 'values': np.repeat(uv, 3, 0)}]}


def of_shots(job, figure, frames_of):
    """The cameras of tailed_biped_anim_blender.py `shots`; the bodies come posed."""
    size, faces = float(np.ptp(figure.body.V, 0).max()), figure.triangles
    _, smooth = np.unique(np.column_stack([figure.point, np.round(figure.normal * 512)]).astype(np.int64), axis=0, return_inverse=True)
    smooth = smooth.ravel()[faces.ravel()]                 # the corners that share a normal at rest share it in the pose

    def posed(co):
        p = co[figure.point]
        flat = np.repeat(np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]]), 3, 0)
        summed = np.stack([np.bincount(smooth, flat[:, k]) for k in range(3)], 1)
        normals = np.zeros_like(p)
        normals[faces.ravel()] = summed[smooth]
        return co, p, normals
    with np.load(job['poses']) as poses:
        last = held = None
        for s in job['shots']:
            if s['key'] != last:
                last, held = s['key'], poses[s['key']].astype(float)
                if held.shape[1] != len(figure.body.V):
                    raise SystemExit(f"{last}: {held.shape[1]} vertices, the rig has {len(figure.body.V)}")
            way = np.array(s['from'], float) / np.linalg.norm(s['from'])
            axes = basis(math.degrees(math.atan2(way[0], -way[1])), math.degrees(math.asin(way[2])))
            ground = None
            if job.get('ground') and way[2] > .03:
                x, y, yaw = s.get('ground') or (0, 0, 0)
                yaw = -math.radians(yaw)
                at = -np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]]) @ (x, y)
                ground = {'step': size / 6, 'level': 0., 'yaw': yaw, 'at': at, 'reach': 14 * size / 6}
            frames_of.add(s['out'], posed(held[s['frame']]), 'shot', np.array(s['at'], float), s['scale'], ground, axes)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('mode', choices=('clips', 'jobs', 'shots'))
    p.add_argument('--out', required=True, type=lambda v: Path(v).resolve())
    p.add_argument('--blend', help='animations.uzsource; clips.json lies beside it')
    p.add_argument('--clips')
    p.add_argument('--tiles', type=int, default=8)
    p.add_argument('--every', type=int, default=0)
    p.add_argument('--views', default='side,three_quarter')
    p.add_argument('--zoom', type=float, default=1.75)
    p.add_argument('--level', type=float, default=.38, help='height of the middle of the picture, in lengths of the creature')
    p.add_argument('--travel', action='store_true')
    p.add_argument('--fixed', action='store_true')
    p.add_argument('--rig')
    p.add_argument('--arrays')
    p.add_argument('--jobs')
    p.add_argument('--job')
    p.add_argument('--basecolor')
    p.add_argument('--size', default='640x480')
    a = p.parse_args(argv)
    if a.mode == 'clips' and not (a.blend and a.clips) or a.mode == 'jobs' and not (a.rig and a.arrays and a.jobs) or a.mode == 'shots' and not (a.rig and a.job):
        p.error('clips needs --blend and --clips, jobs needs --rig, --arrays and --jobs, shots needs --rig and --job')
    a.out.mkdir(parents=True, exist_ok=True)
    source = Path(a.blend or a.rig).resolve()
    with cv.drawn(a.out) as draw:
        scene, mesh = body_clips.open_rig(source, draw.work)
        job = json.loads(Path(a.job).read_text(encoding='utf8')) if a.mode == 'shots' else {}
        if job:
            a.size = 'x'.join(str(v) for v in job['size'])
            if job.get('colour') and not a.basecolor:
                a.basecolor = draw.work / 'palette.png'
                mesh = coloured(mesh, np.load(job['colour']), a.basecolor)
        figure = Figure(scene, mesh)
        frames = Frames(figure, draw.work, a.basecolor, {'clips': CLIPS, 'jobs': JOBS, 'shots': SHOT}[a.mode], PAINT[a.mode], *(int(v) for v in a.size.split('x')))
        if a.mode == 'clips':
            of_clips(a, scene, figure, frames, {c['name']: c for c in json.loads((source.parent / 'clips.json').read_text(encoding='utf8'))['clips']})
        elif job:
            of_shots(job, figure, frames)
        else:
            of_jobs(a, scene, figure, frames)
        frames.end()
    print('REVIEW', a.clips or a.jobs or a.job)


if __name__ == '__main__':
    main()
