"""UV of the low by UzPainter: python Pipeline/creature/uz_uv.py LOW.npz OUT_DIR PACKED.npz UV.json   (LOW.npz: co, tri, part, names, mat; one name per physical part)
Writes OUT_DIR/in/low.glb and parts.json, runs `UzPainter.exe uv unwrap`, reads the UV back in the same face order into PACKED.npz (v up, as Blender) and checks that positions and faces did not change.
UV.json: {"rules": [{"part": "claw*", "density": 1.4, "up": [x, y, z], "seen_from": [x, y, z], "outward": true, "cuts": n, "open_borders": n}, ...]}. Every key of a part comes from the first rule that matches its name and has that key;
  directions in Blender axes (z up, front -y); "outward" gives the x of seen_from the sign of the side the part lies on. Without a rule: density 1, up and seen_from +z. The other keys go to UzPainter as they are (sheet, gap_px, border_px, stretch, limits: src/uv/UV.md of UzPainter)."""
import fnmatch, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
sys.path.append(str(Path(__file__).resolve().parents[1] / 'panel'))
try: import now; now.sign(sys.argv[2], 'low_uv', 'the UV of the low is unwrapped')
except ImportError: pass          # a copy of this file elsewhere (its test) works without the sign
EXE = Path(__file__).resolve().parents[2] / 'Tools/uzpainter/zig-out/bin/UzPainter.exe'; z = dict(np.load(sys.argv[1])); out = Path(sys.argv[2]).resolve(); (out / 'in').mkdir(parents=True, exist_ok=True); names = [str(n) for n in z['names']]; co, tri, part = z['co'].astype(np.float32), z['tri'].astype(np.uint32), z['part'].astype(int)
yup = lambda v: [float(v[0]), float(v[2]), float(-v[1])]; mid = {n: co[tri[part == i]].reshape(-1, 3).mean(0) for i, n in enumerate(names)}; R = json.loads(Path(sys.argv[4]).read_text(encoding='utf-8')); rules = R.pop('rules')
def rule(n, key): return next((r for r in rules if key in r and fnmatch.fnmatchcase(n, r['part'])), {})
def spec(n):
    q = rule(n, 'seen_from'); d = list(q.get('seen_from', (0, 0, 1)))
    if q.get('outward'): d[0] = abs(d[0]) * (1. if mid[n][0] > 0 else -1.)
    return {'name': n, 'density': rule(n, 'density').get('density', 1.), 'up': yup(rule(n, 'up').get('up', (0, 0, 1))), 'seen_from': yup(d), **{k: rule(n, k)[k] for k in ('cuts', 'open_borders') if rule(n, k)}}
unused = [r['part'] for r in rules if not any(fnmatch.fnmatchcase(n, r['part']) for n in names)]; assert not unused, ('rules that match no part', unused)
parts = [spec(n) for n in names]; (out / 'in/parts.json').write_text(json.dumps({'schema': 'uzpainter/uv-parts/1', **R, 'parts': parts, 'face_part': part.tolist()}))
p = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1); fn = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]); n = np.stack([sum(np.bincount(tri[:, c], fn[:, k], len(p)) for c in range(3)) for k in range(3)], 1); n = (n / (np.linalg.norm(n, axis=1)[:, None] + 1e-20)).astype(np.float32)
blob = p.tobytes() + n.tobytes() + tri.tobytes(); a = p.nbytes; doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0, 'name': 'Low'}], 'materials': [{'name': 'Body'}], 'meshes': [{'name': 'Low', 'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1}, 'indices': 2, 'material': 0}]}], 'buffers': [{'byteLength': len(blob)}],
    'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': a}, {'buffer': 0, 'byteOffset': a, 'byteLength': a}, {'buffer': 0, 'byteOffset': 2 * a, 'byteLength': tri.nbytes}], 'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': len(p), 'type': 'VEC3', 'min': p.min(0).tolist(), 'max': p.max(0).tolist()}, {'bufferView': 1, 'componentType': 5126, 'count': len(p), 'type': 'VEC3'}, {'bufferView': 2, 'componentType': 5125, 'count': tri.size, 'type': 'SCALAR'}]}
js = json.dumps(doc).encode(); js += b' ' * (-len(js) % 4); blob += b'\0' * (-len(blob) % 4); u4 = lambda *v: np.array(v, np.uint32).tobytes(); (out / 'in/low.glb').write_bytes(b'glTF' + u4(2, 28 + len(js) + len(blob), len(js)) + b'JSON' + js + u4(len(blob)) + b'BIN\0' + blob)
r = subprocess.run([str(EXE), 'uv', 'unwrap', str(out / 'in/low.glb'), '--parts', str(out / 'in/parts.json'), '--out', str(out)], capture_output=True, text=True, encoding='utf-8', errors='replace'); print('exit', r.returncode, r.stderr[-1500:])
rep = json.loads((out / 'uv-report.json').read_text(encoding='utf-8')) if (out / 'uv-report.json').exists() else json.loads(r.stdout); print(json.dumps({k: v for k, v in rep.items() if k not in ('islands', 'parts')}, indent=0)[:2500])
if r.returncode: sys.exit(1)
b = (out / 'low.glb').read_bytes(); nj = int(np.frombuffer(b[12:16], np.uint32)[0]); d = json.loads(b[20:20 + nj]); bin_ = b[28 + nj:]
def acc(i):
    A = d['accessors'][i]; V = d['bufferViews'][A['bufferView']]; dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[A['componentType']]; c = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[A['type']]; assert 'byteStride' not in V or V['byteStride'] == c * np.dtype(dt).itemsize; o = V.get('byteOffset', 0) + A.get('byteOffset', 0); return np.frombuffer(bin_, dt, A['count'] * c, o).reshape(-1, c)
q = d['meshes'][0]['primitives']; assert len(q) == 1; i = acc(q[0]['indices']).astype(int).reshape(-1, 3); P, U = acc(q[0]['attributes']['POSITION']), acc(q[0]['attributes']['TEXCOORD_0']); move = np.abs(P[i] - p[tri.astype(int)]).max(); assert len(i) == len(tri) and move < 1e-6, ('faces or positions changed', move)
uv = U[i].astype(float); uv[..., 1] = 1 - uv[..., 1]; z['uv'] = uv; z['report'] = json.dumps({'tool': 'UzPainter.exe uv unwrap', 'exe_sha256': hashlib.sha256(EXE.read_bytes()).hexdigest(), 'parts': parts, 'report': rep}); np.savez(sys.argv[3], **z); print('PACKED', sys.argv[3], uv.min((0, 1)).round(4), uv.max((0, 1)).round(4))
