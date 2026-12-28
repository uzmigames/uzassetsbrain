"""python uz_compose.py UZ_DIR NAME PACKED.npz LEGEND.json OUT_DIR SET [BAKE.json]: one map of every kind from the passes of uz_bake.py. A texel takes the first pass whose ray met the high (its ID is a legend colour); a later pass, with its longer ray, only when it gives the material of the low face.
Then 24 px of padding by nearest texel. Writes the maps and compose.json (hit fraction, texels a pass gave, texels without any hit and the parts they lie on).
BAKE.json, optional keys: kin {material: [materials of the high that one part of it may show]}; own_first (true): where the first pass shows another material than the face has and a later one shows its own, the later one is taken; loose: the material of sheets that hang free over other pieces (Docs/Lessons/bake-loose-plate-in-front-is-a-miss.md)."""
import json, sys, cv2, numpy as np
from pathlib import Path
from scipy import ndimage as nd
d, name, packed, legend, out, tset, *cfg = sys.argv[1:]; cfg = json.loads(Path(cfg[0]).read_text(encoding='utf-8')) if cfg else {}; d, out = Path(d), Path(out); out.mkdir(parents=True, exist_ok=True); rd = lambda p: cv2.imread(str(p), cv2.IMREAD_UNCHANGED); n = len(list(d.glob('*-ID'))); KINDS = [q.name[2:] for q in sorted(d.glob('0-*'))]; AS = {'WorldSpaceNormal': 'WorldNormal'}
P = [{k: rd(d / f'{i}-{k}/{name}_{k}.png') for k in KINDS} for i in range(n)]; S = P[0]['ID'].shape[0]; pal = np.array([l['rgb'][::-1] for l in json.loads(Path(legend).read_text(encoding='utf-8'))['layers']])
z = np.load(packed); names = [str(x) for x in z['names']]; part = np.full((S, S), -1, np.int16)
for q, p in zip(z['uv'].reshape(-1, 3, 2) * S, z['part']): t = np.stack([q[:, 0], S - q[:, 1]], 1); cv2.fillConvexPoly(part, np.round((t - .5) * 16).astype(np.int32), int(p), shift=4)
hit = [np.stack([np.abs(p['ID'][..., :3].astype(int) - c).max(2) <= 2 for c in pal], 2).any(2) for p in P]; mats = [l['material'] for l in json.loads(Path(legend).read_text(encoding='utf-8'))['layers']]; home = z['mat'].astype(int); KIN = cfg.get('kin', {}); assert set(KIN) | {m for v in KIN.values() for m in v} <= set(mats), ('kin names a material the legend does not have', KIN, mats)
allowed = np.array([[m in KIN.get(mats[h], (mats[h],)) for m in mats] for h in home]); which = lambda im: np.stack([np.abs(im[..., :3].astype(int) - c).max(2) for c in pal], 2).argmin(2); fits = lambda im: allowed[np.clip(part, 0, None), which(im)]; hit = [m if i == 0 else m & ((part < 0) | fits(P[i]['ID'])) for i, m in enumerate(hit)];       # a longer ray may reach the piece next door: it counts only when it gives the material of its own face
if cfg.get('own_first') and n > 1:       # a short ray that started under a bent plate met the core beneath it: a later pass that shows the material of the face is the better one
    hit[0] = hit[0] & ~((part >= 0) & ~fits(P[0]['ID']) & np.any(hit[1:], 0))
loose = cfg.get('loose'); front = None
if loose:       # a patch of the loose material on a part of another one, thicker than the slip of a border (4 px), is a sheet hanging in front and counts as a miss
    roof = np.array([l['rgb'][::-1] for l in json.loads(Path(legend).read_text(encoding='utf-8'))['layers'] if l['material'] == loose]); assert len(roof) == 1, ('loose names a material the legend does not have', loose); own = pal[home[np.clip(part, 0, None)]]
    front = hit[0] & (part >= 0) & (np.abs(P[0]['ID'][..., :3].astype(int) - roof[0]).max(2) <= 2) & (np.abs(own - roof[0]).max(2) > 2); seed = cv2.erode(front.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0; front = nd.binary_propagation(seed, mask=front, structure=np.ones((3, 3))); hit[0] = hit[0] & ~front
src = np.full((S, S), -1, np.int8)
for i in reversed(range(n)): src[hit[i]] = i
core = cv2.erode((part >= 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0; res = {k: P[0][k].copy() for k in P[0]}
for i in range(1, n):
    for k in res: res[k][src == i] = P[i][k][src == i]
none = (src < 0); res['AO'][none & (part >= 0)] = 0; rows, cols = nd.distance_transform_edt(none, return_distances=False, return_indices=True); near = nd.distance_transform_edt(none) <= 24; g = none & near
for k in res: res[k][g] = res[k][rows[g], cols[g]]
res['Normal'][none & ~near] = np.array([65535, 32768, 32768], res['Normal'].dtype)
for k, im in res.items(): cv2.imwrite(str(out / f'{name}_{tset}_{AS.get(k, k)}.png'), im)
wrong = ~fits(res['ID']) & core & ~none; late = (src > 0) & core; N = lambda m: np.bincount(part[m], minlength=len(names)); tot, nh, nl, nw, nlw = N(core), N(core & ~none), N(late), N(wrong), N(wrong & late)       # does the ray give the material the low face belongs to
c = np.bincount(part[none & core], minlength=len(names)); rep = {'by_part': {names[i]: {'texels': int(tot[i]), 'hit': round(float(nh[i] / max(tot[i], 1)), 4), 'from_a_later_pass': int(nl[i]), 'later_pass_of_another_material': int(nlw[i]), 'of_another_material': round(float(nw[i] / max(nh[i], 1)), 4)} for i in range(len(names))}, 'later_pass_texels_of_the_material_of_their_face': round(float(1 - nlw.sum() / max(nl.sum(), 1)), 4), 'texels_of_the_material_of_their_face': round(float(1 - nw.sum() / max(nh.sum(), 1)), 4), 'texels': int(core.sum()), **({} if front is None else {'loose_sheet_in_front_of_another_piece_texels': int(front.sum())}), 'hit_fraction_first_pass': float(hit[0][core].mean()), 'hit_fraction': float((~none)[core].mean()), 'texels_by_pass': [int(((src == i) & core).sum()) for i in range(n)], 'without_hit_by_part': {names[i]: int(c[i]) for i in np.argsort(-c)[:10] if c[i]}, 'legend_colours_in_the_id': int(sum((np.abs(res['ID'][..., :3].astype(int) - q).max(2)[core] <= 2).any() for q in pal)), 'legend_colours': len(pal)}
(out / 'compose.json').write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=0))
