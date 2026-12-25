"""Pose algebra of the winged biped rig (winged_biped_skeleton.py): numpy only, used by the rig stage and the clips.

Everything works on a whole clip at once: a rotation is (3, 3) or (samples, 3, 3). A pose is given as `whole`, {bone: its
world rotation relative to rest}, and `turn`, {bone: rotation carried by the parent}; a bone in neither follows its
parent. `world` answers with G (samples, bones, 3, 3) and H (samples, bones, 3), the heads. `wing` writes the arm, hand
and struts of one side from a few readable controls, `leg` solves a leg to a foot, `webs` places the pleat bones of the
skin from the struts, `keys` gives what an animation key holds and `turns` what the ROM scripts apply."""
import numpy as np

# the folded wing, angles in the wing plane (0 = straight out, 90 = toward the head): upper arm back along the flank,
# forearm forward against it, hand and struts back again. Struts fan by a few degrees so they lie beside each other.
FOLDED = {'upperarm': -62.0, 'forearm': 96.0, 'hand': -88.0, 'strut': (-80.0, -96.0)}
PLEAT = 0.40            # depth of a pleat as a share of what a stiff skin of the same width would throw up
BITE = 1.15             # turn of the jaw, in rest gapes, that brings the tooth rows together (the upper beak hooks down)
LEG = ('thigh', 'shin', 'hock')
LIMITS = ((-75, 75), (-120, 40), (-60, 105))   # degrees from rest: hip, knee, hock; each folds one way only
REACH = 0.985           # a leg never straightens past this share of its length


def rot(axis, degrees):
    """Right-handed turns about one axis, degrees a number or (samples,)."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = np.radians(np.asarray(degrees, float))[..., None, None]
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def X(degrees):
    """A turn in the side plane: positive lifts the head, steps a leg forward."""
    return rot((-1, 0, 0), degrees)


def Y(degrees):
    """A roll about the long axis: positive leans the creature to its left."""
    return rot((0, 1, 0), degrees)


def Z(degrees):
    """A turn about the vertical: positive looks to the creature's left."""
    return rot((0, 0, 1), degrees)


def polar(M):
    u, _, v = np.linalg.svd(M)
    s = np.ones(M.shape[:-1])
    s[..., 2] = np.linalg.det(u @ v)
    return (u * s[..., None, :]) @ v


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def mul(R, v):
    return np.einsum('...ij,...j->...i', R, v)


def exp_map(w):
    a = np.linalg.norm(w, axis=-1)[..., None, None]
    K = np.zeros(w.shape[:-1] + (3, 3))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 2] = -w[..., 2], w[..., 1], -w[..., 0]
    K[..., 1, 0], K[..., 2, 0], K[..., 2, 1] = w[..., 2], -w[..., 1], w[..., 0]
    return np.eye(3) + np.sinc(a / np.pi) * K + 0.5 * np.sinc(a / (2 * np.pi)) ** 2 * K @ K


def log_map(R):
    v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
    s = np.linalg.norm(v, axis=-1)
    a = np.arctan2(s, 0.5 * (np.trace(R, axis1=-2, axis2=-1) - 1))
    return v * (a / np.maximum(s, 1e-9))[..., None]


def slerp(A, B, w):
    """From A (w = 0) to B (w = 1)."""
    A, B = np.broadcast_arrays(A, B)
    return A @ exp_map(log_map(np.swapaxes(A, -1, -2) @ B) * np.asarray(w, float)[..., None])


def between(a, b):
    """The shortest rotation from direction a to direction b (never opposite ones)."""
    a, b = np.broadcast_arrays(unit(a), unit(b))
    c = np.cross(a, b)
    s = np.linalg.norm(c, axis=-1)
    return exp_map(unit(c) * np.arctan2(s, (a * b).sum(-1))[..., None])


class Rig:
    def __init__(self, skeleton):
        self.order = [b['name'] for b in skeleton['bones']]
        self.at = {n: i for i, n in enumerate(self.order)}
        self.parent = [self.at[b['parent']] if b['parent'] else -1 for b in skeleton['bones']]
        self.heads = np.array([b['head'] for b in skeleton['bones']], float)
        self.tails = np.array([b['tail'] for b in skeleton['bones']], float)
        self.head = dict(zip(self.order, self.heads))
        self.tail = dict(zip(self.order, self.tails))
        notes = skeleton['measurement']
        self.web, self.struts, self.gape = notes['webs'], notes['struts'], notes['gape_deg']
        self.plane = {q: self._plane(q) for q in 'lr'}

    def names(self, start, q=''):
        return [n for n in self.order if n.startswith(start) and n.endswith('_' + q if q else '')]

    def _plane(self, q):
        """(out, up, normal) of the open wing: out along the span, up toward the head, normal out of the back."""
        P = [self.head[b + q] for b in ('upperarm_', 'forearm_', 'hand_')]
        P = np.array(P + [self.tail[self.names(f'strut{k}_', q)[-1]] for k in range(1, self.struts + 1)])
        n = np.linalg.svd(P - P.mean(0))[2][2]
        n = n if n[1] > 0 else -n                                    # the back of the trunk looks to +Y
        out = np.array([1.0 if q == 'l' else -1.0, 0, 0])
        out = unit(out - n * (out @ n))
        up = np.cross(n, out)
        return out, up if up[2] > 0 else -up, n

    def angle(self, bone, q):
        out, up, _ = self.plane[q]
        d = self.tail[bone] - self.head[bone]
        return float(np.degrees(np.arctan2(d @ up, d @ out)))

    def world(self, whole=None, turn=None, move=None, samples=1):
        """G, H of the pose; move[bone] shifts the head of a bone in the world, metres."""
        whole, turn, move = whole or {}, turn or {}, move or {}
        G = np.zeros((samples, len(self.order), 3, 3))
        H = np.zeros((samples, len(self.order), 3))
        for i, (n, p) in enumerate(zip(self.order, self.parent)):
            up = np.eye(3) if p < 0 else G[:, p]
            G[:, i] = whole[n] if n in whole else up @ turn[n] if n in turn else up
            H[:, i] = self.heads[i] if p < 0 else H[:, p] + G[:, p] @ (self.heads[i] - self.heads[p])
            if n in move:
                H[:, i] += move[n]
        return G, H

    def wing(self, q, base=np.eye(3), fold=0.0, flap=0.0, sweep=0.0, twist=0.0, lag=0.0, spread=0.0, hug=0.0, wrist=None):
        """World rotations of one wing on a body turned by base (the chest). Degrees; fold 0-1 (open to folded).
        flap lifts the wing toward the back, sweep moves it toward the tail in its plane, twist raises the leading edge,
        lag bends hand and struts behind the flap, spread fans the struts, hug turns the folded wing round the flank;
        wrist (0-1) folds the hand by itself."""
        fold, flap, sweep, twist, lag, spread, hug = (np.asarray(a, float) for a in (fold, flap, sweep, twist, lag, spread, hug))
        wrist = fold if wrist is None else np.asarray(wrist, float)
        out, up, n = self.plane[q]
        plane = np.cross(out, up)                                     # positive angles go from out to up
        side = 1.0 if plane @ n > 0 else -1.0
        lift = np.cross(out, n)                                       # turning out toward n lifts the wing
        first = base @ rot(lift, flap + hug * fold) @ rot(plane, -sweep) @ rot(out, twist * side)
        arm = lambda b, target, f: rot(plane, (target - self.angle(b + '_' + q, q)) * f)
        pose = {'clavicle_' + q: base @ rot(lift, 0.35 * flap) @ rot(plane, -0.12 * sweep - 10 * fold),
                'upperarm_' + q: first @ arm('upperarm', FOLDED['upperarm'], fold),
                'forearm_' + q: first @ arm('forearm', FOLDED['forearm'], fold),
                'hand_' + q: first @ rot(lift, -0.35 * lag) @ arm('hand', FOLDED['hand'], wrist)}
        lo, hi = FOLDED['strut']
        for k in range(1, self.struts + 1):
            names = self.names(f'strut{k}_', q)
            f = (k - 1) / max(self.struts - 1, 1)
            for j, b in enumerate(names):
                share = 0.5 + 0.5 * (j + 1) / len(names)
                pose[b] = first @ rot(lift, -lag * share) @ rot(plane, (lo + (hi - lo) * f - self.angle(b, q)) * wrist + spread * (0.5 - f))
        return pose

    def leg(self, q, base, hip, ankle, foot, loop=False):
        """The rotations and the reach of bent_leg."""
        return self.bent_leg(q, base, hip, ankle, foot, loop)[:2]

    def bent_leg(self, q, base, hip, ankle, foot, loop=False, ends=(None, None)):
        """World rotations of thigh, shin and hock that bring the ankle to its place: the smallest joint turns from rest,
        in the plane the hip swings to. base: the pelvis, hip: where the thigh starts, foot: the foot's world rotation;
        loop: the last sample repeats the first; ends: the hock turns, radians, of the poses the clip starts from and ends
        in (None: as the pose alone would stand). Also the metres the ankle is out of reach and the hock turns (samples,)."""
        J = np.array([self.head[b + '_' + q] for b in (*LEG, 'foot')])
        v = np.diff(J, axis=0)
        d = np.einsum('...ji,...j->...i', base, ankle - hip)
        rx = v[:, 0].sum()
        full = np.linalg.norm(v[:, 1:], axis=1).sum() * REACH
        far = np.sqrt(np.maximum((d ** 2).sum(-1) - rx ** 2, 1e-4))
        miss = np.maximum(far - full, 0)
        d = d * (np.minimum(far, full) / far)[:, None]
        z = -np.sqrt(np.maximum(d[:, 0] ** 2 + d[:, 2] ** 2 - rx ** 2, 1e-6))
        swing = np.degrees(np.unwrap(np.arctan2(d[:, 0], d[:, 2]) - np.arctan2(rx, z)))
        swing = (swing + 180) % 360 - 180
        goal = np.stack([d[:, 1], z], -1)
        F = np.swapaxes(np.broadcast_to(base, (len(d), 3, 3)), -1, -2) @ foot
        last = np.arctan2(F[:, 1, 2], F[:, 1, 1])
        # every hock turn has one exact answer of thigh and shin (two circles); the cheapest joint turns win
        l1, l2 = (np.linalg.norm(v[i, 1:]) for i in (0, 1))
        r1, r2 = (np.arctan2(v[i, 2], v[i, 1]) for i in (0, 1))
        bend = np.sign(v[0, 1] * v[1, 2] - v[0, 2] * v[1, 1])
        wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi

        def answer(h):                                                # h (samples, tries): turns of the hock, radians
            to = goal[:, None] - np.stack([v[2, 1] * np.cos(h) + v[2, 2] * np.sin(h), -v[2, 1] * np.sin(h) + v[2, 2] * np.cos(h)], -1)
            size = np.linalg.norm(to, axis=-1)
            reach = np.clip(size, abs(l1 - l2) + 1e-6, l1 + l2 - 1e-9)
            first = np.arctan2(to[..., 1], to[..., 0]) - bend * np.arccos(np.clip((l1 ** 2 + reach ** 2 - l2 ** 2) / (2 * l1 * reach), -1, 1))
            second = np.arctan2(to[..., 1] - l1 * np.sin(first), to[..., 0] - l1 * np.cos(first))
            a, b = wrap(r1 - first), wrap(r2 - second)
            cost = 0.5 * a ** 2 + (b - a) ** 2 + (h - b) ** 2 + 0.05 * (last[:, None] - h) ** 2 + (30 * (size - reach)) ** 2
            for turn, (low, high) in zip((a, b - a, h - b), np.radians(LIMITS)):
                cost = cost + 40 * (np.maximum(low - turn, 0) ** 2 + np.maximum(turn - high, 0) ** 2)
            return a, b, cost
        # the way through the whole clip: cheap joint turns at every sample and no sudden change of the hock between two
        tries = np.radians(np.linspace(-110, 110, 177))
        cost = answer(np.broadcast_to(tries, (len(d), len(tries))))[2]
        rows = np.tile(np.arange(len(d) - 1), 3) if loop else np.arange(len(d))
        step = 3.0 * (tries[:, None] - tries) ** 2
        total, came = cost[rows[0]], []
        for r in rows[1:]:
            way = total[:, None] + step
            k = way.argmin(0)
            came.append(k)
            total = way[k, np.arange(len(tries))] + cost[r]
        path = [int(total.argmin())]
        for k in reversed(came):
            path.append(int(k[path[-1]]))
        h = tries[np.array(path[::-1])]
        if len(h) > 2:
            near = np.exp(-0.5 * (np.arange(-4, 5) / 1.2) ** 2)
            h = np.convolve(np.pad(h, 4, 'edge'), near / near.sum(), 'valid')
        if loop:
            n = len(d) - 1
            h = np.append(h[n:2 * n], h[n])
        elif len(h) > 2:
            k = np.arange(len(h))
            first, end = (tries[cost[i].argmin()] if e is None else e for i, e in zip((0, -1), ends))
            h = h + (first - h[0]) * np.clip(1 - k / 6, 0, 1) + (end - h[-1]) * np.clip(1 - k[::-1] / 6, 0, 1)
        a, b, _ = answer(h[:, None])
        t = np.stack([a[:, 0], b[:, 0], h], 1)
        side = base @ Y(swing)
        return {b + '_' + q: side @ X(np.degrees(t[:, i])) for i, b in enumerate(LEG)}, miss, h

    def webs(self, G, H, billow=None, pleat=PLEAT):
        """Places the pleat bones in G, H: head on the harmonic middle of the gap, pushed out along the skin's normal by the
        depth of the pleat (the narrower the gap, the deeper) plus billow {side: metres at the widest row}."""
        def carry(bind):
            ids = [self.at[b] for b in bind['weights']]
            w = np.array(list(bind['weights'].values()))
            w = w / w.sum()
            at = np.array(bind['at'])
            return sum(k * (mul(G[:, i], at - self.heads[i]) + H[:, i]) for k, i in zip(w, ids)), sum(k * G[:, i] for k, i in zip(w, ids))
        for b, w in self.web.items():
            q, i = b[-1], self.at[b]
            n = self.plane[q][2]
            (p0, R0), (p1, R1) = (carry(e) for e in w['ends'])
            a, c = (carry(e)[0] for e in w['edges'])
            a0, c0 = (np.array(e['at']) for e in w['edges'])
            rest, now = np.linalg.norm(c0 - a0), np.linalg.norm(c - a, axis=-1)
            depth = pleat * 0.5 * np.sqrt(np.maximum(rest ** 2 - now ** 2, 0.0)) * min(1.0, 0.35 + w['row'])
            if billow is not None:
                depth = depth + np.asarray(billow[q]) * w['row']
            start = np.array(w['ends'][0]['at'])
            F = []
            for y, m in ((np.array(w['ends'][1]['at']) - start, n), (p1 - p0, mul(polar(R0 + R1), n))):
                y = unit(y)
                m = unit(m - y * (m * y).sum(-1, keepdims=True))
                F.append(np.stack([np.cross(y, m), y, m], -1))
            G[:, i] = F[1] @ F[0].T
            H[:, i] = p0 + F[1][..., 2] * depth[:, None] + mul(G[:, i], self.heads[i] - start)
        return G, H

    def keys(self, G, H):
        """(turn (samples, bones, 3, 3), shift (samples, bones, 3)): every bone in its rest frame carried by the parent."""
        D, S = G.copy(), H - self.heads
        for i, p in enumerate(self.parent):
            if p >= 0:
                back = np.swapaxes(G[:, p], -1, -2)
                D[:, i] = back @ G[:, i]
                S[:, i] = mul(back, H[:, i] - H[:, p]) - (self.heads[i] - self.heads[p])
        return D, np.where(np.abs(S) < 1e-7, 0, S)

    def turns(self, G, H):
        """The first sample as the ROM scripts' turns: {bone: [axis xyz, degrees]} and {bone + 'x': ['MOVE', [x, y, z]]},
        each a world-axis turn about the bone's head after its parents, then a shift."""
        out = {}
        for i, (n, p) in enumerate(zip(self.order, self.parent)):
            C = np.eye(3) if p < 0 else G[0, p]
            w = np.degrees(log_map(G[0, i] @ C.T))
            size = np.linalg.norm(w)
            if size > 1e-3:
                out[n] = [[round(float(c), 6) for c in w / size], round(float(size), 4)]
            at = self.heads[i] if p < 0 else H[0, p] + C @ (self.heads[i] - self.heads[p])
            if np.linalg.norm(H[0, i] - at) > 1e-5:
                out[n + 'x'] = ['MOVE', [round(float(c), 6) for c in H[0, i] - at]]
        return out


def skin(V, G, H, heads, rows, cols, vals):
    """Linear blend skinning of one sample, as every engine does it. G, H, heads: only the deform bones, in weight order."""
    P = (np.einsum('nij,nj->ni', G[cols], V[rows] - heads[cols]) + H[cols]) * vals[:, None]
    return np.stack([np.bincount(rows, P[:, i], len(V)) for i in range(3)], 1)


def rom(rig):
    """{pose: (G, H)} of the ROM set: rest, wings_up, wings_down, wings_folded, step, crouch, bite."""
    both = lambda **k: {**rig.wing('l', **k), **rig.wing('r', **k)}
    out = {'rest': rig.world()}
    out['wings_up'] = rig.webs(*rig.world(both(flap=48, fold=0.10, lag=-8)))
    out['wings_down'] = rig.webs(*rig.world(both(flap=-42, twist=-8, lag=-10)))
    out['wings_folded'] = rig.webs(*rig.world(both(fold=1.0, hug=30)))
    out['step'] = rig.webs(*rig.world({'thigh_l': X(24), 'shin_l': X(-14), 'hock_l': X(22), 'foot_l': X(4), 'thigh_r': X(-14), 'shin_r': X(-22), 'hock_r': X(-6)}))
    low = {}
    for q in 'lr':
        low.update({'thigh_' + q: X(16), 'shin_' + q: X(-20), 'hock_' + q: X(16), 'foot_' + q: np.eye(3)})
    G, H = rig.world(low)
    drop = np.mean([H[0, rig.at['foot_' + q], 2] - rig.head['foot_' + q][2] for q in 'lr'])
    out['crouch'] = rig.webs(*rig.world(low, move={'pelvis': np.array([0, 0, -drop])}))              # the feet stay on the ground
    neck = {f'neck_{k:02d}': X(-3.0 * k) for k in range(1, 6)}
    out['bite'] = rig.webs(*rig.world({**neck, 'head': X(4), 'jaw': X(4 + BITE * rig.gape)}))        # the open beak closes
    return out
