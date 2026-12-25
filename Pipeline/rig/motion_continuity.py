"""Does a movement flow? Numbers for what the eye calls a jerk, a freeze or a slide, inside one clip and across the change
from one clip to another.

Pure numpy on joint positions, so it serves any skeleton:
  jolts(H, names)                 the frames where a joint changes its speed much more than the frames around them
  freeze(H)                       the longest run of frames in which nothing moves
  join(H, end, other, frame)      a clip that begins or ends on a frame of another: the gap in pose and in speed
  handover(A, fa, B, fb, ...)     what a joint does while the engine passes from clip A at frame fa to clip B at frame fb,
                                  by crossfade or by inertialization: how much the speed jumps, how far a paw slides
  passage(before, after, path, ...) the same with the game moving the actor: poses as functions of time, so a play rate, a
                                  blend space or a speed that changes on the way is measured as it is seen on the ground
H: (frames, joints, 3), metres, in the world (add the way the game moves the actor first). Numbers find the places to
look at; a passed number does not make a movement alive - that is judged on consecutive frames, at speed."""
from __future__ import annotations

import numpy as np

FPS = 30
FLOOR = 0.12                                                    # m/s: under this a change of speed is not seen
JOLT = 6.0                                                      # times the change of the frames around it
FREEZE = 0.012                                                  # m/s: slower than this is still


def speed(H, fps=FPS):
    return np.diff(np.asarray(H, float), axis=0) * fps


def jolts(H, names, fps=FPS, limit=JOLT, apart=4, most=8, near=6):
    """[[frame, joint, change of speed in m/s, times its surroundings]], the worst first. A landing or a blow is a jolt
    by intent: the caller knows its contact frames and compares."""
    a = np.linalg.norm(np.diff(speed(H, fps), axis=0), axis=2)
    if not len(a):
        return []
    around = np.stack([np.median(a[max(0, k - near):k + near + 1], axis=0) for k in range(len(a))])
    times = a / (around + FLOOR)
    out, seen = [], []
    for at in np.argsort(-times, axis=None):
        k, j = np.unravel_index(at, times.shape)
        if times[k, j] < limit or len(out) == most:
            break
        if all(abs(k - o) > apart for o in seen):
            seen.append(k)
            out.append([int(k + 1), names[j], round(float(a[k, j]), 2), round(float(times[k, j]), 1)])
    return out


def freeze(H, fps=FPS):
    """(frames, last frame) of the longest stretch in which no joint moves: a living creature has none."""
    still = np.linalg.norm(speed(H, fps), axis=2).max(1) < FREEZE
    run = best = at = 0
    for k, on in enumerate(still):
        run = run + 1 if on else 0
        if run > best:
            best, at = run, k + 1
    return best, at


def slip(P, planted):
    """The farthest a planted paw moves on the ground in one frame, cm. P: (frames, 3) world; planted: (frames,) bool."""
    on = np.asarray(planted)[1:] & np.asarray(planted)[:-1]
    return float((np.linalg.norm(np.diff(np.asarray(P)[:, :2], axis=0), axis=1) * 100 * on).max(initial=0.0))


def join(H, end, other, frame, loop=True, fps=FPS):
    """(gap, excess, joint) where a clip meets another one: H begins ('start') or ends ('end') on that frame of other. gap:
    metres between the two poses. excess: m/s by which a joint changes its speed there beyond the largest change it has
    inside the other clip anyway (a paw that lands on that very frame is no fault of the join); joint: which one."""
    H, other = np.asarray(H, float), np.asarray(other, float)
    if loop:
        frame %= len(other) - 1
    ahead = end == 'start' and frame + 1 < len(other) or frame == 0 and not loop
    if ahead:
        theirs = other[frame + 1] - other[frame]
    else:
        at = frame or len(other) - 1
        theirs = other[at] - other[at - 1]
    mine = H[1] - H[0] if end == 'start' else H[-1] - H[-2]
    run = np.concatenate([other, other[1:3]]) if loop else other
    usual = np.linalg.norm(np.diff(run, 2, axis=0), axis=2).max(0) if len(run) > 2 else 0.0
    over = (np.linalg.norm(mine - theirs, axis=1) - usual) * fps
    gap = np.linalg.norm(H[0 if end == 'start' else -1] - other[frame], axis=1).max()
    return float(gap), float(max(0.0, over.max())), int(over.argmax())


def fade(u):
    return u * u * (3 - 2 * u)


def quintic(x0, v0, t, T):
    """The offset x0 with speed v0 brought to rest at 0 in T seconds without a jump of speed or acceleration."""
    T = np.minimum(T, np.where(x0 * v0 < 0, -5 * x0 / np.where(v0 == 0, 1, v0), T))
    T = np.maximum(T, 1e-4)
    a0 = np.maximum(0, (-8 * v0 * T - 20 * x0) / T ** 2) * (x0 >= 0) + np.minimum(0, (-8 * v0 * T - 20 * x0) / T ** 2) * (x0 < 0)
    A = -(a0 * T ** 2 + 6 * v0 * T + 12 * x0) / (2 * T ** 5)
    B = (3 * a0 * T ** 2 + 16 * v0 * T + 30 * x0) / (2 * T ** 4)
    C = -(3 * a0 * T ** 2 + 12 * v0 * T + 20 * x0) / (2 * T ** 3)
    t = np.minimum(t, T)
    return A * t ** 5 + B * t ** 4 + C * t ** 3 + a0 / 2 * t ** 2 + v0 * t + x0


def handover(A, fa, B, fb, seconds, mode='inertial', feet=(), ground=None, fps=FPS, loop_a=True, loop_b=True):
    """Clip A plays up to frame fa, then the engine passes to clip B from frame fb within the given seconds.
    A, B: (frames + 1, joints, 3), the first frame repeated at the end of a loop. mode: 'fade' (both clips play, their
    weight changes) or 'inertial' (B plays at once, A's pose and speed are brought to it by a quintic). feet: joint
    indices of the paws; ground: their height when planted, metres (None: the lowest each one gets).
    Returns {'jump': the largest change of speed of a joint at the change, m/s, 'usual': the largest one of the clips
    themselves around it, 'slide_cm': how far a paw that is on the ground is carried over it}."""
    n = max(2, int(round(seconds * fps)))
    take = lambda H, k, loop: H[k % (len(H) - 1)] if loop else H[np.clip(k, 0, len(H) - 1)]
    before = take(A, np.arange(fa - 6, fa + 1), loop_a)
    k = np.arange(1, n + 7)
    ahead = take(B, fb + k, loop_b)
    if mode == 'fade':
        w = np.clip(k / n, 0, 1)[:, None, None]
        after = take(A, fa + k, loop_a) * (1 - w) + ahead * w
    else:
        x0 = before[-1] - take(B, np.array([fb]), loop_b)[0]
        v0 = (before[-1] - before[-2] - take(B, np.array([fb]), loop_b)[0] + take(B, np.array([fb - 1]), loop_b)[0]) * fps
        size = np.linalg.norm(x0, axis=1, keepdims=True)
        way = x0 / np.maximum(size, 1e-9)                          # along the offset; the rest of the speed is dropped, as the engine does
        off = quintic(size[None], (v0 * way).sum(1, keepdims=True)[None], (k / fps)[:, None, None], seconds) * way[None]
        after = ahead + off
    H = np.concatenate([before, after])
    change = np.linalg.norm(np.diff(speed(H, fps), axis=0), axis=2)
    own = max(np.linalg.norm(np.diff(speed(C, fps), axis=0), axis=2).max(initial=0.0) for C in (before, ahead))
    slide = 0.0
    for j in feet:
        low = (min(A[:, j, 2].min(), B[:, j, 2].min()) if ground is None else ground) + 0.006
        on = H[:, j, 2] < low
        slide = max(slide, float((np.linalg.norm(np.diff(H[:, j, :2], axis=0), axis=1) * (on[1:] & on[:-1]))[len(before) - 1:].sum() * 100))
    return {'jump': round(float(change[len(before) - 2:].max()), 3), 'usual': round(float(own), 3), 'slide_cm': round(slide, 1)}


# ---- the change as the engine makes it ---------------------------------------------------------------------------
# A track is (Q, M): the local turns of the bones (samples, bones, 4), w first, and the move of the pelvis (samples, 3),
# as chain_quadruped_clips.author gives them (<clip>__turn, <clip>__move), or of every bone (samples, bones, 3), <clip>__shift. The blends run on the local turns, as Unreal's
# do; the formulas are those of AnimNode_StateMachine, AnimNode_Inertialization and AnimNode_DeadBlending of 5.9.

class Body:
    """The skeleton that turns a track into joint positions. names: parent first; parent: index or -1; head: rest, metres."""

    def __init__(self, names, parent, head, pelvis='pelvis'):
        self.names, self.parent, self.head = list(names), list(parent), np.asarray(head, float)
        self.pelvis = self.names.index(pelvis) if pelvis in self.names else None

    def joints(self, Q, M):
        w, x, y, z = np.moveaxis(np.asarray(Q, float), -1, 0)
        D = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                      np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                      np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)
        G, H = np.empty_like(D), np.empty(D.shape[:2] + (3,))
        for b, p in enumerate(self.parent):
            G[:, b] = D[:, b] if p < 0 else G[:, p] @ D[:, b]
            if M.ndim == 3:
                H[:, b] = self.head[b] + M[:, b] if p < 0 else H[:, p] + np.einsum('fij,fj->fi', G[:, p], self.head[b] - self.head[p] + M[:, b])
                continue
            H[:, b] = self.head[b] if p < 0 else H[:, p] + G[:, p] @ (self.head[b] - self.head[p])
            if b == self.pelvis:
                H[:, b] += M
        return H


def qmul(a, b):
    aw, av, bw, bv = a[..., :1], a[..., 1:], b[..., :1], b[..., 1:]
    return np.concatenate([aw * bw - (av * bv).sum(-1, keepdims=True), aw * bv + bw * av + np.cross(av, bv)], -1)


def qlog(q):
    """The turn vector (axis times angle, radians) of the shorter way."""
    q = q * np.where(q[..., :1] < 0, -1.0, 1.0)
    n = np.linalg.norm(q[..., 1:], axis=-1, keepdims=True)
    return q[..., 1:] * np.where(n < 1e-9, 2.0, 2 * np.arctan2(n, q[..., :1]) / np.maximum(n, 1e-12))


def qexp(v):
    a = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.concatenate([np.cos(a / 2), v * np.where(a < 1e-9, 0.5, np.sin(a / 2) / np.maximum(a, 1e-12))], -1)


back = lambda q: q * np.array([1.0, -1.0, -1.0, -1.0])


def mix(tracks, weights):
    """The weighted pose of several tracks of the same length. weights: (tracks,) or (tracks, samples)."""
    Q, M = 0.0, 0.0
    for (q, m), w in zip(tracks, weights):
        w = np.broadcast_to(np.asarray(w, float), (len(q),))
        same = 1.0 if np.isscalar(Q) else np.where((Q * q).sum(-1, keepdims=True) < 0, -1.0, 1.0)
        Q, M = Q + q * same * w[:, None, None], M + m * w.reshape(-1, *[1] * (m.ndim - 1))
    return Q / np.maximum(np.linalg.norm(Q, axis=-1, keepdims=True), 1e-9), M


def sample(track, t, loop=True, fps=FPS):
    """A track at the times t (seconds), between its frames as the engine reads them."""
    Q, M = track
    last = len(Q) - 1
    k = np.asarray(t, float) * fps
    k = k % last if loop else np.clip(k, 0, last)
    i = np.minimum(k.astype(int), last - 1)
    return mix([(Q[i], M[i]), (Q[i + 1], M[i + 1])], [1 - (k - i), k - i])


def _settling(x0, v0, t, T):
    """What is left of an offset x0 >= 0 with speed v0 after t seconds of Unreal's inertialization over T seconds."""
    return np.where(t >= T - 1e-4, 0.0, quintic(x0, np.minimum(v0, 0.0), t, T))


def inertial(A, before, B, t, seconds, dt):
    """Unreal's Inertialization: A and before, the last two poses shown; B, the new movement at the times t."""
    out = []
    for now, last, new, first in ((A[0], before[0], B[0], B[0][:1]), (A[1], before[1], B[1], B[1][:1])):
        if now.shape[-1] == 4:
            d, e = qlog(qmul(now, back(first))), qlog(qmul(last, back(first)))
        else:
            d, e = now - first, last - first
        size = np.linalg.norm(d, axis=-1, keepdims=True)
        way = d / np.maximum(size, 1e-9)
        left = way * _settling(size, (size - (e * way).sum(-1, keepdims=True)) / dt, t.reshape(-1, *[1] * (d.ndim - 1)), seconds)
        out.append(qmul(qexp(left), new) if now.shape[-1] == 4 else new + left)
    return tuple(out)


def dead(A, before, B, t, seconds, dt, half=1.0, least=0.05, most=1.0, turn=np.radians(360.0), move=5.0):
    """Unreal's Dead Blending: A runs on with the speed it had, slowed bone by bone, while the weight passes to B."""
    out = []
    for now, last, new, first, limit in ((A[0], before[0], B[0], B[0][:1], turn), (A[1], before[1], B[1], B[1][:1], move)):
        turns = now.shape[-1] == 4
        v = (qlog(qmul(now, back(last))) if turns else now - last) / dt
        v *= np.minimum(1.0, limit / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9))
        gap = qlog(qmul(first, back(now))) if turns else first - now
        life = np.clip(half * gap / np.where(np.abs(v) < 1e-4, np.where(v < 0, -1e-4, 1e-4), v), least, most)
        at = t.reshape(-1, *[1] * (v.ndim - 1))
        far = v * life / np.log(2) * (1 - np.exp(-np.log(2) * at / life))
        w = 1 - fade(np.clip(at / max(seconds, 1e-6), 0, 1))
        if turns:
            d = qmul(qmul(qexp(far), now), back(new))
            for k in range(1, len(d)):                             # the difference never changes sides on the way
                d[k] *= np.where((d[k] * d[k - 1]).sum(-1, keepdims=True) < 0, -1.0, 1.0)
            d *= np.where(d[:1, ..., :1] < 0, -1.0, 1.0)
            n = np.linalg.norm(d[..., 1:], axis=-1, keepdims=True)
            out.append(qmul(qexp(d[..., 1:] * 2 * np.arctan2(n, d[..., :1]) / np.maximum(n, 1e-12) * w), new))
        else:
            out.append(new * (1 - w) + (now + far) * w)
    return tuple(out)


def passage(body, before, after, place, feet, ground, seconds=0.0, mode='inertial', lead=0.4, tail=0.8, fps=FPS, look=None):
    """The moment in which the engine passes from one movement to another, on the ground of the game.
    before(t), after(t): tracks at the times t, seconds from the change; place(t): (times, 3) where the game has the
    actor: x and y in metres, heading in radians. mode: 'fade' (both play, cubic weight: the engine's default), 'inertial',
    'dead', or 'none' (after alone, for a blend space, which has no change to blend). feet: joints of the paws, ground:
    their height when planted, metres. Returns
      jump, usual  the largest change of speed of a joint from one frame to the next after the change, and the largest one
                   of the two movements by themselves, m/s
      slide_cm     how far the worst paw is carried while it is on the ground, over the whole change
      H            the joints in the world, for jolts() and for a look
      track        the pose that was shown at every one of those times."""
    d, n0, n1 = 1.0 / fps, int(round(lead * fps)), int(round(tail * fps))
    t = np.arange(-n0, n1 + 1) * d
    old, new = t <= 1e-9, t > 1e-9
    A, B = before(t[old]), after(t[new])
    if mode == 'fade':
        w = fade(np.clip(t[new] / max(seconds, 1e-6), 0, 1))
        B = mix([before(t[new]), B], [1 - w, w])
    elif mode != 'none':                                           # the first frame of the new state already shows it from its start
        start = tuple(v[-1:] for v in A), tuple(v[-2:-1] for v in A)
        B = {'inertial': inertial, 'dead': dead}[mode](start[0], start[1], B, t[new], seconds, d)

    def world(track, when):
        P, at = body.joints(*track), place(when)
        c, s = np.cos(at[:, 2])[:, None], np.sin(at[:, 2])[:, None]
        return np.stack([c * P[..., 0] - s * P[..., 1] + at[:, :1], s * P[..., 0] + c * P[..., 1] + at[:, 1:2], P[..., 2]], -1)
    shown = np.concatenate([A[0], B[0]]), np.concatenate([A[1], B[1]])
    H = world(shown, t)
    change = lambda P: np.linalg.norm(np.diff(speed(P, fps), axis=0), axis=2)
    slide = 0.0
    for j in feet:
        on = H[:, j, 2] < ground + 0.006
        slide = max(slide, float((np.linalg.norm(np.diff(H[:, j, :2], axis=0), axis=1) * (on[1:] & on[:-1]))[n0:].sum() * 100))
    return {'jump': round(float(change(H)[n0 - 1:].max()), 3),
            'usual': round(max(float(change(world(before(t[old]), t[old])).max(initial=0)), float(change(world(after(t[new]), t[new])).max(initial=0))), 3),
            'slide_cm': round(slide, 1), 'H': H, 'track': shown}
