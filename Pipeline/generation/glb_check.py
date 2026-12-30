"""Whether a GLB is whole, said at the moment it is written and not days later by the window.

    python Pipeline/generation/glb_check.py FILE.glb [...]        one line a file: its size in metres and "whole", or what is wrong; exit 1 when one is damaged
    python Pipeline/generation/glb_check.py --sketch FILE.glb [...]      the same for the sketch before a high: also refused with 1 % or more open edges
In a script that writes one, as its last line:
    glb_check.demand(out)                                         raises with the reason and leaves the file where it is

Looked at: the header and its lengths, every view inside the buffer, every accessor inside its view, the same count for all attributes of a primitive (the fault of
2026-12-29: one normal a triangle beside three positions a triangle), and no index beyond the last vertex. glTF is Y up: the size is printed as X, Y, Z, so that a
model that lies on its side is seen in the line. Needs numpy alone."""
import json
import struct
import sys
from pathlib import Path

import numpy as np

WIDTH = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
PARTS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


def parts(file):
    """(the document, the buffer) of a GLB; ValueError when it is none or was cut off."""
    raw = np.memmap(file, np.uint8, 'r') if Path(file).stat().st_size else np.zeros(0, np.uint8)
    if len(raw) < 20 or bytes(raw[:4]) != b'glTF':
        raise ValueError('no GLB')
    length, size, kind = *struct.unpack('<I', bytes(raw[8:12])), *struct.unpack('<II', bytes(raw[12:20]))
    if length > len(raw) or 20 + size > len(raw) or kind != 0x4E4F534A:
        raise ValueError(f'cut off: {len(raw)} of {length} bytes')
    document, at = json.loads(bytes(raw[20:20 + size])), 20 + size
    return document, raw[at + 8:at + 8 + struct.unpack('<I', bytes(raw[at:at + 4]))[0]] if at + 8 <= len(raw) else raw[:0]


def faults(file):
    """What is wrong with the file, one line each; [] when it is whole."""
    try:
        doc, data = parts(file)
    except (OSError, ValueError, struct.error) as exc:
        return [str(exc)]
    out, views, accessors = [], doc.get('bufferViews', []), doc.get('accessors', [])
    if doc.get('buffers') and 'uri' not in doc['buffers'][0] and doc['buffers'][0]['byteLength'] > len(data):
        out.append(f'the buffer has {len(data)} bytes and should have {doc["buffers"][0]["byteLength"]}')
    for i, v in enumerate(views):
        if v.get('byteOffset', 0) + v['byteLength'] > len(data):
            out.append(f'view {i} ends behind the buffer')
    for i, a in enumerate(accessors):
        if 'bufferView' not in a or a['bufferView'] >= len(views):
            continue
        view, own = views[a['bufferView']], WIDTH[a['componentType']] * PARTS[a['type']]
        if a['count'] and a.get('byteOffset', 0) + (a['count'] - 1) * view.get('byteStride', own) + own > view['byteLength']:
            out.append(f'accessor {i} ({a["count"]} x {a["type"]}) is longer than its view')
    if out:
        return out
    for mesh in doc.get('meshes', []):
        for primitive in mesh['primitives']:
            name, counts = mesh.get('name', 'mesh'), {k: accessors[i]['count'] for k, i in primitive['attributes'].items()}
            if len(set(counts.values())) > 1:
                out.append(f'{name}: ' + ', '.join(f'{k} {n}' for k, n in counts.items()) + ': every attribute needs one value a vertex')
            if 'indices' in primitive and (a := accessors[primitive['indices']])['count'] and 'bufferView' in a:
                start = views[a['bufferView']].get('byteOffset', 0) + a.get('byteOffset', 0)
                kind = {1: np.uint8, 2: np.uint16, 4: np.uint32}[WIDTH[a['componentType']]]
                last = int(np.frombuffer(data[start:start + a['count'] * WIDTH[a['componentType']]].tobytes(), kind).max())
                if last >= counts['POSITION']:
                    out.append(f'{name}: index {last} with {counts["POSITION"]} vertices')
    return out


def size(file):
    """X, Y, Z in metres, by the bounds of the positions and without the places of the nodes; None without bounds."""
    doc, _data = parts(file)
    held = [doc['accessors'][p['attributes']['POSITION']] for m in doc.get('meshes', []) for p in m['primitives'] if 'POSITION' in p['attributes']]
    held = [a for a in held if 'min' in a]
    return tuple(float(x) for x in np.max([a['max'] for a in held], 0) - np.min([a['min'] for a in held], 0)) if held else None


def lies(file, form):
    """Whether the model lies on its side: against `form`, a GLB of the same thing that stands, it fits better with its height and its length changed. Two models of
    about the same height and length cannot be told apart: False."""
    own, right = size(file), size(form)
    if not own or not right or min(*own[1:], *right[1:]) <= 0:
        return False
    own, right = (np.log(s[1] / s[2]) for s in (own, right))                    # height to length alone: wool and arms change the width
    return bool(abs(own + right) + .1 < abs(own - right))


def open_edges(file):
    """The share of the edges with one triangle only, 0 to 1: corners in one place are one corner (a file has a corner once for every normal), and a triangle without
    area counts for nothing. 0 without triangles."""
    doc, data = parts(file)
    views, accessors, places, corners, first = doc.get('bufferViews', []), doc.get('accessors', []), [], [], 0

    def column(i, kind, wide):
        a = accessors[i]
        view, own = views[a['bufferView']], np.dtype(kind).itemsize * wide
        start, step = view.get('byteOffset', 0) + a.get('byteOffset', 0), view.get('byteStride') or own
        raw = np.asarray(data[start:start + (a['count'] - 1) * step + own])
        return np.ascontiguousarray(np.lib.stride_tricks.as_strided(raw, (a['count'], own), (step, 1))).view(kind).reshape(a['count'], wide)

    for mesh in doc.get('meshes', []):
        for p in mesh['primitives']:
            if p.get('mode', 4) != 4 or not accessors[p['attributes']['POSITION']]['count'] or 'bufferView' not in accessors[p['attributes']['POSITION']]:
                continue
            place = column(p['attributes']['POSITION'], '<f4', 3)
            index = column(p['indices'], {5121: '<u1', 5123: '<u2', 5125: '<u4'}[accessors[p['indices']]['componentType']], 1)[:, 0] if 'indices' in p else np.arange(len(place))
            places.append(place)
            corners.append(index[:len(index) // 3 * 3].astype(np.int64) + first)
            first += len(place)
    if not places:
        return 0.
    place = np.concatenate(places)
    grid = np.round((place - place.min(0)) / max(float(np.ptp(place, 0).max()), 1e-9) * 1e6).astype(np.int64)     # a millionth of the size
    one = np.unique(grid @ np.array([1 << 42, 1 << 21, 1]), return_inverse=True)[1].reshape(-1)[np.concatenate(corners)].reshape(-1, 3)
    one = one[(one[:, 0] != one[:, 1]) & (one[:, 1] != one[:, 2]) & (one[:, 2] != one[:, 0])]
    edges = np.sort(np.concatenate([one[:, [0, 1]], one[:, [1, 2]], one[:, [2, 0]]]), 1)
    held = np.unique(edges[:, 0] * len(place) + edges[:, 1], return_counts=True)[1]
    return float((held == 1).mean()) if len(held) else 0.


OPEN = .01      # the accepted sketches: War Horse and Llama 0, Hoofed Humanoid .002, Slim Humanoid .008 (2026-12-29); a body of loose planes has far more


def broken_sketch(file, form=None):
    """Why the sketch before a high is not shown, '' for a whole one: damaged, on its side beside `form` (a GLB of the same thing that stands), or full of holes. Open
    planes on purpose (a veil, a wing of one layer) are said in the sketch.json beside it, "open": "why"; an empty reason counts as none."""
    if faults(file):
        return 'is damaged'
    if form and lies(file, form):
        return 'lies on its side'
    share = open_edges(file)
    if share < OPEN:
        return ''
    try:
        meant = json.loads(Path(file).with_name('sketch.json').read_text(encoding='utf8')).get('open')
    except (OSError, ValueError, AttributeError):
        meant = None
    return '' if isinstance(meant, str) and meant.strip() else f'has holes: {share:.0%} of its edges are open'


def demand(file):
    if found := faults(file):
        raise ValueError(f'{file} is damaged: ' + '; '.join(found))
    return file


def main(files):
    sketch, bad = '--sketch' in files, 0
    files = [f for f in files if f != '--sketch']
    for file in files:
        found = faults(file)
        if sketch and not found and (why := broken_sketch(file)):
            found = [why]
        bad += bool(found)
        box = None if found else size(file)
        print(f'{file}: ' + (('REFUSED: ' if sketch else 'DAMAGED: ') + '; '.join(found) if found else 'whole' + (', {:.2f} x {:.2f} x {:.2f} m (X, Y up, Z)'.format(*box) if box else '')))
    return bool(bad)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1:]))
