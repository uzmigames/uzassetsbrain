"""Stage body/low_uv of the humanoid route: the body low is the MetaHuman conformed to the high (Mesh to MetaHuman),
in its A pose with the UE skeleton and weights, re-unwrapped with the project's UV chain into texture sets at the
authoring density, measured and validated, with the A0 spec for the preservation gate.

  python Pipeline/engine/mh_conform_low.py --out DIR --high HIGH.blend --name Walker [--package /Game/Wanderer]
         [--resolution 4096] [--density-min 30] [--split-z 1.19] [--contract CONTRACT.json [--regional]]
         [--regional --base BASE.blend --donor DONOR.blend] [--fbx-body B.fbx --fbx-head H.fbx] [--run-a0]

Steps, each timed into DIR/low/report.json:
  1. Blender: conform_target_blender.py decimates the high's object High (<= 250k tris) and exports it in centimetres.
  2. Unreal 5.8 full editor, offscreen (heavy): ue_metahuman_conform.py imports the target, conforms a new MetaHuman
     Character to it, commits the A pose, exports Body and Head as FBX into DIR/unreal/.
     --fbx-body/--fbx-head skip steps 1-2 (a repair of the Blender chain, or a test).
  3. Blender: base_probe_blender.py loads them under one armature (metres, identity, root; eyes, teeth and the hidden
     parts split); low_uv_blender.py joints moves the limb joints onto the conformed mesh (the export keeps joints that
     do not describe it: clothed humanoid wrist 51 mm, finger joints 66-94 mm off; DIR/low/joints.json); Pipeline/rig/fit_pose_to_high.py
     poses Body and Head onto the high through the skeleton (the
     conform commits the MetaHuman's own A pose) and writes DIR/low/bake-pose.json; low_uv_blender.py prepare keeps
     Body and Head (the other parts are their own pieces) and splits off the faces not visible from outside (mouth
     bag, eye sockets, deep nostrils and ear canals), classified on that posed geometry with the eyes and teeth in place;
     the hands are never split.
  4. UV chain per part (Pipeline/uv): uv_organic_charts -> uv_fold_repair_pack repair -> the body split by island
     centroid (uv_split_texture_sets) into Body__Upper (centroid at or above the height holding a third of the body's
     area, measured on the repaired islands, or --split-z), Body__Left (below it, x >= 0: the character's left) and
     Body__Right -> the sets' areas measured -> per set normalize_uv_islands at the set's density, an island whose most
     compressed triangle would fall under --density-min raised to it (toe tips: 0.58 of their foot chart). The pack
     scales the whole set to fill its tile (achieved occupancy 0.49-0.74), so a set still under the floor is normalized
     and packed once more with the floor divided by the scale the pack applied (its measured p50 over the plan) ->
     uv_fold_repair_pack pack -> validate_uv_mesh with the floor. The density of a set is the largest that fits its
     measured area in one tile at 62 % occupancy, between --density-min and 120 px/cm; a set that cannot reach
     --density-min fails, and so does a set with any surface below --density-min (the prepaint gate's floor: the
     distortion inside the body's charts leaves some surface about 20 % under a set's density). Measured:
     horizontal bands at 1.0/0.5 m gave the middle set 7,878 of 15,672 cm2 (36 px/cm, 0.01 % below 30), and no height
     separates the legs, one chart each of about 3,500 cm2 with their centroids at the same height; the sides do.
     With --contract whose anatomy_scope.mode is visible_regions (a permanently equipped monster), prepare keeps of the
     Body only those regions plus --overlap-m of concealed overlap (head_neck: the ring under the Head's border; hands:
     past the wrist), and the Body is one texture set, Body__Visible (measured: 1,531 of 15,672 cm2 kept); the A0
     gate compares it with the high cut to the faces within 15 mm of the low (low_uv_blender.py highcut: DIR/qa/high-visible.blend).
     With --regional (the regional high of high_regions.py: High_head, High_hand_left, High_hand_right) the Unreal
     conform is head-only (TargetPartsType.HEAD_ONLY on High_head), the highs are joined into one High
     (low_uv_blender.py joinhigh), the pose fit moves the fingers (and with --base the wrist) only (the regional
     highs sit in the donor's frames), and low_uv_blender.py wrap moves the hand skin onto the high's hands in the bake
     pose, back to rest through each vertex's linear-blend matrix, only when the posed hand residual p95 is at most
     WRAP_MAX_RESIDUAL_MM (clothed humanoid fixture at 8 mm: p50 2.1 -> 0.7 mm, clean; another at 26 mm: collapsed fingers, so
     there the hands keep the MetaHuman shape and the bake carries the high's surface). With --base (the registered
     visible base) and --donor (its MetaHuman donor) the hands are MetaHuman-native instead, never wrapped and never
     moved by the legacy joints step: the wrist is fitted alone, mh_hand_native_blender.py template builds the donor body
     with the high's hands (correspondence by the skeleton), ue_mh_template_conform.py conforms a MetaHuman to it
     (From Template, joints estimated from the mesh), adopt gives the low its shape, hand-subtree bones and weights,
     and the template's aim pose is the bake pose; bilateral closes go to DIR/review/hands-*.png (tried on one
     humanoid).
  5. low_uv_blender.py finalize: DIR/low/<name>_Low.blend, a bare copy for the A0 gate (DIR/qa/low-bare.blend),
     checker renders DIR/review/checker-board-{front,back,side}.png; DIR/low/report.json with uv_validation (the set
     with the lowest p10 density) and uv_validation_sets. fit_pose_to_high.py --apply-pose poses the finished low with
     the same bake-pose.json into DIR/qa/low-posed.blend (the bake's low); low_uv_blender.py a0copy joins it for the
     gate with the construction zones; DIR/qa/preservation-spec.json (whole-body distance and silhouette tolerances,
     the covered underwear band, the zones). --run-a0 also runs Pipeline/qa/gate_preservation.py into DIR/qa/a0.
Exit 0 when every set passes the numerical UV gate at or above --density-min and the outputs exist; 1 otherwise; 2 on
bad input.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "engine-mh-conform-low",
  "stages": ["low_uv"],
  "status": "candidate",
  "runtime": "System Python 3; Unreal Editor 5.8 with the MetaHuman plugins (full editor, offscreen); Blender 5.2 headless; the Pipeline/uv chain",
  "inputs": {"high": "the high stage's .blend (object High)", "out": "attempt folder", "name": "character name"},
  "outputs": {"low": "DIR/low/<name>_Low.blend", "report": "DIR/low/report.json", "checker": "DIR/review/checker-board-*.png", "spec": "DIR/qa/preservation-spec.json", "bare": "DIR/qa/low-bare.blend"},
  "effects": {"files": "writes DIR/unreal, DIR/low, DIR/review, DIR/qa; creates or replaces the MetaHuman character and target in the Unreal project", "shared_app": true},
  "usage": "python Pipeline/engine/mh_conform_low.py --out DIR --high HIGH.blend --name Walker",
  "archetypes": ["humanoid"],
  "limits": ["No face landmark portrait yet: the face comes from the mesh conform alone", "Three body sets (upper, left, right); a body whose sets do not fit 4K at the floor density fails", "Visible-region mode: the high is cut to the low's neighbourhood for A0, so high detail beyond 15 mm of the low (a sleeve-hidden forearm modelled longer) is not compared"]
}
CATALOG_JSON_END
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').exists())
UNREAL = Path(os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe')
BLENDER = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
PROJECT = ROOT / 'Unreal/Brain.uproject'
ENGINE = ROOT / 'Pipeline/engine'
UV = ROOT / 'Pipeline/uv'
FILL = 0.62
DENSITY_MAX = 120.0
MARGIN_PX = 10.5                 # the UV gate wants 15.9 px between islands and 7.9 px to the border at 4K
PARTS = ('Body', 'Head')
UNDERWEAR_Z = (0.42, 0.59)       # band of the height the rest-pose images' underwear occupies: covered by the trousers
UNDERWEAR_XY = (0.22, 0.3)       # half extents of that box: the pelvis, not the hands hanging at the same height


class Failed(Exception):
    pass


def run_logged(argv, log, timeout_s, env=None):
    started = time.time()
    with open(log, 'a', encoding='utf8', errors='replace') as stream:
        stream.write('\n$ ' + ' '.join(str(a) for a in argv) + '\n')
        stream.flush()
        proc = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, text=True)
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True)
            proc.kill()
            return None, time.time() - started, True
    return proc.returncode, time.time() - started, False


def blender(blend, script, script_args, log, timeout_min=30):
    argv = [str(BLENDER), '-b'] + ([str(blend)] if blend else []) + ['--factory-startup', '--python-exit-code', '2', '--python', str(script), '--', *map(str, script_args)]
    code, seconds, timed_out = run_logged(argv, log, timeout_min * 60)
    if timed_out:
        raise Failed(f'Blender timed out after {timeout_min} min on {Path(script).name}')
    if code != 0:
        tail = Path(log).read_text(encoding='utf8', errors='replace').splitlines()[-8:]
        raise Failed(f'{Path(script).name} failed (exit {code}): ' + ' | '.join(tail))
    return seconds


def unreal_conform(script, env_key, params, editor_log, timeout_min):
    """One offscreen Unreal run of a MetaHuman script taking its arguments as JSON in env_key; returns (the export list
    of its DONE line, its log lines, seconds). The script writes params['log'] ending with DONE and the FBX exports."""
    env = dict(os.environ, **{env_key: json.dumps({k: str(v).replace('\\', '/') for k, v in params.items()})})
    print(f'UNREAL: launching the editor offscreen for {script} (heavy; up to {timeout_min} min)', flush=True)
    argv = [str(UNREAL), str(PROJECT), f'-ExecutePythonScript={(ENGINE / script).as_posix()}', '-unattended', '-nop4',
            '-nosplash', '-RenderOffscreen', '-stdout', '-FullStdOutLogOutput']
    code, seconds, timed_out = run_logged(argv, editor_log, timeout_min * 60, env)
    if timed_out:
        raise Failed(f'Unreal timed out after {timeout_min} min')
    log = Path(params['log'])
    if not log.exists():
        raise Failed(f'{script} wrote no log (exit {code})')
    lines = log.read_text(encoding='utf8', errors='replace').splitlines()
    done = next((l for l in lines if l.startswith('DONE ')), None)
    if done is None:
        raise Failed(f'{script} did not finish: ' + ' | '.join(lines[-6:]))
    return json.loads(done[5:]), lines, seconds


def exported_fbx(exported, part):
    found = next((e for e in exported if e['ok'] and e['fbx'].lower().endswith(f'_{part}.fbx') and e['bytes'] > 0), None)
    if found is None:
        raise Failed(f'no {part} FBX in the conform export')
    return Path(found['fbx'])


def last_json_line(log, prefix):
    for line in reversed(Path(log).read_text(encoding='utf8', errors='replace').splitlines()):
        if line.startswith(prefix + ' '):
            return json.loads(line[len(prefix) + 1:])
    raise Failed(f'no {prefix} line in {log}')


def density_for(area_cm2, resolution, density_min, fill=FILL, density_max=DENSITY_MAX):
    """The largest texel density whose set fits one tile at `fill` occupancy, clamped to [density_min, density_max];
    None when even density_min does not fit."""
    if area_cm2 <= 0:
        return None
    fit = math.sqrt(fill * resolution * resolution / area_cm2)
    if fit < density_min:
        return None
    return round(min(fit, density_max), 2)


def merge_uv_reports(per_set):
    """uv_validation = the set with the lowest p10 density (the gate reads one object); every set under uv_validation_sets."""
    worst = min(per_set.values(), key=lambda r: r['texel_density_area_weighted_p10_p50_p90'][0])
    merged = dict(worst)
    merged['numerical_gate_pass'] = all(r['numerical_gate_pass'] for r in per_set.values())
    merged['sets'] = sorted(per_set)
    return {'uv_validation': merged, 'uv_validation_sets': per_set}


VISIBLE_SILHOUETTE_MM = 3.85   # the full-body 0.06 difference/union rule as a mean boundary offset (measured 3.79-3.89 mm)


def a0_spec(high_blend, bare_blend, sets, name, qa_dir, covered_z=None, zones=(), interior_objects=(), visible=False):
    """Whole-body preservation spec (preservation/1): distance and silhouette tolerances of a conformed base posed
    onto its high, no named features. The tolerances are the archetype's contract, set from the clothed humanoid pilot
    (after the pose fit: p50 3.8 / p95 17.3 / max 55 mm, the tail in the eye and mouth cavities of the
    MetaHuman head and the hair fused into the generated high); they are not widened per candidate.
    Crossings of triangles that share a vertex with normals within about 10 degrees (fan overlaps) are reported, not
    gated; orientation is tested by ray parity through the low and its interior surfaces, the nearest-high-normal
    count reported only."""
    return {
        'schema': 'preservation/1', 'piece': f'{name} body low (MetaHuman conform)', 'root': os.path.relpath(ROOT, qa_dir).replace('\\', '/'),
        'high': {'file': Path(high_blend).resolve().relative_to(ROOT).as_posix(), 'objects': ['High']},
        'low': {'file': Path(bare_blend).resolve().relative_to(ROOT).as_posix(), 'objects': list(sets)},
        'units': {'meters_per_unit': 1, 'coordinate_space': 'Blender world Z-up'},
        'features': {'openings': [], 'layers': [], 'thin_parts': [], 'landmarks': [], 'protected_neighbors': []},
        'covered_regions': ([{'id': 'underwear', 'covering_piece': 'trousers',
                              'reason': 'the rest-pose images carry one opaque underwear layer, modelled into the high; the equipped body is cut under the trousers',
                              'region': {'box_m': [[-UNDERWEAR_XY[0], -UNDERWEAR_XY[1], covered_z[0]], [UNDERWEAR_XY[0], UNDERWEAR_XY[1], covered_z[1]]]}}] if covered_z else []),
        'construction_zones': [{'id': z['id'], 'box_m': z['box_m'],
                                'reason': 'construction zone of the MetaHuman base: crossings and opposed normals reported, not gated'}
                               for z in zones],
        'tolerances': {'distance': {'p50_mm': 5.0, 'p95_mm': 20.0, 'p99_mm': 40.0, 'max_mm': 80.0},
                       'non_manifold_edges': 0, 'inconsistent_winding_edges': 0, 'multi_fan_vertices': 0, 'zero_area_faces': 0,
                       'flipped_faces': 0, 'self_intersection_pairs': 0, 'zero_area_mm2': 1e-6, 'flipped_normal_dot': -0.25,
                       'intersection_epsilon_mm': 0.01, 'silhouette_difference_over_union': 0.06, **({'silhouette_mean_offset_mm': VISIBLE_SILHOUETTE_MM} if visible else {}),
                       'inward_faces': 0, 'unresolved_orientation_faces': 0},
        'intersections': {'exact_verifier': False, 'fan_overlaps': 'report', 'fan_normal_dot': 0.985},
        'orientation': {'method': 'ray_parity', 'rays': 5, 'tilt_deg': 20.0,
                        **({'with': {'file': Path(bare_blend).resolve().relative_to(ROOT).as_posix(), 'objects': list(interior_objects)}} if interior_objects else {})},
        'sampling': {'barycentric': [[1 / 3, 1 / 3, 1 / 3], [0.6, 0.2, 0.2], [0.2, 0.6, 0.2], [0.2, 0.2, 0.6]], 'ray_epsilon_mm': 0.01},
        'review': {'views': [{'id': n, 'direction': d, 'up': [0, 0, 1], 'target_mm': [0, 0, 880], 'ortho_scale_mm': 1950}
                             for n, d in [('front', [0, -1, 0]), ('back', [0, 1, 0]), ('left', [-1, 0, 0]), ('right', [1, 0, 0]), ('three-quarter', [1, -1, 0.4])]],
                   'color_max_mm': 10, 'resolution': [768, 1024], 'threads': 4, 'diagnostic_samples': 8, 'ref_match_clay': False},
    }


BODY_SETS = ['Body__Upper', 'Body__Left', 'Body__Right']
REGIONAL_HIGHS = ['High_head', 'High_hand_left', 'High_hand_right']
# the hand wrap is a nearest-surface projection: proven at a 8 mm residual (clothed humanoid fixture, clean hands), it collapses
# fingers at 22-33 mm (measured: lumpy fingers, merged thumb), so it runs only when the posed residual allows it
WRAP_MAX_RESIDUAL_MM = 10.0
VISIBLE_SETS = ['Body__Visible']
REGIONS = ('hands', 'head_neck')


def concealed_rule(base_blend):
    """The garment-covered part of a visible-region base, for the bake gate: the per-side sleeve cuff distance the base
    measured (its bind-receipt.json `cuff_distance_m`, next to the .blend) and the neck bone below which the collar and
    cowl cover the skin."""
    receipt = Path(base_blend).resolve().parent / 'bind-receipt.json'
    cuff = json.loads(receipt.read_text(encoding='utf8')).get('cuff_distance_m', {}) if receipt.is_file() else {}
    return {'cuff_m': cuff, 'neck_bone': 'neck_01'}


def contract_regions(path):
    """The visible regions of an asset contract whose anatomy_scope.mode is visible_regions, else []; pure."""
    if not path:
        return []
    scope = json.loads(Path(path).read_text(encoding='utf8')).get('anatomy_scope') or {}
    if scope.get('mode') != 'visible_regions':
        return []
    regions = list(scope.get('visible_regions') or [])
    unknown = [r for r in regions if r not in REGIONS]
    if unknown or not regions:
        raise ValueError(f'anatomy_scope.visible_regions must be a non-empty subset of {REGIONS}, got {regions}')
    return regions


def upper_height(islands, share=1 / 3):
    """The height that puts the nearest to `share` of the islands' area ([centroid z, area]) above it by the split's
    rule (an island goes above when its centroid is at or above it), halfway between the two islands it separates;
    pure, for the tests."""
    ordered = sorted(islands, key=lambda i: -i[0])
    target = share * sum(area for _, area in ordered)
    cumulative, best = 0.0, None
    for i in range(len(ordered) - 1):
        cumulative += ordered[i][1]
        if best is None or abs(cumulative - target) < best[0]:
            best = (abs(cumulative - target), (ordered[i][0] + ordered[i + 1][0]) / 2)
    return best[1]


def chart_commands(work, resolution, split_z=None):
    """First half of the UV chain as (label, blend_in, script, args, blend_out) steps, each opening the previous step's
    file: charts and repair per part, then (with split_z) the body split; pure, for the tests."""
    steps, current = [], work / 'uv-00.blend'

    def add(label, script, make_args):
        nonlocal current
        out = work / f'uv-{len(steps) + 1:02d}.blend'
        steps.append((label, current, script, make_args(out), out))
        current = out

    for part in PARTS:
        add(f'{part} charts', UV / 'uv_organic_charts.py', lambda out, p=part: ['--object', p, '--output', str(out)])
        add(f'{part} repair', UV / 'uv_fold_repair_pack.py',
            lambda out, p=part: ['--object', p, '--mode', 'repair', '--resolution', str(resolution), '--output', str(out)])
    if split_z is not None:
        steps.append(split_command(work, len(steps), current, split_z))
        current = steps[-1][4]
    return steps, current


def split_command(work, first, current, split_z, visible=False):
    """The body split (upper above split_z, then the character's left at x >= 0, then the right; with visible, one
    set) as one chain step numbered after `first` steps."""
    config = ({'low': 'Body', 'sets': [{'name': 'Visible', 'rules': []}]} if visible else
              {'low': 'Body', 'sets': [{'name': 'Upper', 'rules': [{'zmin': split_z}]}, {'name': 'Left', 'rules': [{'xmin': 0.0}]},
                                       {'name': 'Right', 'rules': []}]})
    out = work / f'uv-{first + 1:02d}.blend'
    return 'Body split', current, UV / 'uv_split_texture_sets.py', [json.dumps(config), str(out)], out


def floor_retry(per_set, densities, floor):
    """The sets with surface under the floor after the pack, each with the floor in plan units: the floor divided by
    the scale the pack applied (measured p50 density over the planned density); pure, for the tests."""
    out = {}
    for set_name, r in per_set.items():
        if (r.get('surface_fraction_density_below_floor') or 0) > 0:
            out[set_name] = round(floor * densities[set_name] / r['texel_density_area_weighted_p10_p50_p90'][1], 3)
    return out


def pack_commands(work, first, start, resolution, densities, floor=None):
    """Second half: per set, normalize at its density (with the floor: a number, or one per set) and pack; numbering
    continues after `first` steps."""
    steps, current = [], start
    for set_name, density in densities.items():
        set_floor = floor.get(set_name) if isinstance(floor, dict) else floor
        for label, script, make_args in (
                (f'{set_name} normalize', UV / 'normalize_uv_islands.py',
                 lambda out, s=set_name, d=density, f=set_floor: [s, str(resolution), str(d), str(out)] + ([str(f)] if f else [])),
                (f'{set_name} pack', UV / 'uv_fold_repair_pack.py',
                 lambda out, s=set_name: ['--object', s, '--mode', 'pack', '--resolution', str(resolution), '--margin-px', str(MARGIN_PX), '--output', str(out)])):
            out = work / f'uv-{first + len(steps) + 1:02d}.blend'
            steps.append((label, current, script, make_args(out), out))
            current = out
    return steps, current


def a0_failures(a0, verdict_path):
    """--run-a0 makes the A0 verdict part of the tool's status: a run whose gate failed (or wrote no verdict) is not a
    PASS (a run once reported PASS over an A0 fail). Without --run-a0 the runner's own gate decides."""
    if a0 is None:
        return []
    if a0.get('verdict') == 'pass' and a0.get('exit') == 0:       # a crashed gate over a stale PASS file is no pass
        return []
    failed = []
    if Path(verdict_path).is_file():
        failed = json.loads(Path(verdict_path).read_text(encoding='utf8')).get('failures', [])
    return [f"A0 {a0.get('verdict') or 'no verdict'} (exit {a0.get('exit')}): {', '.join(failed) or 'see qa/a0'}"]


def native_hands(a, out, work, low_name, high, regional_high, package, pose, probe_posed, log, report):
    """--base: the MetaHuman-native hands (Epic's From Template conform). The wrist is fitted alone; the donor's
    body with the high's hands (mh_hand_native_blender.py template) is conformed back in Unreal with the joints
    estimated from the mesh (ue_mh_template_conform.py); the low takes its shape, hand-subtree bones and weights
    (adopt); the bake pose is the template's own aim pose, applied to the low for the posed reference."""
    timings = report['timings_s']
    low = work / f'{low_name}.blend'
    wrist = out / 'low' / 'wrist-pose.json'
    timings['wrist_fit_s'] = round(blender(low, ROOT / 'Pipeline/rig/fit_pose_to_high.py',
                                           ['--high', high, '--parts', *PARTS, '--out-pose', wrist, '--report', out / 'qa' / 'wrist-fit-report.json',
                                            '--chains', 'hand'], log, timeout_min=60), 1)
    template_fbx, template_report = out / 'unreal' / 'hand-template.fbx', out / 'low' / 'hand-template.json'
    timings['hand_template_s'] = round(blender(Path(a.donor).resolve(), ENGINE / 'mh_hand_native_blender.py',
                                               ['template', '--base', low, '--high', regional_high, '--pose', wrist, '--out-blend', work / 'hand-template.blend',
                                                '--out-fbx', template_fbx, '--report', template_report], log), 1)
    report['hand_template'] = last_json_line(log, 'HANDTEMPLATE')
    exported, lines, seconds = unreal_conform('ue_mh_template_conform.py', 'UE_MH_TEMPLATE_ARGS',
                                              {'template_fbx': template_fbx, 'package': package, 'name': f'MH_{a.name}_Hands',
                                               'fbx_out': out / 'unreal' / 'hands', 'log': out / 'unreal' / 'hands-conform.log'},
                                              out / 'unreal' / 'hands-editor.log', a.unreal_timeout_min)
    timings['unreal_hands_s'] = round(seconds, 1)
    report['unreal_hands'] = {'exported': exported, 'conform_log': [l for l in lines if not l.startswith('DONE')][:20]}
    timings['hand_adopt_s'] = round(blender(low, ENGINE / 'mh_hand_native_blender.py',
                                            ['adopt', '--donor', Path(a.donor).resolve(), '--conformed-fbx', exported_fbx(exported, 'body'),
                                             '--template-report', template_report, '--output', low, '--pose-out', pose, '--report', out / 'low' / 'hand-adopt.json'],
                                            log), 1)
    report['hand_adopt'] = last_json_line(log, 'HANDADOPT')
    timings['pose_fit_s'] = round(blender(low, ROOT / 'Pipeline/rig/fit_pose_to_high.py',
                                          ['--high', high, '--parts', *PARTS, '--posed-extra', 'Eyes', 'Teeth', '--apply-pose', pose, '--out-posed', probe_posed,
                                           '--report', out / 'qa' / 'pose-fit-report.json'], log, timeout_min=60), 1)
    report['pose_fit_mm'] = json.loads((out / 'qa' / 'pose-fit-report.json').read_text(encoding='utf8'))['distance_mm_p50_p95_max']


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True)
    parser.add_argument('--high', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--package')
    parser.add_argument('--resolution', type=int, default=4096)
    parser.add_argument('--density-min', type=float, default=30.0)
    parser.add_argument('--split-z', type=float, help='fixed height (m) of the upper body set, instead of the measured third of the area')
    parser.add_argument('--contract', help="the asset contract (Concept/construction-contract.json): anatomy_scope selects the visible regions")
    parser.add_argument('--overlap-m', type=float, default=0.04, help='visible-region mode: concealed overlap kept around the regions (m)')
    parser.add_argument('--regional', action='store_true', help='the high is regional (High_head, High_hand_left, High_hand_right); needs --contract with visible regions')
    parser.add_argument('--base', help="--regional: the registered visible base (the base stage's .blend): the low's source, its frames, rig and cut extents")
    parser.add_argument('--donor', help="--base: the base's MetaHuman donor (the full body the visible base was cut from): the native hand step's template")
    parser.add_argument('--fbx-body')
    parser.add_argument('--fbx-head')
    parser.add_argument('--unreal-timeout-min', type=float, default=40)
    parser.add_argument('--run-a0', action='store_true')
    a = parser.parse_args(argv)
    out = Path(a.out).resolve()
    high = Path(a.high).resolve()
    if not high.is_file() or not re.fullmatch(r'[A-Za-z0-9_-]+', a.name):
        print('INVALID: --high must be a .blend and --name letters, digits, _ or -')
        return 2
    for folder in ('unreal', 'low/work', 'review', 'qa'):
        (out / folder).mkdir(parents=True, exist_ok=True)
    log = out / 'low' / 'tool.log'
    log.write_text('', encoding='utf8')
    package = a.package or f'/Game/{a.name}'
    low_name = f'{a.name}_Low'
    report = {'status': 'fail', 'name': a.name, 'high': str(high), 'resolution': a.resolution, 'density_min': a.density_min, 'timings_s': {}, 'failures': []}
    timings = report['timings_s']
    try:
        if a.fbx_body and a.fbx_head:
            fbx_body, fbx_head = Path(a.fbx_body).resolve(), Path(a.fbx_head).resolve()
            report['unreal'] = {'skipped': True}
        else:
            if not UNREAL.is_file() or not PROJECT.is_file() or not BLENDER.is_file():
                print('INVALID: Unreal editor, project or Blender missing')
                return 2
            target = out / 'unreal' / f'{a.name}_Target.fbx'
            timings['target_s'] = round(blender(high, ENGINE / 'conform_target_blender.py', ['--out', target, '--report', out / 'unreal' / 'target.json']
                                                + (['--object', 'High_head'] if a.regional else []), log), 1)
            exported, lines, seconds = unreal_conform('ue_metahuman_conform.py', 'UE_MH_CONFORM_ARGS',
                                                      {'target_fbx': target, 'package': package, 'name': f'MH_{a.name}', 'fbx_out': out / 'unreal',
                                                       'log': out / 'unreal' / 'conform.log', **({'parts': 'head'} if a.regional else {})},
                                                      out / 'unreal' / 'editor.log', a.unreal_timeout_min)
            timings['unreal_s'] = round(seconds, 1)
            report['unreal'] = {'exported': exported, 'conform_log': [l for l in lines if not l.startswith('DONE')][:20]}
            fbx_body, fbx_head = exported_fbx(exported, 'body'), exported_fbx(exported, 'head')
        work = out / 'low' / 'work'
        timings['probe_s'] = round(blender(None, ENGINE / 'base_probe_blender.py', ['--fbx-body', fbx_body, '--fbx-head', fbx_head, '--out', work, '--name', low_name, '--no-weld'], log), 1)
        probe = json.loads((work / 'probe.json').read_text(encoding='utf8'))
        report['probe'] = {k: probe[k] for k in ('height_m', 'bone_count', 'facial_bones', 'front_axis', 'armature_identity')}
        if a.base:
            if not a.regional or not Path(a.base).is_file() or not a.donor or not Path(a.donor).is_file():
                raise Failed('--base needs --regional, an existing base .blend and its --donor .blend')
            conformed = work / 'probe-conform.blend'
            shutil.move(str(work / f'{low_name}.blend'), str(conformed))
            timings['adoptbase_s'] = round(blender(Path(a.base).resolve(), ENGINE / 'low_uv_blender.py',
                                                   ['adoptbase', '--probe-blend', conformed, '--output', work / f'{low_name}.blend'], log), 1)
            report['adoptbase'] = last_json_line(log, 'ADOPTBASE')
        if a.base:                                   # head joints from adoptbase, hand joints from the native MetaHuman solve
            report['joints'] = {'skipped': 'base mode: the base keeps its MetaHuman joints; the hand step sets the hand subtrees'}
        else:
            timings['joints_s'] = round(blender(work / f'{low_name}.blend', ENGINE / 'low_uv_blender.py',
                                                ['joints', '--output', work / f'{low_name}.blend', '--report', out / 'low' / 'joints.json'], log), 1)
            report['joints'] = last_json_line(log, 'JOINTS')
        regions = contract_regions(a.contract)
        if a.regional and not regions:
            raise Failed('--regional needs --contract with anatomy_scope.mode visible_regions')
        regional_high = high
        if a.regional:
            joined = work / 'high-joined.blend'
            timings['joinhigh_s'] = round(blender(high, ENGINE / 'low_uv_blender.py', ['joinhigh', '--objects', *REGIONAL_HIGHS, '--output', joined], log), 1)
            report['high_joined'] = last_json_line(log, 'JOINHIGH')
            high = joined
        covered_z = [round(probe['height_m'] * UNDERWEAR_Z[0], 4), round(probe['height_m'] * UNDERWEAR_Z[1], 4)]
        report['covered_z_m'] = covered_z
        pose = out / 'low' / 'bake-pose.json'
        probe_posed = work / 'probe-posed.blend'
        if a.base:
            native_hands(a, out, work, low_name, high, regional_high, package, pose, probe_posed, log, report)
        else:
            timings['pose_fit_s'] = round(blender(work / f'{low_name}.blend', ROOT / 'Pipeline/rig/fit_pose_to_high.py',
                                                  ['--high', high, '--parts', *PARTS, '--posed-extra', 'Eyes', 'Teeth', '--out-pose', pose, '--out-posed', probe_posed,
                                                   '--report', out / 'qa' / 'pose-fit-report.json'] + (['--chains', 'fingers'] if a.regional else []),
                                                  log, timeout_min=60), 1)
            report['pose_fit_mm'] = json.loads((out / 'qa' / 'pose-fit-report.json').read_text(encoding='utf8'))['distance_mm_p50_p95_max']
        residual = (report['pose_fit_mm'].get('after') or {}).get('hands', [0, 0, 0])[1]
        if a.base:
            report['wrap'] = {'skipped': 'base mode: the hands are the MetaHuman-native conform (mh_hand_native_blender.py), never a surface wrap'}
        elif a.regional and residual <= WRAP_MAX_RESIDUAL_MM:
            timings['wrap_s'] = round(blender(work / f'{low_name}.blend', ENGINE / 'low_uv_blender.py',
                                              ['wrap', '--pose', pose, '--high-blend', high, '--output', work / f'{low_name}.blend'], log), 1)
            report['wrap'] = last_json_line(log, 'WRAP')
        elif a.regional:
            report['wrap'] = {'skipped': f'hand residual p95 {residual} mm after the pose fit > {WRAP_MAX_RESIDUAL_MM} mm: a nearest-surface '
                                         'projection that far pulls fingers onto the wrong finger'}
        areas_path = work / 'areas.json'
        report['visible_regions'] = regions
        timings['prepare_s'] = round(blender(work / f'{low_name}.blend', ENGINE / 'low_uv_blender.py',
                                             ['prepare', '--keep', *PARTS, '--output', work / 'uv-00.blend', '--areas', areas_path,
                                              '--posed-ref', probe_posed]
                                             + (['--visible-regions', *regions, '--overlap-m', a.overlap_m] if regions and not a.base else []), log), 1)
        prepared = json.loads(areas_path.read_text(encoding='utf8'))
        areas = prepared['area_cm2']
        report['area_cm2'] = areas
        report['interior_faces'] = prepared.get('interior', {})
        chart, repaired = chart_commands(work, a.resolution)
        chain = []
        for label, src, script, script_args, dst in chart:
            seconds = blender(src, script, script_args, log)
            chain.append({'step': label, 'seconds': round(seconds, 1), 'blend': dst.name})
        split_z = a.split_z
        if split_z is None and not regions:
            blender(repaired, ENGINE / 'low_uv_blender.py', ['islands', '--objects', 'Body', '--output', repaired], log)
            split_z = upper_height(last_json_line(log, 'ISLANDS'))
        report['split_z_m'] = split_z
        split = split_command(work, len(chart), repaired, split_z, visible=bool(regions))
        chart.append(split)
        label, src, script, script_args, split_file = split
        chain.append({'step': label, 'seconds': round(blender(src, script, script_args, log), 1), 'blend': split_file.name})
        sets = (VISIBLE_SETS if regions else BODY_SETS) + ['Head']
        blender(split_file, ENGINE / 'low_uv_blender.py', ['areas', '--objects', *sets, '--output', split_file], log)
        set_areas = last_json_line(log, 'AREAS')
        report['set_area_cm2'] = set_areas
        densities = {s: density_for(set_areas[s], a.resolution, a.density_min) for s in sets}
        report['density_plan_px_cm'] = densities
        short = [s for s, d in densities.items() if d is None]
        if short:
            raise Failed(f'sets that cannot reach {a.density_min} px/cm in one {a.resolution} tile: {short} (areas cm2 {set_areas})')
        steps, final = pack_commands(work, len(chart), split_file, a.resolution, densities, a.density_min)
        for label, src, script, script_args, dst in steps:
            seconds = blender(src, script, script_args, log)
            chain.append({'step': label, 'seconds': round(seconds, 1), 'blend': dst.name})
        report['uv_chain'] = chain
        timings['uv_chain_s'] = round(sum(c['seconds'] for c in chain), 1)
        per_set = {}
        for set_name in densities:
            blender(final, UV / 'validate_uv_mesh.py', [set_name, a.resolution, a.density_min], log)
            per_set[set_name] = last_json_line(log, 'UV_VALIDATION')
        retry = floor_retry(per_set, densities, a.density_min)
        if retry:
            report['floor_retry'] = retry
            steps, final = pack_commands(work, len(chain), final, a.resolution, {s: densities[s] for s in retry}, retry)
            for label, src, script, script_args, dst in steps:
                seconds = blender(src, script, script_args, log)
                chain.append({'step': f'{label} (floor retry)', 'seconds': round(seconds, 1), 'blend': dst.name})
            timings['uv_chain_s'] = round(sum(c['seconds'] for c in chain), 1)
            for set_name in densities:
                blender(final, UV / 'validate_uv_mesh.py', [set_name, a.resolution, a.density_min], log)
                per_set[set_name] = last_json_line(log, 'UV_VALIDATION')
        report.update(merge_uv_reports(per_set))
        bare = out / 'qa' / 'low-bare.blend'
        low_blend = out / 'low' / f'{low_name}.blend'
        timings['finalize_s'] = round(blender(final, ENGINE / 'low_uv_blender.py',
                                              ['finalize', '--output', low_blend, '--bare', bare, '--checker-dir', out / 'review',
                                               '--resolution', a.resolution, '--sets', *densities]
                                              + (['--concealed', json.dumps(concealed_rule(a.base))] if a.base else []), log), 1)
        if a.base:
            report['concealed_faces'] = last_json_line(log, 'CONCEALED')
        posed = out / 'qa' / 'low-posed.blend'
        timings['pose_apply_s'] = round(blender(low_blend, ROOT / 'Pipeline/rig/fit_pose_to_high.py',
                                                ['--high', high, '--apply-pose', pose, '--out-posed', posed,
                                                 '--report', out / 'qa' / 'pose-apply-report.json'], log), 1)
        report['posed_mm'] = json.loads((out / 'qa' / 'pose-apply-report.json').read_text(encoding='utf8'))['distance_mm_p50_p95_max']['after']
        if a.base:
            timings['hand_closes_s'] = round(blender(posed, ENGINE / 'mh_hand_native_blender.py', ['closes', '--high', regional_high, '--out-dir', out / 'review'], log), 1)
            report['hand_closes'] = last_json_line(log, 'HANDCLOSES')['images']
        a0_low, zones_path = out / 'qa' / 'low-a0.blend', out / 'qa' / 'construction-zones.json'
        timings['a0copy_s'] = round(blender(posed, ENGINE / 'low_uv_blender.py', ['a0copy', '--objects', *densities, '--output', a0_low, '--zones', zones_path,
                                                                                 '--parts-blend', work / f'{low_name}.blend']
                                                + (['--cap-open'] if regions else []), log), 1)
        report['a0_low'] = last_json_line(log, 'A0COPY')
        zones = json.loads(zones_path.read_text(encoding='utf8')) if zones_path.exists() else []
        interior = [report['a0_low']['interior_object']] if report['a0_low'].get('interior_object') else []
        a0_high = high
        if regions:
            a0_high = out / 'qa' / 'high-visible.blend'
            timings['highcut_s'] = round(blender(high, ENGINE / 'low_uv_blender.py', ['highcut', '--objects', 'LowAll', '--low-blend', a0_low,
                                                                                       '--output', a0_high], log), 1)
            report['highcut'] = last_json_line(log, 'HIGHCUT')
        spec = a0_spec(a0_high, a0_low, ['LowAll'], a.name, out / 'qa', None if regions else covered_z, zones, interior, visible=bool(regions))
        (out / 'qa' / 'preservation-spec.json').write_text(json.dumps(spec, indent=1), encoding='utf8')
        if a.run_a0:
            started = time.time()
            run = subprocess.run([sys.executable, str(ROOT / 'Pipeline/qa/gate_preservation.py'), '--spec', str(out / 'qa' / 'preservation-spec.json'),
                                  '--output', str(out / 'qa' / 'a0')], cwd=ROOT, capture_output=True, text=True, timeout=3600)
            timings['a0_s'] = round(time.time() - started, 1)
            verdict_path = out / 'qa' / 'a0' / 'verdict.json'
            report['a0'] = {'exit': run.returncode, 'verdict': json.loads(verdict_path.read_text(encoding='utf8')).get('status') if verdict_path.exists() else None}
        failures = [f'{s}: numerical gate fail' for s, r in per_set.items() if not r['numerical_gate_pass']]
        failures += a0_failures(report.get('a0'), out / 'qa' / 'a0' / 'verdict.json')
        failures += [f'{s}: p10 density {r["texel_density_area_weighted_p10_p50_p90"][0]} < {a.density_min}' for s, r in per_set.items()
                     if r['texel_density_area_weighted_p10_p50_p90'][0] < a.density_min]
        failures += [f'{s}: {r["surface_fraction_density_below_floor"] * 100:.2f} % of the surface below {a.density_min} px/cm' for s, r in per_set.items()
                     if (r.get('surface_fraction_density_below_floor') or 0) > 0]
        if report['a0_low'].get('hand_interior_faces'):
            failures.append(f"{report['a0_low']['hand_interior_faces']} interior faces at the hands: the pose fit left the hands off the high (never a zone, decision 06)")
        failures += [f'missing {p}' for p in [low_blend, bare, *(out / 'review' / f'checker-board-{v}.png' for v in ('front', 'back', 'side'))] if not p.is_file()]
        if a.base:
            failures += [f'missing {p}' for p in (out / 'review' / f'hands-{s}-{m}-{v}.png' for s in ('left', 'right') for m in ('over-high', 'low')
                                                  for v in ('dorsal', 'palmar', 'front')) if not p.is_file()]
        report['failures'] = failures
        report['status'] = 'pass' if not failures else 'fail'
    except Failed as exc:
        report['failures'].append(str(exc))
    (out / 'low' / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print(f'{report["status"].upper()}: {out / "low" / "report.json"}' + ('' if report['status'] == 'pass' else ': ' + '; '.join(report['failures'])))
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    sys.exit(main())
