"""The preview ball of the smart materials: our own form, built from its measures. A sign of your own, `symbol.png` beside
this script (dark or light, its shape is the alpha), stands in the medallion in real relief; without one the medallion is smooth.

    Tools/mesh-venv/Scripts/python.exe SmartMaterials/_ball/make_ball.py clay     the bare form, sheet in _tmp/smart-ball/clay
    ... make_ball.py uv        low, UV, its audit, layout and checker
    ... make_ball.py all       both, the bake and every file beside this script

Centimetres, Z up, front -Y, origin at the middle of the ball. Low and high are the same construction at another step, with
the normals of the construction. No Blender. A profile is walked with the outside on its left hand.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.override.md').is_file())
sys.path[:0] = [str(ROOT / 'Pipeline/scene')]
WORK = ROOT / '_tmp/smart-ball'
LOGO = HERE / 'symbol.png'
SIZE = 4096                                    # side of the maps
EYE = '18,10,.94'                             # the camera of the picture: UzCatalog --eye

R, TOTAL, TILT = 22.4, 54.62, 8.0              # ball, whole height (the extent that sets the scale of the swatches), lean of the medallion
WELL, LIP, DEEP = 13.6, .30, 1.7               # medallion: radius, round of its edge, depth
LOGO_R, LOGO_H, BEVEL = 12.0, 1.9, .36         # the symbol: circle round it, height, round of its edge
GROOVE_AT, GROOVE_W, GROOVE_D = 78., .75, 1.1  # the joint round the ball: degrees from the axis, width, depth
FLAT, TOP, SKIRT = 6.5, 8.6, 1.8               # foot: half of the straight side, height, height of its edge
TILE = 10.0                                    # the true-size place: ten by ten centimetres

rad = np.deg2rad
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)  # noqa: E731


# ------------------------------------------------------------ profiles: lines and arcs in (r, h)

def line(p, q, n=1):
    p, q = np.array(p, float), np.array(q, float)
    t = unit(q - p)
    return lambda k: (p + np.linspace(0, 1, n * k + 1)[:, None] * (q - p), np.tile([-t[1], t[0]], (n * k + 1, 1)))


def arc(centre, radius, a0, a1, n):
    """Degrees; rising angles are a hollow (normal to the centre), falling ones a round."""
    def points(k):
        a = rad(np.linspace(a0, a1, n * k + 1))
        d = np.stack([np.cos(a), np.sin(a)], 1)
        return np.array(centre) + radius * d, d * (1 if a1 < a0 else -1)
    return points


def rounded(points, radii, steps):
    """A line through the points with its inner corners rounded: the parts in order, corner by corner."""
    p, parts, last = np.array(points, float), [], np.array(points[0], float)
    for k in range(1, len(p) - 1):
        a, b = unit(p[k] - p[k - 1]), unit(p[k + 1] - p[k])
        turn = a[0] * b[1] - a[1] * b[0]
        cut = radii[k - 1] * np.tan(np.arccos(np.clip(a @ b, -1, 1)) / 2)
        side = np.array([-a[1], a[0]]) * np.sign(turn)
        first, centre = p[k] - a * cut, p[k] - a * cut + side * radii[k - 1]
        a0 = np.degrees(np.arctan2(*(first - centre)[::-1]))
        parts += [line(last, first), arc(centre, radii[k - 1], a0, a0 + np.degrees(np.arcsin(np.clip(turn, -1, 1)) if a @ b >= 0 else np.sign(turn) * np.arccos(a @ b)), steps[k - 1])]
        last = p[k] + b * cut
    return parts + [line(last, p[-1])]


def walked(parts, k):
    """Points, normals and the way walked of several parts in one row."""
    got = [part(k) for part in parts]
    p = np.concatenate([g[0] if i == 0 else g[0][1:] for i, g in enumerate(got)])
    n = np.concatenate([g[1] if i == 0 else g[1][1:] for i, g in enumerate(got)])
    return p, n, np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


# ------------------------------------------------------------ an island: a profile swept round

def ring(a0, a1, n):
    """Stations of a turn: middle of the turn, angle, straight way before the station."""
    a = np.linspace(a0, a1, n + 1)
    return np.zeros((n + 1, 2)), a, np.zeros(n + 1)


def square(half, start, stop, n, straight=4):
    """Stations round a square of corners, from the middle of side `start` to the middle of side `stop` (0 is +X, 1 is +Y)."""
    middle, angle, way = [], [], []
    corner = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    side = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    for s in range(start, stop):
        a, c, b = np.array(side[s % 4]) * half, np.array(corner[s % 4]) * half, np.array(side[(s + 1) % 4]) * half
        rows = [(a + (c - a) * t, s * 90., half / straight if t else 0.) for t in np.linspace(0, 1, straight + 1)]
        rows += [(c, s * 90 + 90 * t, 0.) for t in np.linspace(0, 1, n + 1)[1:]]
        rows += [(c + (b - c) * t, s * 90 + 90., half / straight) for t in np.linspace(0, 1, straight + 1)[1:]]
        for m, d, w in rows if s == start else rows[1:]:
            middle.append(m), angle.append(d), way.append(w)
    return np.array(middle), np.array(angle), np.array(way)


def swept(name, profile, stations, frame, turn, density=1.):
    """The island of a profile round its axis. `turn`: how much of the angle is kept on the sheet, 1 a disc, 0 a strip."""
    (p, n, s), (middle, angle, way), (origin, e1, e2, axis) = profile, stations, frame
    c, d = np.cos(rad(angle)), np.sin(rad(angle))
    x, y = middle[:, :1] + np.outer(c, p[:, 0]), middle[:, 1:] + np.outer(d, p[:, 0])
    at = origin + x[..., None] * e1 + y[..., None] * e2 + np.broadcast_to(p[:, 1], x.shape)[..., None] * axis
    normal = (n[:, 0] * c[:, None])[..., None] * e1 + (n[:, 0] * d[:, None])[..., None] * e2 + np.broadcast_to(n[:, 1], x.shape)[..., None] * axis
    sign = 1 if p[-1, 0] >= p[0, 0] else -1
    weight = np.gradient(s) * np.maximum(p[:, 0], 1e-3)
    mean = lambda v: (v * weight).sum() / weight.sum()  # noqa: E731
    out = sign * s
    if turn:
        out = out + (0 if p[0, 0] < 1e-6 and sign > 0 else out.max() - out.min() if p[-1, 0] < 1e-6 else mean(p[:, 0]) / turn - mean(out))
    a, psi, sheet = np.zeros(2), 0., np.zeros((*x.shape, 2))
    for k in range(len(angle)):
        if k:
            step = rad(angle[k] - angle[k - 1])
            a = a + (way[k] + (0 if turn else mean(p[:, 0]) * step)) * np.array([-np.sin(psi), np.cos(psi)])
            psi += turn * step
        sheet[k] = a + out[:, None] * [np.cos(psi), np.sin(psi)]
    i, j = np.meshgrid(np.arange(len(angle) - 1), np.arange(len(p) - 1), indexing='ij')
    q = np.stack([i * len(p) + j, (i + 1) * len(p) + j, (i + 1) * len(p) + j + 1, i * len(p) + j + 1], -1).reshape(-1, 4)
    return island(name, at.reshape(-1, 3), normal.reshape(-1, 3), sheet.reshape(-1, 2), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), density)


def island(name, at, normal, sheet, tri, density=1.):
    """Every triangle looks out, the empty ones are gone, and the sheet is not mirrored."""
    face = np.cross(at[tri[:, 1]] - at[tri[:, 0]], at[tri[:, 2]] - at[tri[:, 0]])
    keep = np.linalg.norm(face, axis=1) > 1e-7
    tri, face = tri[keep], face[keep]
    back = np.einsum('ij,ij->i', face, normal[tri].sum(1)) < 0
    tri[back] = tri[back][:, [0, 2, 1]]
    e, f = sheet[tri[:, 1]] - sheet[tri[:, 0]], sheet[tri[:, 2]] - sheet[tri[:, 0]]
    if (e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum() < 0:
        sheet = sheet * [-1, 1]
    used, tri = np.unique(tri, return_inverse=True)
    return {'name': name, 'at': at[used], 'normal': unit(normal[used]), 'sheet': sheet[used] * density, 'tri': tri.reshape(-1, 3), 'density': density}


# ------------------------------------------------------------ the symbol

def outline():
    """The two shapes of the symbol as chains of points between sharp corners, in pixels, y up. Counter-clockwise."""
    from PIL import Image
    from scipy.interpolate import splev, splprep
    from skimage.measure import find_contours
    alpha = np.asarray(Image.open(LOGO).convert('RGBA'))[:, :, 3].astype(float)
    shapes, worst = [], 0.
    for c in find_contours(np.pad(alpha, 4), 127.5):
        c = np.stack([c[:, 1], -c[:, 0]], 1)
        long = np.linalg.norm(np.diff(c, axis=0), axis=1).sum()
        if long < 200:
            continue
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        m = int(long * 2)
        p = np.stack([np.interp(np.linspace(0, long, m, endpoint=False), s, c[:, i]) for i in (0, 1)], 1)
        if (p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)).sum() < 0:
            p = p[::-1]
        a, b = p - np.roll(p, 14, 0), np.roll(p, -14, 0) - p
        bend = np.degrees(np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1))))
        near = np.stack([np.roll(bend, k) for k in range(-16, 17)])
        corners = np.flatnonzero((bend > 24) & (bend >= near.max(0)))
        corners = corners[np.r_[True, np.diff(corners) > 8]]
        ways = []
        for k, first in enumerate(corners):
            run = np.arange(first, corners[(k + 1) % len(corners)] + (m if k == len(corners) - 1 else 0) + 1) % m
            q = p[run[6:-6]] if len(run) > 24 else p[run[len(run) // 4:-(len(run) // 4)]]
            t = unit(q[-1] - q[0])
            if len(q) < 8 or np.abs((q - q[0]) @ [-t[1], t[0]]).max() < 1.3:
                mid = q.mean(0)
                t = np.linalg.svd(q - mid)[2][0] * np.sign(np.linalg.svd(q - mid)[2][0] @ t)
                ways.append((np.array([mid + t * ((q[0] - mid) @ t), mid + t * ((q[-1] - mid) @ t)]), t, t))
            else:
                knots = splprep(q.T, s=len(q) * .30 ** 2)[0]
                u = np.linspace(0, 1, 400)
                e = np.stack(splev([0, 1], knots, der=1), 1)
                ways.append((np.stack(splev(u, knots), 1), unit(e[0]), unit(e[1])))
        chains = []
        meet = []
        for k in range(len(ways)):
            (q, _, t), (w, v, _) = ways[k - 1], ways[k]
            x = np.linalg.solve(np.stack([t, -v], 1), w[0] - q[-1])
            joint = q[-1] + t * x[0]
            meet.append(joint if np.linalg.norm(joint - p[corners[k]]) < 9 else p[corners[k]])
        for k, (q, _, _) in enumerate(ways):
            chains.append(np.concatenate([[meet[k]], q, [meet[(k + 1) % len(ways)]]]))
        whole = np.concatenate(chains)
        from scipy.spatial import cKDTree
        fine = np.concatenate([np.stack([np.interp(np.linspace(0, len(whole) - 1, 40000), np.arange(len(whole)), whole[:, i]) for i in (0, 1)], 1)])
        worst = max(worst, np.quantile(cKDTree(fine).query(p)[0], .995))
        shapes.append(chains)
    print(f'symbol: {len(shapes)} shapes, {[len(s) for s in shapes]} chains, 99.5 % of the traced edge within {worst:.2f} px')
    return shapes


def fitted(shapes, radius):
    """The shapes in centimetres in the smallest circle round them, middle at 0."""
    from scipy.optimize import minimize
    p = np.concatenate([c for s in shapes for c in s])
    far = lambda m: np.linalg.norm(p - m, axis=1).max()  # noqa: E731
    m = minimize(far, p.mean(0), method='Nelder-Mead', options={'xatol': 1e-4, 'fatol': 1e-4}).x
    return [[(c - m) * radius / far(m) for c in s] for s in shapes]


def stepped(chain, step):
    """A chain with even points along its bends; a straight one has only its ends."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(chain, axis=0), axis=1))]
    chord = chain[-1] - chain[0]
    off = np.abs((chain - chain[0]) @ [chord[1], -chord[0]]) / np.hypot(*chord)
    n = 2 if off.max() < 1e-3 else max(3, int(np.ceil(s[-1] / step)) + 1)
    p = np.stack([np.interp(np.linspace(0, s[-1], n), s, chain[:, i]) for i in (0, 1)], 1)
    t = np.gradient(p, axis=0)
    if n > 2:
        t[0], t[-1] = 2 * (p[1] - p[0]) - t[1] * 1., 2 * (p[-1] - p[-2]) - t[-2] * 1.
    t = unit(t)
    return p, np.stack([t[:, 1], -t[:, 0]], 1)


def filled(at, tri):
    """The triangles of a cap with their inner sides turned until each pair has its widest angles (Delaunay), so that no needle without area stays."""
    tri = [list(map(int, t)) for t in tri]

    def area(a, b, c):
        return (at[b, 0] - at[a, 0]) * (at[c, 1] - at[a, 1]) - (at[b, 1] - at[a, 1]) * (at[c, 0] - at[a, 0])

    def angle(a, b, c):
        u, v = at[a] - at[b], at[c] - at[b]
        return np.arctan2(abs(u[0] * v[1] - u[1] * v[0]), u @ v)
    turned = True
    while turned:
        turned, side = False, {(t[k], t[(k + 1) % 3]): (i, t[(k + 2) % 3]) for i, t in enumerate(tri) for k in range(3)}
        for (a, b), (i, c) in side.items():
            j, d = side.get((b, a), (None, None))
            if d is not None and angle(a, c, b) + angle(a, d, b) > np.pi + 1e-6 and area(a, d, c) > 0 and area(d, b, c) > 0:
                tri[i], tri[j], turned = [a, d, c], [d, b, c], True
                break
    return np.asarray(tri)


def raised(name, shapes, frame, height, sunk, bevel, step, steps, density=1.):
    """Shapes standing on a plane with a rounded edge: a cap for each, and one strip of wall and edge for each chain, mitred where two meet."""
    from manifold3d import triangulate
    origin, e1, e2, axis = frame
    angle = np.linspace(0, np.pi / 2, steps + 1)
    inset = np.r_[0, bevel * (1 - np.cos(angle))]
    level = np.r_[-sunk, height - bevel + bevel * np.sin(angle)]
    tilt, wide = np.r_[0, angle], np.r_[0, height - bevel + sunk + bevel * angle]
    made = []
    for number, chains in enumerate(shapes):
        chains = [stepped(np.asarray(c, float), step) for c in chains]
        mitre = [(a[-1] + b[0]) / (1 + a[-1] @ b[0]) for (_, a), (_, b) in zip(chains, chains[1:] + chains[:1])]
        rim = []
        for c, (p, n) in enumerate(chains):
            way = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            along = np.stack([-n[:, 1], n[:, 0]], 1)
            low, high = mitre[c - 1] @ along[0], mitre[c] @ along[-1]
            at, normal, sheet = [], [], []
            for d, h, a, v in zip(inset, level, tilt, wide):
                u = -low * d + way / way[-1] * (way[-1] - high * d + low * d)
                assert u[-1] > u[0], (name, number, c, 'shorter than its bevel')
                of = lambda w: np.stack([np.interp(u, way, w[:, i]) for i in (0, 1)], 1)  # noqa: E731,B023
                side = unit(of(n))
                q = of(p) + np.minimum(u, 0)[:, None] * along[0] + np.maximum(u - way[-1], 0)[:, None] * along[-1] - side * d
                q[0], q[-1] = p[0] - mitre[c - 1] * d, p[-1] - mitre[c] * d
                at.append(origin + q[:, :1] * e1 + q[:, 1:] * e2 + h * axis)
                normal.append(np.cos(a) * (side[:, :1] * e1 + side[:, 1:] * e2) + np.sin(a) * axis)
                sheet.append(np.stack([u, 0 * u + v], 1))
            rim.append(q[:-1])
            m = len(p)
            i, j = np.meshgrid(np.arange(m - 1), np.arange(len(level) - 1), indexing='ij')
            quad = np.stack([j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i], -1).reshape(-1, 4)
            made.append(island(f'{name}{number}_edge{c}', *map(np.concatenate, (at, normal, sheet)), np.concatenate([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]), density))
        cap = np.concatenate(rim)
        made.append(island(f'{name}{number}_cap', origin + cap[:, :1] * e1 + cap[:, 1:] * e2 + height * axis, np.tile(axis, (len(cap), 1)), cap, filled(cap, np.asarray(triangulate([cap], -1.))), density))
    return made


# ------------------------------------------------------------ the form

def form(k=1):
    """Every island of the ball; k=1 the low, more is finer."""
    x, y, z = np.eye(3)
    s, c = np.sin(rad(TILT)), np.cos(rad(TILT))
    ball = (np.zeros(3), x, s * y + c * z, -c * y + s * z)
    lipped = WELL + LIP
    hc = np.sqrt((R - LIP) ** 2 - lipped ** 2)
    floor, g = hc + LIP * np.sin(np.arctan2(hc, lipped)) - DEEP, .7
    a0 = np.degrees(np.arctan2(hc, lipped))
    a1, half, f, d, b = 90 - GROOVE_AT, np.degrees(GROOVE_W / 2 / R), .14, GROOVE_D, .22
    up, dn = a1 + half, a1 - half
    turn = lambda q, w: np.degrees(np.arcsin(q / w))  # noqa: E731
    polar = lambda q, a: (q * np.cos(rad(a)), q * np.sin(rad(a)))  # noqa: E731
    round1, round2 = up + turn(f, R - f), dn - turn(f, R - f)
    in1, in2 = up - turn(b, R - d + b), dn + turn(b, R - d + b)
    out, deep = np.sqrt((R - f) ** 2 - f ** 2), np.sqrt((R - d + b) ** 2 - b ** 2)
    n = 192 * k
    parts = [
        swept('floor', walked([line((0, floor), (WELL - g, floor)), arc((WELL - g, floor + g), g, -90, 0, 5)], k), ring(90, 450, n), ball, 1),
        swept('wall', walked([line((WELL, floor + g), (WELL, hc))], k), ring(90, 450, n), ball, 0),
        swept('shell', walked([arc((lipped, hc), LIP, 180, a0, 4), arc((0, 0), R, a0, round1, 26), arc(polar(R - f, round1), f, round1, up - 90, 3),
                               line(polar(out, up), polar(deep, up)), arc(polar(R - d + b, in1), b, up + 90, in1 + 180, 3)], k), ring(90, 450, n), ball, 1),
        *[swept(f'band{i}', walked([arc((0, 0), R - d, in1, in2, 1), arc(polar(R - d + b, in2), b, in2 + 180, dn + 270, 3), line(polar(deep, dn), polar(out, dn)),
                                    arc(polar(R - f, round2), f, dn + 90, round2, 3), arc((0, 0), R, round2, -34, 15)], k), ring(q0, q1, m * k), ball, 0, .55)
          for i, (q0, q1, m) in enumerate([(-90, 180, 144), (180, 270, 48)])],
        swept('back', walked([arc((0, 0), R, -34, -90, 18)], k), ring(90, 450, n), ball, 1, .5)]

    ground = -(TOTAL - R)
    foot = (np.array([0, 0, ground]), x, y, z)
    up_z, wide, low = TOTAL - R, 13.6, 4.4
    body = rounded([(.3, TOP), (low, TOP), (wide, SKIRT), (wide, 0), (.3, 0)], [1.3, .06, .2], [6, 2, 3])
    slope = (wide - low) / np.hypot(wide - low, TOP - SKIRT)
    parts += [
        swept('foot_top', walked(body[:2], k), square(FLAT, 1, 5, 12 * k), foot, 1),
        *[swept(f'foot_slope{i}', walked(body[2:3], k), square(FLAT, *q, 12 * k), foot, slope) for i, q in enumerate(((2, 5), (1, 2)))],
        *[swept(f'foot_skirt{i}', walked(body[3:6], k), square(FLAT, *q, 12 * k), foot, 0) for i, q in enumerate(((2, 5), (1, 2)))],
        swept('foot_under', walked(body[6:], k), square(FLAT, 1, 5, 12 * k), foot, 1, .35)]

    gap, edge, neck, seat = .45, .4, 9.7, 7.9
    bowl = R + gap
    rim = up_z - np.sqrt((bowl + edge) ** 2 - (neck - edge) ** 2)
    a_in, a_out = -np.degrees(np.arccos(seat / bowl)), -np.degrees(np.arccos((neck - edge) / (bowl + edge)))
    seat_z = up_z + bowl * np.sin(rad(a_in))
    inner = [line((seat, seat_z + 1.), (seat, seat_z)), arc((0, up_z), bowl, a_in, a_out, 6), arc((neck - edge, rim), edge, a_out + 180, 0, 6)]
    parts += [swept('cup_in', walked(inner, k), ring(90, 450, n), foot, 1),
              swept('cup_out', walked([line((neck, rim), (neck, TOP - .3))], k), ring(90, 450, n), foot, 0)]

    normal = np.array([0, -(TOP - SKIRT), wide - low]) / np.hypot(wide - low, TOP - SKIRT)
    middle = np.array([0, -FLAT - (wide + low + .12) / 2, ground + (TOP + SKIRT) / 2])
    h = TILE / 2
    corner = [(-h, -h), (h, -h), (h, h), (-h, h)]
    tile = [[np.array([corner[i], corner[(i + 1) % 4]], float) for i in range(4)]]
    parts += raised('tile', tile, (middle, x, np.cross(normal, x), normal), .75, .1, .12, 100, 2 if k == 1 else 8)
    if LOGO.is_file():
        parts += raised('logo', fitted(outline(), LOGO_R), (floor * ball[3], *ball[1:]), LOGO_H, .1, BEVEL, .30 / k, 4 if k == 1 else 14)
    return parts


def joined(parts):
    """One mesh of all islands: positions, normals, sheet, triangles, number of the island of a triangle."""
    start = np.r_[0, np.cumsum([len(p['at']) for p in parts])]
    return (*[np.concatenate([p[key] for p in parts]) for key in ('at', 'normal', 'sheet')], np.concatenate([p['tri'] + a for p, a in zip(parts, start)]),
            np.repeat(np.arange(len(parts)), [len(p['tri']) for p in parts]))


# ------------------------------------------------------------ the sheet

def packed(parts, grid=1024, gap=40, border=20):
    """Every island on one sheet, straight or a quarter turned, at the largest common scale that fits. gap and border in pixels of 4096."""
    from PIL import Image, ImageDraw
    from scipy.ndimage import binary_dilation
    from scipy.signal import fftconvolve
    gap, border = gap * grid / 4096, border * grid / 4096
    turned = [[q - q.min(0) for q in (p['sheet'], np.stack([-p['sheet'][:, 1], p['sheet'][:, 0]], 1))] for p in parts]
    long = [np.ptp(t[0], axis=0).max() for t in turned]
    big = [np.prod(np.ptp(t[0], axis=0)) for t in turned]
    disk = np.hypot(*np.mgrid[-12:13, -12:13]) <= gap + 1.5
    edge = int(np.ceil(14 - border))

    def tried(scale, order, across):
        room, spot = np.zeros((grid + 28, grid + 28), np.float32), {}
        for i in order:
            found = []
            for way, flat in enumerate(turned[i]):
                q = flat * scale + 14
                w, h = np.ceil(q.max(0)).astype(int) + 15
                if max(w, h) - 28 > grid - 2 * border:
                    continue
                image = Image.new('1', (int(w), int(h)))
                draw = ImageDraw.Draw(image)
                for t in q[parts[i]['tri']]:
                    draw.polygon([tuple(v) for v in t], 1, 1)
                solid = np.asarray(image)
                hit = fftconvolve(room, binary_dilation(solid, disk).astype(np.float32)[::-1, ::-1], 'valid') > .5
                hit[:14 - edge], hit[:, :14 - edge], hit[hit.shape[0] - 14 + edge:], hit[:, hit.shape[1] - 14 + edge:] = True, True, True, True
                rows, cols = np.nonzero(~hit)
                if len(rows):
                    score = (rows + h) + (cols + w) * across
                    best = score.argmin()
                    found.append((score[best], way, rows[best], cols[best], solid))
            if not found:
                return None
            _, way, r, c, solid = min(found, key=lambda v: v[0])
            h, w = solid.shape
            room[r:r + h, c:c + w] = np.maximum(room[r:r + h, c:c + w], solid)
            spot[i] = (way, np.array([c, r]))
        return spot

    good, spot = 4., None
    for key in (big, long):
        order = sorted(range(len(parts)), key=lambda i: -key[i])  # noqa: B023
        for across in (.02, .35, 1.):
            low, high = (good, 14.) if spot else (4., 14.)
            for _ in range(8):
                scale = (low + high) / 2
                got = tried(scale, order, across)
                if got:
                    low = good = scale
                    spot = got
                else:
                    high = scale
    print(f'sheet: {good * 4096 / grid:.1f} px/cm at 4096')
    return [{**p, 'sheet': (turned[i][spot[i][0]] * good + spot[i][1]) / grid} for i, p in enumerate(parts)]


# ------------------------------------------------------------ files

def document(at, normal, tri, sheet=None):
    import toolbox
    more = {'corner_normals': normal[tri].reshape(-1, 3)}
    if sheet is not None:
        more |= {'uv': [{'name': 'UVMap', 'values': sheet[tri].reshape(-1, 2)}]}
    return toolbox.triangles('Ball', at / 100, tri, **more)


def write_glb(path, at, normal, sheet, tri):
    import struct
    turn = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype('<f4')  # noqa: E731
    p, n, uv, t = turn(at / 100), turn(normal), np.stack([sheet[:, 0], 1 - sheet[:, 1]], 1).astype('<f4'), tri.astype('<u4').reshape(-1)
    blob, views = b'', []
    for a, target in ((p, 34962), (n, 34962), (uv, 34962), (t, 34963)):
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': a.nbytes, 'target': target})
        blob += a.tobytes()
    acc = [{'bufferView': 0, 'componentType': 5126, 'count': len(p), 'type': 'VEC3', 'min': p.min(0).tolist(), 'max': p.max(0).tolist()},
           {'bufferView': 1, 'componentType': 5126, 'count': len(n), 'type': 'VEC3'}, {'bufferView': 2, 'componentType': 5126, 'count': len(uv), 'type': 'VEC2'},
           {'bufferView': 3, 'componentType': 5125, 'count': len(t), 'type': 'SCALAR'}]
    doc = {'asset': {'version': '2.0', 'generator': 'make_ball.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'Ball'}],
           'materials': [{'name': 'Body', 'pbrMetallicRoughness': {'baseColorFactor': [.8, .8, .8, 1], 'metallicFactor': 0, 'roughnessFactor': .5}}],
           'meshes': [{'name': 'Ball', 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3, 'material': 0}]}],
           'accessors': acc, 'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]}
    text = json.dumps(doc).encode()
    text += b' ' * (-len(text) % 4)
    path.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(blob), b'BIN\0') + blob)


def write_obj(path, at, normal, sheet, tri):
    turn = lambda v: np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)  # noqa: E731
    rows = lambda key, a: ''.join(f'{key} ' + ' '.join(f'{x:.6f}' for x in r) + '\n' for r in a)  # noqa: E731
    face = ''.join('f ' + ' '.join(f'{i}/{i}/{i}' for i in t) + '\n' for t in tri + 1)
    path.write_text('mtllib Ball.mtl\no Ball\n' + rows('v', turn(at / 100)) + rows('vn', turn(normal)) + rows('vt', sheet) + 's 1\nusemtl Body\n' + face, encoding='ascii')
    path.with_name('Ball.mtl').write_text('newmtl Body\nKd 0.8 0.8 0.8\nNs 250\nillum 2\n', encoding='ascii')


def clay(parts, name, views, *flags, size=900, columns=3):
    import shutil
    import toolbox
    at, normal, _, tri, _ = joined(parts)
    out = WORK / 'clay'
    shutil.rmtree(out / name, ignore_errors=True)
    (out / name).mkdir(parents=True)
    made, _ = toolbox.call('geometry.clay', out / name, 'clay.png', '--size', str(size), '--columns', str(columns), *flags, input=document(at, normal, tri), views=views)
    print(made, len(tri), 'triangles, whole', np.ptp(at, axis=0).round(2))


def on_sheet(out):
    """The low on its sheet, judged: `uv.audit`, and the layout and the checker to look at."""
    import shutil
    import toolbox
    parts = packed(form())
    at, normal, sheet, tri, _ = joined(parts)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    print(json.dumps(toolbox.judge('uv.audit', out, document(at, normal, tri, sheet), '--resolution', str(SIZE)))[:3000])
    write_glb(out / 'low.glb', at, normal, sheet, tri)
    toolbox.call('uv.checker', out, '', '--resolution', str(SIZE), '--density-floor', '10', '--tile-px', '1600', '--cell', '32', fine=(0, 2), input=out / 'low.glb')
    return at, normal, sheet, tri


def baked(out, at, normal, sheet, tri):
    """The maps from the fine form on the low, and every file of the ball beside this script."""
    import shutil
    import toolbox
    from PIL import Image
    ha, hn, hs, ht, _ = joined(form(4))
    write_glb(out / 'high.glb', ha, hn, hs, ht)
    print('high', len(ht), 'triangles')
    made, report = toolbox.call('bake.maps', out, '', '--resolution', str(SIZE), '--cage', '.0006', '--ray', '.0012', '--ao-distance', '.12', '--ao-samples', '128', '--padding', '64',
                                '--curvature-radius', '.004', '--averaged-high-normals', '--no-thickness', '--no-position', '--no-id', low=out / 'low.glb', high=out / 'high.glb')
    print(sorted(p.name for p in made.iterdir()), json.dumps(report)[:900])
    for name in ('Normal', 'AO', 'Curvature'):               # as they are: UzPainter takes the normal only with 16 bits
        shutil.copyfile(made / f'bake_1001_{name}.png', HERE / f'Ball_{name}.png')
    Image.new('RGB', (SIZE, SIZE), 'white').save(HERE / 'Ball_ID.png')
    write_glb(HERE / 'Ball.glb', at, normal, sheet, tri)
    write_obj(HERE / 'Ball.obj', at, normal, sheet, tri)
    (HERE / 'ball.json').write_text(json.dumps({'size': SIZE, 'extent_cm': TOTAL, 'triangles': len(tri), 'eye': EYE}, indent=1) + '\n', encoding='utf8')


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if what not in ('clay', 'uv', 'all'):
        sys.exit(__doc__)
    mid = [0, 0, -.049]
    if what in ('clay', 'all'):
        clay(form(), 'form', {'front': [0, 6, mid, .62], 'quarter': [28, 12, mid, .62], 'side': [90, 4, mid, .62],
                              'logo': [20, 12, [0, -.18, .02], .27], 'foot': [25, 18, [0, -.12, -.25], .34], 'back': [200, 20, mid, .62]})
    if what in ('uv', 'all'):
        low = on_sheet(WORK / 'uv')
        if what == 'all':
            baked(WORK / 'uv', *low)
