"""One package at a time: a package is a group of pieces that belong together, and it is finished, delivered pictures included, before the next one starts. Three packages at work and none finished is worth nothing.
make_all.py and finish_all.py work on the first package that is not delivered and stop there.
    PROPS_HOME=<biome> python packs.py            what is open and what it still lacks
The packages are the table PACKS of the biome, in the order they are made: {'Building pieces': ['Beam', ...], 'Yard': [...]}. Without it all pieces of P are one package."""
from prop_home import HOME, table
from props import P


def packs():
    return {k: list(v) for k, v in table('PACKS', None).items()} if table('PACKS', None) else {'All pieces': list(P)}


def delivered(n):
    paint, final = HOME / f'Props/{n}/Project/paint/out/{n}_BaseColor.png', HOME / f'Props/{n}/Final/SM_{n}.glb'
    low, making = HOME / f'Props/{n}/Project/packed.npz', HOME / f'Project/local/{n}.making'
    return all(f.is_file() for f in (low, paint, final, HOME / f'Props/{n}/preview.png')) and final.stat().st_mtime >= paint.stat().st_mtime >= low.stat().st_mtime and not making.exists()


def open_pack():
    """(name, its pieces, those that are not delivered), or None when all are."""
    for name, pieces in packs().items():
        if left := [n for n in pieces if not delivered(n)]:
            return name, pieces, left


if __name__ == '__main__':
    for name, pieces in packs().items():
        print(f'{name}: {len(pieces)} pieces, missing:', *([n for n in pieces if not delivered(n)] or ['nothing']))
