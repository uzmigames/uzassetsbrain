"""The tables of a biome: what every piece is, how low it goes and what it is painted with. Copy this file to Environments/<Name>/Project/props_tables.py and put your own pieces in place of these three,
a chest, a barrel and a wooden beam. All scripts of Pipeline/environment/props and Pipeline/generation/local3d read it through the environment variable PROPS_HOME=Environments/<Name>.

Only P has to be there. Every other table is a correction: leave it out until a piece asks for it. Metres; Z up; the front of a piece looks to -Y; origin on the ground under its middle.
A function here imports paint, areas or prop_id INSIDE itself: at the top of the file it would be a circle."""
import numpy as np

# ---------------------------------------------- what the pieces are
# name: (name, 0, 'h' the metres are its height or 'l' its longest side, metres, quarter turns that bring its front to -Y, substances, paint options)
# Substances with a recipe: stone iron wood cloth rope bone wax coal clay bronze paper resin egg crust (dark places, paint.py), fieldstone timber bark wattle straw moss leaf plaster linen soil (daylight,
# paint_country.py), meat gut organ hide horn roast stew (paint_flesh.py). Name first the substance most of the piece is made of.
P = {
    'Chest': ('Chest', 0, 'l', 1.10, 0, 'timber iron', {
        'timber': {'indoor': True},                                             # options of one substance: the arguments of its recipe
        'iron': {'rust': .6, 'polish': .3},
        'dust': .6}),                                                           # 0 to 1, on what looks up; .5 when nothing is said
    'Barrel': ('Barrel', 0, 'h', .95, 0, 'timber iron', {
        'timber': {'wet': .10},                                                 # metres more of the damp foot
        # 'tones': [[58, 44, 34], [104, 82, 64], [150, 126, 102]] in the options of a substance does the same as the table TONES
        'tile': 1.,                                                             # factor on the size of every photograph; a tall piece gets it by itself (metres / 3.5)
        # 'swatch': {'timber': 'wood_tarred'},                                  # another photograph for this piece: Concept/Swatches/wood_tarred_{tile,height,rough}.png, made by swatches.py
        # 'soot': (.70, .40),                                                   # smoke round this height, reaching so far, in metres
        # 'gore': ((.2, -.3, .8), .35),                                         # old blood round a point, with this radius
        # 'fire': 'basket', or ('candles', .06, .3)                             # where it burns, for the lamps of the level: the coals of a basket; the tip of every candle at least .06 m apart and .3 m high
        'dust': .12}),
    'Beam': ('Beam', 0, 'l', 3.0, 0, 'timber', {'dust': .12}),
}

# ---------------------------------------------- pictures (pictures.py, swatches.py, tones.py)
SETTING = 'an old harbour town'                                                 # a few words for the prompt: where the objects come from
# format, reference (an approved picture of the place in Concept/, or the name of a finished piece whose sister this one is), what it is: construction, true measures, state. No adjective of mood.
PICTURES = {
    'Chest': ('3:2', 'Harbour-01-Quay-v1.png', 'a sea chest, one metre ten wide, sixty centimetres deep and sixty-five high, lid shut: oak boards four centimetres thick with dovetailed corners, flat lid of three boards, two iron straps over lid and front, a square lock plate, a hinged iron handle on each end; the corners bumped round, one strap bent.'),
    'Barrel': ('2:3', 'Harbour-01-Quay-v1.png', 'a barrel standing upright, ninety-five centimetres high and seventy across the belly: twenty-two oak staves of uneven width, six hand-forged iron hoops, flat head let in two centimetres, a wooden bung in the side, dark tide marks.'),
    'Beam': ('3:2', 'Harbour-01-Quay-v1.png', 'one single hewn oak beam from a timber-framed house, three metres long and twenty centimetres square, lying on the ground: slightly bowed, adze marks on all faces, long drying checks, one empty mortise near one end, both ends sawn square.'),
}
# SWATCHES = {'wood_tarred': (40, 'Harbour-01-Quay-v1.png', (.10, .40, .30, .60), (.50, .88), 'Old oak planking under many coats of tar ...')}      # see swatches.py
# INK = {'timber': (0, 255, 0), 'rope': (255, 255, 0)}                          # flat colours on NAME-ID.png; only when two substances of one piece share a colour in props_id.py
# MEANS = {'horn': 'the panes of the lantern'}                                  # what the prompt of the colour map calls a substance
TONES = {'Barrel': {'iron': [[48, 42, 38], [78, 70, 64], [118, 108, 100]]}}     # dark, middle, light (sRGB 0-255), read by hand on the picture where the substance is too small or lies in shade

# ---------------------------------------------- the high (Pipeline/generation/local3d/prop_high.py)
# What a house or a wall is built of has its module along every axis: long (X), deep (Y), high (Z); the origin in the middle of its body. Furniture, trees and rocks never: they keep their proportions.
FIT = {'Beam': (3.0, .20, .20)}
# TURN = {'Chest': 12, 'Sail': (180, 2.5, .3)}                                  # degrees about the vertical; or with a lean to one side and the height of the foot whose middle is the origin
# TILT = ('Shingles',)                                                          # flat pieces that were pictured on the slope of a roof: they are laid down
# BOTTOMLESS = ('Boulder', 'Haystack')                                          # solid things that came as a skin with nothing underneath: filled (a thatch had 389 tunnels without it and 15 with it)
# HOLLOWS = {'Well': ((0, 0, .2, 2.0), (-.5, 0, 2.3, 9))}                       # full inside but for these places: (x, y, from height, to height)
# SHUT = {'Door': (9, ((.27, -.30, 1.03), (.53, -.08, 1.33)))}                  # holes up to so many cells are shut everywhere but in this box, where the ring hangs free
# COMBED = {'Haystack': (9, 4)}                                                 # hay, brush: a smooth body for the low, the stalks come from the bake: (cells shut, cells rounded)
# SHEET = ('Sail',)                                                             # canvas and the like, thinner than a cell of the grid
# WALL = ('Torch',)                                                             # hangs on a wall: its origin lies on its flat back
# NOSNAP = ('Boulder',)                                                         # round or askew by nature: not turned until its sides stand square

# ---------------------------------------------- the low and its UV (prop_low.py, prop_mid.py, prop_charts.py)
TRIS = {'Chest': 9000, 'Barrel': 5000, 'Beam': 1600}                            # 9000 when nothing is said; open ironwork, racks 16000, a wall of field stone 20000 to 30000, a tree 26000 to 50000
CLOSE = {'Barrel': 3}                                                           # cells of the holes that are shut in the middle mesh: 2 when nothing is said; open work, spokes, rails 1.2 to 1.5; stones, straw, leaves 3 to 9
# CUT = {'Boulder': {'least': .02, 'stop': .8}}                                 # smallest island as a share of the surface; cost at which islands stop joining: for a piece that comes in too many or too few

# ---------------------------------------------- which substance is where (prop_id.py, areas.py)
LEAST = {'Barrel': .0002}                                                       # smallest patch that stays, share of the surface: .0008 when nothing is said, .004 to .012 where the picture left specks
ROUND = {'Barrel': [(0., 0., .33, .02, .93, .06)]}                              # barrels, stumps: x and y of the axis, radius, from and to height, tolerance; prop_id.hoops() reads wood and bands off it
# Poles, rods, ropes clicked on the grid of grid_view.py: (kind, radius, view, what is left out, points on that view); then `areas.py --fit NAME`
# CLICKS = {'Ridge': [('pole', .025, 'over', 'y>0', [(-.70, .40), (-.10, .62)]), ('pole', .025, 'over', 'y>0', [(-.40, .65), (.20, .38)])]}


def rules(name, v, f, n, lab, mats):
    """What the picture cannot show, said by measure. v (N, 3) in metres, n normals, lab the first guess. Returns for every point the index of its substance in mats, or -1: left to the picture."""
    import prop_id
    out = np.full(len(v), -1)
    if name == 'Barrel':                                                        # its back is not in the picture: the hoops are read off the form all round
        for staves, bands in prop_id.hoops(v, name):
            out[staves], out[bands] = mats.index('timber'), mats.index('iron')
    if name == 'Chest':                                                         # the bottom is wood, whatever shade the picture has there
        out[n[:, 2] < -.8] = mats.index('timber')
    return out


# ---------------------------------------------- how the grain runs (paint.py)
GRAIN = {'Beam': 'x', 'Barrel': 'zy'}                                           # where the form does not say it: along X; 'zy': along Z, and along Y for a region three times as long that way (the head of the barrel)


def way(name, v, n, lab, mats):
    """The last word on the way of the wood: directions (N, 3), or (directions, where), or None: read off the form."""
    if name == 'Chest':                                                         # the boards lie along the chest; its ends have their boards along Y
        w = np.zeros_like(v)
        w[:, 0] = 1
        w[np.abs(n[:, 0]) > .7] = 0, 1, 0
        return w
    return None


# UPRIGHT = {'ChopBlock': .62}                                                  # the wood below this height is a stump: its grain stands
# BARS = {'Rack': [((-.9, 0, .1), (.9, 0, .1), (.05, .05)), ((-.8, 0, .1), (-.8, 0, 1.8), (.04, .04))]}      # wood that came out as one region: its bars, (start, end, (half across, half up))

# ---------------------------------------------- the paint (prop_paint.py)
# SKIN = {'timber': (75, .42, .80, .20)}                                        # tile of the photograph in cm, share of the first tones over it, share of the later layers, relief
# PHOTO = {'timber': 'wood'}                                                    # the photograph of a substance for the whole biome
# DEEP = {'timber': (25, 17, 12)}                                               # the colour of its hollows
# FINE = {'timber': .55}                                                        # how strong the grain of the photograph stands over the flat colours
# EMPTY = ('Brazier',)                                                          # has coal, but nothing in it glows
REFINED = ('Chest',)                                                            # painted by prop_refine.py: seen from close, or has a story


def _used(P):
    """What was done with the chest, for the texels P of the whole piece: {substance: {name: 0-1 for every texel of that substance}}."""
    import prop_refine as R
    wood, r = P.of('timber'), np.random.default_rng(3)
    v, top = P.v[wood], P.v[:, 2].max()
    lid = (P.n[wood, 2] > .7) & (v[:, 2] > .8 * top)
    a = np.c_[r.uniform(-.35, .35, 26), r.uniform(-.22, .16, 26)]               # knives were tried on the lid
    b = a + r.normal(0, .07, a.shape)
    near, _ = R.segments(v[:, :2], a, b, r.uniform(.0006, .0016, 26))
    spots = np.c_[r.uniform(-.4, .4, 40), r.uniform(-.25, .25, 40), np.full(40, top)]      # tar dripped on it
    return {'timber': {'cuts': (near < 1) * lid, 'tar': R.drops(v, spots, r.uniform(.003, .014, 40)) * lid}}


def _laid(L, s):
    """The layers of it, over those of the substance: label, share, mask, and what each one changes (color, rough, metal, relief)."""
    L('Knife cuts', .85, s['cuts'], color=(150, 122, 90), rough=.86)
    L('Knife cuts, relief', .030, relief=.8 - .7 * s['cuts'])
    L('Tar', .95, s['tar'], color=(16, 13, 12), rough=.28)


STORY = {'Chest': (_used, {'timber': _laid})}

# ---------------------------------------------- the lanes (packs.py, publish.py)
PACKS = {'Building pieces': ['Beam'], 'Things of the quay': ['Chest', 'Barrel']}      # made one after the other, each finished before the next starts; every piece of P in one of them
# SLOPE = {'Shingles': 48}                                                      # degrees: a flat piece that lies on a roof stands on a slope for its picture
