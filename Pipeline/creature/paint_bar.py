"""python Pipeline/creature/paint_bar.py [FOLDER ...] [--mesh FILE] [--wet]: is a paint as rich as approved ones?

Each FOLDER holds *_BaseColor.png and *_ORM.png of the body. Put your own approved creatures into APPROVED (Family/Name under Creatures/, maps in Final/): they are
printed above for comparison. FLOOR was set on seven approved creatures of hide, scale, bone and leather.
Colour and roughness are split in bands of size (pixels of a 2048 map): fine < 2, middle 2-10, broad 10-50, zones > 50; the number is
the spread (standard deviation, 0-255) of each band. A flat paint is low in `middle` and `broad`. A FOLDER under FLOOR ends with exit code 1.
--mesh FILE (.npz with `uv`, three corners a face, or .glb), for the FOLDERs named: only texels that a face covers are counted, and no band mixes them with the sheet between the pieces.
A sheet of straps needs it: without it the padding and the empty sheet beside narrow pieces count as paint. The approved bodies are measured as before.
--wet, for bare flesh that has to look wet, bloody and sombre: the bands say how much a sheet changes, not where. Three numbers say where (`where`, limits WET): the darkest tenth is really dark, the lightest
tenth is really light (Lab lightness, 0-100), and the shine also lies on the open forms, where a lamp reaches it, and not only down in the folds (roughness against occlusion, high = open forms dry). Hair and dry hide are not held to it.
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
WET = (11.5, 36, .08)      # darkest tenth at most, lightest tenth at least, roughness against occlusion at most; the approved flesh: 4 to 11, 38 to 45, -.41 to .04; two refused dry paints: 14 and 12, 41 and 44, .33 and .15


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


def where(folder, on=None):
    """Lab lightness of the darkest and the lightest tenth, and the correlation of roughness with occlusion."""
    base = sorted(p for p in Path(folder).glob('*_BaseColor.png') if 'Body' in p.name) or sorted(Path(folder).glob('*_BaseColor.png'))
    small = lambda p: Image.open(p).convert('RGB').resize((SIZE // 2, SIZE // 2), Image.BOX)      # noqa: E731
    colour, (ao, rough, _) = small(base[0]), small(str(base[0]).replace('_BaseColor', '_ORM')).split()
    rgb = np.asarray(colour.filter(ImageFilter.GaussianBlur(2)), np.float32) / 255
    y = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4) @ [.2126, .7152, .0722]
    light = np.where(y > .008856, 116 * np.cbrt(y) - 16, 903.3 * y)
    if on is None:
        on = np.asarray(colour.convert('L').filter(ImageFilter.GaussianBlur(25))) > 6
    elif on.shape != light.shape:
        on = on[::2, ::2]
    a, r = np.asarray(ao, np.float32)[on], np.asarray(rough, np.float32)[on]
    dark, pale = np.percentile(light[on], [10, 90])
    return float(dark), float(pale), float(np.corrcoef(a, r)[0, 1]) if a.std() > 0 and r.std() > 0 else 0.


def main(folders):
    folders, low, on = list(folders), False, None
    wet = '--wet' in folders
    if wet:
        folders.remove('--wet')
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
        if wet:
            d, p, g = where(folder, on if own else None); why = [t for t, no in (('no real dark', d > WET[0]), ('no light forms', p < WET[1]), ('the open forms are drier than the folds', g > WET[2])) if no]
            low |= own and bool(why)
            print(f'{"":<44}       darkest tenth {d:4.1f}  lightest {p:4.1f}  roughness against occlusion {g:5.2f}' + ('   DRY OR EVEN: ' + ', '.join(why) if own and why else ''))
    print(f"fine, middle, broad, zones; floor of middle and broad: colour {FLOOR['colour']}, rough {FLOOR['rough']}")
    return int(low)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
