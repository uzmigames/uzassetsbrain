"""The preview.png of finished pieces, from the front right and a little above.     PROPS_HOME=<biome> python publish.py [Name ...]        (none named: every piece whose Final/ is newer than its preview)
A piece that lies on a roof or a floor is stood on a slope for its picture, as in its concept: table SLOPE of the biome, {piece: degrees}; the piece itself is not touched.
Look at <biome>/Temp/published.jpg, which has them side by side, before anybody is told: a wrong piece shows here."""
import json
import math
import struct
import subprocess
import sys

import cv2
import numpy as np

from prop_home import HOME, UZCATALOG, table

SLOPE = table('SLOPE', {})
(HOME / 'Temp').mkdir(exist_ok=True)


def sloped(glb, degrees, out):
    d = glb.read_bytes()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    scene = j['scenes'][j.get('scene', 0)]
    half = math.radians(degrees) / 2
    j['nodes'].append({'children': scene['nodes'], 'rotation': [math.sin(half), 0, 0, math.cos(half)]})
    scene['nodes'] = [len(j['nodes']) - 1]
    t = json.dumps(j, separators=(',', ':')).encode()
    t += b' ' * (-len(t) % 4)
    rest = d[20 + n:]
    out.write_bytes(struct.pack('<4sII', b'glTF', 2, 20 + len(t) + len(rest)) + struct.pack('<I4s', len(t), b'JSON') + t + rest)
    return out


names = sys.argv[1:]
if not names:
    for f in sorted(HOME.glob('Props/*/Final/SM_*.glb')):
        p = f.parents[1] / 'preview.png'
        if not p.exists() or p.stat().st_mtime < f.stat().st_mtime:
            names.append(f.parents[1].name)
board = []
for n in names:
    glb, out = HOME / f'Props/{n}/Final/SM_{n}.glb', HOME / f'Props/{n}/preview.png'
    if n in SLOPE:
        glb = sloped(glb, SLOPE[n], HOME / f'Temp/SM_{n}.glb')
    r = subprocess.run([str(UZCATALOG), '--model', str(glb), '--side', 'quarter', '--size', '1200x1200', '--screenshot', str(out)], capture_output=True, text=True, creationflags=0x08000000)
    assert r.returncode == 0, r.stderr[-300:]
    if n in SLOPE:
        glb.unlink()
    a = cv2.resize(cv2.imread(str(out)), (480, 480), interpolation=cv2.INTER_AREA)
    cv2.putText(a, n, (8, 22), 0, .6, (255, 255, 255), 1, cv2.LINE_AA)
    board.append(a)
if board:
    board += [np.zeros_like(board[0])] * (-len(board) % 5)
    cv2.imwrite(str(HOME / 'Temp/published.jpg'), np.vstack([np.hstack(board[i:i + 5]) for i in range(0, len(board), 5)]))
print('PUBLISHED', *names)
