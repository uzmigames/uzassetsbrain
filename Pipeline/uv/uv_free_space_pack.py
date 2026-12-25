"""Place new UV islands into the free space of a tile whose existing islands stay locked (system python).

python Pipeline/uv/uv_free_space_pack.py IN.npz OUT.json --res 4096 --cell 2 --gap 18 --border 10 [--skip-unfit]
IN.npz: old_tris (n,3,2) UV of the locked islands; new_tris (m,3,2); new_island (m,) island id per new triangle.
Raster occupancy of the locked islands (conservative: triangle pixels + dilation by gap), tile border reserved;
each new island (largest first) tries 4 cardinal rotations and goes to the lowest free position found by FFT
correlation; the placed island is added to the occupancy. Output: per island rotation (deg) and translation; with
--skip-unfit the islands with no free position are listed under "unfit" instead of failing the run.
"""
import argparse, json
import numpy as np
from scipy import ndimage as ndi
from scipy.signal import fftconvolve


def raster(tris, n, scale, off=(0.0, 0.0)):
    """conservative raster: cells touched by each triangle (bbox cells tested with an inflated edge function)"""
    M = np.zeros((n, n), bool)
    T = (tris - np.array(off)) * scale
    for t in T:
        x0, y0 = np.floor(t.min(0)).astype(int); x1, y1 = np.ceil(t.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, n), min(y1, n)
        if x1 <= x0 or y1 <= y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        P = np.stack([xs, ys], -1)
        inside = np.ones(xs.shape, bool)
        area = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
        sgn = 1.0 if area >= 0 else -1.0
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            e = (b[0] - a[0]) * (P[..., 1] - a[1]) - (b[1] - a[1]) * (P[..., 0] - a[0])
            L = np.hypot(b[0] - a[0], b[1] - a[1])
            inside &= sgn * e >= -0.75 * L          # half-diagonal inflation: any touched cell
        M[y0:y1, x0:x1] |= inside
    return M


def rot(P, deg):
    r = np.radians(deg); c, s = np.cos(r), np.sin(r)
    return P @ np.array([[c, s], [-s, c]])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out')
    ap.add_argument('--res', type=int, default=4096); ap.add_argument('--cell', type=int, default=2)
    ap.add_argument('--gap', type=float, default=18); ap.add_argument('--border', type=float, default=10)
    ap.add_argument('--skip-unfit', action='store_true', help='list islands that do not fit under "unfit" instead of failing')
    a = ap.parse_args()
    d = np.load(a.inp)
    n = a.res // a.cell; scale = n
    occ = raster(d['old_tris'], n, scale)
    g = int(np.ceil(a.gap / a.cell)) + 1
    st = ndi.generate_binary_structure(2, 2)              # square: the gap holds diagonally too (a cross gave gap / sqrt 2)
    occ_d = ndi.binary_dilation(occ, structure=st, iterations=g)
    b = int(np.ceil(a.border / a.cell)) + 1
    occ_d[:b] = occ_d[-b:] = True; occ_d[:, :b] = occ_d[:, -b:] = True
    new, nid = d['new_tris'], d['new_island']
    ids = np.unique(nid)
    areas = {i: np.abs(np.cross(new[nid == i][:, 1] - new[nid == i][:, 0], new[nid == i][:, 2] - new[nid == i][:, 0])).sum() / 2 for i in ids}
    out = {}
    for i in sorted(ids, key=lambda k: -areas[k]):
        T = new[nid == i]
        best = None
        for deg in (0, 90, 180, 270):
            R = rot(T.reshape(-1, 2), deg).reshape(-1, 3, 2)
            lo = R.reshape(-1, 2).min(0)
            Rl = R - lo                                   # island bbox at origin
            ext = np.ceil(Rl.reshape(-1, 2).max(0) * scale).astype(int) + 2
            if (ext >= n).any():
                continue
            m = raster(Rl, int(ext.max()) + 2, scale)[:ext[1] + 1, :ext[0] + 1]
            # overlap count for every placement (top-left corner at (y, x))
            k = m[::-1, ::-1].astype(np.float32)
            ov = fftconvolve(occ_d.astype(np.float32), k, mode='valid')
            free = np.argwhere(ov < 0.5)
            if not len(free):
                continue
            y, x = free[np.lexsort((free[:, 1], free[:, 0]))][0]     # lowest row, then leftmost
            cand = (y, x, deg, lo, m)
            if best is None or (y, x) < (best[0], best[1]):
                best = cand
        if best is None:
            if a.skip_unfit:
                out.setdefault('unfit', []).append(int(i))
                continue
            raise SystemExit(f'island {i} does not fit')
        y, x, deg, lo, m = best
        md = ndi.binary_dilation(np.pad(m, g), structure=st, iterations=g)
        y0, x0 = y - g, x - g
        ys, xs = max(0, -y0), max(0, -x0)
        ye, xe = min(md.shape[0], n - y0), min(md.shape[1], n - x0)
        occ_d[y0 + ys:y0 + ye, x0 + xs:x0 + xe] |= md[ys:ye, xs:xe]
        out[int(i)] = {'deg': deg, 'lo': lo.tolist(), 'offset': [x / scale, y / scale]}
        print('placed', int(i), deg, x, y)
    json.dump(out, open(a.out, 'w'), indent=1)
    print('RESULT uvpack_free', len(out) - ('unfit' in out))


if __name__ == '__main__':
    main()
