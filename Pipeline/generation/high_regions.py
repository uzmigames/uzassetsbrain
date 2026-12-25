"""Two resumable Meshy jobs for head/neck and left hand, then rigid regional import.

Inputs are the registered concept_regions receipt and regional base. No image generation.
Head uses one registered image at 4K; all three views remain review evidence. Hand uses two views at 2K.
--head-glb and --hand-glb permit offline import repair without spending credits.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys

sys.path.insert(0, str(Path(__file__).parent))
import meshy_run


GENERATION_VIEWS = {'head': ('front',), 'hand-left': ('hand-palmar', 'hand-dorsal')}


def generation_images(region, refs, head_view='front'):
    """Keep generation inputs distinct from the complete geometry-review views."""
    if head_view not in ('front', 'side'):
        raise ValueError('head generation view must be front or side')
    if region == 'head':
        return [refs[head_view]]
    return [refs[key] for key in GENERATION_VIEWS[region]]


def preserve_offline_source(source, out, region):
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError('missing GLB: '+str(source))
    dest = Path(out)/'sources'/region/'model.glb'
    dest.parent.mkdir(parents=True,exist_ok=True)
    if source != dest.resolve():
        shutil.copyfile(source,dest)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise ValueError('offline source copy differs')
    return dest, {'offline_import': True, 'copied_from': str(source), 'sha256':digest}


def verified_generation_views(record, refs, requested_keys):
    """An offline GLB or old journal must not inherit the current request's provenance."""
    if record.get('offline_import'):
        return {}
    actual = record.get('references', [])
    expected = [{'path': str(Path(refs[key]).resolve().relative_to(meshy_run.ROOT)),
                 'sha256': hashlib.sha256(Path(refs[key]).read_bytes()).hexdigest()}
                for key in requested_keys]
    if actual != expected:
        raise ValueError('Meshy journal references differ from the requested generation views')
    return {key: refs[key] for key in requested_keys}


def inputs(receipt, base=None):
    data = json.loads(Path(receipt).read_text(encoding='utf8'))
    if data.get('status') != 'pass' or data.get('method') != 'unchanged_registered_regional_references':
        raise ValueError('passed regional concept receipt required')
    if base is not None and Path(base).resolve() != Path(data['base']).resolve():
        raise ValueError('base differs from registered concept donor')
    for path, digest in data['inputs'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError('changed concept input: '+path)
    if str(Path(data['base']).resolve()) not in data['inputs']:
        raise ValueError('base hash missing from receipt')
    keys = ('front', 'back', 'side', 'hand-palmar', 'hand-dorsal')
    result = {}
    for key in keys:
        item = data['images'][key]
        path = Path(item['path']).resolve()
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('changed image: ' + key)
        result[key] = str(path)
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True)
    p.add_argument('--base', required=True)
    p.add_argument('--receipt', required=True)
    p.add_argument('--name', default='Character')
    p.add_argument('--head-glb')
    p.add_argument('--hand-glb')
    p.add_argument('--head-view', choices=('front', 'side'), default='front',
                   help='registered head generation input; all views still reviewed')
    p.add_argument('--hand-yaw-deg', type=float, default=0)
    p.add_argument('--timeout-min', type=float, default=45)
    p.add_argument('--blender-timeout-min', type=float, default=30)
    a = p.parse_args(argv)
    refs = inputs(a.receipt, a.base)
    if not Path(a.base).is_file():
        raise ValueError('missing regional base')
    out = Path(a.out).resolve()
    (out / 'high').mkdir(parents=True, exist_ok=True)
    jobs = {}
    for region, keys, existing in [('head', ('front','back','side'), a.head_glb),
                                    ('hand-left', ('hand-palmar','hand-dorsal'), a.hand_glb)]:
        if existing:
            glb, record = preserve_offline_source(existing, out, region)
        else:
            glb, record = meshy_run.generate(out / region, region, generation_images(region, refs, a.head_view), a.timeout_min, 20, print)
        from PIL import Image
        framing = {}
        for key in keys:
            mask = meshy_run.figure_mask(refs[key])
            ys, xs = mask.nonzero()
            if not len(ys):
                raise ValueError('reference has no measurable foreground: ' + key)
            with Image.open(refs[key]) as im:
                framing[key] = {'size':list(im.size), 'bbox':[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]}
        generated_keys = (a.head_view,) if region == 'head' else GENERATION_VIEWS[region]
        jobs[region] = {'glb': str(glb), 'task_id': record.get('id'),
                        'source_provenance':record if existing else {'sha256':hashlib.sha256(glb.read_bytes()).hexdigest()},
                        'generation_views': verified_generation_views(record, refs, generated_keys),
                        'views': {k: refs[k] for k in keys}, 'framing':framing}
    spec = {'base': str(Path(a.base).resolve()), 'jobs': jobs, 'name': a.name, 'hand_yaw_deg':a.hand_yaw_deg}
    spec_path = out / 'high' / 'input.json'
    spec_path.write_text(json.dumps(spec, indent=2), encoding='utf8')
    command = [str(meshy_run.BLENDER), '-b', '--factory-startup', '--python-exit-code', '2',
               '--python', str(Path(__file__).with_name('high_regions_blender.py')), '--',
               '--spec', str(spec_path), '--out', str(out)]
    with (out / 'high' / 'blender.log').open('w', encoding='utf8') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True,
                       timeout=a.blender_timeout_min*60)
    report = json.loads((out/'high'/'import-report.json').read_text())
    if not report.get('saved_reopened') or sum(len(r['renders']) for r in report['regions'].values()) != 5:
        raise ValueError('incomplete regional saved-scene/render evidence')
    for region in ('head','hand-left','hand-right'):
        if not (out/'review'/('close-'+region+'.png')).is_file():
            raise ValueError('missing regional close: '+region)
    for region in report['regions'].values():
        for view, pair in region['renders'].items():
            meshy_run.board(pair['image'], pair['render'], out/'review'/('clay-board-'+view+'.png'))
    report['status'] = 'pass'
    report['status_scope'] = 'import completed; geometry acceptance pending independent review'
    (out/'high'/'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
