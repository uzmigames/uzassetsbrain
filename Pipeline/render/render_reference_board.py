"""Compose reference/render detail pairs without color changes or perspective warps.

python render_reference_board.py --reference ref.png --render preview.png \
    --regions regions.json --output board.png [--render-label "Candidate"]

Regions use normalized xyxy boxes with upper-left origin. Each corresponding
pair must have the same normalized width/height. This keeps relative scale
across different input resolutions; it does not register different geometries.
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--render', type=Path, required=True)
    parser.add_argument('--regions', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--render-label', default='Render')
    args = parser.parse_args()
    spec = json.loads(args.regions.read_text(encoding='utf-8-sig'))
    if spec.get('format') != 'reference-regions/1':
        raise ValueError('Unsupported regions format')
    source = [Image.open(path).convert('RGB') for path in (args.reference, args.render)]
    if abs(source[0].width / source[0].height - source[1].width / source[1].height) > 1e-3:
        raise ValueError('Input frames must have matching aspect ratios')
    rows = spec['regions']
    cell_width, cell_height, header = 640, 350, 42
    board = Image.new('RGB', (2 * cell_width, len(rows) * (cell_height + header)), (40, 40, 40))
    draw = ImageDraw.Draw(board)
    try:
        font = ImageFont.truetype('arial.ttf', 22)
    except OSError:
        font = ImageFont.load_default(size=22)
    for index, row in enumerate(rows):
        boxes = [row[key] for key in ('reference', 'render')]
        for box in boxes:
            if len(box) != 4 or not all(0 <= v <= 1 for v in box) or box[2] <= box[0] or box[3] <= box[1]:
                raise ValueError(f'Invalid box: {row["key"]}')
        dimensions = [(box[2] - box[0], box[3] - box[1]) for box in boxes]
        if any(abs(a - b) > 1e-5 for a, b in zip(*dimensions)):
            raise ValueError(f'Paired box dimensions differ: {row["key"]}')
        aspect = source[0].width / source[0].height
        normalized_width, normalized_height = dimensions[0]
        scale = min((cell_width - 24) / (normalized_width * aspect),
                    (cell_height - 18) / normalized_height)
        size = (round(normalized_width * aspect * scale), round(normalized_height * scale))
        y = index * (cell_height + header)
        for column, (image, box) in enumerate(zip(source, boxes)):
            label = 'Referencia' if column == 0 else args.render_label
            draw.text((column * cell_width + 12, y + 8), f'{index + 1}. {row["label"]} | {label}', font=font, fill='white')
            pixels = tuple(v * (image.width if i % 2 == 0 else image.height) for i, v in enumerate(box))
            # Floating-point source boxes keep the requested common scale exact.
            crop = image.resize(size, Image.Resampling.LANCZOS, box=pixels)
            board.paste(crop, (column * cell_width + (cell_width - size[0]) // 2,
                               y + header + (cell_height - size[1]) // 2))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    board.save(args.output)
    print(json.dumps({'output': str(args.output), 'pixels': board.size, 'regions': len(rows)}))


if __name__ == '__main__':
    main()
