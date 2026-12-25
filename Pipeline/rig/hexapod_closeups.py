"""Two sheets a reviewer can read, cut from the clip sheets of hexapod_anim_stage.py (anim-<clip>.png: a title, then twelve frames in side view over
the same twelve in three-quarter view) without a new render:

  python Pipeline/rig/hexapod_closeups.py DIR/anim/review [--head idle_look,turn_left,turn_right] [--whole attack_explode]

close-head.jpg: the head and the front legs of the three-quarter view, at the size they were rendered in, all twelve frames of each clip.
close-whole.jpg: the whole creature in the three-quarter view. Both are at most 1024 px wide and tall, so run.py sends them as they are."""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

TITLE, TILE, FRAMES = 24, (400, 300), 12
HEAD = (70, 124, 240, 264)          # of a three-quarter tile, in pixels


def sheet(folder, clips, box, size, across, out):
    rows = -(-FRAMES // across)
    board = Image.new('RGB', (across * size[0], len(clips) * (rows * size[1] + 18)), (40, 40, 44))
    draw = ImageDraw.Draw(board)
    for c, clip in enumerate(clips):
        with Image.open(folder / f'anim-{clip}.png') as image:
            source = image.convert('RGB')
        if source.size != (FRAMES * TILE[0], TITLE + 2 * TILE[1]):
            raise SystemExit(f'anim-{clip}.png is {source.size}: not twelve frames in two views')
        top = c * (rows * size[1] + 18)
        draw.text((6, top + 3), f'{clip}: the twelve frames of its sheet, left to right, top to bottom', fill=(240, 240, 240))
        for i in range(FRAMES):
            x, y = i * TILE[0], TITLE + TILE[1]
            tile = source.crop((x + box[0], y + box[1], x + box[2], y + box[3])).resize(size, Image.Resampling.LANCZOS)
            board.paste(tile, (i % across * size[0], top + 18 + i // across * size[1]))
    if max(board.size) > 1024:
        raise SystemExit(f'{out.name} is {board.size}: over 1024 pixels, leave a clip out')
    board.save(out, 'JPEG', quality=88, optimize=True)
    return f'{out} {board.size} {out.stat().st_size} bytes'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('folder', type=Path)
    p.add_argument('--head', default='idle_look,turn_left,turn_right')
    p.add_argument('--whole', default='attack_explode')
    a = p.parse_args()
    print(sheet(a.folder, a.head.split(','), HEAD, (HEAD[2] - HEAD[0], HEAD[3] - HEAD[1]), 6, a.folder / 'close-head.jpg'))
    print(sheet(a.folder, a.whole.split(','), (0, 0, *TILE), (256, 192), 4, a.folder / 'close-whole.jpg'))


if __name__ == '__main__':
    main()
