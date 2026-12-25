"""python Pipeline/creature/sheet.py OUT.jpg|png WIDTH COLUMNS [--concept IMAGE] IMAGE ...: images of one width in a grid; "@x0,y0,x1,y1" is a crop of the concept"""
import sys
from PIL import Image


def sheet(images, width, columns):
    T = [im.resize((width, round(im.height * width / im.width)), Image.LANCZOS) for im in images]
    rows = [T[i:i + columns] for i in range(0, len(T), columns)]; hs = [max(t.height for t in r) for r in rows]; S = Image.new('RGB', (columns * width, sum(hs))); y = 0
    for r, h in zip(rows, hs):
        for i, t in enumerate(r): S.paste(t, (i * width, y))
        y += h
    return S


if __name__ == '__main__':
    out, w, cols, *names = sys.argv[1:]; concept = None
    if names[0] == '--concept': concept = Image.open(names[1]).convert('RGB'); names = names[2:]
    S = sheet([concept.crop([int(v) for v in n[1:].split(',')]) if n[0] == '@' else Image.open(n).convert('RGB') for n in names], int(w), int(cols)); S.save(out, **({'quality': 88} if out.endswith('.jpg') else {}))
