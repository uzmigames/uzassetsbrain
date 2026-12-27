"""Is this piece too large for one generation?   python Pipeline/generation/local3d/scale_check.py NAME=METRES[:far] ...   (METRES: its longest side; ends with 1 when one is too large)

The generator sees its picture with the longest side of the object on about 930 pixels, however large the file is. What a pixel covers is the finest relief the high can hold, and the normal map cannot be better than its high.
A tower of 42 m made in one go got 4.6 cm a pixel, and the owner sent it back: its carving was gone; a wall of 8 m gets 0.9 cm.
Limits: 1.0 cm a pixel for what a player can stand beside (9.3 m), 1.5 cm for what is only seen from afar (14 m). Above them the piece is divided where masonry has a joint (string course, capital, plinth, middle axis), and every part gets a picture and a
generation of its own; what repeats round an axis or along a wall is made once."""
import math
import sys

SEEN = 1024 / 1.1                                                                # pixels of the longest side, local3d.cut_out
NEAR, FAR = 1.0, 1.5                                                             # cm a pixel


def cm(metres):
    return 100 * metres / SEEN


def parts(metres, far=False):
    """How many parts the longest side needs; 1 = one generation is enough."""
    return max(1, math.ceil(cm(metres) / (FAR if far else NEAR) - .02))


def report(sizes):
    """sizes: {name: (metres, far)}. The lines of those that are too large."""
    return [f'{n}: {m:g} m in one generation is {cm(m):.1f} cm a pixel, the limit is {FAR if far else NEAR} cm: divide it into {parts(m, far)} parts along its longest side'
            for n, (m, far) in sizes.items() if parts(m, far) > 1]


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    said = report({n: (float(v.split(':')[0]), v.endswith(':far')) for n, v in (a.split('=') for a in sys.argv[1:])})
    print('\n'.join(said) or 'every piece fits into one generation')
    sys.exit(bool(said))
