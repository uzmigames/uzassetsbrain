"""Compose the saved views of a character into one reference board (reference-package skill, step 4).

Each view is cropped to the character's silhouette (pixels that differ from the grey background), scaled so every
figure has the same height, and placed side by side with the soles on one ground line, on one uniform background
through a soft silhouette matte. Nothing is generated or retouched: the character pixels are the saved views, only
cropped and uniformly scaled; only the original background around them is replaced.

python Pipeline/generation/reference_views_board.py OUT.png LABEL=PATH [LABEL=PATH ...]
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FIGURE_H = 1400      # px, figure height (hood top to sole) on the board
GAP = 90             # px between figures
PAD = 70             # px border
LABEL_H = 70         # px label strip above the figures
THRESHOLD = 40       # max channel difference from the fitted background that still counts as background
BAND = 24            # px border band used to fit the background
MIN_RUN = 4          # a row/column needs this many subject pixels to count (drops speckles)


def silhouette_box(rgb):
    """Bounding box of the pixels that differ from a smooth background fitted to the image border (the generated
    backgrounds carry a vignette and a floor gradient, so a single background colour does not work)."""
    a = np.asarray(rgb).astype(np.float32)
    h, w, _ = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    u, v = (xx / w).ravel(), (yy / h).ravel()
    basis = np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], 1)
    band = np.zeros((h, w), bool)
    band[:BAND] = band[-BAND:] = True
    band[:, :BAND] = band[:, -BAND:] = True
    model = np.empty_like(a)
    for c in range(3):
        coef, *_ = np.linalg.lstsq(basis[band.ravel()], a[..., c].ravel()[band.ravel()], rcond=None)
        model[..., c] = (basis @ coef).reshape(h, w)
    mask = np.abs(a - model).max(axis=2) > THRESHOLD
    rows = np.where(mask.sum(axis=1) >= MIN_RUN)[0]
    cols = np.where(mask.sum(axis=0) >= MIN_RUN)[0]
    bg = np.median(a[band], axis=0)
    alpha = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(2))
    return (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1), bg, alpha


def main(out, items):
    figures, record = [], []
    bg_ref = None
    for item in items:
        label, path = item.split('=', 1)
        img = Image.open(path).convert('RGB')
        box, bg, alpha = silhouette_box(img)
        bg_ref = bg if bg_ref is None else bg_ref
        crop = img.crop(box)
        scale = FIGURE_H / crop.height
        size = (round(crop.width * scale), FIGURE_H)
        fig = crop.resize(size, Image.Resampling.LANCZOS)
        matte = alpha.crop(box).resize(size, Image.Resampling.BILINEAR)
        figures.append((label, fig, matte))
        record.append({'label': label, 'source': path, 'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                       'silhouette_box_px': box, 'figure_height_src_px': crop.height, 'scale': round(scale, 4)})
    width = PAD * 2 + sum(f.width for _, f, _ in figures) + GAP * (len(figures) - 1)
    height = PAD * 2 + LABEL_H + FIGURE_H
    board = Image.new('RGB', (width, height), tuple(int(c) for c in bg_ref))
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=34)
    x = PAD
    for label, fig, matte in figures:
        board.paste(fig, (x, PAD + LABEL_H), matte)
        tw = draw.textlength(label, font=font)
        draw.text((x + (fig.width - tw) / 2, PAD), label, fill=(40, 40, 40), font=font)
        x += fig.width + GAP
    ground = PAD + LABEL_H + FIGURE_H
    draw.line([(PAD // 2, ground), (width - PAD // 2, ground)], fill=(150, 150, 150), width=2)
    board.save(out)
    Path(out).with_suffix('.json').write_text(json.dumps({
        'schema': 'reference-board-v1', 'board': str(out), 'board_px': [width, height], 'figure_height_px': FIGURE_H,
        'method': 'silhouette crop per view, uniform scale to a common figure height, soles on one ground line; '
                  'no generation or retouching', 'views': record}, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'board': str(out), 'size': [width, height],
                      'views': [(r['label'], r['silhouette_box_px'], r['scale']) for r in record]}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
