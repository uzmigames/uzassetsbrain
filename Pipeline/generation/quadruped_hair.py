"""Hair-curve source of a quadruped, authored on its approved bone high (numpy only; Blender side:
hair_curves_blender.py). The bone high is in the importer's frame: metres, ground at z = 0, head toward -Y, the
creature's left side toward +X.

Landmarks are read from the dorsal profile of the mid-sagittal slab: the poll (highest point of the front quarter), the
withers (highest point between 35 and 55 % of the length), the tail dock (rearmost slab point above 65 % of the height),
the four fetlocks (hoof clusters) with the rearmost bone point and the back-half bone surface points at each fetlock,
and the half-width of the bone under the
crest along the neck. Strands are polylines: the mane goes out over the neck bone and falls to one side, the forelock
hangs forward over the forehead, the tail hair wraps the root and arches out behind as a tapering bundle, and a small
tuft hangs from the back half of each fetlock to the coronet. Seeded, so the same high gives the same curves."""
import numpy as np

SLAB = 0.03
POINTS = 12


def dorsal_profile(v, bins=80):
    """(y, z) of the highest mid-sagittal point per bin along the length, bins without points dropped."""
    s = v[np.abs(v[:, 0]) < SLAB]
    edges = np.linspace(v[:, 1].min(), v[:, 1].max(), bins + 1)
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = s[(s[:, 1] >= a) & (s[:, 1] < b)]
        if len(m):
            top = m[m[:, 2].argmax()]
            out.append((top[1], top[2]))
    return np.array(out)


def landmarks(v):
    v = np.asarray(v, dtype=float)
    lo, hi = v.min(0), v.max(0)
    length, height = hi[1] - lo[1], hi[2] - lo[2]
    prof = dorsal_profile(v)

    def peak(f0, f1):
        m = prof[(prof[:, 0] >= lo[1] + f0 * length) & (prof[:, 0] <= lo[1] + f1 * length)]
        if not len(m):
            raise ValueError(f'no dorsal profile between {f0:.2f} and {f1:.2f} of the length')
        return m[m[:, 1].argmax()]

    poll, withers = peak(0.0, 0.25), peak(0.35, 0.55)
    croup = peak(0.65, 0.85)
    s = v[(np.abs(v[:, 0]) < SLAB) & (v[:, 1] > croup[0]) & (v[:, 2] > croup[1] - 0.12)]
    dock = s[s[:, 1].argmax()]                  # where the tail leaves the croup line and starts to fall
    chain = v[(np.abs(v[:, 0]) < SLAB) & (v[:, 1] > dock[1] - 0.05) & (v[:, 2] > dock[2] - 0.4) & (v[:, 2] < dock[2] + 0.06)]
    chain = chain[np.argsort(-chain[:, 2])][:: max(1, len(chain) // 40)]
    hooves = v[v[:, 2] < lo[2] + 0.03 * height]
    mx, my = (hooves[:, 0].min() + hooves[:, 0].max()) / 2, (hooves[:, 1].min() + hooves[:, 1].max()) / 2
    fetlocks = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            g = hooves[(np.sign(hooves[:, 0] - mx) == sx) & (np.sign(hooves[:, 1] - my) == sy)]
            if not len(g):
                raise ValueError('a hoof cluster is empty: four hooves on the ground are required')
            fetlocks.append([g[:, 0].mean(), g[:, 1].max(), lo[2] + 0.12 * height])
    backs, surfaces = [], []
    for f in fetlocks:                                   # the back of the fetlock joint: rearmost bone point at its height
        col = v[(np.abs(v[:, 2] - f[2]) < 0.015 * height) & (np.hypot(v[:, 0] - f[0], v[:, 1] - f[1] + 0.04) < 0.1)]
        backs.append(col[col[:, 1].argmax()].tolist() if len(col) else list(f))
        centre = col.mean(0) if len(col) else np.array(f)
        back = col[col[:, 1] > centre[1] - 0.012] if len(col) else col   # the back and the sides of the joint
        surfaces.append({'centre': centre.tolist(), 'points': back[:: max(1, len(back) // 80)].tolist()})
    # half-width of the bone in the top 10 cm under the crest along the neck: the mane must clear it (atlas wings,
    # cervical processes); capped at 1.3 x the neck's median, so the scapula tops beside the withers (0.2-0.29 m on the
    # first quadruped) never send the mane out over the shoulder
    width = []
    for y in np.linspace(poll[0], withers[0], 24):
        top = np.interp(y, prof[:, 0], prof[:, 1])
        m = v[(np.abs(v[:, 1] - y) < 0.03) & (v[:, 2] > top - 0.10) & (v[:, 2] <= top + 0.01)]
        width.append([float(y), float(np.abs(m[:, 0]).max()) if len(m) else 0.03])
    cap = 1.3 * float(np.median([w for _, w in width]))
    width = [(y, min(w, cap)) for y, w in width]
    return {'poll': [0.0, float(poll[0]), float(poll[1])], 'withers': [0.0, float(withers[0]), float(withers[1])],
            'dock': dock.tolist(), 'tail_chain': chain.tolist(), 'fetlocks': np.array(fetlocks).tolist(),
            'fetlock_backs': backs, 'fetlock_surfaces': surfaces, 'neck_width': width, 'height_m': float(height), 'profile': prof.tolist()}


def _strand(root, first, length, sag, rng):
    """A polyline from root: it leaves along `first` (unit) and bends down under gravity over `length` metres."""
    t = np.linspace(0, 1, POINTS)[:, None]
    down = np.array([0.0, 0.0, -1.0])
    path = root + length * (first * (t * (1 - sag * t)) + down * (sag * t ** 2))
    return path + rng.normal(0, 0.004, path.shape) * t


def _mane_strand(root, side, clear, length, spread, rng):
    """A mane strand: from the crest it arches out over the bone (`clear` metres from the midline) while it starts to
    fall, then hangs down the neck's side fluffing outward by `spread`; a gentle wave along it."""
    t = np.linspace(0, 1, POINTS)
    over = np.sin(0.5 * np.pi * np.minimum(1.0, t / 0.35))          # one smooth arch over the bone, no ledge
    x = side * (abs(root[0]) + (clear - abs(root[0])) * over + spread * t)
    z = root[2] + 0.012 * np.sin(np.pi * np.minimum(1.0, t / 0.3)) - length * t ** 1.6
    y = root[1] + rng.normal(0, 0.012) * t + 0.006 * np.sin(t * rng.uniform(8, 14) + rng.uniform(0, 6))
    line = np.column_stack([x, y, z])
    return line + rng.normal(0, 0.003, line.shape) * t[:, None]


def strands(lm, side=1.0, seed=7, density=1.0):
    """Polylines (each a (POINTS, 3) array) per group: mane, forelock, tail, feathering. side +1 drops the mane toward +X.
    Counts at density 1: mane 1200, forelock 60, tail 680, feathering 70 per leg (cards use about a third)."""
    rng = np.random.default_rng(seed)
    h = lm['height_m']
    poll, withers, dock = (np.array(lm[k]) for k in ('poll', 'withers', 'dock'))
    prof = np.array(lm['profile'])
    neck = np.array(lm.get('neck_width') or [(poll[1], 0.03), (withers[1], 0.03)])
    neck = neck[np.argsort(neck[:, 0])]
    out = {'mane': [], 'forelock': [], 'tail': [], 'feathering': []}
    for _ in range(int(1200 * density)):                # from the crest, over the bone, down the neck's side
        y = rng.uniform(poll[1] + 0.08, withers[1] - 0.15)    # behind the ears to before the withers spines rise
        z = np.interp(y, prof[:, 0], prof[:, 1])
        clear = np.interp(y, neck[:, 0], neck[:, 1]) + rng.uniform(0.03, 0.05)
        u = (y - poll[1] - 0.08) / max(withers[1] - 0.15 - poll[1] - 0.08, 1e-6)
        taper = 0.4 + 0.6 * np.sin(np.pi * np.clip(u, 0, 1)) ** 0.5      # shorter at the poll and the withers: no cut end
        out['mane'].append(_mane_strand(np.array([side * rng.uniform(0.0, 0.02), y, z + 0.01]), side, clear,
                                        taper * rng.uniform(0.04, 0.18) * h, taper * rng.uniform(0.02, 0.09), rng))
    for _ in range(int(60 * density)):                  # in front of the poll, between the ears, over the forehead
        root = poll + np.array([rng.normal(0, 0.012), -rng.uniform(0.07, 0.1), 0.008])   # on the poll, no tab above it
        first = np.array([rng.normal(0, 0.1), -0.85, -0.5])
        out['forelock'].append(_strand(root, first / np.linalg.norm(first), rng.uniform(0.09, 0.14) * h,
                                       rng.uniform(0.4, 0.6), rng))
    chain = np.array(lm.get('tail_chain') or [lm['dock']])
    chain = chain[np.argsort(-chain[:, 2])]
    t = np.linspace(0, 1, POINTS)
    for _ in range(int(680 * density)):                 # a bundle wrapping the tail root and covering the chain
        k = rng.integers(max(1, len(chain) // 3))       # roots on the upper third of the chain: the dock is covered
        angle = rng.uniform(-1.0, 1.0) * np.pi            # all around the root
        radial = np.array([np.sin(angle), np.cos(angle), 0.0])
        rr = rng.uniform(0.06, 0.10)                       # outside the tail vertebrae's processes, so the front hairs survive
        root = chain[k] + radial * rr
        end_z = (0.04 + 0.26 * rng.random() ** 1.6) * h  # broken lengths: most near the fetlocks, many shorter
        zs = root[2] + (end_z - root[2]) * t
        axis = np.stack([np.interp(-zs, -chain[:, 2], chain[:, 0]), np.interp(-zs, -chain[:, 2], chain[:, 1])], 1)
        below = np.clip((chain[:, 2].min() - zs) / 0.3, 0, 1)
        profile = (0.8 + 0.8 * np.sin(0.5 * np.pi * np.minimum(1.0, t / 0.5))) * (1 - 0.6 * t ** 2)    # full, then tapering
        r = rr * profile * (1 + rng.uniform(-0.35, 0.35))                    # irregular outer contour
        back = 0.02 * below                                                       # hangs around the chain and covers it
        line = np.column_stack([axis[:, 0] + radial[0] * r, axis[:, 1] + radial[1] * r + back, zs])
        for _ in range(3):                               # smooth the path: no hard bend where the chain ends
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
        wander = np.cumsum(rng.normal(0, 0.009, (POINTS, 3)), 0) * np.array([1, 1, 0])   # strands break up below
        out['tail'].append(line + wander * t[:, None])
    top = chain[: max(2, len(chain) // 6)]               # the proximal tail beside the pelvis: short strands lying along
    for _ in range(int(160 * density)):                  # it from the dorsal side and the flanks, so no bare chain shows
        k = rng.integers(len(top))
        angle = rng.uniform(-0.6, 0.6) * np.pi            # top, back and sides (away from the pelvis in front)
        radial = np.array([np.sin(angle), np.cos(angle), 0.35])
        radial /= np.linalg.norm(radial)
        root = top[k] + radial * rng.uniform(0.03, 0.05)
        first = np.array([0.0, 0.55, -1.0]) + 0.3 * radial
        out['tail'].append(_strand(root, first / np.linalg.norm(first), rng.uniform(0.18, 0.32), 0.6, rng))
    for surface in lm.get('fetlock_surfaces') or []:    # a tuft on the back half of each fetlock, down to the coronet
        points, centre = np.array(surface['points']), np.array(surface['centre'])
        if not len(points):
            continue
        for _ in range(int(70 * density)):
            point = points[rng.integers(len(points))]      # rooted on a measured bone surface point
            radial = point - centre
            radial[2] = 0.0
            radial = radial / max(np.linalg.norm(radial), 1e-6)
            root = point + radial * 0.008
            first = 0.35 * radial + np.array([0.0, 0.0, -1.0])
            length = min(rng.uniform(0.05, 0.08) * h, root[2] - 0.035)        # over the pastern to the hoof
            out['feathering'].append(_strand(root, first / np.linalg.norm(first), length, 0.25, rng))
    return out


CARD_WIDTH = {'mane': (0.022, 0.016), 'forelock': (0.018, 0.008), 'tail': (0.045, 0.015), 'feathering': (0.035, 0.015)}


def tip_uv(cu):
    """UVs of a card cut short (both edges, root first): V stretched back to root 1 .. tip 0, U unchanged, so the
    atlas's tapered strand ends show instead of a blunt cut through the middle of the atlas."""
    cu = np.array(cu, dtype=float)
    v0, v1 = cu[:, 1].max(), cu[:, 1].min()
    if v0 - v1 > 1e-9:
        cu[:, 1] = (cu[:, 1] - v1) / (v0 - v1)
    return cu


def _across(group, line, rng):
    """The direction a card spreads its width: the mane mostly along the neck, a third of its cards turned across it for
    volume seen from behind; the forelock and the feathering sideways; the tail mostly around its bundle (a shell), the
    rest at a random horizontal angle (the cards cross and give the tail volume)."""
    if group == 'mane':
        if rng.random() < 0.35:
            a = rng.uniform(0.35, 0.65) * np.pi
            return np.array([np.cos(a), np.sin(a), 0.0])
        return np.array([0.0, 1.0, 0.0])
    if group == 'forelock':                             # sideways, fanned: from behind no flat block between the ears
        a = rng.uniform(-0.45, 0.45)
        return np.array([np.cos(a), np.sin(a), 0.0])
    if group == 'feathering':
        return np.array([1.0, 0.0, 0.0])
    if rng.random() < 0.7:
        out = line[len(line) // 3] - line[0]
        out[2] = 0.0
        if np.linalg.norm(out) > 1e-6:
            out /= np.linalg.norm(out)
            return np.array([-out[1], out[0], 0.0])        # tangent to the bundle
    a = rng.uniform(0, np.pi)
    return np.array([np.cos(a), np.sin(a), 0.0])


def cards(lm, side=1.0, seed=11, density=0.35, columns=8):
    """Hair cards over the guide strands: per card (vertices (2*POINTS, 3), quads, uvs per vertex, group). A card is a
    ribbon along its strand, tapering from root to tip, its width across the strand and the facing direction; its UV is
    one random column of a `columns`-wide strand atlas, v = 1 at the root and 0 at the tip. The ribbon starts narrow
    at the root, widens over its first 15 % and tapers to the tip."""
    rng = np.random.default_rng(seed)
    out = []
    for group, lines in strands(lm, side=side, seed=seed, density=density).items():
        w0, w1_max = CARD_WIDTH[group]
        for line in lines:
            line = np.asarray(line)
            tangent = np.gradient(line, axis=0)
            tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
            hint = _across(group, line, rng)
            across = hint - (tangent @ hint)[:, None] * tangent          # the hint made perpendicular to the strand
            norm = np.linalg.norm(across, axis=1, keepdims=True)
            across = np.where(norm > 1e-6, across / np.maximum(norm, 1e-9), np.array([0.0, 1.0, 0.0]))
            t = np.linspace(0, 1, len(line))[:, None]
            w1 = rng.uniform(0.25, 1.0) * w1_max                    # tips of different widths
            root = 0.35 + 0.65 * np.minimum(1.0, t / 0.15) ** 0.6     # a narrow root: no square card start
            half = root * (w0 + (w1 - w0) * t ** rng.uniform(0.6, 1.4)) / 2
            verts = np.concatenate([line - across * half, line + across * half])
            n = len(line)
            quads = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
            c = rng.integers(columns)
            u0, u1 = (c + 0.08) / columns, (c + 0.92) / columns
            v = 1 - t[:, 0]
            uvs = np.concatenate([np.stack([np.full(n, u0), v], 1), np.stack([np.full(n, u1), v], 1)])
            out.append((verts, quads, uvs, group))
    return out
