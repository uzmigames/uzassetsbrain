"""Joint-cap plates move as one solid (numpy only; used by auto_rig_humanoid_blender.py, tested without Blender).

A rigid plate (a part region whose faces are a hard material: steel, gold, gem...) that sits over a joint gets bone-heat
weights split between the two bones of the joint, e.g. a pauldron over the shoulder: clavicle about 0.44, upper arm
about 0.55, as a gradient across the plate. Linear blend skinning then gives each vertex its own
mix of two transforms that differ by the whole joint turn, and the plate folds (engine_check a3, G2 point 2: arms_up,
upper arm turned about 140 degrees against the clavicle). An averaged weight set does not cure it: one linear mix of two
rotations that far apart is a strong shrink, not a rotation. The industry rule for a part that must look rigid is 100%
of its vertices on one bone; a cap plate is mounted on the parent side of its joint (the pauldron rides the shoulder,
the arm moves under it), so it takes the parent bone.

joint_caps(): for every region whose faces are at least `hard_fraction` rigid materials, the mean weight of its vertices
per bone; when a bone and its nearest weighted ancestor both carry at least `share` of that mean, every vertex of the
region is bound 100% to the ancestor. The vertices outside the plate within `band` x the plate's size (bounding-box
diagonal) of it, along the mesh edges, blend from the plate's bone back to their own weights (smoothstep), so the
welded rim of the cloth under the plate spreads its stretch over a band instead of one ring of faces. Other vertices are
left as they are.
"""
import heapq

import numpy as np

SHARE = 0.3              # each side of the joint carries at least this much of the plate's mean weight
HARD_FRACTION = 0.95     # faces of rigid materials in the region
BAND = 0.2               # blend band around a bound plate, fraction of its bounding-box diagonal


def weighted_parent(bone, names, parents):
    p = parents.get(bone)
    while p is not None and p not in names:
        p = parents.get(p)
    return p


def edge_distance(V, face_verts, sources, limit):
    """Shortest distance along the mesh edges from any source vertex, up to `limit` (inf beyond)."""
    adj = [[] for _ in range(len(V))]
    for vs in face_verts:
        for a, b in zip(vs, np.roll(vs, -1)):
            d = float(np.linalg.norm(V[a] - V[b]))
            adj[a].append((b, d))
            adj[b].append((a, d))
    dist = np.full(len(V), np.inf)
    dist[sources] = 0.0
    heap = [(0.0, int(v)) for v in sources]
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        for u, w in adj[v]:
            nd = d + w
            if nd < dist[u] and nd <= limit:
                dist[u] = nd
                heapq.heappush(heap, (nd, u))
    return dist


def joint_caps(W, names, parents, face_region, face_material, face_verts, rigid_ids, V=None, share=SHARE,
               hard_fraction=HARD_FRACTION, band=BAND):
    """Return (W, caps): W with every joint-cap plate bound to one bone (and its band blended when V is given), and
    one record per plate bound."""
    W0, W = W, W.copy()
    col = {n: j for j, n in enumerate(names)}
    rigid = np.isin(face_material, list(rigid_ids))
    caps = []
    for region in np.unique(face_region):
        faces = np.nonzero(face_region == region)[0]
        if rigid[faces].mean() < hard_fraction:
            continue
        verts = np.unique(np.concatenate([face_verts[f] for f in faces]))
        mean = W[verts].mean(0)
        pairs = []
        for child in names:
            parent = weighted_parent(child, col, parents)
            if parent is not None and mean[col[child]] >= share and mean[col[parent]] >= share:
                pairs.append((mean[col[parent]] + mean[col[child]], parent, child))
        if not pairs:
            continue
        _, parent, child = max(pairs)
        W[verts] = 0.0
        W[verts, col[parent]] = 1.0
        caps.append({'region': int(region), 'vertices': int(len(verts)), 'bone': parent, 'joint': [parent, child],
                     'mean_weight_before': {parent: round(float(mean[col[parent]]), 3),
                                            child: round(float(mean[col[child]]), 3)}, '_verts': verts})
    bound = np.zeros(len(W), bool)
    for cap in caps:
        bound[cap['_verts']] = True
    for cap in caps:
        verts = cap.pop('_verts')
        if V is None or band <= 0:
            continue
        width = band * float(np.linalg.norm(V[verts].max(0) - V[verts].min(0)))
        dist = edge_distance(V, face_verts, verts, width)
        ring = np.nonzero(np.isfinite(dist) & ~bound)[0]
        t = dist[ring] / width
        s = (t * t * (3 - 2 * t))[:, None]                     # 0 at the plate rim, 1 at the band edge
        row = np.zeros(W.shape[1])
        row[col[cap['bone']]] = 1.0
        W[ring] = (1 - s) * row + s * W0[ring]
        cap['band_m'] = round(width, 4)
        cap['band_vertices'] = int(len(ring))
    return W, caps
