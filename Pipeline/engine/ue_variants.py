"""Colour variants as Unreal material instances driven by a dye mask (00-plan premise 12; dye mask from
Pipeline/painting/dye_mask_pack.py). Headless Unreal 5.8, never replaces an existing asset.

  python Pipeline/engine/ue_variants.py --spec VARIANTS.json [--timeout-min 10]

Spec: {"name": "Fixture", "set": "Outfit", "masked": false, "out": "dir",
       "namespace": "/Game/PipelineChecks/ColourVariants/<tag>",
       "textures": {"BaseColor": png, "Normal": png, "ORM": png, "DyeMask": png, "Opacity": png (masked only)},
       "variants": [{"name": "V1", "tints": {"R": [180, 40, 40]}}, ...],
       "probe_points": [{"name": "cloth", "uv": [0.1, 0.5]}, ...]}
The dye mask must be RGBA (A = 0 where unused). Probe points are declared UVs; the expected colour at each comes from
the dye mask values read there, so the check holds for any mask, not only a fixture with known bands.
Tints are sRGB 0-255 and become linear vector parameters Tint_R/G/B/A (white = neutral). The material computes
BaseColor * prod_c lerp(1, Tint_c, DyeMask_c), the same formula dye_mask_pack.apply_tints documents.

Two runs of the pythonscript commandlet: "build" creates the dye master, an unlit probe master built by the same graph
helper, the base MI and one MI per variant (parented to the base MI, overriding only tints), and draws each probe to a
render target to measure the colours per dye region; "verify" reloads the saved assets in a fresh process and checks
parents, parameter values, shader settings and the base MI file hash. Report: <out>/variants-report.json.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UNREAL_CMD = Path(os.environ.get('UZ_UNREAL_EDITOR') or 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe').with_name(
    'UnrealEditor-Cmd.exe')
PROJECT = ROOT / 'Unreal' / 'Brain.uproject'
CHANNELS = ('R', 'G', 'B', 'A')
TEXTURES = ('BaseColor', 'Normal', 'ORM', 'DyeMask')


class VariantError(ValueError):
    pass


def srgb_to_linear(v255):
    c = v255 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_tints(tints):
    """{"R": [r, g, b] sRGB 0-255} -> {"Tint_R": [lr, lg, lb, 1]}; channels left out stay white (neutral)."""
    out = {}
    for c in CHANNELS:
        rgb = tints.get(c, [255, 255, 255])
        if len(rgb) != 3 or any(not 0 <= v <= 255 for v in rgb):
            raise VariantError(f'tint {c} must be sRGB [r, g, b] 0-255')
        out[f'Tint_{c}'] = [round(srgb_to_linear(v), 6) for v in rgb] + [1.0]
    return out


def expected_linear(base_linear, mask, tints_linear):
    """Reference of the material math for one texel: base (linear RGB), mask per channel 0-1, linear tints."""
    out = list(base_linear)
    for i, c in enumerate(CHANNELS):
        t = tints_linear[f'Tint_{c}']
        m = mask[i] if i < len(mask) else 0.0
        out = [o * (1.0 + m * (t[k] - 1.0)) for k, o in enumerate(out)]
    return out


def validate(spec, base=Path('.')):
    for key in ('name', 'set', 'namespace', 'textures', 'variants', 'out'):
        if key not in spec:
            raise VariantError(f'spec: missing {key}')
    if not spec['namespace'].startswith('/Game/'):
        raise VariantError('namespace must be under /Game/')
    needed = TEXTURES + (('Opacity',) if spec.get('masked') else ())
    missing = [t for t in needed if t not in spec['textures']]
    if missing:
        raise VariantError(f'textures missing {missing}')
    names = [v.get('name') for v in spec['variants']]
    if not names or len(set(names)) != len(names) or not all(names):
        raise VariantError('variants need unique non-empty names')
    textures = {}
    for k, p in spec['textures'].items():
        path = (base / p).resolve()
        if not path.is_file():
            raise VariantError(f'texture {k} not found: {path}')
        textures[k] = str(path)
    mask = dye_mask_array(textures['DyeMask'])
    points = probe_points(spec.get('probe_points', []), mask)
    return {'name': spec['name'], 'set': spec['set'], 'masked': bool(spec.get('masked')),
            'namespace': spec['namespace'].rstrip('/'), 'textures': textures, 'probe_points': points,
            'variants': [{'name': v['name'], 'tints_srgb': v['tints'], 'params': linear_tints(v['tints'])}
                         for v in spec['variants']],
            'neutral': linear_tints({}), 'out': str((base / spec['out']).resolve())}


def dye_mask_array(path):
    """The dye mask as linear 0-1 RGBA. An RGB mask is refused: Unreal reads a missing alpha as 1, which would tint
    every texel through Tint_A (write A = 0 explicitly, as dye_mask_pack.py does)."""
    from PIL import Image
    with Image.open(path) as im:
        if im.mode != 'RGBA':
            raise VariantError(f'dye mask must be RGBA with A = 0 where unused, got {im.mode}: {path}')
        import numpy as np
        return np.asarray(im, dtype=np.float32) / 255.0


def probe_points(points, mask):
    """Declared probe UVs (u right, v down from the top, as Unreal render targets read) with the dye mask values the
    material should see there. The expected colour is computed from these values, never from assumed bands."""
    out = []
    h, w = mask.shape[:2]
    for p in points:
        u, v = p['uv']
        if not (0 <= u <= 1 and 0 <= v <= 1):
            raise VariantError(f"probe {p.get('name')}: uv outside 0-1")
        px = mask[min(h - 1, int(v * h)), min(w - 1, int(u * w))]
        out.append({'name': p['name'], 'uv': [u, v], 'mask': [round(float(x), 4) for x in px]})
    return out


def collect(out, mode, run_id, rc):
    """The report of THIS run only: a nonzero exit or a report from another run (stale file) never passes."""
    report = Path(out) / f'variants-{mode}.json'
    data = json.loads(report.read_text(encoding='utf-8')) if report.is_file() else {'result': 'no report'}
    if data.get('run_id') != run_id:
        data = {'result': 'fail', 'error': f'stale or foreign report (run_id {data.get("run_id")} != {run_id})'}
    if rc != 0:
        data['result'] = 'fail'
        data['error'] = data.get('error', '') + f' process exit code {rc}'
    data['rc'] = rc
    return data


def run_mode(config, mode, timeout_min):
    out = Path(config['out'])
    out.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex
    cfg_path = out / 'variants-config.json'
    cfg_path.write_text(json.dumps(config | {'run_id': run_id}, indent=1), encoding='utf-8')
    env = dict(os.environ, UZ_VARIANTS_CONFIG=str(cfg_path), UZ_VARIANTS_MODE=mode)
    log = out / f'ue_variants_{mode}.log'
    cmd = [str(UNREAL_CMD), str(PROJECT), '-run=pythonscript', f'-script={(HERE / "ue_variants_editor.py").as_posix()}',
           '-unattended', '-nop4', '-nosplash', '-AllowCommandletRendering', '-stdout', '-FullStdOutLogOutput']
    t0 = time.time()
    with log.open('w', encoding='utf-8', errors='replace') as f:
        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
        print(json.dumps({'mode': mode, 'pid': proc.pid, 'log': str(log)}), flush=True)
        try:
            rc = proc.wait(timeout=timeout_min * 60)
        except subprocess.TimeoutExpired:
            subprocess.call(['taskkill', '/PID', str(proc.pid), '/T', '/F'])
            raise SystemExit(f'{mode}: timed out after {timeout_min} min; process tree {proc.pid} stopped')
    data = collect(out, mode, run_id, rc)
    data['seconds'] = round(time.time() - t0, 1)
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--spec', required=True)
    ap.add_argument('--timeout-min', type=float, default=10.0)
    ap.add_argument('--mode', choices=('all', 'build', 'verify'), default='all')
    a = ap.parse_args()
    spec_path = Path(a.spec).resolve()
    try:
        config = validate(json.loads(spec_path.read_text(encoding='utf-8')), spec_path.parent)
    except VariantError as e:
        raise SystemExit(f'VARIANTS REFUSED: {e}')
    results = {}
    for mode in (('build', 'verify') if a.mode == 'all' else (a.mode,)):
        results[mode] = run_mode(config, mode, a.timeout_min)
        if results[mode].get('result') != 'ok':
            break
    report = {'spec': str(spec_path), 'namespace': config['namespace'], 'results': results,
              'result': 'ok' if all(r.get('result') == 'ok' for r in results.values()) and len(results) else 'fail'}
    Path(config['out'], 'variants-report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print(json.dumps({k: v.get('result') for k, v in results.items()} | {'result': report['result']}))
    sys.exit(0 if report['result'] == 'ok' else 1)


if __name__ == '__main__':
    main()
