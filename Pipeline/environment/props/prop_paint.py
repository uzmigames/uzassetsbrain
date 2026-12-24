"""The paint of the props in UzPainter, on the processor:   PROPS_HOME=<biome> PYTHONPATH=Tools/uv-relax-lib python prop_paint.py Name ... [-j N] [--log2 12] [--masks | --uz]
masks  paint/masks/*.png + paint/stack.json. The substances are those of paint.py: every step of a substance (a colour laid over the last one where something is so: open edge, hollow, underside, height, below
       a nail) becomes one layer with its own mask, computed here for every texel at its place in space.
uz     one UzPainter project: a group for every substance, masked by its colour in the baked ID; the photographed swatch of Concept/Swatches at its real size underneath; then what settles on the whole piece.
       Exports paint/out/<Name>_{BaseColor,Normal,ORM,Emissive}.png and saves paint/<Name>.uzp with the masks inside. No colour is made outside UzPainter.
Masks and photographs are as fine as the sheet (--log2 12 = 4096, 11 = 2048 for a small piece that has its ten pixels a centimetre there). Computed at 2048, with photographs of 512, and enlarged, a sheet of 4096 is
only the small one made bigger. A sheet of 4096 needs about 10 GB while its masks are made: one piece at a time.
A piece named in the table REFINED is painted by prop_refine.py instead.

Options of one piece (last place of its line in the table P): the name of a substance: what its recipe is told; 'tile': factor on the size of every swatch; 'swatch': {'stone': 'stone_lime'}, this piece takes
stone_lime_{tile,height,rough}.png for its stone; 'dust' 0-1; 'soot': (height, reach) in metres; 'gore': ((x, y, z), radius), old blood."""
import ctypes, json, shutil, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from prop_home import BLENDER, HERE, HOME, NUMERIC, ROOT, UZPAINTER as UZ, swatches, table
FLAGS = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
sys.path[:0] = [str(ROOT / 'Pipeline/creature'), str(NUMERIC)]
import paint, props
ss, rgb, noise = paint.ss, paint.rgb, paint.noise; S = 4096; u = lambda p: Path(p).resolve().as_posix()
# substance: tile of its swatch in cm, share of the flat first tones over it, share of the later layers, relief of the swatch
SKIN = {'stone': (60, .42, .85, .20), 'crust': (45, .50, .85, .06), 'coal': (22, .45, .85, .14), 'iron': (28, .50, .85, .07), 'bronze': (24, .55, .85, .06), 'clay': (22, .55, .85, .06), 'wood': (40, .50, .80, .12), 'cloth': (16, .60, .90, .06), 'rope': (12, .45, .85, .10), 'bone': (14, .55, .85, .16), 'wax': (9, .60, .85, .05), 'paper': (20, .55, .85, .03), 'egg': (16, .82, .92, .06), 'resin': (18, .55, .85, .08),
        'meat': (24, .50, .80, .08), 'gut': (14, .55, .85, .04), 'organ': (12, .55, .85, .03), 'hide': (22, .45, .80, .10), 'horn': (12, .50, .85, .05), 'roast': (20, .45, .80, .10), 'stew': (18, .45, .80, .08),
        'fieldstone': (85, .42, .80, .20), 'timber': (75, .42, .80, .20), 'bark': (60, .42, .80, .20), 'wattle': (40, .42, .80, .20), 'straw': (65, .45, .80, .20), 'moss': (26, .62, .85, .16), 'leaf': (26, .62, .85, .06), 'plaster': (90, .55, .80, .05), 'linen': (16, .60, .90, .06), 'soil': (60, .55, .85, .06)}
# the photograph a substance takes where the piece names none; the files are those of swatches.py
PHOTO = {'fieldstone': 'stone_field', 'timber': 'wood', 'bark': 'bark_oak', 'wattle': 'wattle_hazel', 'straw': 'straw_thatch', 'moss': 'moss_cushion', 'leaf': 'leaf', 'plaster': 'plaster_lime', 'linen': 'cloth', 'soil': 'ground_soil'}
GRAINED = ('wood', 'timber', 'rope', 'straw', 'wattle', 'bark')                 # their photograph runs one way: it is laid along every plank and rope; all others from the three axes of the piece
FAINT = {(136, 126, 117): .45}                                                  # lime runs on stone: at texel size they come out as hard lines
GLOW = {'coal': ((255, 124, 46), 1.0), 'wax': ((255, 174, 97), .50), 'egg': ((255, 139, 63), .10), 'resin': ((255, 139, 63), .30)}
SKIN, PHOTO = table('SKIN', SKIN), table('PHOTO', PHOTO)
UPRIGHT = table('UPRIGHT', {})                                                  # {piece: height in m}: the wood below it is a tree stump, its grain stands, whatever the outline of its pieces says
BARS = table('BARS', {})                                                        # pieces whose wood came out as one region: the bars it is built of, [(start, end, (half across, half up)), ...] in m; every point takes the way of the nearest one
EMPTY = table('EMPTY', ())                                                      # pieces with a glowing substance in which nothing glows
REFINED = table('REFINED', ())
WOODEN = ('wood', 'timber')
FEW = 1_000_000                                                                 # texels worked on at a time
POOL, _laid = ThreadPoolExecutor(6), {}


def barred(v, bars):
    """The way of the bar that lies nearest to every point (distance to its box)."""
    best, way = np.full(len(v), np.inf), np.zeros_like(v)
    for a, b, half in bars:
        a, b = np.array(a, float), np.array(b, float); long = np.linalg.norm(b - a); u = (b - a) / long; x = np.cross(u, [0, 0, 1.] if abs(u[2]) < .8 else [0, 1., 0]); x /= np.linalg.norm(x); y = np.cross(x, u)
        q = np.abs((v - (a + b) / 2) @ np.stack([u, x, y], 1)) - [long / 2, *half]; d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0); k = d < best; best[k], way[k] = d[k], u
    return way


class Texels:
    """What paint.py asks of a piece, for every texel of the sheet that shows it."""
    def __init__(s, name):
        from masklib import raster
        D = HOME / f'Props/{name}/Project'; p = np.load(D / 'packed.npz'); q = np.load(HOME / f'Project/kit/raw/{name}.npz'); rd = lambda k: cv2.resize(cv2.imread(str(D / f'maps/{name}_{k}.png'), cv2.IMREAD_UNCHANGED), (S, S), interpolation=cv2.INTER_NEAREST if k == 'ID' else cv2.INTER_AREA)
        t = np.full((S, S, 3), -1., np.float64); raster(p['uv'], S, t); s.on = cv2.dilate((t[..., 0] >= 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; r, c = ndi.distance_transform_edt(t[..., 0] < 0, return_distances=False, return_indices=True); t = t[r[s.on], c[s.on]]; f = t[:, 0].astype(int); w = np.clip(np.c_[t[:, 1:], 1 - t[:, 1] - t[:, 2]], 0, 1); w /= w.sum(1, keepdims=True); tri = p['tri'][f]; co = p['co']; low = np.cross(co[p['tri'][:, 1]] - co[p['tri'][:, 0]], co[p['tri'][:, 2]] - co[p['tri'][:, 0]]); vn = np.zeros_like(co); [np.add.at(vn, p['tri'][:, i], low) for i in range(3)]; ln = np.einsum('ni,nij->nj', w, (vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12))[tri]); ln /= np.maximum(np.linalg.norm(ln, axis=1, keepdims=True), 1e-9)
        s.v = np.einsum('ni,nij->nj', w, co[tri]); wn = rd('WorldNormal')[s.on][:, ::-1].astype(float) / 65535 * 2 - 1; wn = np.stack([wn[:, 0], -wn[:, 2], wn[:, 1]], 1); wn /= np.maximum(np.linalg.norm(wn, axis=1, keepdims=True), 1e-6); s.agree = float((wn * ln).sum(1).mean()); s.n = wn
        s.mats = [str(m) for m in q['mats']]; Q = paint.Piece(q['v'].astype(float), q['f'].astype(np.int64), q['n'].astype(float), q['cav'], q['edge'], q['lab'], s.mats, q['region'], name); wooden = np.isin(Q.lab, [i for i, m in enumerate(s.mats) if m in WOODEN]); i = cKDTree(q['v']).query(s.v, workers=3)[1]; s.h = Q.h; s.z = s.v[:, 2]; s.region, s.grain, s.way = Q.region[i], Q.grain[i], Q.way[i].copy(); s.way[(s.z < UPRIGHT.get(name, -9)) & wooden[i]] = 0, 0, 1
        if name in BARS: k = wooden[i]; s.way[k] = barred(s.v[k], BARS[name])
        k = s.way - s.n * (s.way * s.n).sum(1, keepdims=True); l = np.linalg.norm(k, axis=1, keepdims=True); s.grain = np.where(l > .15, k / np.maximum(l, 1e-6), s.grain)
        # hollow and edge: the broad ones of the piece, the fine ones of the bake
        cu = rd('Curvature')[s.on].astype(float) / 65535; m = np.median(cu); a = np.percentile(np.abs(cu - m), 97) + 1e-6; s.cur = np.clip((cu - m) / a, -1.5, 1.5); ao = rd('AO')[s.on].astype(float) / 65535; s.cav = np.clip(np.maximum(Q.cav[i], .5 - .42 * s.cur * (s.cur < 0)), 0, 1); s.edge = np.clip(np.maximum(Q.edge[i] * .8, .75 * s.cur), 0, 1); s.ao = Q.ao[i] * (.45 + .55 * ao); s.sky = Q.sky[i] * (.5 + .5 * ao)
        leg = json.loads((D / 'regions/legend.json').read_text())['layers']; im = rd('ID')[..., :3][s.on][:, ::-1].astype(int); s.legend = leg; s.lab = np.array([s.mats.index(l['material']) for l in leg])[np.stack([np.abs(im - l['rgb']).max(1) for l in leg], 1).argmin(1)]; s.top = s
    def of(s, m): return s.lab == s.mats.index(m) if m in s.mats else np.zeros(len(s.v), bool)
    def sub(s, k):
        o = object.__new__(Texels); o.__dict__.update({a: (b[k] if isinstance(b, np.ndarray) and len(b) == len(s.v) and a != 'on' else b) for a, b in s.__dict__.items()}); o.top, o.pick = s, k; return o
    def below(s, m, reach=.6, wide=.05): return paint.Piece.below(s if s.top is s else type('Q', (), {'of': lambda _, q: s.top.of(q), 'v': s.v, 'top': s.top})(), m, reach, wide) if s.top is s else under(s, m, reach, wide)


def under(s, m, reach, wide):
    """Piece.below for a part of the texels: the points come from the whole piece."""
    a = s.top.of(m); out = np.zeros(len(s.v))
    if a.sum() < 20: return out
    q = s.top.v[a]; q = q[np.random.default_rng(2).choice(len(q), min(len(q), 60000), False)]; k = np.array([1, 1, wide / reach]); T = cKDTree(q * k)
    for drop in (.0, .35, .8): d, i = T.query((s.v + [0, 0, reach * drop * .5]) * k, distance_upper_bound=wide * 2.2, workers=3); ok = np.isfinite(d); dz = np.zeros(len(d)); dz[ok] = q[i[ok], 2] - s.v[ok, 2]; out = np.maximum(out, np.exp(-(np.where(ok, d, 9) / wide) ** 2) * (dz > -.02) * np.clip(1 - dz / reach, 0, 1))
    return out


class Steps(list):
    """Stands in for paint.mix: does the same sum and writes down every colour with its mask."""
    def __call__(s, a, b, t):
        t = np.clip(np.asarray(t, float), 0, 1)
        if a.ndim == 1: s.append((a, None))
        assert b.ndim == 1, 'a substance lays flat colours only'
        s.append((b, t)); return a + (b - a) * t[..., None]


def photograph(name, k):
    """One map of a photograph; `fine`: its brightness without its broad patches, in steps of its own spread."""
    im = cv2.imread(str(swatches(f"{name}_{'tile' if k == 'fine' else k}.png")), cv2.IMREAD_UNCHANGED).astype(np.float32)
    if k == 'fine':
        im = im[..., :3] @ np.float32([.114, .587, .299])
        im -= ndi.gaussian_filter(im, im.shape[0] / 26, mode='wrap')
        im /= im.std() + 1e-6
    return im if im.ndim == 3 else im[..., None]


def along(P, m, name, cm):
    """The photograph `name` of the substance m, for 12 million texels and more: colour, relief, roughness and fine grain, laid from three sides, along the way of every point where it has a grain."""
    key = name, cm, len(P.v), float(P.v[0].sum())
    if key in _laid:
        return _laid[key]
    way = m in GRAINED
    ims = {k: photograph(name, k) for k in ('tile', 'height', 'rough', 'fine')}
    out = {k: np.empty((len(P.v), im.shape[2]), np.float32) for k, im in ims.items()}

    def part(i):
        s = slice(i, i + FEW)
        v, m = P.v[s], P.n[s]
        g = P.way[s] if way else np.tile([0., 0, 1], (len(v), 1))
        a = np.cross(g, np.where(np.abs(g[:, 2:]) < .8, [[0, 0, 1.]], [[1., 0, 0]]))
        a /= np.linalg.norm(a, axis=1, keepdims=True)
        b = np.cross(g, a)
        na, nb, ng = [np.abs((m * x).sum(1)) ** 5 for x in (a, b, g)]
        w = np.stack([nb, na, ng * (.6 if way else 1)], 1)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        A, B, G = [(v * x).sum(1) for x in (a, b, g)]
        if way:                                                                 # slowly drawn out and in along the grain, so that the photograph does not come back every 75 cm; a jump from region to region stands as a crack across the board
            G = G + .10 * np.sin(v @ (1.9, 1.3, 1.5) + 1) + .05 * np.sin(v @ (-2.9, 3.6, 3.3) + 2)
        q = [((np.stack([y, x], 1) / (cm / 100)) % 1).T for x, y in ((A, G), (B, G), (A, B))]
        for k, im in ims.items():
            n = im.shape[0]
            out[k][s] = sum(w[:, j, None] * np.stack([ndi.map_coordinates(im[..., c], q[j] * n, order=1, mode='grid-wrap') for c in range(im.shape[2])], 1) for j in range(3))
    list(POOL.map(part, range(0, len(P.v), FEW)))
    _laid.clear()
    _laid[key] = out
    return out


def masks(name, log2=12):
    global S
    if name in REFINED: import prop_refine; return prop_refine.masks(name, 'paint', log2)
    S = 2 ** log2; _laid.clear()
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; O = D / 'paint'; M = O / 'masks'; shutil.rmtree(M, ignore_errors=True); M.mkdir(parents=True); P = Texels(name); how = props.how(name); groups = []; full = np.zeros(int(P.on.sum()))
    def save(tag, x, deep=False):
        im = np.zeros((S, S), np.float32); im[P.on] = x; r, c = save.near; im = im[r, c]; f = M / f'{tag}.png'; cv2.imwrite(str(f), (np.clip(im, 0, 1) * (65535 if deep else 255) + .5).astype(np.uint16 if deep else np.uint8)); return f.name
    d, i = ndi.distance_transform_edt(~P.on, return_indices=True); i = np.where(d <= 10, i, np.indices((S, S))); save.near = (i[0], i[1])
    for l in P.legend:
        m = l['material']; k = P.of(m)
        if k.sum() < 20: continue
        cm, tone, later, relief = SKIN[m]; cm *= how.get('tile', 1); photo = how.get('swatch', {}).get(m, PHOTO.get(m, m)); Q = P.sub(k); Q.photo = lambda Q=Q, a=(m, photo, cm): along(Q, *a); rec = Steps(); keep, paint.mix = paint.mix, rec
        try: _, r, me, heat = paint.MATERIAL[m](Q, **how.get(m, {}))
        finally: paint.mix = keep
        put = lambda x: (full.__setitem__(slice(None), 0), full.__setitem__(k, x), full)[2]; G = {'name': m, 'swatch': photo, 'rgb': l['rgb'], 'tile_cm': cm, 'relief': relief, 'layers': []}
        a = Q.photo(); im = np.zeros((S, S, 3), np.float32); im[P.on] = np.stack([put(a['tile'][:, c]).copy() for c in range(3)], 1)
        cv2.imwrite(str(M / f'{m}_tile.png'), im[save.near].astype(np.uint8)); G['laid'] = {'tile': f'{m}_tile.png', 'height': save(f'{m}_height', put(a['height'][:, 0] / 65535), True), 'rough': save(f'{m}_rough', put(a['rough'][:, 0] / 65535))}
        for j, (c, t) in enumerate(rec):
            if t is not None and t.max() < .02: continue
            G['layers'].append({'label': f'{m} {j:02d}', 'color': [int(round(x * 255)) for x in c], 'op': FAINT.get(tuple(int(round(x * 255)) for x in c), tone if j < 2 else later), **({} if t is None else {'mask': save(f'{m}_{j:02d}', put(np.broadcast_to(t, (int(k.sum()),))))})})
        G['rough'] = save(f'{m}_roughness', put(np.broadcast_to(r, (int(k.sum()),)))); me = np.broadcast_to(me, (int(k.sum()),))
        if me.max() > .02: G['metal'] = save(f'{m}_metal', put(me))
        if np.max(heat) > .02 and m in GLOW and name not in EMPTY: G['glow'] = {'mask': save(f'{m}_glow', put(np.asarray(heat) * GLOW[m][1])), 'color': GLOW[m][0]}
        groups.append(G)
    v, z, n = P.v, P.z, P.n; T = []; add = lambda label, color, t, **o: t.max() > .03 and T.append({'label': label, 'color': list(color), 'mask': save('all_' + label.replace(' ', '_'), t), **o})          # what paint.paint lays over every substance
    add('Rust water under the iron', (78, 44, 27), P.below('iron', .7, .035) * ~P.of('iron') * ~P.of('coal') * .55 * ss(-.8, .6, noise(v, (.03, .03, .5), 131)))
    if 'gore' in how: g = how['gore']; d = np.linalg.norm((v - np.array(g[0])) * [1, 1, .45], axis=1) / g[1]; add('Old blood', (56, 22, 19), ss(1, .3, d + .30 * noise(v, .12, 132) + .34 * noise(v, (.04, .04, .7), 133)) * ~P.of('iron') * .8); add('Old blood wet', (52, 14, 12), ss(.75, .15, d + .30 * noise(v, .12, 132) + .34 * noise(v, (.04, .04, .7), 133)) * ~P.of('iron') * .55, rough=.42)
    add('Shade in the depths', (11, 6, 4), ss(.75, .25, P.ao) * .75 * .56); add('Splashed foot', (36, 31, 29), ss(.16, .0, z + .03 * noise(v, .1, 134)) * .55, rough=.9)
    if 'soot' in how: f = how['soot']; add('Soot of the fire', (26, 23, 23), ss(f[1], 0, np.abs(z - f[0]) + .10 * noise(v, .12, 135)) * .55 * ~P.of('coal'), rough=.92)
    dust = ss(.62, .96, n[:, 2] + .16 * noise(v, .10, 136)) * P.sky * ss(-.9, .8, noise(v, .35, 137)) * how.get('dust', .5) * ~np.logical_or.reduce([P.of(k) for k in ('egg', 'coal', 'wax', *paint.paint_flesh.WET)]); add('Dust', (126, 117, 111), dust, rough=.94, metal=0.)
    (O / 'stack.json').write_text(json.dumps({'name': name, 'extent_cm': float(np.ptp(np.load(D / 'packed.npz')['co'], 0).max() * 100), 'groups': groups, 'settled': T, 'sharp': log2}, indent=1)); return f'MASKS {name} {sum(len(g["layers"]) for g in groups)} + {len(T)} layers, normals agree {P.agree:.2f}, {time.time() - t0:.0f} s'


CODE = r'''
import dataclasses, json, os, time
import substance_painter.project as project, substance_painter.layerstack as ls, substance_painter.textureset as ts, substance_painter.resource as rs, substance_painter.colormanagement as cm, substance_painter.export as ex
A = json.loads(ARGS); K = A["stack"]; t0 = time.time()
def idle(s=600):
    t = time.time()
    while project.is_busy() and time.time() - t < s: time.sleep(.05)
project.create(mesh_file_path=A["mesh"], settings=project.Settings(normal_map_format=project.NormalMapFormat.OpenGL, default_texture_resolution=4096, import_cameras=False)); idle()
s = ts.all_texture_sets()[0]; stack = s.get_stack()
for usage, f in A["maps"].items(): s.set_mesh_map_resource(ts.MeshMapUsage.__members__[usage], rs.import_project_resource(f, rs.Usage.TEXTURE, "bake_" + usage, "mesh_maps").identifier())
if not {"Emissive", "EmissionColor"} & {str(c).split(".")[-1] for c in stack.all_channels()}: stack.add_channel(ts.ChannelType.Emissive, ts.ChannelFormat.sRGB8)
have = {str(c).split(".")[-1]: c for c in stack.all_channels()}; CT = dict(ts.ChannelType.__members__)
for a, b in (("Roughness", "SpecularRoughness"), ("Metallic", "BaseMetalness"), ("Emissive", "EmissionColor")):
    if b in have: CT[a] = CT[b]
srgb = lambda c: cm.Color(*[v / 255 for v in c], color_space=cm.GenericColorSpace.sRGB); grey = lambda v: cm.Color(v, v, v); _res = {}
def res(path):
    if path not in _res: _res[path] = rs.import_project_resource(path, rs.Usage.TEXTURE, path.rsplit("/", 1)[1].rsplit(".", 1)[0], "prop").identifier()
    return _res[path]
def space(src, colour):
    for c in src.list_available_color_spaces():
        if getattr(c, "name", str(c)) in (("sRGB",) if colour else ("Raw", "raw")): src.set_color_space(c); return
    raise RuntimeError("no colour space")
def mask(node, f):
    node.add_mask(ls.MaskBackground.Black); m = ls.insert_fill(ls.InsertPosition.inside_node(node, ls.NodeStack.Mask)); space(m.set_source(None, res(A["masks"] + "/" + f)), False); m.set_projection_mode(ls.ProjectionMode.UV)
BC, RO, ME, HE, EM = (CT[c] for c in ("BaseColor", "Roughness", "Metallic", "Height", "Emissive"))
def fill(parent, prev, label, channels):
    n = ls.insert_fill(ls.InsertPosition.above_node(prev) if prev is not None else ls.InsertPosition.inside_node(parent, ls.NodeStack.Substack)); n.set_name(label); n.active_channels = set(channels); return n
base = ls.insert_fill(ls.InsertPosition.from_textureset_stack(stack)); base.set_name("Seam fallback"); base.active_channels = {BC, RO, ME, EM}
for c, v in ((BC, srgb(K["groups"][0]["layers"][0]["color"])), (RO, grey(.8)), (ME, grey(0.0)), (EM, srgb((0, 0, 0)))): base.set_source(c, v)
top = base; made = 0; enc = lambda v: 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
for G in K["groups"]:
    g = ls.insert_group(ls.InsertPosition.above_node(top)); g.set_name(G["name"]); top = g; g.add_mask(ls.MaskBackground.Black); cs = ls.insert_color_selection_effect(ls.InsertPosition.inside_node(g, ls.NodeStack.Mask)); cs.set_parameters(dataclasses.replace(cs.get_parameters(), colors=[cm.Color(*[enc(v / 255) for v in G["rgb"]])], tolerance=.12, hardness=1.0, output_value=1.0))
    n = fill(g, None, "Swatch " + G["name"], (BC, RO, ME, HE)); S = A["masks"] + "/" + G["name"]
    space(n.set_source(BC, res(S + "_tile.png")), True); space(n.set_source(RO, res(S + "_rough.png")), False); space(n.set_source(HE, res(S + "_height.png")), False); n.set_source(ME, grey(0.0))
    n.set_projection_mode(ls.ProjectionMode.UV)
    n.set_blending_mode(ls.BlendingMode.LinearDodge, HE); n.set_opacity(G["relief"], HE); prev = n
    n = fill(g, prev, "Roughness by place", (RO,)); space(n.set_source(RO, res(A["masks"] + "/" + G["rough"])), False); n.set_projection_mode(ls.ProjectionMode.UV); n.set_opacity(.62, RO); prev = n
    if "metal" in G: n = fill(g, prev, "Bare metal", (ME,)); n.set_source(ME, grey(1.0)); mask(n, G["metal"]); prev = n
    for L in G["layers"]:
        n = fill(g, prev, L["label"], (BC,)); prev = n; n.set_source(BC, srgb(L["color"])); n.set_opacity(L["op"], BC); made += 1
        if "mask" in L: mask(n, L["mask"])
    if "glow" in G: n = fill(g, prev, "Glow", (EM,)); prev = n; n.set_source(EM, srgb(G["glow"]["color"])); mask(n, G["glow"]["mask"])
g = ls.insert_group(ls.InsertPosition.above_node(top)); g.set_name("Settled on everything"); prev = None
for L in K["settled"]:
    ch = [BC] + [c for c, k in ((RO, "rough"), (ME, "metal")) if k in L]; n = fill(g, prev, L["label"], ch); prev = n; n.set_source(BC, srgb(L["color"])); made += 1
    for c, k in ((RO, "rough"), (ME, "metal")):
        if k in L: n.set_source(c, grey(L[k]))
    mask(n, L["mask"])
idle(); t1 = time.time(); os.makedirs(A["out"], exist_ok=True); project.save_as(A["uzp"], project.ProjectSaveMode.Full); idle(); t2 = time.time()
def ch(dst, typ, name, src="L"): return {"destChannel": dst, "srcChannel": src, "srcMapType": typ, "srcMapName": name}
em = "emissive" if "Emissive" in have else "emissioncolor"; ro, me = ("specularRoughness", "baseMetalness") if "SpecularRoughness" in have else ("roughness", "metallic")
maps = [{"fileName": A["name"] + "_BaseColor", "channels": [ch(c, "documentMap", "baseColor", c) for c in "RGB"]}, {"fileName": A["name"] + "_Normal", "channels": [ch(c, "virtualMap", "Normal_OpenGL", c) for c in "RGB"]}, {"fileName": A["name"] + "_ORM", "channels": [ch("R", "meshMap", "ambient_occlusion"), ch("G", "documentMap", ro), ch("B", "documentMap", me)]}]
if any("glow" in G for G in K["groups"]): maps.append({"fileName": A["name"] + "_Emissive", "channels": [ch(c, "documentMap", em, c) for c in "RGB"]})
r = ex.export_project_textures({"exportShaderParams": False, "exportPath": A["out"], "defaultExportPreset": "m", "exportPresets": [{"name": "m", "maps": maps}], "exportList": [{"rootPath": s.name()}], "exportParameters": [{"parameters": {"fileFormat": "png", "bitDepth": "8", "sizeLog2": A["log2"], "paddingAlgorithm": "infinite", "dithering": False}}]})
print("RESULT" + json.dumps({"layers": made, "export": str(r.status), "message": r.message, "seconds": [round(t1 - t0, 1), round(t2 - t1, 1), round(time.time() - t2, 1)]}))
'''


def low_fbx(D, name):
    """The mesh the project of UzPainter opens; the bake clears its work folder behind it."""
    W = D / 'work'; W.mkdir(exist_ok=True)
    if not (W / 'low.fbx').exists() or (W / 'low.fbx').stat().st_mtime < (D / 'packed.npz').stat().st_mtime: p = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(HERE / 'prop_fbx.py'), '--', str(D), name, 'low'], capture_output=True, text=True, creationflags=FLAGS); assert p.returncode == 0, p.stdout[-600:]
    return W / 'low.fbx'


def uz(name, log2=12):
    if name in REFINED: import prop_refine; return prop_refine.uz(name, 'paint', log2)
    t0 = time.time(); D = HOME / f'Props/{name}/Project'; O = D / 'paint'; W = D / 'work'; mesh = low_fbx(D, name)
    stack = json.loads((O / 'stack.json').read_text()); a = {'name': name, 'stack': stack, 'mesh': u(mesh), 'masks': u(O / 'masks'), 'uzp': u(O / f'{name}.uzp'), 'out': u(O / 'out'), 'log2': log2, 'maps': {k: u(D / f'maps/{name}_{f}.png') for k, f in {'Normal': 'Normal', 'AO': 'AO', 'WorldSpaceNormal': 'WorldNormal', 'Curvature': 'Curvature', 'ID': 'ID'}.items()}}
    (W / 'paint.py').write_text('ARGS = ' + repr(json.dumps(a)) + '\n' + CODE, encoding='utf-8'); p = subprocess.run([str(UZ), 'run', str(W / 'paint.py'), '--evaluator-profile', 'uzp-production-1'], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=FLAGS); (O / 'uz.log').write_text(p.stdout + p.stderr, encoding='utf-8'); i = p.stdout.find('RESULT{'); assert p.returncode == 0 and i >= 0, (p.stdout + p.stderr)[-1400:]
    line = json.JSONDecoder().raw_decode(p.stdout[i + 6:].replace('\\"', '"'))[0]; assert 'Success' in line['export'], line; return f'PAINT {name} {line["layers"]} layers {line["seconds"]} s, all {time.time() - t0:.0f} s'


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; opt = lambda k, x: int(a.pop(a.index(k) + 1)) if k in a else x; j, log2 = opt('-j', 1), opt('--log2', 12); do = [f for f in ('--masks', '--uz') if f in a] or ['--masks', '--uz']; a = [x for x in a if not x.startswith('-')]
    if '--masks' in do:
        with ProcessPoolExecutor(j) as ex:
            for r in ex.map(masks, a, [log2] * len(a)): print(r, flush=True)
    def safe(n):
        try: return uz(n, log2)
        except Exception as e: return f'FAILED {n} {str(e)[-1200:]}'
    if '--uz' in do:
        with ThreadPoolExecutor(min(j, 3)) as ex:
            for r in ex.map(safe, a): print(r, flush=True)
