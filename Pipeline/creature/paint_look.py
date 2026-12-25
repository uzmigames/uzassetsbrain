"""python Pipeline/creature/paint_look.py WORKDIR [--size 1300] [--final] [VIEW ...]: renders the exported maps of the open paint attempt on the low into WORKDIR/work/look.
lane.json (uz_paint.py) also gives low (low.blend) and views (table of paint_views_blender.py). --final renders every view and writes the pictures of the
attempt: review/board-overview.png (lit), review/basecolor-overview.png (unlit) and the close views."""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
sys.path.insert(0, str(HERE)); from sheet import sheet


def render(low, maps, table, out, size, views=()):
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    r = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '2', '--python', str(HERE / 'paint_views_blender.py'), '--', '--low', str(low), '--maps', str(maps), '--table', str(table), '--out', str(out),
                        '--size', str(size), *(['--views', *views] if views else [])], env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
    if r.returncode: raise SystemExit((r.stdout + r.stderr)[-2000:])
    print(*[x for x in r.stdout.splitlines() if x.startswith(('RENDER', 'DEVICE'))], sep='\n')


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
