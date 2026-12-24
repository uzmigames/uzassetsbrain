"""UV of a prop by UzPainter:   PYTHONPATH=Tools/uv-relax-lib python prop_uv.py Name ... [-j N]      (called by prop_low.py)
low.npz -> uv/UV.json (what is never seen gets fewer texels; seams go to the side turned to the axis of the piece, to the ground or to the wall) -> Pipeline/creature/uz_uv.py -> packed.npz (adds uv), layout.png."""
import ctypes, json, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from prop_home import HOME, ROOT, table
WALL = table('WALL', ())


def rules(name, z):
    v, f, p = z['co'], z['tri'], z['part']; n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); a = np.linalg.norm(n, axis=1) / 2; c = v[f].mean(1); H = np.ptp(v[:, 2]); mid = (v.min(0) + v.max(0)) / 2; R = []
    for i, q in enumerate(z['names']):
        k = p == i; w = a[k] / a[k].sum(); m = (n[k] / 2).sum(0) / a[k].sum(); o = (c[k] * w[:, None]).sum(0); under = m[2] < -.75 and c[k][:, 2].max() < .06 * H + .02; back = name in WALL and m[1] > .75 and c[k][:, 1].min() > -.05
        out = o - mid; out[2] = 0; out /= np.linalg.norm(out) + 1e-9; d = np.array([0, -1, .4]) if name in WALL else .8 * out + .7 * m + [0, 0, .5]; d /= np.linalg.norm(d) + 1e-9; R.append({'part': str(q), 'density': .3 if under or back else 1., 'seen_from': [round(float(x), 3) for x in d]})
    return R


def weld(z):
    """Points under 0.02 mm apart along the mesh become one, all of a knot together; the faces that lose their area or fall on each other go.
    Where that would lay two sheets on one edge, the points are moved apart instead: each a tenth of the way to the middle of its other neighbours, 1 mm at the most."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    v, f = z['co'], z['tri']; third = lambda t: (np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0, return_counts=True)[1] > 2).sum()
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e = e[np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) < 2e-5]
    if not len(e): return z, 0
    l = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2), directed=False)[1]; first = np.full(l.max() + 1, len(v)); np.minimum.at(first, l, np.arange(len(v))); t = first[l][f]
    live = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0]); _, same, times = np.unique(np.sort(t, 1), axis=0, return_inverse=True, return_counts=True); live &= times[same.ravel()] == 1
    if third(t[live]) > third(f):
        v = v.copy(); knot = np.unique(e); to = {}
        for k in knot: ring = np.setdiff1d(f[(f == k).any(1)], knot); d = .1 * (v[ring].mean(0) - v[k]) if len(ring) else np.zeros(3); to[k] = v[k] + d * min(1, 1e-3 / (np.linalg.norm(d) + 1e-12))
        for k in knot: v[k] = to[k]
        return {**z, 'co': v}, len(knot)
    use, inv = np.unique(t[live], return_inverse=True); return {**z, 'co': v[use], 'tri': inv.reshape(-1, 3), 'part': z['part'][live]}, int((~live).sum())


def mend(z, bad):
    """Slivers that fold in the UV: the shortest edge of each is closed, onto the end that may not move; returns the arrays and how many were closed."""
    v, f, p = z['co'].copy(), z['tri'].copy(), z['part'].copy(); live = np.ones(len(f), bool); nrm = lambda t: np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); done = 0
    for i in sorted(bad):
        if not live[i]: continue
        e = sorted(((f[i][j], f[i][(j + 1) % 3]) for j in range(3)), key=lambda q: np.linalg.norm(v[q[0]] - v[q[1]]))
        for a, b in [(x, y) for q in e for x, y in (q, q[::-1])]:
            A, B = [np.flatnonzero(live & (f == k).any(1)) for k in (a, b)]; both = np.intersect1d(A, B); ring = np.intersect1d(np.setdiff1d(f[A], [a, b]), np.setdiff1d(f[B], [a, b])); keep = np.setdiff1d(A, both)
            if len(both) != 2 or len(ring) != 2: continue
            short = np.linalg.norm(v[a] - v[b]); along = short < 5e-4 and p[both[0]] != p[both[1]] and np.isin(p[A], p[B]).all()          # under half a millimetre, along the border of two parts
            if len(np.unique(p[A])) > 1 and not along: continue           # any other corner on a border stays where it is
            n0 = nrm(f[keep]); t = np.where(f[keep] == a, b, f[keep]); n1 = nrm(t); l0, l1 = np.linalg.norm(n0, axis=1), np.linalg.norm(n1, axis=1)
            if (l1 < 1e-12).any() or ((n0 * n1).sum(1) < .3 * l0 * l1)[l0 > 1e-9].any(): continue
            f[keep] = t; live[both] = False; done += 1; break
    f, p = f[live], p[live]; use, inv = np.unique(f, return_inverse=True); return {'co': v[use], 'tri': inv.reshape(-1, 3), 'part': p, 'names': z['names'], 'mat': z['mat']}, done


def halves(z, i):
    """Part i in two across its long axis, each connected piece a part of its own; crumbs stay with their neighbour's half."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    f, p = z['tri'], z['part'].copy(); k = np.flatnonzero(p == i); T = f[k]; c = z['co'][T].mean(1); x = c - c.mean(0); h = (x @ np.linalg.eigh(x.T @ x)[1][:, 2] > 0).astype(int); names = [str(n) for n in z['names']]; mat = list(z['mat']) if len(z['mat']) == len(names) else None
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); own = np.tile(np.arange(len(T)), 3); o = np.lexsort(e.T[::-1]); e, own = e[o], own[o]; q = np.flatnonzero((e[1:] == e[:-1]).all(1)); A, B = own[q], own[q + 1]
    for _ in range(4):
        w = h[A] == h[B]; l = connected_components(coo_matrix((np.ones(w.sum()), (A[w], B[w])), (len(T),) * 2), directed=False)[1]; n = np.bincount(l); small = n[l] < min(max(12, .02 * len(T)), .2 * len(T))
        if not small.any(): break
        h[small] ^= 1
    base = str(z['names'][i]).split('h')[0]; free = (f'{base}h{j}' for j in range(1, 999) if f'{base}h{j}' not in names)
    for g in np.unique(l)[1:]: p[k[l == g]] = len(names); names.append(next(free)); mat is not None and mat.append(z['mat'][i])
    return {**z, 'part': p, 'names': np.array(names), 'mat': np.array(mat) if mat is not None else z['mat']}, len(np.unique(l))


def one(name):
    """Unwraps; what folds is cured part by part, from the least change to the largest: its slivers closed, its seams cut in another way, the part made into two."""
    t = time.time(); D = HOME / f'Props/{name}/Project'; z = dict(np.load(D / 'low.npz')); U = D / 'uv'; U.mkdir(exist_ok=True); (D / 'packed.npz').unlink(missing_ok=True); note = ''; tried = {}; cuts = {}
    for _ in range(24):
        R = rules(name, z); [q.update(cuts=cuts[q['part']]) for q in R if q['part'] in cuts]
        (U / 'uv-report.json').unlink(missing_ok=True); (U / 'UV.json').write_text(json.dumps({'stretch': 1.35, 'limits': {'stretch_p90': 1.6, 'over_2': .08, 'used': .3}, 'rules': R}, indent=0))
        r = subprocess.run([sys.executable, str(ROOT / 'Pipeline/creature/uz_uv.py'), str(D / 'low.npz'), str(U), str(D / 'packed.npz'), str(U / 'UV.json')], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW); log = r.stdout + r.stderr; (U / 'uv.log').write_text(log, encoding='utf-8')
        if r.returncode == 0 and (D / 'packed.npz').exists(): break
        if 'repeats a vertex' in log:                                            # points so close that they are one in the file: made one before anything else
            z, n = weld(z); note += f' {n} points made one'; np.savez(D / 'low.npz', **z)
            if n: continue
            break
        names = [str(n) for n in z['names']]; q = z['co'][z['tri']]; big = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); q = big / np.maximum(((q - np.roll(q, 1, 1)) ** 2).sum(2).max(1), 1e-18); q[big < 1e-3 * np.median(big)] = 0          # slivers and specks
        k = re.search(r'"overlap_samples": \[(.*?)\],\s*"overlapping_pairs"', log, re.S); tris = {int(i) for i in re.findall(r'\d+', k[1])} if k else set(); bad = {names[z['part'][i]] for i in tris}; stuck = re.search(r"part '([^']+)': the start of the unwrap turns a triangle over", log); flat = '"name": "zero_area", "needs": "=", "pass": false' in ' '.join(log.split())
        if stuck: bad = {stuck[1]}
        if not bad and not flat: break                                          # another check failed: nothing to cure here
        thin = {int(i) for i in np.flatnonzero(q < .02)} | tris | ({int(i) for i in np.flatnonzero((z['part'] == names.index(stuck[1])) & (q < .03))} if stuck else set()); n = 0; new = [b for b in sorted(bad) if not tried.get(b)]
        if (new or flat) and len(tris) <= 12: z, n = mend(z, thin)
        for b in bad: tried[b] = tried.get(b, 0) + 1
        if not n and flat: z, n = weld(z)
        if n: note += f' {n} slivers closed'
        else:
            for b in sorted(bad):
                if not stuck and b not in cuts: cuts[b] = 0; note += f' {b} cut again'
                elif not stuck and cuts[b] == 0: cuts[b] = 12; note += f' {b} cut more'
                else: cuts.pop(b, None); z, m = halves(z, names.index(b)); note += f' {b} in {m}'
            if not bad: break
        np.savez(D / 'low.npz', **z)
    if not (D / 'packed.npz').exists(): return f'FAILED {name} {time.time() - t:.0f} s {note} {log[:200]}'
    q = json.loads((U / 'uv-report.json').read_text(encoding='utf-8')); shutil.copy2(U / 'uv-layout.png', D / 'layout.png'); c = {k['name']: round(k['value'], 3) for k in q['checks']}; return f"UV {name} {time.time() - t:.0f} s{note} {c}"


if __name__ == '__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000); a = sys.argv[1:]; j = int(a.pop(a.index('-j') + 1)) if '-j' in a else 3; a = [x for x in a if x != '-j']
    with ThreadPoolExecutor(j) as ex: R = [(print(r, flush=True), r)[1] for r in ex.map(one, a)]
    sys.exit(any(r.startswith('FAILED') for r in R))
