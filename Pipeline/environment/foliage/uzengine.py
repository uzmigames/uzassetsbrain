"""The plants of a biome for UzEngine:     python uzengine.py RECIPES.py [Name ...]
Plants/Project/<Name>.npz -> Plants/Final/UzEngine/SM_<Name>.uzmesh, all its levels in one file, and every material once (.uzmat with its .uztexture), a season being another material on the same mesh.
Mesh and maps are cooked by the toolbox (delivery.cook_uzengine, checked against the engine's own headers), one level at a time because it writes only one; here the levels are joined into the table
that the format has for them. What the format has no place for (engine/asset/formats/uzmesh_format.h: position, normal, one UV, tangent): the wind of UV2, the flutter of UV3 and the shade of the crown."""
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

import mesh as M
from make import QUIET, ROOT, looks
from sheet import recipes

TOOL = ROOT / 'Toolbox/out/Release/UzAsset3D.exe'


def steps(levels, high):
    """How small a plant is on the screen, as a share of its height, when each of its levels takes over. Unreal gets the same numbers. A tree of 12 m changes at about 30, 75 and 170 m, a bush at 12 and 40 m, a tuft at 7 and 20 m."""
    return (0., .75, .30, .13) if levels == 4 else (0., .36, .11) if high > 1.2 else (0., .22, .08) if high > .75 else (0., .10, .035)


KEEP = 'v', 'n', 'uv', 'grey', 'sway', 'leaf', 'f', 'm'


def png(file, size=None, keep_alpha=False):
    """In place of mesh.picture: the cook takes nothing but PNG."""
    im = cv2.imread(str(file), cv2.IMREAD_UNCHANGED)
    im = im if keep_alpha else im[..., :3]
    im = cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA) if size else im
    return 'image/png', cv2.imencode('.png', im, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes()


M.picture = lru_cache(None)(png)


def cook(glb, out, textures):
    c = Path(out).with_suffix('.json')
    c.write_text(json.dumps({'schema': 'uzasset.uzengine-cook/1', 'uzpainter_exe': str(ROOT / 'Tools/uzpainter/zig-out/bin/UzPainter.exe'), 'engine_dir': str(ROOT.parent / 'UzEngine/runtime'), 'timeout_s': 900, 'textures': textures}))
    shutil.rmtree(out, ignore_errors=True)
    r = subprocess.run([str(TOOL), 'op', 'delivery.cook_uzengine', '--source', f'mesh={glb}', '--source', f'cook={c}', '--output-dir', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace', creationflags=QUIET)
    if r.returncode or '"diagnostics_pass":true' not in r.stdout:
        raise RuntimeError(f'{glb}: {(r.stdout + r.stderr)[-900:]}')


def read(raw):
    """The parts of a static .uzmesh: submeshes (first vertex, first index, count, material), vertices (n, 48 bytes), indices."""
    magic, version, flags, lods, subs, nv, ni, stride, wide, at_v, at_i = struct.unpack_from('<11I', raw)
    assert (magic, version, flags, stride) == (0x534D5A55, 2, 0, 48), (hex(magic), version, flags, stride)
    table = np.frombuffer(raw, '<u4', subs * 4, 64 + 16 * lods).reshape(-1, 4)
    levels = [struct.unpack_from('<IIIf', raw, 64 + 16 * i) for i in range(lods)]
    return levels, table, np.frombuffer(raw, np.uint8, nv * 48, at_v).reshape(-1, 48), np.frombuffer(raw, '<u2' if wide == 2 else '<u4', ni, at_i).astype(np.uint32)


def joined(files, high):
    """One file out of the files of its levels, each with its own vertices behind those of the level before; laid out as WriteUzMesh of the engine does it."""
    levels, subs, verts, index, nv, ni = [], [], [], [], 0, 0
    for i, f in enumerate(files):
        _, table, v, k = read(f.read_bytes())
        levels.append((i, len(subs), len(table), steps(len(files), high)[i]))
        subs += [(a, b + ni, c, m) for a, b, c, m in table.tolist()]
        verts.append(v)
        index.append(k + nv)
        nv, ni = nv + len(v), ni + len(k)
    wide = 2 if nv <= 65535 else 4
    up = lambda x: (x + 63) // 64 * 64                                       # noqa: E731
    at_v = up(64 + 16 * (len(levels) + len(subs)))
    at_i = up(at_v + 48 * nv)
    out = bytearray(at_i)
    struct.pack_into('<16I', out, 0, 0x534D5A55, 2, 0, len(levels), len(subs), nv, ni, 48, wide, at_v, at_i, 0, 0, 0, 0, 0)
    for i, row in enumerate(levels):
        struct.pack_into('<IIIf', out, 64 + 16 * i, *row)
    for i, row in enumerate(subs):
        struct.pack_into('<4I', out, 64 + 16 * (len(levels) + i), *row)
    out[at_v:at_v + 48 * nv] = np.concatenate(verts).tobytes()
    return bytes(out) + np.concatenate(index).astype('<u2' if wide == 2 else '<u4').tobytes()


def plant(job):
    book, name, final, work = job
    z = np.load(final.parent / f'Project/{name}.npz')
    want, got, files = [], [], []
    for i in range(int(z['levels'])):
        p = {k: z[f'{k}{i}'] for k in KEEP}
        glb, out = work / f'{name}_{i}.glb', work / f'{name}_{i}'
        M.glb(glb, {f'SM_{name}': p}, [{**m, 'size': 64} for m in looks(book, book.GROWN[name], book.SEASONS[0])])      # its maps are cooked once for all, below
        cook(glb, out, False)
        files.append(out / f'SM_{name}.uzmesh')
        want.append(int(sum((p['m'] == m).sum() * (2 if m == 0 else 1) for m in np.unique(p['m']))))      # the back of a leaf has faces of its own
        got.append(int(read(files[-1].read_bytes())[1][:, 2].sum()) // 3)
    assert want == got, (name, want, got)
    file = final / f'UzEngine/SM_{name}.uzmesh'
    file.write_bytes(joined(files, np.ptp(z['v0'][:, 2])))
    levels, subs, v, k = read(file.read_bytes())
    count = [int(subs[a:a + n, 2].sum()) // 3 for _, a, n, _ in levels]
    assert count == want and k.max() < len(v), (name, count)
    size = np.ptp(np.ascontiguousarray(v[:, :12]).view('<f4').reshape(-1, 3), 0)[[1, 0, 2]] / 100                      # the engine: X = depth, Y = -side, centimetres
    whole = np.ptp(np.concatenate([z[f'v{i}'] for i in range(len(want))]), 0)
    assert np.abs(size - whole).max() < 2e-3, (name, size, whole)
    return name, count, size


def main():
    book = recipes(sys.argv[1])
    names, final = sys.argv[2:] or list(book.GROWN), Path(book.OUT).parent
    out, work = final / 'UzEngine', final.parents[1] / 'Temp/foliage-unreal/cook'
    out.mkdir(exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    t = time.time()
    with ThreadPoolExecutor(6) as pool:
        for name, count, size in pool.map(plant, [(book, n, final, work) for n in names]):
            print(f'{name:18} triangles {count}  metres {size.round(2).tolist()}', flush=True)
    print(f'meshes {len(names)} {time.time() - t:.0f} s', flush=True)
    if len(sys.argv) > 2:
        return
    every = {m['name']: m for n in names for s in book.SEASONS for m in looks(book, book.GROWN[n], s)}
    leaf = {'v': np.array([[0, 0, 0], [.1, 0, 0], [0, 0, .1]]), 'n': np.tile([0, -1., 0], (3, 1)), 'uv': np.array([[0, 1], [1, 1], [0, 0.]]), 'grey': np.ones((3, 1)), 'sway': np.zeros((3, 2)), 'leaf': np.zeros((3, 2)), 'f': np.array([[0, 1, 2]]), 'm': np.array([0])}

    def maps(m):
        glb = work / f'{m["name"]}.glb'
        M.glb(glb, {'SM_One': leaf}, [{k: v for k, v in m.items() if k != 'size'}])                                    # at full size
        cook(glb, work / m['name'], True)
        for f in (work / m['name']).glob('M_*.uz*'):
            shutil.copy2(f, out / f.name)
        return m['name'], sorted(f.name for f in (work / m['name']).glob('M_*.uz*'))
    with ThreadPoolExecutor(2) as pool:
        for name, files in pool.map(maps, every.values()):
            print(name, files, flush=True)
    dark = sorted(out.glob('*_emissive.uztexture'), key=lambda f: f.stat().st_size)                                   # the cook gives every material a black picture of its own for the light it does not give: the smallest serves all
    assert all(len({raw[i:i + 16] for i in range(len(raw) - 16 * 1024, len(raw) - 64, 16)}) == 1 for raw in (f.read_bytes() for f in dark))
    for u in out.glob('*.uzmat'):
        u.write_text(u.read_text(encoding='utf8').replace(f'"{u.stem}_emissive.uztexture"', f'"M_{book.NAME}_Black.uztexture"'), encoding='utf8', newline='')
    shutil.copy2(dark[0], out / f'M_{book.NAME}_Black.uztexture')
    for f in dark:
        f.unlink()
    seen = {}
    for f in sorted(out.glob('*.uztexture'), key=lambda f: (len(f.name), f.name)):                                    # a season has the relief of the first one: the same picture lies there once
        first = seen.setdefault(hashlib.sha256(f.read_bytes()).hexdigest(), f)
        if first is not f:
            for u in out.glob('*.uzmat'):
                u.write_text(u.read_text(encoding='utf8').replace(f'"{f.name}"', f'"{first.name}"'), encoding='utf8', newline='')
            f.unlink()
    for u in out.glob('*.uzmat'):
        assert all((out / e['stringParams']['texturePath']).is_file() for e in json.loads(u.read_text(encoding='utf8'))['expressions'] if e['type'] == 'TextureSample'), u
    print(f'all {time.time() - t:.0f} s, {sum(f.stat().st_size for f in out.iterdir()) / 2**20:.0f} MB')


if __name__ == '__main__':
    main()
