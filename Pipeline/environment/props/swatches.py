"""The photographs of the substances, laid on every prop from three sides by prop_paint.py: one GPT picture for each, then its seamless tile, its relief and its roughness, so that colour, height and roughness
agree texel by texel.
    PROPS_HOME=<biome> python swatches.py [--codex] [name ...]       without names: every substance the pieces of P use
        Concept/Swatches/NAME.png -> NAME_tile.png, NAME_height.png, NAME_rough.png (16 bit), swatches.json. An existing picture is kept, the maps are always made again.

A substance looks for the file its name says, or the one PHOTO names (prop_paint.py); a piece may ask for another with the option 'swatch'. The words below are neutral. For a place with a character of its own
write the substance into the table SWATCHES of the biome, with a crop of its approved picture:
    SWATCHES = {'stone': (60, 'Harbour-01-Quay-v1.png', (.10, .06, .26, .46), (.62, .95), 'Dense dark basalt ...')}
    = centimetres the tile shows, reference in Concept/ (None: no picture attached), its crop as left, top, right, bottom in 0-1, roughness of the raised and of the deep places, words.
The size must be true: it is the scale at which the photograph lies on every piece."""
import concurrent.futures as cf
import json
import sys

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from prop_home import HOME, table
from pictures import by_codex, by_router
from prop_paint import PHOTO
from props import P

OUT = HOME / 'Concept/Swatches'
HEAD = ('Flat square material swatch for a game texture, photographed straight on, filling the whole frame edge to edge. A photograph of the real material, not a painting, nothing stylized. Perfectly even diffuse light: no cast shadows, no highlights, no vignette, '
        'no perspective, no objects, no text. Even density over the whole square so that it can repeat; opposite edges match. Realistic, with broad, medium and fine variation; natural irregular detail, no regular pattern. ')
LIKE = ('The attached photograph shows an object or a place made of this material: match its colour, its wear and its grain, but show only the flat surface. ')
SIZE = 'The square shows about {cm} cm of the real surface. '
S = table('SWATCHES', {
    'iron': (28, None, None, (.46, .92), 'Hand-forged wrought iron, centuries old, left in the damp: near-black forge scale with broad eaten areas of dark brown rust, few small patches of dull orange rust only inside the deepest pits, dense shallow corrosion pits of many sizes, flaking edges of scale, faint hammer facets. Mostly dark: charcoal black and dark umber, the orange covers less than a tenth. No rivets, no seams, no scratches in one direction, no shine.'),
    'coal': (22, None, None, (.62, .96), 'The flat face of a burnt log of charcoal: matt black charred wood split into small rectangular blocks by a net of deep fine cracks across and along the grain, thin pale-grey ash in part of the cracks and as a light dust on a few blocks, some blocks with a faint graphite sheen. Mostly black. No fire, no embers, no red, no brown wood.'),
    'stone': (60, None, None, (.62, .95), 'Dense dark stone, dressed by hand centuries ago and weathered in the damp: dark cool grey with warmer brown-grey areas, small open pores and pits, worn tool marks almost gone, shallow chipped spots, a few hairline cracks, faint dull rust-brown stains running through part of it. No blocks, no joints, no carving, no moss.'),
    'stone_field': (60, None, None, (.60, .94), 'The surface of one weathered field stone of grey granite: neutral grey with soft darker and paler clouds, rough coarse grain, shallow pits, a few hairline cracks, scattered crusts of pale grey-green and white lichen, thin dark wet stains, a very little moss in the deepest pits. One continuous stone: no joints, no blocks, no mortar, no brown.'),
    'wood': (40, None, None, (.60, .92), 'The face of very old oak timber, all the grain running from top to bottom: dark weathered grey-brown, deep long drying cracks along the grain, raised hard grain and eaten soft grain, a few small knots, darker damp stains, worn paler fibres. One continuous face: no plank joints, no nails, no iron.'),
    'bark_oak': (60, None, None, (.72, .97), 'The bark of a very old oak: deep furrows and long rough ridges that run from top to bottom and join into a net, grey-brown ridges, black-brown furrows, grey lichen spots and a thin film of green algae on part of it, wet. One continuous face: no branches, no holes, no trunk outline.'),
    'wattle_hazel': (30, None, None, (.66, .94), 'Old split and round hazel rods lying close side by side, ALL running from top to bottom, one to three centimetres thick: weathered grey-brown bark with small pale pores, some rods split and showing dry fibres, dark gaps between them, a little lichen. No stakes, no weave, no knots of rope.'),
    'straw_thatch': (60, None, None, (.74, .97), 'The surface of a very old thatched roof of water reed: hundreds of thin stalks side by side, ALL running from top to bottom, weathered grey-brown with a few paler straw-yellow ones, broken ends, dark gaps between small bundles, a trace of green algae. One continuous surface: no steps, no edges, no poles, no moss cushions, no ropes.'),
    'moss_cushion': (30, None, None, (.80, .99), 'Thick wet cushions of moss seen from close above, covering everything: soft rounded humps of dense tiny stems, dull olive green and yellow-green, darker brown-green in the hollows, a few dead brown patches, two or three bits of fallen needles. No stone showing, no bright emerald, no flowers.'),
    'leaf': (24, None, None, (.38, .74), 'The surface of a large thick garden leaf seen close: dull blue-green with a waxy grey bloom, one thick pale midrib running from bottom to top, a net of pale veins that fork from it, soft blisters between the veins, a few small holes with brown edges, some yellowed spots. Flat, filling the frame, no leaf outline, no water drops.'),
    'plaster_lime': (90, None, None, (.66, .95), 'Very old lime plaster on the wall of a house, put on by hand: dirty cream to pale grey-brown, uneven and slightly wavy, hairline cracks, small flaked spots that show brown clay with chopped straw, long faint dark stains of rain running down, a little grey-green algae. Flat wall: no beams, no bricks, no holes, no window.'),
    'ground_soil': (240, None, None, (.70, .97), 'GROUND SEEN STRAIGHT FROM ABOVE: dug earth in late autumn, damp and loose: dark brown crumbs and clods from the size of a pea to that of a fist, bits of old roots, a few tiny weeds. The same everywhere: no rows, no furrows, no tracks. No plants larger than a finger, no stones larger than a coin.'),
    'rope': (12, None, None, (.80, .98), 'Coarse old hemp fibre seen close: hundreds of tightly laid parallel strands running diagonally, dirty straw brown with dark grime between the strands, short broken hairs. No rope outline, no knot, no gap.'),
    'cloth': (16, None, None, (.82, .98), 'Heavy hand-woven wool cloth, very old: visible coarse plain weave of uneven threads, neutral dirty grey-brown so that it can be tinted, worn thin areas where the weave opens, stains of damp, pilling, a few pulled threads. Flat, no folds, no holes, no seam, no pattern.'),
    'bone': (14, None, None, (.52, .86), 'Old dry bone: yellowed ivory with brown stains, fine lengthwise cracks filled with black dirt, small areas of open spongy pores, darker tea-coloured patches. No teeth, no holes, no skull shape.'),
    'wax': (9, None, None, (.30, .62), 'Old tallow candle wax: cream yellow, soft long vertical runs and drips melted together, smooth rounded relief, a little soot and dust in the hollows. No wick, no flame.'),
    'clay': (22, None, None, (.66, .94), 'Unglazed old earthenware: dull brown terracotta with charcoal grey fire clouds, very fine horizontal turning lines, small lime spots, scratches, dirt in the lines, a few flaked spots. No rim, no handle, no crack through.'),
    'bronze': (24, None, None, (.36, .82), 'Old cast bronze: dark brown almost black patina, thin grey-green corrosion in broad thin clouds and in the pits, small casting pits, few rubbed spots where dull brown metal shows. No letters, no bands, no bright green, no gold.'),
    'paper': (20, None, None, (.80, .97), 'The page of an old parchment book: warm tan with darker brown stains toward some areas, fine wrinkles, faint blurred lines of unreadable brown ink in part of it, water rings, foxing. Flat, no page edge.'),
    'resin': (18, None, None, (.14, .56), 'Hardened tree resin in a thick crust: glossy translucent dark amber to blackish brown, stretched stringy strands and drips fused in layers, small round bubbles, wet shine shown only as even tone. No insects, no bark.'),
    'crust': (45, None, None, (.40, .86), 'Cooled ropy lava crust: black to dark brown-grey basalt, flowing rope folds of different widths, small gas bubbles, sharp broken cracks, thin iron-red oxidation in few spots. Not glowing, no lava, no orange.'),
    'hide': (22, None, None, (.48, .90), 'Old thick cattle hide: dark grey-brown leathery skin with fine pores and dry creases, worn paler edges, a few scars. Flat, no hole, no edge, no hair.'),
    'horn': (12, None, None, (.30, .74), 'Old ox horn: yellow-brown to dark grey-brown keratin with fine lengthwise fibres from top to bottom, faint cross growth rings, small chips and flaking layers, dirt in the lines. Flat, no outline.'),
})


def tile(a):
    """Its own middle, laid over the border: opposite edges match."""
    h, w = a.shape[:2]
    r = lambda n: np.clip((np.minimum(np.arange(n), np.arange(n)[::-1]) / n - .02) / .10, 0, 1)                  # noqa: E731
    m = np.minimum.outer(r(h), r(w))[..., None]
    return a * m + np.roll(a, (h // 2, w // 2), (0, 1)) * (1 - m)


def norm(a):
    lo, hi = np.percentile(a, (1, 99))
    return np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1)


def blur(a, s):
    p = int(4 * s)
    return cv2.GaussianBlur(np.pad(a, p, mode='wrap'), (0, 0), s)[p:-p, p:-p]


def boards(h):
    """The relief of wood. Taken point by point from the brightness every speck of a board stood out as a grain, like popcorn up close. So the wood between the cracks is smooth along its grain, rises and falls
    softly across it, and only what is a crack in the photograph goes down, with a clean edge. The grain runs down the picture."""
    k = h.shape[0] / 1024
    soft = lambda im, along, across: ndi.gaussian_filter(im, (along * k, across * k), mode='wrap')               # noqa: E731
    wood = soft(h, 34, 2.2)                                                      # long soft ridges
    line = soft(h, 9, 1.) - soft(h, 26, 9)                                      # what is darker than the wood round it, as long as a crack is
    at = np.percentile(line, (2, 14))
    crack = np.clip((at[1] - line) / (at[1] - at[0]), 0, 1)
    low, high = np.percentile(wood, (2, 98))
    fine = soft(h, 16, .7) - soft(h, 16, 3)                                     # the threads of the wood, thin and long
    return np.clip(.45 + .30 * np.clip((wood - low) / (high - low), 0, 1) + .11 * np.clip(fine / fine.std(), -2, 2) / 2 - .45 * crack ** 1.2, 0, 1)


def write(name, a):
    cv2.imencode('.png', a)[1].tofile(OUT / f'{name}.png')


def maps(name):
    lo, hi = S[name][3]
    img = tile(cv2.imdecode(np.fromfile(OUT / f'{name}.png', np.uint8), cv2.IMREAD_COLOR).astype(np.float32))
    lum = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    b, _, r = [img[..., i] / 255 for i in range(3)]
    if name == 'iron':                                                          # the orange rust is bright but lies in the pits
        lum = lum - 1.2 * np.clip(r - b - .04, 0, .5)
    if name == 'coal':                                                          # the ash lies in the cracks
        lum = lum - .9 * np.clip(lum - .30, 0, 1)
    relief = norm(.6 * (blur(lum, 1.2) - blur(lum, 40)) + .4 * (blur(lum, 5) - blur(lum, 90)))
    rough = lo + (hi - lo) * np.clip(1 - relief + (.6 * norm(r - b) if name == 'iron' else 0), 0, 1)
    if name.startswith('wood'):
        relief = boards(relief)
    write(f'{name}_tile', np.clip(img, 0, 255).astype(np.uint8))
    write(f'{name}_height', (relief * 65535).astype(np.uint16))
    write(f'{name}_rough', (rough * 65535).astype(np.uint16))
    if name == 'coal':                                                          # where the ember shines through
        write('coal_crack', (np.clip((.42 - relief) / .30, 0, 1) * 65535).astype(np.uint16))
    seam = float(np.abs(np.diff(np.concatenate([lum[:, -1:], lum[:, :1]], 1))).mean() / np.abs(np.diff(lum, axis=1)).mean())
    return {'mean_srgb': [int(x) for x in img.reshape(-1, 3).mean(0)[::-1]], 'border_step_over_inner_step': round(seam, 2)}


def run(name, codex):
    cm, ref, box, _, words = S[name]
    out, rec = OUT / f'{name}.png', {'tile_cm': cm}
    if not out.exists():
        refs, prompt = [], HEAD + (LIKE if ref else '') + SIZE.format(cm=cm) + words
        if ref:
            im = Image.open(HOME / 'Concept' / ref).convert('RGB')
            w, h = im.size
            im = im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
            refs = [OUT / f'{name}-reference.png']
            im.resize((im.width * 2, im.height * 2), 3).save(refs[0])
        if error := (by_codex if codex else by_router)(prompt, refs, out, '1024x1024'):
            raise RuntimeError(f'{name}: {error}')
        rec.update(prompt=prompt, reference=ref, crop=box)
    return name, {**rec, **maps(name)}


def used():
    """The photographs that the pieces of P ask for."""
    want = set()
    for line in P.values():
        for m in line[5].split():
            want.add(line[6].get('swatch', {}).get(m, PHOTO.get(m, m)))
    return sorted(want)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or used()
    if lost := [n for n in names if n not in S]:
        sys.exit(f'No words for: {", ".join(lost)}. Write them into the table SWATCHES of the biome.')
    book = OUT / 'swatches.json'
    known = json.loads(book.read_text(encoding='utf-8')) if book.exists() else {}
    with cf.ThreadPoolExecutor(3) as ex:                                        # three at once: the quota of the account is shared
        for job in cf.as_completed([ex.submit(run, n, '--codex' in sys.argv) for n in names]):
            try:
                name, rec = job.result()
            except Exception as e:
                print('FAILED', type(e).__name__, str(e)[:300], flush=True)
                continue
            known[name] = {**known.get(name, {}), **rec}
            print(name, rec['mean_srgb'], 'border', rec['border_step_over_inner_step'], flush=True)
            book.write_text(json.dumps(known, indent=1), encoding='utf-8')
