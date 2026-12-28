"""python Pipeline/creature/paint_bar.py [FOLDER ...] [--mesh FILE]: is a paint as rich as approved ones?

Each FOLDER holds *_BaseColor.png and *_ORM.png of the body. Put your own approved creatures into APPROVED (Family/Name under Creatures/, maps in Final/): they are
printed above for comparison. FLOOR was set on seven approved creatures of hide, scale, bone and leather.
Colour and roughness are split in bands of size (pixels of a 2048 map): fine < 2, middle 2-10, broad 10-50, zones > 50; the number is
the spread (standard deviation, 0-255) of each band. A flat paint is low in `middle` and `broad`. A FOLDER under FLOOR ends with exit code 1.
--mesh FILE (.npz with `uv`, three corners a face, or .glb), for the FOLDERs named: only texels that a face covers are counted, and no band mixes them with the sheet between the pieces.
A sheet of straps needs it: without it the padding and the empty sheet beside narrow pieces count as paint. The approved bodies are measured as before.
It finds flat paint, it does not prove a good one: noise raises a number too. The judge is the picture beside the concept and the approved ones.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[2]
APPROVED = []       # your own, such as 'Animals/Ox'
FLOOR = {'colour': (7, 11), 'rough': (10, 15)}      # middle, broad: a little under the lowest approved one (a smooth shell: colour 7.5 and 12.3)
SIZE = 2048


def bands(image, mask):
    a = [np.asarray(image, np.float32)] + [np.asarray(image.filter(ImageFilter.GaussianBlur(r)), np.float32) for r in (2, 10, 50)]
    return [float((a[i] - a[i + 1])[mask].std()) for i in range(3)] + [float(a[3][mask].std())]


def covered(mesh):
    """The texels of the sheet under the faces of a mesh (all of its UV on one sheet)."""
    if str(mesh).endswith('.npz'):
        uv = np.load(mesh)['uv'].reshape(-1, 3, 2).astype(float)
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from eyes import load, values
        doc, blob = load(mesh); uv = []
        for q in (q for m in doc['meshes'] for q in m['primitives']):
            t = np.asarray(values(doc, blob, q['attributes']['TEXCOORD_0']), float); i = np.asarray(values(doc, blob, q['indices'])).astype(int).ravel()
            uv.append(t[i].reshape(-1, 3, 2) * [1, -1] + [0, 1])                # the V of a GLB runs down
        uv = np.concatenate(uv)
    sheet = Image.new('L', (SIZE, SIZE)); draw = ImageDraw.Draw(sheet)
    for t in uv * [SIZE, -SIZE] + [-.5, SIZE - .5]:
        draw.polygon([tuple(q) for q in t], fill=1)
    return np.asarray(sheet.filter(ImageFilter.MinFilter(3))) > 0      # the outermost texel of a piece may be half empty


def bands_on(image, on):
    """The bands of the covered texels alone: every blur is a mean over covered texels, so that a strap is not compared with the empty sheet beside it."""
    from scipy.ndimage import gaussian_filter
    x, w = np.asarray(image, np.float32), on.astype(np.float32)
    a = [x] + [gaussian_filter(x * w, r, truncate=3) / np.maximum(gaussian_filter(w, r, truncate=3), 1e-6) for r in (2, 10, 50)]
    return [float((a[i] - a[i + 1])[on].std()) for i in range(3)] + [float(a[3][on].std())]


def measure(folder, on=None):
    base = sorted(p for p in Path(folder).glob('*_BaseColor.png') if 'Body' in p.name) or sorted(Path(folder).glob('*_BaseColor.png'))
    if not base:
        return None
    colour = Image.open(base[0]).convert('RGB'); native = colour.size[0]
    colour = colour.resize((SIZE, SIZE), Image.BOX).convert('L')
    rough = Image.open(str(base[0]).replace('_BaseColor', '_ORM')).convert('RGB').resize((SIZE, SIZE), Image.BOX).split()[1]
    if on is not None:
        return native, bands_on(colour, on), bands_on(rough, on)
    mask = np.asarray(colour.filter(ImageFilter.GaussianBlur(50))) > 6
    return native, bands(colour, mask), bands(rough, mask)


def main(folders):
    folders, low, on = list(folders), False, None
    if '--mesh' in folders:
        i = folders.index('--mesh'); on = covered(folders[i + 1]); del folders[i:i + 2]
        print(f'{on.mean():.1%} of the sheet is covered by the mesh, only that is counted')
    for name in APPROVED + folders:
        own = name in folders; folder = Path(name) if own else ROOT / 'Creatures' / name / 'Final/master'
        if not own and not folder.is_dir():
            folder = folder.parent
        m = measure(folder, on if own else None)
        if m is None:
            print(f'{name}: no BaseColor in {folder}'); low |= own; continue
        native, c, r = m; bad = own and (c[1] < FLOOR['colour'][0] or c[2] < FLOOR['colour'][1] or r[1] < FLOOR['rough'][0] or r[2] < FLOOR['rough'][1]); low |= bad
        if own and native < 4096:
            low = True; print(f'  map of {native}: the standard is 4096')
        print(f'{name[-44:]:<44} {native}  colour ' + ' '.join(f'{v:5.1f}' for v in c) + '   rough ' + ' '.join(f'{v:5.1f}' for v in r) + ('   FLAT: under the floor' if bad else ''))
    print(f"fine, middle, broad, zones; floor of middle and broad: colour {FLOOR['colour']}, rough {FLOOR['rough']}")
    return int(low)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
