"""Read-only structural inspection of delivered GLB files; no mesh changes.

python inspect_glb.py [GENERATION_DIR_OR_GLB ...]
A folder is scanned for */model.glb (a Meshy batch) and gets inspection.json; with no argument, the robed skeleton's
Meshy-High-v1 batch. Single GLB paths are only printed.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
ARGS = [Path(a).resolve() for a in sys.argv[1:]]
if not ARGS:
    sys.exit(__doc__)
OUT = next((a for a in ARGS if a.is_dir()), None)
results = []
for path in sorted(p for a in ARGS for p in (a.glob('*/model.glb') if a.is_dir() else [a])):
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from('<4sII', raw)
    if magic != b'glTF' or version != 2 or length != len(raw):
        raise ValueError('Invalid GLB header: ' + str(path))
    offset = 12
    doc = None
    bin_length = 0
    while offset < length:
        size, kind = struct.unpack_from('<I4s', raw, offset)
        offset += 8
        if offset + size > length:
            raise ValueError('Truncated GLB chunk')
        if kind == b'JSON':
            doc = json.loads(raw[offset:offset + size])
        elif kind == b'BIN\x00':
            bin_length += size
        offset += size
    if doc is None:
        raise ValueError('Missing GLB JSON')
    for view in doc.get('bufferViews', []):
        if view.get('buffer', 0) == 0 and view.get('byteOffset', 0) + view['byteLength'] > bin_length:
            raise ValueError('Buffer view out of range')
    primitives = [p for mesh in doc.get('meshes', []) for p in mesh.get('primitives', [])]
    vertices = 0
    triangles = 0
    bounds = []
    for p in primitives:
        pos = doc['accessors'][p['attributes']['POSITION']]
        vertices += pos['count']
        if p.get('mode', 4) == 4:
            triangles += (doc['accessors'][p['indices']]['count'] if 'indices' in p else pos['count']) // 3
        bounds.append({'min': pos.get('min'), 'max': pos.get('max')})
    results.append({'asset': path.parent.name, 'file': str(path.relative_to(ROOT)), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'vertices': vertices, 'triangles': triangles, 'meshes': len(doc.get('meshes', [])), 'materials': len(doc.get('materials', [])), 'images': len(doc.get('images', [])), 'skins': len(doc.get('skins', [])), 'animations': len(doc.get('animations', [])), 'local_bounds': bounds, 'structural_check': 'passed'})
if OUT is not None:
    (OUT / 'inspection.json').write_text(json.dumps(results, indent=2), 'utf-8')
print(json.dumps([{'asset': r['asset'], 'triangles': r['triangles'], 'MB': round(r['bytes']/1e6, 2), 'skins': r['skins'], 'images': r['images']} for r in results]))
