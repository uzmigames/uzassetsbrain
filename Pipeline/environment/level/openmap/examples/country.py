"""An example: a small country of 2 x 2 km, for the scripts of Pipeline/environment/level/openmap/. Copy it to <Environments/Name>/Project/map/country.py and put your own land into it.

What the scripts read from here (blocks.py, walk.py, look.py, view.py, plan.py):
  BASE, STOREY      height of the lowest storey and of every one above it, metres (24 m = six steps of 4 m)
  REGIONS           name: (anchor points that keep its shape, its colour on the map)
  PLACES            name: (region, x, y, radius of its level ground, its storey or None for the height it has, what happens there)
  ENTRY             gates: where the roads leave the map, on its border
  ROADS             name: (width, the places and points it joins, in order). ('span', place): the last stretch is a bridge
  design()          the shape of the land: height, water (1 lake or river, 2 pools, 3 melt), masks 0..1 (`wall`, 0 in the country and 1 at its edge, and one for every region), mountains
Optional: ROCK, ROAD, WATER, HAZE (colours, look.py and view.py), VIEWS (cameras, plan.py).
Every field has N x N points, one every 4 m. Metres, X east, Y north, Z up, origin in the middle."""
from pathlib import Path

import numpy as np

import terrain

terrain.size(1024., Path(__file__).resolve().parent)
from terrain import *   # noqa: E402,F403   N, X, Y, HALF, CELL, UNIT, STEP, noise, ss, lerp, along, beside ... for this size

BASE, STOREY = 30., 24.
REGIONS = {
    'Low Meadow': ([(0, -500), (-450, -250), (400, -300)], (112, 124, 74)),
    'High Heath': ([(0, 500), (450, 350), (-400, 450)], (134, 112, 96)),
}
PLACES = {
    'Ford': ('Low Meadow', 40, -560, 45, 0, 'first camp beside the road'),
    'Mill': ('Low Meadow', 420, -180, 40, 1, 'a mill over the lake; quest'),
    'Old Tower': ('High Heath', -330, 330, 40, 2, 'a ruin on the edge of the heath: one sees the whole meadow from it'),
    'Shepherds Rest': ('High Heath', 380, 470, 45, 3, 'huts on the highest ground; settlement'),
}
ENTRY = {'South': (0, -1024), 'North': (150, 1024)}
ROADS = {
    'Main Road': (6, [ENTRY['South'], 'Ford', 'Mill', 'Shepherds Rest', ENTRY['North']]),
    'Tower Path': (4, ['Ford', 'Old Tower', 'Shepherds Rest']),
}
LAKE = (-170, -170, 190, 120)                            # middle and half axes
VIEWS = {'Gate': ((0, -900), 3, 'Ford', 10, 75), 'Tower': ('Old Tower', 12, 'Ford', 0, 75), 'Mill': ('Mill', 3, (-170, -170), 0, 75)}   # from where, metres up, towards what, metres over it, angle of view


def regions():
    """The weight of every region in every cell: near a border two of them share it, and the border winds."""
    wx, wy = X + noise(11, 500, 4, .55) * 90, Y + noise(12, 500, 4, .55) * 90
    d = np.stack([np.min([np.hypot(wx - a, wy - b) for a, b in spots], 0) for spots, _colour in REGIONS.values()])
    w = np.exp(-(d - d.min(0)) / 60)
    return w / w.sum(0)


def design():
    share = dict(zip(REGIONS, regions()))
    # the great shape as a number of storeys: it rises to the north, with waves of its own
    f = .5 + 3.0 * ss(-650, 620, Y + noise(1, 700, 3) * 170) + .55 * noise(2, 420, 3) + share['High Heath'] * .35 * noise(3, 260, 2)
    # the edge: 0 in the country, 1 at the border; a gate is a valley right through the mountains, not a notch in their edge
    wall = ss(330, 40, HALF - np.maximum(np.abs(X), np.abs(Y)) + noise(4, 420, 4) * 70)
    for x, y in ENTRY.values():
        wall *= ss(50, 190, np.hypot(X - x, np.maximum(np.abs(Y - y) - 330, 0)) + noise(5, 160, 2) * 18)
    for _region, x, y, wide, _storey, _what in PLACES.values():
        wall *= ss(wide + 20, wide + 160, np.hypot(X - x, Y - y))
    # water cuts its valleys down to the lake
    x, y, a, b = LAKE
    basin = np.hypot((X - x) / a, (Y - y) / b) + noise(6, 200, 3) * .12
    before = gaussian_filter(BASE + STOREY * f + wall * 110, 2)[::4, ::4]
    strength = (.020 + .030 * wall) * ss(.9, 1.6, basin)
    cut, _area = kept(before, strength[::4, ::4], 7, (basin < 1)[::4, ::4])
    r, c = np.mgrid[0:N, 0:N].astype(np.float32) / 4
    f += map_coordinates(gaussian_filter(cut - before, 1.2), [r, c], order=2, mode='nearest').astype(np.float32) / STOREY
    f = np.clip(f, .3, 4.4)
    for _region, x, y, wide, storey, _what in PLACES.values():            # a place lies in the middle of its storey, with room round it
        if storey is not None:
            f = lerp(f, storey + .5, ss(wide * 1.5 + 110, wide * 1.5 + 20, np.hypot(X - x, Y - y) + noise(7, 200, 3) * 25))
    f = gaussian_filter(f, 4)
    # wide terraces of 4 m, like a rice field, and between two storeys a cliff here (`sheer` near 1) and a stair of fields there (near 0)
    sheer = .92 * ss(-.45, .25, noise(8, 420, 2))
    z = BASE + STOREY * lerp(f - .5, np.floor(f), sheer) + 5 * noise(9, 300, 3)
    z += wall_cliff(wall, .16, 40.) + wall_cliff(wall, .30, 32.)         # both where the land is still made of blocks (blocks.BLOCKS)
    # the lake
    x, y, a, b = LAKE
    z = lerp(z, np.minimum(z, BASE - 6 + 10 * ss(.6, 1.05, basin)), ss(1.35, 1.0, basin))
    water = np.where(basin < 1, 1, 0).astype(np.uint8)
    # level ground for the places
    for _region, x, y, wide, storey, _what in PLACES.values():
        far = np.hypot(X - x, Y - y) + noise(10, 70, 3) * wide * .13
        flat = BASE + STOREY * storey if storey is not None else float(np.median(z[far < wide * .8]))
        z = lerp(z, STEP * round((flat - 2) / STEP) + 2, ss(wide * 1.7 + 10, wide * 1.05 + 6, far))
    # behind the cliffs of the edge, mountains: ribs and chutes, 54 degrees at most
    high = z + ss(.34, 1., wall) ** 1.15 * (30 + 190 * ridged(600, 700, 5))
    steep = ss(.42, .95, np.hypot(*np.gradient(gaussian_filter(high, 3), CELL))) * ss(.30, .50, wall)
    high = gentle(chutes(gentle(high, wall), steep, drops=60_000), wall)
    return z.astype(np.float32), water, {**share, 'wall': wall}, high.astype(np.float32)
