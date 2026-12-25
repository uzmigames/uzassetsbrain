"""python Pipeline/rig/hooked_serpent_measures.py posed.npz [OUT.json]: numbers of a hooked serpent per ROM pose, from the posed
vertices of hooked_serpent_looks_blender.py.
stretch: longest side of the ratio posed/rest of the edges, 1st, 50th and 99th hundredth, for the roof and for the skin (hooks, teeth, spike and
skull are rigid by construction). thickness: the body against rest, smallest over the bones (a collapse or a candy wrapper shows here).
crossings: pairs of triangles of two parts that cross in the pose and not in rest, and how deep the first lies in the second, millimetres
(no depth for the roof: a slab is a thin sheet, it has no inside to measure)."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mesh_crossings as mc  # noqa: E402


def table(path):
    z = np.load(path)
    T, kind = z['T'], z['kind'][z['part']]
    top, groups = z['top'], [str(g) for g in z['groups']]
    rest = z['pose_rest'].astype(float)
    e = lambda f: np.unique(np.sort(np.vstack([T[f][:, [0, 1]], T[f][:, [1, 2]], T[f][:, [2, 0]]]), 1), axis=0)
    edges = {'roof': e(kind == 'plate'), 'skin': e(kind == 'skin')}
    bone_of_face = np.array([groups[g] for g in top])[T[:, 0]]
    hooks = {b: T[(kind == 'hook') & (bone_of_face == b)] for b in sorted(set(bone_of_face[kind == 'hook'])) if b.startswith('hook_')}
    plate, skin = T[kind == 'plate'], T[kind == 'skin']
    teeth_low = T[(kind == 'tooth') & np.char.startswith(bone_of_face, 'mandible')]
    teeth_up = T[(kind == 'tooth') & (bone_of_face == 'head')]
    arms = {s: T[np.char.startswith(bone_of_face, 'mandible') & np.char.endswith(bone_of_face, s)] for s in 'lr'}
    flap = T[np.char.startswith(bone_of_face, 'flap')]
    skull = T[(bone_of_face == 'head')]
    t = T[kind == 'plate']                                                # the roof by its loose layers, whatever the parts are called
    e_ = np.vstack([t[:, [0, 1]], t[:, [1, 2]]])
    shell = connected_components(coo_matrix((np.ones(len(e_)), (e_[:, 0], e_[:, 1])), (len(rest),) * 2), directed=False)[1][t[:, 0]]
    sheets = {i: t[shell == i] for i in np.unique(shell)}
    body = [i for i, g in enumerate(groups) if g.startswith('body_')]
    rings = {groups[i]: np.unique(skin[top[skin[:, 0]] == i]) for i in body}
    out = {}
    for key in z.files:
        if not key.startswith('pose_'):
            continue
        P = z[key].astype(float)
        r = {}
        for k, E in edges.items():
            a, b = (np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1) for Q in (P, rest))
            long = b > 0.003
            r[f'{k}_edge_ratio_p1_p50_p99'] = [round(float(q), 3) for q in np.percentile(a[long] / b[long], (1, 50, 99))]
        thick = {}
        for g, v in rings.items():                                       # thinnest spread of a band of skin across its middle
            if len(v) > 30:
                s = [np.linalg.svd(Q[v] - Q[v].mean(0), compute_uv=False) / np.sqrt(len(v)) for Q in (P, rest)]
                thick[g] = float(np.sqrt(np.prod(s[0]) / np.prod(s[1])))
        low = min(thick, key=thick.get)
        r['body_section_against_rest'] = [low, round(thick[low], 3)]
        cross = {}

        def note(name, A, B):
            if not len(A) or not len(B):
                return
            now = mc.pairs(P, A, B)
            if len(now):
                before = {tuple(q) for q in mc.pairs(rest, A, B)}
                new = np.array([q for q in now.tolist() if tuple(q) not in before]).reshape(-1, 2)
                if len(new):
                    n, d = cross.get(name, (0, 0.0))
                    cross[name] = (n + len(new), max(d, mc.depth(P, A, B, new) * 1000))
        bones = list(hooks)
        for i, a in enumerate(bones):
            for b in bones[i + 1:]:
                note('hook / other hook', hooks[a], hooks[b])
            note('hook / roof', hooks[a], plate)
        order = list(sheets)
        for i, a in enumerate(order):
            for b in order[i + 1:]:
                note('roof layer / roof layer', sheets[a], sheets[b])
        note('roof / skin', plate, skin)
        note('mandible teeth / upper teeth', teeth_low, teeth_up)
        note('mandible / mandible', arms['l'], arms['r'])
        for s in 'lr':
            note('mandible / skull', T[(kind != 'skin') & np.char.startswith(bone_of_face, 'mandible') & np.char.endswith(bone_of_face, s)], skull)
            note('mandible / flap', arms[s], flap)
        r['new_crossings'] = {k: {'pairs': n, **({} if 'roof' in k else {'depth_mm': round(d, 1)})} for k, (n, d) in cross.items()}
        r['lowest_point_m'] = round(float(P[:, 2].min()), 3)
        r['highest_point_m'] = round(float(P[:, 2].max()), 3)
        out[key[5:]] = r
    return out


if __name__ == '__main__':
    text = json.dumps(table(sys.argv[1]), indent=1)
    Path(sys.argv[2]).write_text(text, encoding='utf8') if len(sys.argv) > 2 else print(text)
