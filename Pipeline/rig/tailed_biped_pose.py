"""Pose algebra of the tailed biped rig (tailed_biped_skeleton.py): numpy only, used by the rig stage, the engine ROM export
and the clips. Rotations, the leg solver, the keys and the ROM turns are those of winged_biped_pose.py (same legs: thigh,
shin, hock, foot); what is new here is a body without wings and the jaw with its muscles.

A jaw muscle is a bow of two bones: masseter_01 starts on the skull, masseter_02 on the jaw, and both end in the belly of
the muscle. Their lengths are fixed, so the bow bulges when the jaw closes and flattens when it opens, with turns alone:
no scale and no translation key. `bow` places them after the jaw has moved.

Signs: X lifts the head, steps a leg forward and closes the jaw; Y leans to the creature's left; Z looks to its left."""
import numpy as np

try:
    from . import winged_biped_pose as wp
except ImportError:
    import winged_biped_pose as wp

X, Y, Z, unit, mul, slerp, between = wp.X, wp.Y, wp.Z, wp.unit, wp.mul, wp.slerp, wp.between
LEG = wp.LEG
ROM = ('rest', 'step', 'crouch', 'gape', 'bite', 'head_turn', 'tail_swing')
GAPE = 14.0             # degrees the jaw opens past its open rest in the ROM; the clips stay inside it


class Rig(wp.Rig):
    def __init__(self, skeleton):
        self.order = [b['name'] for b in skeleton['bones']]
        self.at = {n: i for i, n in enumerate(self.order)}
        self.parent = [self.at[b['parent']] if b['parent'] else -1 for b in skeleton['bones']]
        self.heads = np.array([b['head'] for b in skeleton['bones']], float)
        self.tails = np.array([b['tail'] for b in skeleton['bones']], float)
        self.head = dict(zip(self.order, self.heads))
        self.tail = dict(zip(self.order, self.tails))
        self.notes = skeleton['measurement']
        self.shut = float(self.notes['shut_deg'])                    # the jaw closes this far before a tooth touches
        self.tails_ = sorted(n for n in self.order if n.startswith('tail_'))
        self.ball = {q: self.tail['foot_' + q] for q in 'lr'}
        self.toes = {q: sorted(self.names('toe', q)) for q in 'lr'}

    def front(self, toe):
        """A toe that points forward; the rear one goes with the foot."""
        return self.tail[toe][1] < self.head[toe][1]

    def bow(self, G, H):
        """Turns the muscle bones in G (samples, bones, 3, 3) to the belly the skull and the jaw leave them."""
        for q in 'lr':
            i, j = self.at['masseter_01_' + q], self.at['masseter_02_' + q]
            O, I, B = self.heads[i], self.heads[j], self.tails[i]
            a, b = np.linalg.norm(B - O), np.linalg.norm(B - I)
            o, e = H[:, i], H[:, j]
            u = e - o
            far = np.linalg.norm(u, axis=1)
            u = u / far[:, None]
            c = np.clip(far, abs(a - b) + 1e-4, (a + b) * 0.9995)
            along = (a * a - b * b + c * c) / (2 * c)
            high = np.sqrt(np.maximum(a * a - along ** 2, 0.0))
            rest = unit(I - O)
            out0 = unit(B - O - rest * ((B - O) @ rest))
            out = mul(wp.polar(G[:, self.parent[i]] + G[:, self.parent[j]]), out0)
            out = unit(out - u * (out * u).sum(1, keepdims=True))
            belly = o + u * along[:, None] + out * high[:, None]
            for k, start, rest_way in ((i, o, B - O), (j, e, B - I)):
                F = []
                for y, m in ((rest_way[None], out0[None]), (belly - start, out)):
                    y = unit(y)
                    m = unit(m - y * (m * y).sum(-1, keepdims=True))
                    F.append(np.stack([np.cross(y, m), y, m], -1))
                G[:, k] = F[1] @ np.swapaxes(F[0], -1, -2)
        return G, H

    def pose(self, whole=None, turn=None, move=None, samples=1):
        """world() with the muscles in their place."""
        return self.bow(*self.world(whole, turn, move, samples))

    def plant(self, q, P, pelvis, ball, foot, loop=False, splay=0.0, ends=(None, None), hock=None):
        """{bone: world rotation} of a leg whose ball stands `ball` metres from its rest place with the foot turned by
        foot (samples, 3, 3), on a pelvis turned by P at `pelvis`; and the metres it is out of reach. splay: degrees the
        knee goes outward about the line hip - ankle, away from the cheek. ends: the hock turns to start from and end in;
        hock: a dict that takes the hock turns of the samples under q."""
        P, foot = (np.broadcast_to(R, (len(pelvis), 3, 3)) for R in (P, foot))
        hip = pelvis + mul(P, self.head['thigh_' + q] - self.head['pelvis'])
        ankle = self.ball[q] + ball + mul(foot, self.head['foot_' + q] - self.ball[q])
        out, miss, turns = self.bent_leg(q, P, hip, ankle, foot, loop, ends)
        if hock is not None:
            hock[q] = turns
        if np.any(splay):
            outward = wp.exp_map(unit(ankle - hip) * np.radians((-1 if q == 'l' else 1) * np.asarray(splay, float))[..., None])
            out = {b: outward @ R for b, R in out.items()}
        out['foot_' + q] = foot
        return out, miss


def rom(rig, asleep=False):
    """{pose: (G, H)} of the ROM set, in the order of ROM. asleep: with the lair pose of the clips after it, belly on the
    ground and the legs folded out, which pulls the skin between throat and thigh further than the set does."""
    eye = np.eye(3)

    def body(move=(0, 0, 0), P=eye, spine=eye, neck=eye, head=eye, jaw=0.0, feet=None, tail=(0.0, 0.0), splay=0.0):
        """Trunk turns shared by spine and chest, the neck and head on top, both feet planted, the tail bent evenly."""
        whole = {'pelvis': P, 'spine': P @ spine, 'chest': P @ spine @ spine}
        whole['neck'] = whole['chest'] @ neck
        whole['head'] = whole['neck'] @ head
        whole['jaw'] = whole['head'] @ X(jaw)
        at = rig.head['pelvis'] + np.asarray(move, float)
        for q in 'lr':
            offset, heel = (feet or {}).get(q, ((0, 0, 0), 0.0))
            whole.update(rig.plant(q, P, at[None], np.asarray(offset, float), X(heel), splay=splay)[0])
            for t in rig.toes[q]:                                    # the heel rises over toes that stay on the ground
                whole[t] = eye if rig.front(t) else X(heel)
        run = P
        for k, b in enumerate(rig.tails_):
            run = run @ Z(-tail[1]) @ X(-tail[0])
            whole[b] = run
        return rig.pose(whole, move={'pelvis': np.asarray(move, float)})
    h = rig.notes['height_m']
    lair = {'lair': body((0.01 * h, 0.17 * h, -0.45 * h), X(6), Z(2), X(4) @ Z(5), X(4) @ Z(5), 0.7 * rig.shut,
                         {'l': ((0.22 * h, 0, 0), 0.0), 'r': ((-0.22 * h, 0, 0), 0.0)}, (-1.0, 7.0), 70.0)} if asleep else {}
    return {'rest': rig.pose(),
            'step': body((0.012 * h, 0.03 * h, -0.035 * h), Z(-5) @ Y(2) @ X(3), Z(4), Z(3), Z(2), 0.45 * rig.shut,
                         {'l': ((0, -0.16 * h, 0), 0.0), 'r': ((0, 0.20 * h, 0), -38.0)}, (0.6, 2.2), 20.0),
            'crouch': body((0, 0.07 * h, -0.11 * h), X(9), X(-1), X(2), X(1), 0.5 * rig.shut, None, (1.2, 0), 16.0),
            'gape': body((0, 0.03 * h, 0), X(9), X(2), X(2), X(1), -GAPE, None, (-1.0, 0)),
            'bite': body((0, -0.06 * h, -0.04 * h), X(-2), X(-1), X(-2), X(-3), rig.shut, None, (1.5, 0), 14.0),
            'head_turn': body((0, 0.02 * h, 0), X(6) @ Z(4), Z(4), Z(7), Z(9) @ Y(8), 0.6 * rig.shut, None, (0.3, 2.5), 18.0),
            'tail_swing': body((-0.02 * h, 0, -0.02 * h), Z(6), Z(-4), Z(-5), Z(-4), 0.6 * rig.shut, None, (2.0, 9.0), 14.0), **lair}
