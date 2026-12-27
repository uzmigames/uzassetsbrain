"""python Pipeline/creature/paint_look.py WORKDIR [--size 1300] [--final] [VIEW ...]: pictures of the exported maps of the open paint attempt on the low, drawn by UzCatalog without a window, into WORKDIR/work/look.
lane.json (uz_paint.py) also gives low (low.blend; a .uzsource or an .fbx of low_fbx.py is read faster) and views (table of check_views.py). --final draws every view and writes the pictures of the
attempt: review/board-overview.png (lit), review/basecolor-overview.png (unlit) and the close views."""
import argparse, json, shutil, sys, tempfile
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE)); import check_views, low_fbx; from sheet import sheet


def render(low, maps, table, out, size, views=()):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out, prefix='.low-') as work:
        model = Path(low)
        if model.suffix.lower() != '.fbx': model = Path(work) / 'low.fbx'; low_fbx.low(low, model)
        print(*[f'RENDER {name}' for name in check_views.painted(model, maps, table, out, size, views)], sep='\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('work'); p.add_argument('views', nargs='*'); p.add_argument('--size', type=int, default=1300); p.add_argument('--final', action='store_true'); a = p.parse_args()
    work = Path(a.work).resolve(); L = json.loads((work / 'lane.json').read_text(encoding='utf-8')); out, table, attempt = work / 'work/look', ROOT / L['views'], ROOT / L['attempt']
    render(ROOT / L['low'], attempt / 'maps', table, out, a.size, () if a.final else a.views)
    if a.final:
        review = attempt / 'review'; review.mkdir(exist_ok=True); names = list(json.loads(table.read_text(encoding='utf-8'))); whole = [n for n in names if not n.startswith('close')]
        for tag in ('board', 'basecolor'): sheet([Image.open(out / f'{tag}-{n}.png').convert('RGB') for n in whole], 1000, 3).save(review / f'{tag}-overview.png')
        for n in names:
            if n.startswith('close'): shutil.copy2(out / f'{n}.png', review / f'{n}.png')
        print('REVIEW', sorted(q.name for q in review.glob('*.png')))
