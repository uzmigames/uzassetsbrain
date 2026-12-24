"""Substances of the country in daylight: walls of field stone, oak, thatch, lime plaster, linen, moss. Built like those of paint.py: the first three tones are measured on the picture of the piece (tones.py; each
function has its own where there is no picture), and where they lie is decided here, by what the piece is. A substance lays flat colours only, one mask each: every step becomes a layer that can be changed by
hand in the UzPainter project.
They are asked for by name through paint.MATERIAL; paint.mix is looked up at the call, because prop_paint.py puts its recorder there."""
import numpy as np
from scipy.spatial import cKDTree

import paint


def zero(Q):
    return np.zeros(len(Q.v))


def T3(tones, mine):
    return [paint.rgb(*c) for c in (tones or mine)]


def scale(Q):
    return max(1., Q.h / 2.5)


def share(Q, seed):
    """One random number for every region between creases: a stone, a board, a pot."""
    return np.random.default_rng(seed).random(int(Q.region.max()) + 1)[Q.region]


def three(T, a, b):
    """The three tones laid over each other: a says where the middle one shows on the dark one, b where the light one lies on both."""
    return paint.mix(paint.mix(T[0], T[1], a), T[2], b)


def fieldstone(Q, tones=None, soot=0., weeds=None, moss=None):
    """Grey field stone, every stone of its own tone, green film where it stays wet, pale lichen on the faces that see the sky. `moss`, three tones: cushions of it in the joints; `weeds`, three tones: leaves the
    generation grew into the wall; `soot`, 0 to 1.4: the inside of a hearth whose opening looks to -Y."""
    T, v, k = T3(tones, ((66, 62, 56), (112, 107, 98), (158, 152, 141))), Q.v, scale(Q)
    big, mid, fine, own = paint.noise(v, .8 * k, 1), paint.noise(v, .20 * k, 2), paint.noise(v, .05 * k, 3, 1.4), share(Q, 7)
    C = three(T, paint.ss(-1.5, .7, .4 * big + .5 * mid + .35 * fine + 2.2 * (own - .5)), paint.ss(.2, 1.7, .5 * mid + .5 * fine + 1.6 * (own - .35)) * .8)
    C = paint.mix(C, paint.rgb(124, 98, 72), paint.ss(.72, .95, share(Q, 8)) * paint.ss(-.8, .8, mid) * .40)                 # a few stones are warm brown
    wall = np.abs(Q.n[:, 2]) < .6
    C = paint.mix(C, paint.rgb(62, 66, 44), paint.ss(.1, 1.3, .8 * paint.noise(v, .5 * k, 4) + .4 * fine + 1.6 * (Q.cav - .5) + .5 * Q.sky) * (.55 if soot == 0 else .1))
    C = paint.mix(C, paint.rgb(182, 180, 164), paint.ss(1.05, 1.7, .7 * paint.noise(v, .11 * k, 5, 1.7) + .7 * paint.noise(v, .035 * k, 6, 1.5)) * paint.ss(.2, .7, Q.sky) * .55)      # lichen
    C = paint.mix(C, T[2], np.clip(Q.edge * 1.4 - .1, 0, 1) * paint.ss(-.6, .8, fine) * .45)
    C = paint.mix(C, paint.rgb(28, 26, 22), paint.ss(.58, .92, Q.cav) * .82)
    C = paint.mix(C, paint.rgb(52, 46, 38), paint.ss(.28, .0, Q.z / k + .05 * mid) * wall * .45)                       # damp foot
    if moss:                                                                    # cushions in the joints, on ledges and at the foot: on the colour map they are spots, and the vote of whole stones drowns them
        grow = paint.ss(1.0, 1.6, .75 * paint.noise(v, .45 * k, 8) + .5 * mid + .35 * fine + 1.3 * (Q.cav - .5) + .55 * Q.n[:, 2].clip(-.3, 1) + .5 * paint.ss(.35, .0, Q.z / k)) * paint.ss(.04, .2, Q.sky + .3)
        M = T3(moss, None)
        C = paint.mix(C, M[1], grow * .9)
        C = paint.mix(C, M[0], grow * paint.ss(.2, -1.2, fine) * .8)
        C = paint.mix(C, M[2], grow * paint.ss(.2, 1.5, fine + .5 * mid) * .7)
    if weeds:                                                                   # leaves that the generation grew into the stone: nothing but surfaces turned every way within a hand's width
        near = cKDTree(v).query(v, k=80, workers=4)[1]
        wild = np.abs((Q.n[near] * Q.n[:, None]).sum(2)).mean(1)                # .5 where they point anywhere; without regard to the side, for the high is a skin with an inside
        wild = paint.ss(.645, .585, wild[near].mean(1) + .012 * mid)
        W = T3(weeds, None)
        C = paint.mix(C, W[1], wild)
        C = paint.mix(C, W[0], wild * paint.ss(.3, -1.2, fine))
        C = paint.mix(C, W[2], wild * paint.ss(.3, 1.4, fine + .5 * mid) * .7)
    r = .86 - .08 * paint.ss(.3, 1.4, mid) + .05 * np.clip(Q.edge, 0, 1)
    if soot:                                                                    # the fire opening and what the smoke licked over it
        x, y, z = v.T
        w = np.abs(x) / max(np.ptp(x) * .30, .01)
        s = paint.ss(1.15, .75, w + .12 * mid) * paint.ss(1.55, 1.05, z / Q.h * 1.6 + .12 * mid) * paint.ss(-.16, -.34, Q.v[:, 1]) * soot        # not through to the outer face of the back
        s = np.maximum(s * paint.ss(-.95, -.55, y / max(np.ptp(y) * .5, .01) + .25), paint.ss(1., .3, w + .2 * mid) * paint.ss(.62, .95, z / Q.h) * .55)
        C = paint.mix(C, paint.rgb(22, 19, 18), np.clip(s, 0, 1) * .9)
        r = r + .06 * np.clip(s, 0, 1)
    return C, r, zero(Q), zero(Q)


def timber(Q, tones=None, wet=0., indoor=False, cover=None):
    """Old oak: fibres dark and light along the grain, every board of its own tone, silver where rain and sun reach it, long open checks, damp ends. `indoor`: no green film and no weather, tops rubbed dark by
    hands; `wet`: metres more of the damp foot; `cover`, a function of Q giving 0 to 1: where bark is left on split logs."""
    T, v, g = T3(tones, ((58, 44, 34), (104, 82, 64), (150, 126, 102))), Q.v, Q.way
    q = v - g * (v * g).sum(1, keepdims=True) * .955
    lng = v - g * (v * g).sum(1, keepdims=True) * .78                           # weather runs along the board: round clouds of it lie as bands across a whole wall of boards
    fib, vein, blot, own = paint.noise(q, .026, 21, 1.3), paint.noise(q, .09, 22, 1.7), paint.noise(lng, .24, 23), share(Q, 21)
    C = three(T, paint.ss(-1.5, .7, .8 * fib + .7 * vein + .4 * blot + 1.5 * (own - .5)), paint.ss(.2, 1.8, .7 * fib + .5 * vein + .4 * blot + 1.2 * (own - .4)) * .8)
    C = paint.mix(C, paint.rgb(142, 134, 122), paint.ss(.3, 1.5, blot + .4 * vein + 1.1 * Q.sky - .4) * (.10 if indoor else .36))        # silver of the weather
    C = paint.mix(C, paint.rgb(92, 58, 36), paint.ss(.6, 1.6, paint.noise(v, .22, 24) + .4 * vein) * (.45 if indoor else .28))
    C = paint.mix(C, T[2], np.clip(Q.edge * 1.4 - .15, 0, 1) * paint.ss(-.6, .8, fib) * .55)
    C = paint.mix(C, paint.rgb(26, 19, 15), np.maximum(paint.ss(.60, .9, Q.cav), .8 * paint.ss(.95, 1.8, fib + .35 * vein)) * .85)
    if cover is not None:                                                        # bark where the wood was not split
        t, rib, big = np.clip(cover(Q), 0, 1), paint.noise(q, .05, 31, 1.5), paint.noise(v, .22, 32)
        k, d = (Q.tone[3], np.asarray(Q.tone[:3]) / 255) if getattr(Q, 'tone', None) else (1., 0.)
        own = lambda *c: (paint.rgb(*c) - d) / k                                       # noqa: E731   the shift that brings the split faces to the picture is not for the bark
        C = paint.mix(C, own(100, 86, 72), t)
        C = paint.mix(C, own(56, 45, 36), t * paint.ss(.5, -1.1, .9 * rib + .4 * big) * .85)
        C = paint.mix(C, own(156, 144, 127), t * paint.ss(.3, 1.6, .8 * rib + .5 * big + .6 * Q.edge) * .7)
        C = paint.mix(C, own(80, 80, 48), t * paint.ss(.6, 1.6, .8 * big + .7 * Q.sky - .2 + .3 * rib) * .45)
        C = paint.mix(C, own(26, 21, 17), t * paint.ss(.56, .88, Q.cav) * .85)
    if not indoor:
        C = paint.mix(C, paint.rgb(70, 72, 46), paint.ss(.7, 1.7, paint.noise(lng, .30, 26) + .5 * paint.noise(v, .06, 27) + .7 * Q.sky - .2 * (Q.z > .5)) * .35)         # green film
        C = paint.mix(C, paint.rgb(42, 34, 28), paint.ss(.26 + wet, .0, Q.z + .06 * vein) * .55)
    else:
        C = paint.mix(C, paint.rgb(66, 44, 30), paint.ss(.4, 1.0, Q.n[:, 2]) * paint.ss(-.4, 1.0, blot) * .35)                                                    # tops rubbed dark by hands and grease
    C = paint.mix(C, paint.rgb(88, 50, 32), Q.below('iron', .28, .025) * .6 * paint.ss(-1, .6, vein))
    r = .84 - .06 * paint.ss(0, 1, fib) - (.14 * paint.ss(.4, 1.0, Q.n[:, 2]) if indoor else 0.) - (.25 * paint.ss(.26 + wet, .0, Q.z) if wet else 0.)
    return C, r, zero(Q), zero(Q)


def bark(Q, tones=None):
    """Oak bark: grey-brown ridges, black furrows, moss on the north and on what looks up, pale wood where a branch broke."""
    T, v, k = T3(tones, ((52, 46, 38), (94, 84, 70), (138, 126, 106))), Q.v, max(1., Q.h / 5)
    g = Q.grain
    q = v - g * (v * g).sum(1, keepdims=True) * .85
    rib, mid, big = paint.noise(q, .10 * k, 31, 1.5), paint.noise(v, .3 * k, 32), paint.noise(v, 1.1 * k, 33)
    C = three(T, paint.ss(-1.4, .7, .9 * rib + .4 * mid + .5 * Q.edge), paint.ss(.2, 1.7, .8 * rib + .6 * Q.edge + .3 * big) * .8)
    C = paint.mix(C, paint.rgb(82, 88, 48), paint.ss(.4, 1.5, .8 * big + .5 * mid + .9 * np.clip(Q.n[:, 1], 0, 1) + .7 * Q.sky + .5 * paint.ss(.35, 0, Q.z / Q.h) - .5) * .62)
    C = paint.mix(C, paint.rgb(158, 158, 140), paint.ss(1.0, 1.8, paint.noise(v, .16 * k, 34, 1.6) + .3 * mid) * .4)
    C = paint.mix(C, paint.rgb(26, 22, 18), paint.ss(.54, .85, Q.cav) * .88)
    C = paint.mix(C, paint.rgb(46, 38, 30), paint.ss(.10, .0, Q.z / Q.h + .02 * mid) * .5)
    return C, .9 - .04 * paint.ss(0, 1, rib), zero(Q), zero(Q)


def wattle(Q, tones=None):
    """Split hazel: some rods dark with bark, some pale where they were split, grey on the weather side."""
    T, v, own = T3(tones, ((64, 48, 34), (112, 86, 60), (162, 132, 98))), Q.v, share(Q, 41)
    mid = np.where(np.abs(Q.way[:, 2]) > .5, paint.noise(v, (.035, .035, .30), 41), paint.noise(v, (.30, .30, .035), 41))             # stakes stand, rods lie
    fine = paint.noise(v, .03, 42, 1.4)
    C = three(T, paint.ss(-1.3, .6, .6 * mid + .4 * fine + 2.2 * (own - .5)), paint.ss(.3, 1.6, .5 * mid + .4 * fine + 1.8 * (own - .35)) * .85)
    C = paint.mix(C, paint.rgb(126, 118, 104), paint.ss(.2, 1.3, paint.noise(v, .4, 43) + .5 * Q.sky) * .35)
    C = paint.mix(C, T[2], np.clip(Q.edge * 1.3 - .1, 0, 1) * .4)
    C = paint.mix(C, paint.rgb(26, 20, 15), paint.ss(.55, .85, Q.cav) * .9)
    C = paint.mix(C, paint.rgb(48, 38, 28), paint.ss(.22, .0, Q.z + .05 * mid) * .5)
    return C, .86 - .05 * fine.clip(-1, 1), zero(Q), zero(Q)


def straw(Q, tones=None, gold=None, grey=.45):
    """Reed and straw: single stalks light and dark along their way, grey where it is old and open, golden where it was cut or lies dry, green film on a roof. `gold`, a function of Q giving 0 to 1, says
    where that is; `grey`: how much of the weather."""
    T, v, g = T3(tones, ((74, 58, 40), (128, 106, 76), (182, 156, 114))), Q.v, Q.way
    q = v - g * (v * g).sum(1, keepdims=True) * .95
    stalk, lock, big = paint.noise(q, .016, 51, 1.1), paint.noise(q, .06, 52, 1.6), paint.noise(v, .45, 53)
    C = three(T, paint.ss(-1.3, .6, .9 * stalk + .6 * lock + .3 * big), paint.ss(.3, 1.7, .9 * stalk + .5 * lock + .4 * Q.edge) * .85)
    C = paint.mix(C, paint.rgb(116, 108, 94), paint.ss(-.1, 1.2, .7 * big + .4 * lock + .9 * Q.sky - .4) * grey)
    C = paint.mix(C, paint.rgb(74, 62, 40), paint.ss(.5, 1.6, paint.noise(v, .28, 54) + .4 * lock) * .5)
    if gold is not None:                                                         # dry straw keeps its colour where rain does not lie on it: cut ends, the edges of a gable, the roll on the ridge
        t = np.clip(gold(Q) + .18 * lock, 0, 1)
        C = paint.mix(C, paint.rgb(154, 116, 66), t * paint.ss(-1.2, .8, .9 * stalk + .4 * lock) * .75)
        C = paint.mix(C, paint.rgb(206, 170, 112), t * paint.ss(.6, 1.7, .9 * stalk + .4 * lock) * .7)
    C = paint.mix(C, paint.rgb(30, 23, 16), np.maximum(paint.ss(.56, .86, Q.cav), .7 * paint.ss(1.0, 1.9, -stalk)) * .82)
    return C, .93 - .04 * stalk.clip(-1, 1), zero(Q), zero(Q)


def moss(Q, tones=None):
    """Cushions of moss."""
    v = Q.v
    T = T3(tones, ((52, 58, 26), (92, 102, 44), (136, 142, 70)))
    mid, fine = paint.noise(v, .12, 61), paint.noise(v, .022, 62, 1.3)
    C = three(T, paint.ss(-1.3, .6, .7 * mid + .7 * fine), paint.ss(.2, 1.6, .5 * mid + .8 * fine + .6 * Q.edge) * .85)
    C = paint.mix(C, paint.rgb(112, 92, 52), paint.ss(.7, 1.6, paint.noise(v, .2, 63) + .3 * fine) * .5)
    C = paint.mix(C, paint.rgb(28, 28, 14), paint.ss(.55, .85, Q.cav) * .85)
    return C, .95 - .05 * fine.clip(-1, 1), zero(Q), zero(Q)


def leaf(Q, tones=None):
    """Leaves and herbs in a bunch or a heap. Not for trees: their leaves are cards."""
    v = Q.v
    T = T3(tones, ((52, 74, 38), (96, 128, 66), (158, 178, 112)))
    mid, fine = paint.noise(v, .10, 65), paint.noise(v, .02, 66, 1.4)
    C = three(T, paint.ss(-1.3, .7, .8 * mid + .5 * fine), paint.ss(.4, 1.7, .6 * mid + .5 * fine + .9 * Q.edge) * .8)
    C = paint.mix(C, paint.rgb(26, 30, 16), paint.ss(.56, .88, Q.cav) * .8)
    return C, .86 + .05 * fine.clip(-1, 1), zero(Q), zero(Q)


def plaster(Q, tones=None, daub=None):
    """Old lime plaster: cream in clouds, rain stains, a green damp foot. Where the hazel shows, the brown clay it was laid on (`daub`, three tones): one substance on the picture, two in colour."""
    T, v = T3(tones, ((150, 132, 104), (190, 174, 146), (214, 202, 178))), Q.v
    big, mid, fine = paint.noise(v, .6, 71), paint.noise(v, .15, 72), paint.noise(v, .03, 73, 1.4)
    C = three(T, 1 - paint.ss(.3, 1.9, .7 * big + .5 * mid + .3 * fine) * .8, paint.ss(.0, 1.5, .6 * mid + .4 * fine - .4 * big) * .8)
    C = paint.mix(C, T[0], paint.ss(.9, 1.9, paint.noise(v, (.05, .05, .9), 75)) * .25)                                                       # rain
    whole = getattr(Q, 'top', None) or Q                                         # the painter hands over the plaster alone: the hazel is looked for on the whole piece
    hazel = whole.of('wattle')
    if daub is not None and hazel.any():
        D = T3(daub, None)
        thick = np.array([1, 3, 1])                                                # not through the panel to the rods of the other face
        near = cKDTree(whole.v[hazel] * thick).query(v * thick, workers=4)[0] + .018 * mid + .010 * fine
        C = paint.mix(C, D[1], paint.ss(.115, .085, near))
        C = paint.mix(C, D[0], paint.ss(.115, .085, near) * paint.ss(.2, 1.6, -(.6 * mid + .6 * fine)) * .8)
        C = paint.mix(C, D[2], paint.ss(.115, .085, near) * paint.ss(.3, 1.5, .5 * mid + .7 * fine) * .6)
    C = paint.mix(C, paint.rgb(84, 70, 52), paint.ss(.62, .92, Q.cav) * .6)
    C = paint.mix(C, paint.rgb(96, 92, 66), paint.ss(.34, .0, Q.z + .10 * mid) * .45)
    return C, .9 - .05 * mid.clip(-1, 1), zero(Q), zero(Q)


def linen(Q, tones=None, sack=None, dyed=None):
    """Undyed linen and wool: threads both ways, folds light on the ridge and dark in the valley, clouds of wear, a brown tide mark, damp near the ground. `sack`, a function of Q giving 0 to
    1: where it is the coarser, browner cloth of a sack; with `dyed`, three tones, another cloth altogether, such as the blanket on a bed. (The `cloth` of paint.py has black mould: it is for ruins.)"""
    T, v = T3(tones, ((92, 76, 60), (140, 122, 102), (180, 163, 141))), Q.v
    big, mid = paint.noise(v, .30, 101), paint.noise(v, .09, 102)
    warp, weft = paint.noise(v, (.010, .010, .12), 103, 1.2), paint.noise(v, (.12, .12, .010), 104, 1.2)
    C = three(T, paint.ss(-1.5, .5, .7 * big + .5 * mid + .35 * (warp + weft)), paint.ss(.1, 1.8, .5 * mid + .45 * (warp + weft) + .8 * Q.edge + .3 * big) * .85)
    if dyed is not None:
        k, off = (Q.tone[3], np.asarray(Q.tone[:3]) / 255) if getattr(Q, 'tone', None) else (1, 0)
        D, here = [(np.asarray(paint.rgb(*c)) - off) / k for c in dyed], np.clip(sack(Q), 0, 1)     # the match to the picture (toned) is that of the other cloth: taken back here
        t = .28 * mid + .16 * big + .25 * (warp + weft) + .5 * Q.edge - .8 * Q.cav
        for c, m in ((D[1], here), (D[1], here), (D[1], here), (D[0], here * paint.ss(.0, -.9, t) * .9), (D[2], here * paint.ss(.1, 1.1, t) * .8)):       # a later layer covers only a part: three times
            C = paint.mix(C, c, m)
        return C, .95 - .04 * (warp + weft).clip(-1, 1), zero(Q), zero(Q)
    if sack is not None:
        C = paint.mix(C, paint.rgb(140, 110, 80), np.clip(sack(Q), 0, 1) * paint.ss(-1.8, .8, mid + .5 * (warp + weft)) * .85)
    C = paint.mix(C, paint.rgb(118, 94, 68), paint.ss(.7, 1.7, paint.noise(v, .17, 105) + .5 * big) * .40)
    C = paint.mix(C, paint.rgb(74, 60, 46), paint.ss(.50, .85, Q.cav + .05 * mid) * .70)
    C = paint.mix(C, paint.rgb(92, 78, 60), paint.ss(.20, .0, Q.z / Q.h + .04 * mid) * .45)
    return C, .93 - .04 * (warp + weft).clip(-1, 1), zero(Q), zero(Q)


def soil(Q, tones=None):
    """Dug earth: the clod a pole stands in, a bed."""
    T, v = T3(tones, ((56, 42, 32), (96, 74, 56), (134, 108, 84))), Q.v
    mid, fine = paint.noise(v, .16, 95), paint.noise(v, .03, 96, 1.3)
    C = three(T, paint.ss(-1.3, .6, .7 * mid + .6 * fine), paint.ss(.3, 1.6, .5 * mid + .7 * fine + .5 * Q.edge) * .8)
    return paint.mix(C, paint.rgb(26, 19, 14), paint.ss(.55, .85, Q.cav) * .85), .95 + zero(Q), zero(Q), zero(Q)


RECIPE = {'fieldstone': fieldstone, 'timber': timber, 'bark': bark, 'wattle': wattle, 'straw': straw, 'moss': moss, 'leaf': leaf, 'plaster': plaster, 'linen': linen, 'soil': soil}
