"""An example of a book of plants: the two sheets that all plants of a place share, and the recipe of every species (Pipeline/environment/foliage/README.md).
Copy it to Environments/<Place>/Project/foliage/recipes.py and change the entries. A new species is an entry here, not a new painting; another season is the same sheet in other colours.
It wants the pictures of examples/pictures.py in Concept/Plants/ and a seamless tile of bark, Concept/Swatches/bark_oak_tile.png with bark_oak_height.png and bark_oak_rough.png (Pipeline/environment/props/swatches.py)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACE, ROOT = HERE.parents[1], HERE.parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/environment/foliage'))
import climber                                                               # noqa: E402
import ground                                                                # noqa: E402
import tree                                                                  # noqa: E402
from sheet import flat, mat, spray, tufted                                   # noqa: E402

NAME, PLANTS, OUT, SEASONS = PLACE.name.replace(' ', ''), PLACE / 'Concept/Plants', PLACE / 'Plants/Final/Textures', ['summer', 'autumn']
K = 1024
FIR = (.52, .62, .50)                                                       # the needles were photographed on a light table: in a crown they are a dark green
OLD, YOUNG = (.27, .22, .16), (.33, .31, .17)                               # stems of last year and of this one
OAK, THORN = ('oak', (0, 1, 2, 3, 5, 6, 7)), ('oak', (0, 1, 3, 5, 6, 7))      # without the yellowing leaf (4): on every twig of a crown the eye finds it again


def cell(name, col, row, twig, w=K, h=K, **more):
    """A twig in its cell: column and row in cells of 1024 pixels. turns: it has colours of autumn."""
    return {'name': name, 'at': (int(col * K), int(row * K)), 'px': (w, h), 'twig': twig, **more}


TWIGS = [
    cell('oak_a', 0, 0, (tufted, (3, .60, OAK, .150, 6, 7, 3)), stem=OLD, turns=True),
    cell('oak_b', 1, 0, (tufted, (8, .60, OAK, .140, 7, 6, 3)), stem=OLD, turns=True),
    cell('oak_c', 2, 0, (tufted, (21, .56, OAK, .150, 4, 7, 2)), stem=OLD, turns=True),
    cell('linden_a', 3, 0, (spray, (4, .58, 'linden', .125, 6, 6)), stem=OLD, turns=True),
    cell('linden_b', 0, 1, (spray, (9, .58, 'linden', .115, 7, 6)), stem=OLD, turns=True),
    cell('apple_a', 1, 1, (spray, (5, .50, 'apple', .095, 7, 7)), stem=OLD, turns=True),
    cell('apple_b', 2, 1, (spray, (12, .50, 'apple', .100, 6, 6)), stem=OLD, turns=True),
    cell('apple_blossom', 3, 1, (spray, (15, .50, ('apple', (0, 2, 5, 6)), .060, 7, 4, .003, .95, ('blossom', (0, 1, 2, 3), .050, 60, .45))), stem=OLD),
    cell('hawthorn_a', 0, 2, (spray, (6, .40, THORN, .052, 9, 9)), stem=OLD, turns=True),
    cell('hawthorn_blossom', 1, 2, (spray, (7, .40, THORN, .048, 9, 7, .003, .95, ('blossom', (4, 5), .062, 26, .4))), stem=OLD),
    cell('spruce_a', 2, 2, (flat, (1, .62, 'spruce', 0)), 512, tint=FIR),
    cell('spruce_b', 2.5, 2, (flat, (1, .62, 'spruce', 1)), 512, tint=FIR),
    cell('spruce_c', 3, 2, (flat, (1, .62, 'spruce', 2)), 512, tint=FIR),
    cell('ivy_mat', 0, 3, (mat, (5, .55, .52, 'ivy', .105, 120)), K, 768, stem=YOUNG),
    *[cell(f'ivy_{i}', 1 + .375 * (i % 4), 3 + .375 * (i // 4), (flat, (1, .11, 'ivy', i)), 384, 384) for i in range(8)],
    cell('apple_fruit', 2.5, 3, (flat, (1, .080, 'blossom', 6)), 384, 384),
    *[cell(f'leaf_{n}', 2.875 + .375 * (i % 3), 3 + .375 * (i // 3), (flat, (1, m, p, w)), 384, 384, turns=True) for i, (n, p, w, m) in enumerate((('oak_a', 'oak', 0, .125), ('oak_b', 'oak', 3, .115), ('oak_c', 'oak', 5, .12), ('oak_d', 'oak', 6, .11), ('linden', 'linden', 0, .10), ('apple', 'apple', 0, .085)))],
    {'name': 'bark', 'at': (0, 3840), 'px': (4096, 256), 'tile': PLACE / 'Concept/Swatches/bark_oak_tile.png', 'metres': .60, 'round': .15, 'repeat': 4, 'tint': 1.15},
]
HERBS = (('fern_a', .55), ('fern_b', .55), ('dandelion', .16), ('plantain', .17), ('clover', .10), ('strawberry', .11), ('dock', .22), ('yarrow', .14))       # name, metres from stalk to tip
FLOWERS = (('poppy_a', .080), ('poppy_b', .075), ('daisy_a', .055), ('daisy_b', .050), ('cornflower_a', .045), ('cornflower_b', .045), ('buttercup', .030), ('dandelion', .042))
MEADOW = [
    *[cell(f'grass_{i}', i * .25, 0, (flat, (1, .60, 'grasses', i)), 256, turns=True) for i in range(8)],
    *[cell(f'herb_{n}', 2 + .5 * (i % 4), .5 * (i // 4), (flat, (1, s, 'herbs', i)), 512, 512, turns=True, tint=(.74, .82, .66) if 'fern' in n else (1, 1, 1)) for i, (n, s) in enumerate(HERBS)],
    *[cell(f'flower_{n}', .5 * (i % 4), 1 + .5 * (i // 4), (flat, (1, s, 'flowers', i)), 512, 512) for i, (n, s) in enumerate(FLOWERS)],
    *[cell(f'blossom_{i}', 2 + .5 * (i % 4), 1 + .5 * (i // 4), (flat, (1, s, 'blossom', i)), 512, 512) for i, s in ((0, .045), (1, .045), (4, .05), (7, .16))],
]
BARK = {'Bark': {'tile': PLACE / 'Concept/Swatches/bark_oak_tile.png', 'metres': .60, 'tint': 1.15}}      # for the stems that are grown here
SHEETS = {'Twigs': (4096, 4096, TWIGS), 'Meadow': (4096, 2048, MEADOW)}


# ------------------------------------------------ the plants
def meadow(what, **settings):
    return {'sheet': 'Meadow', 'grow': (what, settings), 'levels': (1, .45, .18)}


def on_trunk(prop, twigs, **settings):
    """A tree on the trunk of a finished prop: its wood and its paint stay as they are, thin branches and leaves are added."""
    T = PLACE / f'Props/{prop}/Final/Textures/T_{prop}'
    return {'sheet': 'Twigs', 'grow': (tree.crowned, {'folder': PLACE / f'Props/{prop}', 'twigs': twigs, **settings}), 'levels': TREE, 'trunk': {'name': f'M_{prop}', **{k: f'{T}_{k}.png' for k in ('BaseColor', 'Normal', 'ORM')}}}


def own_stem(what, **settings):
    """A tree or bush that is grown whole, with the bark tile on its stem."""
    return {'sheet': 'Twigs', 'grow': (what, settings), 'levels': TREE, 'trunk': {'name': f'M_{NAME}_Bark', **{k: OUT / f'T_{NAME}_Bark_{k}.png' for k in ('BaseColor', 'Normal', 'ORM')}}}


def twigs_only(what, **settings):
    return {'sheet': 'Twigs', 'grow': (what, settings), 'levels': (1, .45, .18)}


TREE, SPRING = (1, .5, .22, .08), {'seasons': ['summer']}                      # what blossoms has no autumn
OAKS, LINDENS = ('oak_a', 'oak_b', 'oak_c'), ('linden_a', 'linden_b')
APPLE = {'seed': 4, 'floor': 1.5, 'spread': .75, 'gap': .30, 'thickest': .16, 'clouds': 1.6, 'size': (.8, 1.1)}
GROWN = {
    'Oak': on_trunk('OakTree', OAKS, seed=3, floor=3.2, spread=1.2, gap=.52, thickest=.26, size=(.95, 1.3), more=.75),
    'Apple': on_trunk('AppleTree', ('apple_a', 'apple_b'), apples=90, **APPLE),
    'Apple_Blossom': SPRING | on_trunk('AppleTree', ('apple_blossom', 'apple_a'), **APPLE),
    'Linden': own_stem(tree.grown, seed=7, twigs=LINDENS, tall=11., radius=3.4, low=2.3, gap=.50, step=.24, size=(1., 1.35), more=1., bark=.6, base=.21),
    'Linden_Young': own_stem(tree.grown, seed=12, twigs=LINDENS, tall=5.2, radius=1.35, low=1.5, gap=.36, step=.18, size=(.8, 1.1), bark=.6, base=.055),
    'Spruce': own_stem(tree.spruce, seed=2),
    'Spruce_Young': own_stem(tree.spruce, seed=5, tall=5.2, radius=1.45, low=.25, whorl=.22, size=.85),
    'Hazel': twigs_only(tree.grown, seed=9, twigs=LINDENS, tall=3.0, radius=1.45, low=.35, form=tree.BUSH, foot=.22, stems=7, lean=.45, gap=.34, step=.15, size=(.75, 1.05), more=.75),
    'Hawthorn': twigs_only(tree.grown, seed=5, twigs=('hawthorn_a',), tall=2.4, radius=1.25, low=.25, form=tree.BUSH, foot=.14, stems=5, lean=.4, gap=.27, step=.13, size=(.85, 1.15), more=.8),
    'Hawthorn_Blossom': SPRING | twigs_only(tree.grown, seed=5, twigs=('hawthorn_blossom', 'hawthorn_a'), tall=2.4, radius=1.25, low=.25, form=tree.BUSH, foot=.14, stems=5, lean=.4, gap=.27, step=.13, size=(.85, 1.15), more=.8),
    'Ivy_Wall_0': twigs_only(climber.wall, seed=3),
    'Ivy_Wall_1': twigs_only(climber.wall, seed=8, wide=2.6, tall=1.7, foot=.7),
    'Ivy_Hanging': twigs_only(climber.hanging, seed=4),
    'Leaves_Oak': twigs_only(ground.fallen, seed=6, names=('leaf_oak_a', 'leaf_oak_b', 'leaf_oak_c', 'leaf_oak_d'), many=90),
    'Leaves_Linden': twigs_only(ground.fallen, seed=7, names=('leaf_linden', 'leaf_apple'), many=90),
    **{f'Grass_Trodden_{i}': meadow(ground.grass, seed=11 + i, blades=90, tall=(.05, .13), radius=.16, lean=1., bend=(.4, 1.7), wide=.006, rows=3) for i in range(2)},
    **{f'Grass_Short_{i}': meadow(ground.grass, seed=21 + i, blades=110, tall=(.10, .24), radius=.13, bend=(.4, 1.7), wide=.006, rows=3) for i in range(3)},
    **{f'Grass_Knee_{i}': meadow(ground.grass, seed=31 + i, blades=110, tall=(.22, .52), radius=.12, lean=.42, bend=(.4, 1.9), wide=.008) for i in range(3)},
    **{f'Grass_Seeds_{i}': meadow(ground.grass, seed=41 + i, blades=90, tall=(.20, .45), radius=.11, lean=.42, bend=(.4, 1.8), wide=.008, heads=7, head_tall=(.42, .72)) for i in range(2)},
    'Poppy': meadow(ground.flower, seed=51, heads=('poppy_a', 'poppy_b'), stems=9, tall=(.28, .52), radius=.16, cup=.65, look=.45, leaf=('herb_yarrow',), leaves=14, leaf_size=(.8, 1.3), leaf_lean=.7, grass_=30),
    'Daisy': meadow(ground.flower, seed=52, heads=('daisy_a', 'daisy_b'), stems=12, tall=(.16, .34), radius=.14, cup=-.12, look=.35, leaf=('herb_plantain',), leaves=16, leaf_size=(.35, .6), leaf_lean=1.1, grass_=30),
    'Cornflower': meadow(ground.flower, seed=53, heads=('cornflower_a', 'cornflower_b'), stems=9, tall=(.30, .55), radius=.13, cup=.25, look=.5, grass_=46),
    'Buttercup': meadow(ground.flower, seed=54, heads=('buttercup',), stems=16, tall=(.18, .36), radius=.15, cup=.7, look=.3, thick=.0012, leaf=('herb_strawberry',), leaves=12, leaf_size=(.5, .8), leaf_lean=.8, grass_=24),
    'Dandelion': meadow(ground.flower, seed=55, heads=('dandelion',), stems=6, tall=(.10, .22), radius=.05, cup=.25, look=.25, thick=.002, leaf=('herb_dandelion',), leaves=17, leaf_size=(.8, 1.25), leaf_lean=1.25),
    'Fern': meadow(ground.rosette, seed=61, names=('herb_fern_a', 'herb_fern_b'), leaves=13, size=(.95, 1.45), radius=.05, lean=.85, bend=(.7, 1.3), rows=6),
    'Fern_Small': meadow(ground.rosette, seed=62, names=('herb_fern_b', 'herb_fern_a'), leaves=9, size=(.55, .85), radius=.03, lean=.9, bend=(.6, 1.3), rows=5),
    'Dock': meadow(ground.rosette, seed=63, names=('herb_dock',), leaves=14, size=(.9, 1.5), radius=.03, lean=.8, bend=(.4, 1.1)),
    'Plantain': meadow(ground.rosette, seed=64, names=('herb_plantain',), leaves=12, size=(.6, 1.05), radius=.02, lean=1.3, bend=(.2, .8)),
    'Clover': meadow(ground.rosette, seed=65, names=('herb_clover', 'herb_strawberry', 'herb_clover'), leaves=46, size=(.6, 1.05), radius=.20, lean=.55, bend=(.9, 1.5), fold=.1),
}
# A tree on a trunk needs that trunk, a finished prop with its Final/. Until it is there, its plants are left out.
GROWN = {n: p for n, p in GROWN.items() if p['grow'][0] is not tree.crowned or (Path(p['grow'][1]['folder']) / 'Final').is_dir()}
