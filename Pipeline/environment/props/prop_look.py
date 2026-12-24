"""Pictures of props without a window or the graphics card:   PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python prop_look.py MODE OUT.jpg Name ... [-c COLUMNS] [-s SIZE] [-v az,el;az,el]
MODE: islands (one colour each, seams dark), checker, wire, id (substances of the high), high (clay), low (clay), baked (low with its normal and AO), base (BaseColor, no light), lit (painted, simple light).
A small z-buffer renderer in numba; a check of the producer, never a delivery picture (those come from UzCatalog)."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
from numba import njit
from prop_home import HOME
RGB = {'iron': (90, 110, 150), 'coal': (30, 30, 34), 'stone': (150, 146, 140), 'fieldstone': (150, 146, 140), 'wood': (150, 96, 50), 'timber': (150, 96, 50), 'rope': (214, 190, 120), 'straw': (226, 200, 90), 'cloth': (170, 40, 50),
       'linen': (225, 215, 190), 'bone': (232, 222, 190), 'wax': (250, 240, 170), 'clay': (200, 110, 70), 'bronze': (190, 160, 60), 'paper': (250, 250, 250), 'plaster': (240, 236, 226), 'moss': (90, 140, 40), 'leaf': (60, 170, 70),
       'bark': (90, 64, 48), 'wattle': (170, 130, 80), 'soil': (84, 54, 34), 'crust': (70, 90, 70), 'meat': (190, 40, 50), 'hide': (90, 70, 40), 'horn': (60, 190, 190)}


def colour(name):
    """Of a substance in these pictures; one that is not in the list gets a colour of its own from its name."""
    return RGB.get(name) or tuple(int(x) for x in np.random.default_rng([*name.encode()]).integers(60, 250, 3))


@njit(cache=True)
def raster(p, f, S):
    zb = np.full((S, S), 1e9); fi = np.full((S, S), -1, np.int64); bc = np.zeros((S, S, 3))
    for t in range(len(f)):
        a, b, c = p[f[t, 0]], p[f[t, 1]], p[f[t, 2]]; d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if d >= 0: continue                                                     # turned away
        for y in range(max(0, int(np.ceil(min(a[1], b[1], c[1])))), min(S - 1, int(np.floor(max(a[1], b[1], c[1])))) + 1):
            for x in range(max(0, int(np.ceil(min(a[0], b[0], c[0])))), min(S - 1, int(np.floor(max(a[0], b[0], c[0])))) + 1):
                u = ((b[0] - x) * (c[1] - y) - (c[0] - x) * (b[1] - y)) / d; v = ((c[0] - x) * (a[1] - y) - (a[0] - x) * (c[1] - y)) / d; w = 1 - u - v
                if u < -1e-9 or v < -1e-9 or w < -1e-9: continue
                z = u * a[2] + v * b[2] + w * c[2]
                if z < zb[y, x]: zb[y, x] = z; fi[y, x] = t; bc[y, x] = (u, v, w)
    return fi, bc


def view(v, f, az, el, S, box=None):
    a, e = np.radians(az), np.radians(el); fwd = -np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)]); right = np.cross(fwd, [0, 0, 1.]); right /= np.linalg.norm(right); up = np.cross(right, fwd); lo, hi = box if box is not None else (v.min(0), v.max(0)); m = (lo + hi) / 2; k = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - m; ext = max(np.ptp(k @ right), np.ptp(k @ up)) * 1.04; q = v - m
    p = np.stack([(q @ right / ext + .5) * S, (.5 - q @ up / ext) * S, q @ fwd], 1); return *raster(p, f, S), fwd, right, up


def normals(v, f):
    c = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); n = np.stack([sum(np.bincount(f[:, i], c[:, k], len(v)) for i in range(3)) for k in range(3)], 1); return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)


def light(N, fwd, right, up):
    L = -fwd * .55 + up * .65 + right * -.45; L /= np.linalg.norm(L); F = -fwd * .5 + right * .8 + up * .1; F /= np.linalg.norm(F); return .16 + .78 * np.clip(N @ L, 0, 1) + .22 * np.clip(N @ F, 0, 1) + .10 * (N @ up * .5 + .5)


def sample(m, x, y):
    """cv2.remap in rows of 8192, because it takes no longer ones."""
    n = len(x); h = -(-n // 8192); q = [np.pad(a, (0, h * 8192 - n)).astype(np.float32).reshape(h, 8192) for a in (x, y)]; r = cv2.remap(m, *q, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); return r.reshape(h * 8192, *r.shape[2:])[:n]


def picture(a):
    mode, name, S, VIEWS = a; D = HOME / f'Props/{name}/Project'; Q = 2 * S; out = []; hz = np.load(D / 'high.npz') if mode in ('id', 'high') else None; src = hz if hz is not None else np.load(D / ('packed.npz' if (D / 'packed.npz').exists() else 'low.npz')); v = (src['v'] if hz is not None else src['co']).astype(float); f = (src['f'] if hz is not None else src['tri']).astype(np.int64); n = normals(v, f); maps = {}
    rd = lambda k: cv2.cvtColor(cv2.imread(str(next(p for w in (('maps',) if mode == 'baked' else ('paint/out', 'maps')) for p in (D / w).glob(f'*_{k}.png')))), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    if mode in ('baked', 'lit'): maps['n'] = rd('Normal')
    if mode == 'baked': maps['ao'] = rd('AO')
    if mode in ('base', 'lit'): maps['c'] = rd('BaseColor')
    if mode == 'lit': maps['orm'] = rd('ORM')
    for az, el in VIEWS:
        fi, bc, fwd, right, up = view(v, f, az, el, Q); on = fi >= 0; t = fi[on]; b = bc[on]; N = (n[f[t]] * b[:, :, None]).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; im = np.full((Q, Q, 3), .74, np.float32)
        if 'uv' in src.files and mode not in ('islands', 'wire', 'low'):
            uv = (src['uv'][t] * b[:, :, None]).sum(1); size = next(iter(maps.values())).shape[0] if maps else 0; pick = lambda m: sample(m, uv[:, 0] * size - .5, (1 - uv[:, 1]) * size - .5)
        if 'n' in maps:
            P, U = v[f[t]], src['uv'][t]; e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; r = np.where(np.abs(r) < 1e-14, 1e-14, r)[:, None]; T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / r; T -= N * (T * N).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12; B = np.cross(N, T) * np.sign(r); m = pick(maps['n']) * 2 - 1; N = T * m[:, :1] + B * m[:, 1:2] + N * m[:, 2:3]; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        s = light(N, fwd, right, up)[:, None]
        if mode == 'islands': r = np.random.default_rng(5); C = r.uniform(.25, 1, (int(src['part'].max()) + 1, 3))[src['part'][t]] * s
        elif mode == 'checker': g = np.floor(uv * 64); C = np.where((g.sum(1) % 2)[:, None] > 0, [.9, .55, .3], [.25, .4, .6]) * s
        elif mode == 'id': leg = json.loads((D / 'regions/legend.json').read_text())['layers']; C = np.array([colour(q['material']) for q in leg])[np.load(D / 'regions/labels.npy')[t]] / 255 * s
        elif mode == 'base': C = pick(maps['c'])
        elif mode == 'lit': C = pick(maps['c']) ** 2.2; o = pick(maps['orm']); h = -fwd + (-fwd * .55 + up * .65 - right * .45) / 1.0; h /= np.linalg.norm(h); sp = np.clip(N @ h, 0, 1)[:, None] ** (2 / np.maximum(o[:, 1:2], .1) ** 3) * (1 - o[:, 1:2]) * 1.2; C = np.clip(C * s * 2.1 * (.35 + .65 * o[:, :1]) + sp * (.04 + .6 * o[:, 2:3] * C), 0, 1) ** (1 / 2.2)
        elif mode == 'baked': C = np.full((len(t), 3), .8) * s * (.3 + .7 * pick(maps['ao'])[:, :1])
        else: C = np.full((len(t), 3), .8) * s
        im[on] = C; x = src['part'] if mode == 'islands' else None
        if mode in ('islands', 'wire'):
            k = np.where(on, x[np.clip(fi, 0, None)] if x is not None else fi, -1); e = np.zeros((Q, Q), bool); e[:, 1:] |= k[:, 1:] != k[:, :-1]; e[1:] |= k[1:] != k[:-1]; im[e & on] *= .25 if mode == 'islands' else .55
        out.append(cv2.resize(im, (S, S), interpolation=cv2.INTER_AREA))
    im = (np.clip(np.hstack(out), 0, 1) * 255).astype(np.uint8)[..., ::-1].copy(); cv2.putText(im, f'{name} {len(f)}', (6, 18), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 0, 200), 1, cv2.LINE_AA); return im


if __name__ == '__main__':
    a = sys.argv[1:]; opt = {'-c': 4, '-s': 340, '-v': '-35,20;145,20'}
    for k in list(opt):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    V = [tuple(map(float, q.split(','))) for q in opt['-v'].split(';')]; c = int(opt['-c'])
    with ProcessPoolExecutor(6) as ex: P = list(ex.map(picture, [(a[0], n, int(opt['-s']), V) for n in a[2:]]))
    while len(P) % c: P.append(np.full_like(P[0], 60))
    cv2.imwrite(a[1], np.vstack([np.hstack(P[i:i + c]) for i in range(0, len(P), c)]), [1, 88]); print('LOOK', a[1])
