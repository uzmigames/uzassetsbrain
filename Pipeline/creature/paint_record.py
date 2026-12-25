"""python Pipeline/creature/paint_record.py WORKDIR [OUT.json]: paint-record.json of the open attempt: the stack as painted, what UzPainter read back, the exported maps measured.
lane.json of the work folder (uz_paint.py) also gives: library {region: [materials of SmartMaterials/ it starts from]}; optional refused [what UzPainter did not make, and what replaced it]."""
import datetime, hashlib, json, sys
from pathlib import Path
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[2]; HERE = Path(sys.argv[1]).resolve()
L = json.loads((HERE / 'lane.json').read_text(encoding='utf-8')); OUT = ROOT / L['attempt']; SET = L.get('set', 'Body'); LIBRARY = L['library']
stack = json.loads((HERE / 'stack.json').read_text(encoding='utf-8'))
reply = lambda n: json.loads((HERE / f'reply-{n}.json').read_text(encoding='utf-8'))
legend = {l['colour']: l['rgb'] for l in json.loads((ROOT / L['legend']).read_text(encoding='utf-8'))['layers']}
read = lambda n: np.array(Image.open(OUT / 'maps' / f'{SET}_{n}.png'))[::2, ::2]
ident = np.array(Image.open(OUT / f'work/{SET}_PainterID.png').convert('RGB'))[::2, ::2].astype(int)
base, orm, emissive = read('BaseColor')[..., :3], read('ORM')[..., :3], read('Emissive')[..., :3]
measured = {}
for k, c in legend.items():
    m = np.abs(ident - np.array(c)).sum(-1) < 30; v = base[m] / 255; top = v.max(1); sat = (top - v.min(1)) / np.maximum(top, 1e-3)
    measured[k] = {'texels_sampled': int(m.sum()), 'rgb_median': np.median(base[m], 0).round().astype(int).tolist(),
                   'value_p5_50_95': np.percentile(top, [5, 50, 95]).round(3).tolist(), 'saturation_p50_90': np.percentile(sat, [50, 90]).round(3).tolist(),
                   'gloss_p10_50_90': (1 - np.percentile(orm[m][:, 1] / 255, [90, 50, 10])).round(3).tolist(), 'metallic_max': int(orm[m][:, 2].max())}
SHELF = {f.parent.name: f.parent.relative_to(ROOT).as_posix() for f in ROOT.glob('SmartMaterials/*/*/material.json')}      # name -> SmartMaterials/<Theme>/<Name>
missing = [n for v in LIBRARY.values() for n in v if n not in SHELF]
if missing: raise SystemExit(f'not in the library: {missing}')
if set(LIBRARY) != {r['name'] for r in stack['regions']}: raise SystemExit(f"lane.json library: {sorted(LIBRARY)}, regions of the stack: {sorted(r['name'] for r in stack['regions'])}")
record = {
    'schema': 'paint-record-v1', 'piece': L.get('piece', '00-Body'), 'texture_set': SET, 'date': datetime.date.today().isoformat(),
    'method': 'pbr-painting skill, section "Creature flesh: wet"; UzPainter by command line, profile uzp-production-1; region masks by Color Selection on the ID baked in UzPainter '
              'from the region-coloured high; feature masks computed per texel in 3D on the low (masks.py of the creature with Pipeline/creature/masklib.py)',
    'materials': [{'region': r['name'], 'id_rgb_legend': r['id'], 'id_rgb': legend[r['id']], 'starts_from': [SHELF[n] for n in LIBRARY[r['name']]], 'reference_piece': r['reference_piece'],
                   'layers': [l['label'] for l in r['layers']]} for r in stack['regions']],
    'refused_by_uzpainter': L.get('refused', []), 'refused_note': 'as listed in lane.json; the run itself is in work/uz-*.log and reply-*.json',
    'glow': stack['glow'], 'mesh_maps': reply('maps')['mesh_maps'],
    'measured': measured, 'emissive_share_over_8': round(float((emissive.max(-1) > 8).mean()), 4), 'recipe': stack,
    'files': {p.name: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'size': list(Image.open(p).size), 'mode': Image.open(p).mode}
              for p in sorted((OUT / 'maps').glob('*.png'))}}
(Path(sys.argv[2]) if len(sys.argv) > 2 else OUT / 'paint-record.json').write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding='utf-8')
for k, v in measured.items(): print(k, v)
print('emissive', record['emissive_share_over_8'], [(k, v['size'], v['mode']) for k, v in record['files'].items()])
