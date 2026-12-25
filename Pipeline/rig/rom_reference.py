"""The ROM gate's reference limits:
a rig passes a measure at a pose when it is not worse than the approved reference measured with the same gate.

  python Pipeline/rig/rom_reference.py --report REF/rom-report.json --source REF.fbx --out Pipeline/rig/rom_reference_humanoid.json

Reads a rom_gate.py report of the reference creature and writes, per pose id, the reference's value of each measure:
band volume loss (largest over the pose's volume bands, a gain counted as 0), minimum section (smallest over its section
bands), inverted and degenerate triangles, largest edge stretch, largest armpit collapse, added visible crossings and
their depth. A measure the reference did not produce (an open band, no armpit region) is left out, and
rom_gate.py then applies the fixed limit to it. Each side's pose takes the stricter of the two sides' values
(approval does not authorize inheriting defects: boils of the reference, fused
to its right arm and left leg, gave its right elbow at 120 degrees 1,278 inverted triangles and 27x stretch against 24
and 3.6x on its left). Provenance: the source file's sha256, the gate's code hash and the pose set of the measurement.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "rig-rom-reference",
  "stages": ["rig"],
  "status": "candidate",
  "runtime": "System Python 3",
  "inputs": {"report": "rom_gate.py report of the reference creature", "source": "the reference's FBX (hashed)"},
  "outputs": {"out": "the reference limits JSON rom_gate.py --reference reads"},
  "effects": {"files": "writes --out", "shared_app": false},
  "usage": "python Pipeline/rig/rom_reference.py --report REF/rom-report.json --source REF.fbx --out Pipeline/rig/rom_reference_humanoid.json",
  "archetypes": ["humanoid"],
  "limits": ["One reference creature; re-measured only when the gate's measurement code changes, as a recorded recipe change"]
}
CATALOG_JSON_END
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def limits(pose):
    """The reference values of one pose of a rom_gate.py report (only the measures it produced)."""
    out = {}
    named = pose['pose']
    volumes = [pose['bands'][b]['volume_loss_percent'] for b in named.get('volume_bands', []) if b in pose['bands']]
    if volumes:
        out['volume_loss_percent'] = max(0.0, max(volumes))
    sections = [pose['bands'][b]['section_ratio_min'] for b in named.get('section_bands', [])
                if b in pose['bands'] and pose['bands'][b]['section_ratio_min'] is not None and pose['bands'][b]['all_sections_valid']]
    if sections:
        out['section_ratio_min'] = min(sections)
    out['inverted_triangles'] = pose['inverted_triangles']
    out['degenerate_triangles'] = pose['degenerate_triangles']
    out['edge_stretch_max'] = pose['edge_stretch']['max']
    armpits = [a['max_mm'] for a in pose['armpits'].values() if a['max_mm'] is not None]
    if armpits:
        out['armpit_collapse_mm'] = max(armpits)
    out['visible_intersection_pairs'] = pose['intersections']['visible_pair_count']
    out['intersection_depth_mm'] = pose['intersections']['depth_lower_bound_mm']
    return out


def stricter_sides(poses):
    """Per pose id ending in _l or _r, each measure takes the stricter of the two sides' values (the larger section
    ratio, the smaller value of every other measure) where either side has it; a pose without a side is kept."""
    out = {}
    for pid, values in poses.items():
        if pid[-2:] not in ('_l', '_r'):
            out[pid] = dict(values)
            continue
        mirror = poses.get(pid[:-1] + ('r' if pid.endswith('_l') else 'l'), {})
        out[pid] = {k: (max if k == 'section_ratio_min' else min)(v for v in (values.get(k), mirror.get(k)) if v is not None)
                    for k in sorted(set(values) | set(mirror))}
    return out


def build(report, source):
    return {'schema': 'rom-reference/1', 
            'source': str(source), 'source_sha256': hashlib.sha256(Path(source).read_bytes()).hexdigest(),
            'gate_sha256': report.get('tool_sha256'), 'measured_blender': report.get('blender'), 'sides': 'stricter',
            'poses': stricter_sides({p['id']: limits(p) for p in report['poses']})}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--report', required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--out', required=True)
    a = parser.parse_args(argv)
    if not Path(a.report).is_file() or not Path(a.source).is_file():
        print('INVALID: --report and --source must exist')
        return 2
    data = build(json.loads(Path(a.report).read_text(encoding='utf8')), a.source)
    Path(a.out).write_text(json.dumps(data, indent=1), encoding='utf8')
    print(f'WROTE {a.out}: {len(data["poses"])} poses')
    return 0


if __name__ == '__main__':
    sys.exit(main())
