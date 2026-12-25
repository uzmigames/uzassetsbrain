"""Project preview image: one picture of where a creature project stands, refreshed as the work moves.

It saves opening folders to see how a project is doing.

  python Pipeline/production/project_preview.py CREATURE

Writes Creatures/<Family>/<Name>/Docs/preview.jpg (at most ~90 KB, so the checklist pane can embed it) and
preview.json (UTC, size, sources). Top: the newest saved assembly board (flat colour, every view). Below: the current
candidate image of every open occurrence (occurrences.py), labelled, so a correction in progress is what is shown.
occurrences.py rebuilds it on every `wip` and `resolve`; run it by hand after any other visible change.
"""
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
WIDTH = 1100
MAX_BYTES = 90_000
IMAGE = ('.png', '.jpg', '.jpeg')


def font(size, bold=False):
    try:
        return ImageFont.truetype(f'C:/Windows/Fonts/{"arialbd" if bold else "arial"}.ttf', size)
    except OSError:
        return ImageFont.load_default()


def assembly_board(creature):
    attempts = sorted((creature / 'Project/Assembly/Stages').glob('*/a*'),
                      key=lambda p: int(p.name[1:]) if p.name[1:].isdigit() else -1)
    for attempt in reversed(attempts):
        for name in ('review/distinct-board-full.png', 'board.png'):
            if (attempt / name).is_file() and (attempt / 'assembly.blend').is_file():
                return attempt / name
    return None


def candidates(creature):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import occurrences
    out = []
    for item in occurrences.state(creature).values():
        if item.get('status') == 'resolved' or not item['candidates']:
            continue
        files = [ROOT / f['path'] for f in item['candidates'][-1]['files']]
        image = next((f for f in files if f.suffix.lower() in IMAGE and f.is_file()), None)
        if image:
            out.append((f"{item['id']} {item.get('piece')}", image))
    return out


def build(creature):
    creature = Path(creature)
    if not creature.is_absolute():
        creature = ROOT / creature
    parts = []
    board = assembly_board(creature)
    if board:
        im = Image.open(board).convert('RGB')
        im = im.resize((WIDTH, max(1, int(im.height * WIDTH / im.width))))
        parts.append(('assembly', im))
    tiles = candidates(creature)
    if not board and not tiles:
        # before its first assembly a project shows the newest runner source boards of each piece (reference beside
        # the generated high), else its reference images (canonical, A-pose views)
        newest = {}
        for path in (creature / 'Project').glob('*/Stages/*/a*/review/source-board-front.png'):
            piece = path.relative_to(creature / 'Project').parts[0]
            if piece not in newest or path.stat().st_mtime > newest[piece].stat().st_mtime:
                newest[piece] = path
        tiles = [(f'{piece} high', path) for piece, path in sorted(newest.items())]
        # and once a piece is painted, the paint boards of its newest attempt
        for piece in newest:
            painted = sorted((creature / 'Project' / piece / 'Stages').glob('*-paint/a*/review/board-*.png'), key=lambda f: f.stat().st_mtime)
            tiles += [(f'{piece} paint {f.stem[6:]}', f) for f in painted if f.parent == painted[-1].parent]
        if not tiles:
            tiles = [(p.stem, p) for p in sorted((creature / 'Concept').glob('*.png')) if 'attempt' not in p.stem][:8]
    tile_w, tile_h = 270, 170
    if tiles:
        per_row = WIDTH // tile_w
        rows = (len(tiles) + per_row - 1) // per_row
        sheet = Image.new('RGB', (WIDTH, rows * (tile_h + 22)), (32, 32, 32))
        d = ImageDraw.Draw(sheet)
        for k, (label, path) in enumerate(tiles):
            im = Image.open(path).convert('RGB')
            im.thumbnail((tile_w - 6, tile_h))
            x, y = (k % per_row) * tile_w, (k // per_row) * (tile_h + 22)
            sheet.paste(im, (x + 3, y + 20))
            d.text((x + 4, y + 2), label, fill=(240, 220, 120), font=font(13))
        parts.append(('candidates', sheet))
    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    head = Image.new('RGB', (WIDTH, 34), (24, 24, 24))
    ImageDraw.Draw(head).text((10, 7), f'{creature.name}  |  preview {stamp}  |  in-progress candidates below',
                              fill='white', font=font(17, True))
    height = head.height + sum(im.height for _, im in parts)
    canvas = Image.new('RGB', (WIDTH, height), (32, 32, 32))
    canvas.paste(head, (0, 0))
    y = head.height
    for _, im in parts:
        canvas.paste(im, (0, y))
        y += im.height
    scale = 1.0
    while True:
        im = canvas if scale == 1.0 else canvas.resize((int(WIDTH * scale), int(height * scale)))
        for quality in (80, 70, 60, 50):
            buffer = io.BytesIO()
            im.save(buffer, 'JPEG', quality=quality, optimize=True)
            if buffer.tell() <= MAX_BYTES:
                break
        if buffer.tell() <= MAX_BYTES or scale < 0.4:
            break
        scale *= 0.85
    out = creature / 'Docs/preview.jpg'
    out.write_bytes(buffer.getvalue())
    record = {'utc': stamp, 'width': im.width, 'height': im.height, 'bytes': buffer.tell(),
              'assembly': board.relative_to(ROOT).as_posix() if board else None,
              'candidates': [(label, p.relative_to(ROOT).as_posix()) for label, p in tiles]}
    (creature / 'Docs/preview.json').write_text(json.dumps(record, indent=1))
    return out, record


if __name__ == '__main__':
    path, record = build(sys.argv[1])
    print('PREVIEW', path.relative_to(ROOT).as_posix(), record['width'], record['height'], record['bytes'])
