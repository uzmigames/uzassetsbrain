"""Small parts of a live set (compose.py): the corner of a mesh, the kind of a piece, the relief of a tiling surface, a picture written aside."""
import os
import struct
import zlib

import numpy as np

VERTEX = np.dtype([('at', '<f4', 3), ('normal', '<i2', 4), ('uv', '<u2', 2), ('light', '<f2', 4), ('a', 'u1', 4), ('b', 'u1', 4)])


def settle(aside, path):
    """Give a file that several pictures share its name, unless another export has just made the same one and is reading it."""
    try:
        os.replace(aside, path)
    except PermissionError:
        if not path.is_file():
            raise
        aside.unlink()


def png(path, pixels):
    """8 bits a channel, 3 or 4 of them, top row first. Written aside and moved, because two pictures may be exported at once."""
    h, w, c = pixels.shape
    rows = np.concatenate([np.zeros((h, 1), 'u1'), pixels.astype('u1').reshape(h, -1)], 1).tobytes()
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))   # noqa: E731
    aside = path.with_name(f'{path.name}.{os.getpid()}')
    path.parent.mkdir(parents=True, exist_ok=True)
    aside.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 1)) + chunk(b'IEND', b''))
    settle(aside, path)


def relief(height, rough=None):
    """The slopes of a tiling height, the height and the roughness in one picture; and how steep its white is (height per tile)."""
    n = height.shape[0]
    du, dv = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * n / 2, (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * n / 2
    steep = float(np.percentile(np.abs(du), 99.7))
    out = np.stack([.5 + du / steep / 2, .5 + dv / steep / 2, height, rough if rough is not None else np.ones_like(height)], -1)
    return (np.clip(out, 0, 1) * 255 + .5).astype('u1')[::-1], steep


def grain(n=1024, base=32, octaves=5, roughness=.66, seed=4):
    """Tiling noise with `base` bumps along its edge: a field of random slopes would do, waves of random phase are shorter to write."""
    rng = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.rfftfreq(n, 1 / n), indexing='ij')
    f = np.hypot(fx, fy)
    power = np.where((f > base * .5) & (f < base * 2 ** octaves), (np.maximum(f, 1) / base) ** (np.log2(roughness) - 1), 0) * np.minimum(1, (f / base) ** 2)
    h = np.fft.irfft2(power * np.exp(2j * np.pi * rng.random(f.shape)), s=(n, n))
    return np.clip(.5 + h / h.std() * .15, 0, 1).astype('f4')


def kind_of(mesh):
    name = mesh.materials[0].name.split('.')[0]
    if name.startswith('Rock'):
        return 'rock'
    if name.startswith('Crust '):
        return 'crust'
    if name.startswith('Creature'):
        return 'model'
    return {'Lava': 'melt', 'Stand-in': 'standin', 'Leaf': 'standin', 'Sparks': 'ember', 'Flakes': 'ash'}.get(name, 'prop')
