"""Meat, gut, organ, hide, horn, roast, stew: a butcher's yard, a kitchen, a lair. Built like the substances of paint.py: layers read from the piece, one flat colour and its mask each.
They are asked for by name through paint.MATERIAL; paint.mix is looked up at the call, because prop_paint.py puts its recorder there.
z runs along the piece: meat hangs, so its bundles, fat and runs go up and down."""
import numpy as np
import paint as K


def meat(P, dry=.45, pale=0.0):
    """Raw muscle a day old: dark red bundles, white sinew on what stands out, yellowed fat in sheets, purple and brown where it dried."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; big, mid = noise(v, .30, 141), noise(v, .09, 142); band, strand = noise(v, (.035, .035, .50), 143, 1.6), noise(v, (.010, .010, .22), 144, 1.3)
    C = K.mix(rgb(82, 26, 25), rgb(144, 58, 50), ss(-1.3, 1.5, .6 * big + .5 * mid + .5 * strand)); C = K.mix(C, rgb(86, 28, 38), ss(.2, 1.5, noise(v, .20, 145)) * .55)
    C = K.mix(C, rgb(190, 146, 128), ss(.55, 1.6, .8 * band + .5 * strand + 1.3 * (e - .12) + pale) * .72); C = K.mix(C, rgb(204, 170, 126), ss(.95, 1.9, noise(v, .15, 146) + .6 * band + .8 * e + pale) * .80)
    C = K.mix(C, rgb(62, 26, 22), ss(.6, 1.7, noise(v, .26, 147) + .3 * strand) * dry); C = K.mix(C, rgb(38, 9, 11), ss(.56, .90, c) * .86)
    return C, .44 + .20 * dry * ss(.3, 1.5, noise(v, .26, 147)) - .12 * ss(.5, .8, c), np.zeros(len(v)), np.zeros(len(v))


def gut(P, dark=(150, 108, 100), light=(204, 168, 146), vein=(116, 50, 62)):
    """Thin moist membrane, pink-grey, vessels under it, cream fat along the seams. The plucked bird is the same with warmer tones."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; mid, fine = noise(v, .10, 151), noise(v, .025, 152, 1.4)
    C = K.mix(rgb(*dark), rgb(*light), ss(-1.2, 1.3, .8 * mid + .4 * fine + .5 * e)); C = K.mix(C, rgb(*vein), ss(.12, .02, np.abs(noise(v, .085, 153, 1.8))) * ss(-.6, .8, mid) * .55); C = K.mix(C, rgb(214, 190, 150), ss(.9, 1.8, noise(v, .12, 154) + .5 * e) * .65)
    C = K.mix(C, rgb(124, 62, 58), ss(.45, .72, c) * .55); C = K.mix(C, rgb(52, 20, 21), ss(.62, .92, c) * .85); return C, .33 + .10 * ss(0, 1.4, mid), np.zeros(len(v)), np.zeros(len(v))


def organ(P):
    """Liver, heart, sausage and tentacle: tight dark skin; what stands out as a rim (the suckers) is pale."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; big, mid, fine = noise(v, .24, 161), noise(v, .07, 162), noise(v, .02, 163, 1.4)
    C = K.mix(rgb(66, 22, 26), rgb(126, 48, 46), ss(-1.2, 1.4, .7 * big + .5 * mid + .3 * fine)); C = K.mix(C, rgb(98, 40, 58), ss(.3, 1.5, noise(v, .18, 164)) * .5); C = K.mix(C, rgb(166, 98, 84), np.clip(e * 1.5 - .30, 0, 1) * ss(-1.8, 1.6, mid) * .52)
    C = K.mix(C, rgb(48, 14, 20), ss(.10, .02, np.abs(noise(v, .075, 165, 1.8))) * .45); C = K.mix(C, rgb(30, 9, 12), ss(.60, .92, c) * .88); return C, .27 + .12 * ss(0, 1.4, mid), np.zeros(len(v)), np.zeros(len(v))


def hide(P, dark=(46, 41, 38), light=(96, 84, 73), worn=(138, 122, 105)):
    """Dead skin with its scales or its bristles (the swatch says which), worn pale on what stands out, blood and dirt in the creases."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; big, mid, fine = noise(v, .30, 171), noise(v, .09, 172), noise(v, .022, 173, 1.4)
    C = K.mix(rgb(*dark), rgb(*light), ss(-1.2, 1.5, .7 * big + .5 * mid + .4 * fine)); C = K.mix(C, rgb(92, 62, 46), ss(.4, 1.6, noise(v, .20, 174)) * .45); C = K.mix(C, rgb(*worn), np.clip(e * 1.4 - .18, 0, 1) * ss(-.8, .7, fine + .4 * mid) * .60)
    C = K.mix(C, rgb(74, 22, 20), ss(.9, 1.8, noise(v, .17, 175) + .5 * (c - .5)) * .60); C = K.mix(C, rgb(20, 15, 14), ss(.58, .92, c) * .86); return C, .74 - .12 * np.clip(e, 0, 1) - .14 * ss(.9, 1.8, noise(v, .17, 175)), np.zeros(len(v)), np.zeros(len(v))


def horn(P):
    """Horns, hooves, claws, tusks and beaks: brown to straw keratin, fibres along the piece, dirt in the rings."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; big, mid, fine = noise(v, .22, 181), noise(v, .06, 182), noise(v, .018, 183, 1.3); ring = noise(v, (.30, .30, .022), 184, 1.3)
    C = K.mix(rgb(70, 54, 41), rgb(166, 138, 100), ss(-1.3, 1.6, .9 * big + .5 * mid + .4 * fine)); C = K.mix(C, rgb(50, 40, 34), ss(.3, 1.6, noise(v, .16, 185) + .5 * ring) * .60); C = K.mix(C, rgb(196, 172, 134), np.clip(e * 1.4 - .2, 0, 1) * .50)
    C = K.mix(C, rgb(38, 27, 21), np.maximum(ss(.56, .88, c), .6 * ss(1.0, 1.9, ring + .3 * fine)) * .80); return C, .50 + .12 * ss(0, 1.3, mid) - .12 * np.clip(e, 0, 1), np.zeros(len(v)), np.zeros(len(v))


def roast(P):
    """Hours over the coals: amber glaze of fat, brown skin, black blistered crust on the back and on every tip."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; big, mid, fine = noise(v, .28, 191), noise(v, .08, 192), noise(v, .02, 193, 1.4); burnt = ss(.10, 1.2, .7 * noise(v, .20, 194) + .5 * fine + .7 * e + .5 * P.n[:, 2] - .1)
    C = K.mix(rgb(78, 34, 20), rgb(158, 82, 38), ss(-1.2, 1.4, .7 * big + .5 * mid + .3 * fine)); C = K.mix(C, rgb(190, 116, 54), ss(.5, 1.6, noise(v, .13, 195) + .4 * mid) * .60); C = K.mix(C, rgb(104, 36, 24), ss(.5, 1.6, noise(v, .15, 196)) * .50)
    C = K.mix(C, rgb(30, 20, 17), burnt * .84); C = K.mix(C, rgb(18, 9, 8), ss(.58, .90, c) * .86); return C, .34 + .40 * burnt, np.zeros(len(v)), np.zeros(len(v))


def stew(P):
    """Thick gravy with shreds of meat; what runs down the pot has dried."""
    v, c, e, ss, rgb, noise = P.v, P.cav, P.edge, K.ss, K.rgb, K.noise; mid, fine = noise(v, .10, 201), noise(v, .025, 202, 1.4)
    C = K.mix(rgb(48, 18, 14), rgb(108, 46, 30), ss(-1.2, 1.4, .7 * mid + .5 * fine + .5 * e)); C = K.mix(C, rgb(156, 90, 48), ss(1.0, 1.9, noise(v, .08, 203) + .4 * fine) * .60); C = K.mix(C, rgb(26, 9, 8), ss(.56, .90, c) * .82); return C, .22 + .22 * ss(.2, 1.5, mid), np.zeros(len(v)), np.zeros(len(v))


RECIPE = {'meat': meat, 'gut': gut, 'organ': organ, 'hide': hide, 'horn': horn, 'roast': roast, 'stew': stew}
WET = ('meat', 'gut', 'organ', 'roast', 'stew')          # no dust settles on these
