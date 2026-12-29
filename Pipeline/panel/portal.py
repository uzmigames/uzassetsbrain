"""The list and the 3D previews of the native results viewer (UzCatalog, Toolbox/catalog; README.md beside this file).

  python Pipeline/panel/portal.py --index         writes cache/catalog.json: every creature and environment, its newest model, its step
  python Pipeline/panel/portal.py --build MODEL   builds the newest preview GLB of one model, and writes the list
  python Pipeline/panel/portal.py --photograph CREATURE VIEW   the final picture of a view kept in the screenshots tab, in 4K

UzCatalog runs both by itself. The list also says in which step each creature is, with the pictures worth seeing of every step
(process()). Reviews and
corrections stay in `Pipeline/production/run.py status` and `occurrences.py`.

Stdlib plus Pillow, and NumPy for the levels of a creature with a hand item. The newest model of a creature is chosen by model_source; its preview is cached in cache/glb/. Read-only on project data.
"""
import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'Pipeline/production'))
sys.path.insert(0, str(HERE))
sys.path.append(str(ROOT / 'Pipeline/render'))
sys.path.append(str(ROOT))
import glb_preview  # noqa: E402
import gpu_turn  # noqa: E402
import blend as blend_file  # noqa: E402  (Pipeline/scene, which glb_preview puts on the path)
import game_mesh  # noqa: E402
import map_steps  # noqa: E402
import occurrences  # noqa: E402
import piece_look  # noqa: E402
import run as runner  # noqa: E402

_prod = {}


def stat_sig(path):
    try:
        s = Path(path).stat()
        return (s.st_mtime_ns, s.st_size)
    except OSError:
        return None


def production(cdir):
    """The runner object, rebuilt only when production.json changes (it is append-only and hash-chained)."""
    sig = stat_sig(cdir / 'Project/production.json')
    hit = _prod.get(cdir)
    if hit and hit[0] == sig:
        return hit[1]
    prod = runner.Production(rel(cdir))
    _prod[cdir] = (sig, prod)
    return prod


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def creature_dirs():
    return sorted(p.parents[1] for p in ROOT.glob('Creatures/*/*/Project/production.json'))


GLB = HERE / 'cache' / 'glb'
SETS = HERE / 'cache' / 'sets'   # the 3D sets of the screenshots, by family, creature and picture (Pipeline/screenshots)
PREVIEW_MAKER, DOCUMENT_MAKER = HERE / 'glb_preview.py', ROOT / 'Pipeline/scene/blend.py'
DOCUMENTS = 40   # of .blend files are kept in cache/scenes, the last ones used
HAIR_MAKER, CARD_MAKER = HERE / 'hair_mesh.py', HERE / 'card_mesh.py'
VIEWER = ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe'
SCENE_MAKER, LEVEL_MAKER, LOOK, GAME = HERE / 'props_scene.py', HERE / 'level_scene.py', HERE / 'stone_look.py', HERE / 'game_mesh.py'
SKETCH_MAKER = HERE / 'sketch_scene.py'
SCENES = 'catalog.json'   # in the folder of an environment: the scenes it is shown in
LAST = GLB / 'last.json'   # {creature/piece: the newest finished preview}, shown while a newer one is being built
def write_json(path, data):
    """In one step: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data, indent=1), encoding='utf8')
    os.replace(tmp, path)


def previews():
    """{creature/piece: its newest finished preview}."""
    try:
        return json.loads(LAST.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def finished(name, src, out):
    """What the viewer shows of a finished preview; recorded as the newest one of the piece."""
    fur = src.get('hair') or {}
    maps = {**src['maps'], **({fur['name']: fur['maps']} if 'cards' in fur else {})}
    files = [Path(m) for entry in maps.values() for m in entry.values() if m and Path(m).is_file()]
    info = {'glb': rel(out), 'stats': json.loads(out.with_suffix('.json').read_text(encoding='utf8')),
            'textures': textures(maps), 'label': src['label'],
            'time': max(f.stat().st_mtime for f in [Path(src['blend']), *files])}
    table = previews()
    if table.get(name) != info:
        table[name] = info
        write_json(LAST, table)
    return info


def attempt_dirs(prod, piece, stage):
    """The stage's runner attempt folders, newest first."""
    opened = [e for e in prod.events if e['action'] == 'open' and e['piece'] == piece and e['stage'] == stage]
    dirs = [ROOT / e['data']['dir'] for e in reversed(opened) if e['data'].get('dir')]
    return [d for d in dirs if d.is_dir()]


def moving_mesh(cdir, prod, piece, low):
    """The mesh that shows the most of this low: its animated clips, else its rig, else the low itself. Files older than the
    low belong to another UV and are left out. A rig never hides clips: the runner registers it after they were made. A hand
    item is its own low: the clips move the creature that holds it."""
    if any(p['id'] == piece and p['kind'] == 'hand_item' for p in prod.pieces):
        return low
    meshes = [next((f for d in attempt_dirs(prod, piece, stage) for f in sorted(d.glob(pattern))), None)
              for stage, pattern in (('rig', 'rig/rig.blend'), ('engine_check', 'anim/animations.blend'))]
    loose = [m for base in ('Temp', 'Docs/sources') for m in (cdir / base).rglob('animations.blend')]   # a closed project
    meshes = [m for m in [*meshes, *loose] if m and m.stat().st_mtime > low.stat().st_mtime]            # has no Temp/
    named = lambda folder: {f.name for f in folder.glob('*.fbx')}
    clips, delivered = {m: named(m.parent / 'fbx') for m in meshes if m.name == 'animations.blend'}, named(cdir / 'Final/animations')
    since = max((m.stat().st_mtime for m in clips if delivered and clips[m] == delivered), default=0)
    clips = {m: len(c) for m, c in clips.items() if m.stat().st_mtime >= since}      # a set from before the delivered one is replaced, also when it had more clips
    if clips:                                              # an iteration with a few clips never hides the whole set
        return max(clips, key=lambda m: (clips[m], m.stat().st_mtime))
    return next(iter(meshes), low)


def place(cdir, path):
    """Where a file of the creature is, in words: 'NN-stage aN' of the runner, or its folder."""
    parts = path.relative_to(cdir).parts
    return ' '.join(parts[3:5]) if parts[0] == 'Project' else '/'.join(parts[:-1])


def painted_piece(colour):
    """The piece a paint in progress belongs to: that of the runner attempt in the lane.json of its work folder."""
    try:
        attempt = Path(json.loads((colour.parents[2] / 'lane.json').read_text(encoding='utf8'))['attempt'])
    except (OSError, ValueError, KeyError):
        return None
    return attempt.parts[attempt.parts.index('Project') + 1] if 'Project' in attempt.parts else None


def delivered_paint(cdir, sets, paint):
    """The BaseColor (master size) that Final/ holds for these texture sets when it is another picture than `paint`, the one the runner
    registered: a touch-up that the owner ordered after the stages had passed. None while both are the same, told by the size of the files:
    reading them costs almost a second for each creature."""
    if not paint or not paint.is_file():
        return None
    found = (f for s in sets for f in sorted((cdir / 'Final').glob(f'**/master/T_*_{s}_BaseColor.png')))
    return next((f for f in found if f.stat().st_size != paint.stat().st_size), None)


def painted_model(cdir, prod, piece, cited):
    """The painted creature as it is now, for a piece whose low and paint come from the runner: the newest painted maps
    (runner paint attempt, Final/ when its paint is another one, or the export a current correction cites) on the newest
    mesh that carries that low (animated clips, else the rig, else the low). Work in Temp/ is labelled as not registered.
    Maps or a rig older than the low belong to another UV and are left out."""
    def first(stage, pattern):
        return next((f for d in attempt_dirs(prod, piece, stage) for f in sorted(d.glob(pattern))), None)
    low = first('low_uv', 'low/*.blend')
    if not low:
        return None
    since = low.stat().st_mtime
    paint, sets = first('paint', 'maps/*_BaseColor.png'), next((p.get('texture_sets', []) for p in prod.pieces if p['id'] == piece), [])
    colours = [paint, *(c for c in cited if c.name.endswith('_BaseColor.png')), delivered_paint(cdir, sets, paint),
               *(c for c in (cdir / 'Temp').rglob('progress/*/*_BaseColor.png') if painted_piece(c) == piece)]   # a paint that is
                                                                          # being made: uz_paint.py progress
    colours = [c for c in colours if c and c.is_file() and c.stat().st_mtime > since]
    if not colours:
        return None
    folder = max(colours, key=lambda c: c.stat().st_mtime).parent
    maps = {}
    for colour in sorted(folder.glob('*_BaseColor.png')):
        stem = colour.name[:-len('_BaseColor.png')]
        name = next((s for s in sets if stem.endswith(f'_{s}')), stem)            # Final/ writes T_<Name>_<Set>_BaseColor.png
        maps[name] = {'basecolor': str(colour)}
        for kind in ('Normal', 'ORM', 'AO', 'Emissive', 'Opacity'):
            if (folder / f'{stem}_{kind}.png').is_file():
                maps[name][kind.lower()] = str(folder / f'{stem}_{kind}.png')
        if paint and 'ao' not in maps[name] and (paint.parent / f'{name}_AO.png').is_file():
            maps[name]['ao'] = str(paint.parent / f'{name}_AO.png')           # Final/ holds it only inside the ORM; same bake
    mesh = moving_mesh(cdir, prod, piece, low)
    looks = f'painted · maps {place(cdir, folder / "x")}'
    if folder.parent.name == 'progress':
        state = json.loads((folder / 'progress.json').read_text(encoding='utf8'))
        looks = f'being painted · {len(state["done"])} of {state["total"]} materials: {", ".join(state["done"])}'
    return {'blend': mesh, 'maps': maps, 'label': f'{looks} · mesh {place(cdir, mesh)}',
            'registered': 'Temp' not in (folder.relative_to(cdir).parts[0], mesh.relative_to(cdir).parts[0]),
            'source': rel(mesh.parent)}


def model_source(cdir, prod, piece):
    """The piece's model to look at in 3D: the painted creature of the runner (painted_model), else the baked low of its
    current correction (part-bake-sets-v1 report, normal and
    AO maps), else that correction's low, else the runner's newest low_uv low, else the correction's blend, else the
    runner's fit placement (a high, decimated for viewing) or source high. The assembly piece shows its newest saved
    assembly scene."""
    if any(p['id'] == piece and p['kind'] == prod.recipe.get('assembly_kind') for p in prod.pieces):
        scenes = sorted((cdir / 'Project' / piece / 'Stages').glob('*/a*/assembly.blend'),
                        key=lambda s: int(s.parent.name[1:]) if s.parent.name[1:].isdigit() else -1)
        if scenes:
            return {'blend': scenes[-1], 'maps': {}, 'label': f'assembly {scenes[-1].parent.name} (decimated)',
                    'registered': True, 'source': rel(scenes[-1].parent), 'max_tris': 600_000}
        return None
    # What is current comes from the owner's corrections first (occurrences.py current), then the runner (the review
    # panel's rule). A Temp/ bake counts only when a current candidate of the piece cites its low, a file in its folder,
    # or a low beside its folder: an unregistered preview bake (the 03-Head-v2 preview with blank AO islands) never
    # poses as the piece, and a superseded runner low (the rejected automatic UV) never hides the corrected one.
    items = sorted((i for i in occurrences.state(cdir).values()
                    if i.get('piece') == piece and i.get('status') != 'resolved' and i['candidates']),
                   key=lambda i: i['candidates'][-1]['utc'], reverse=True)
    cited = [(i['id'], ROOT / f['path']) for i in items for f in i['candidates'][-1]['files']]
    current = painted_model(cdir, prod, piece, [c for _i, c in cited])
    if current:
        return current
    reports = []
    for report in (cdir / 'Temp').rglob('bake-report.json') if (cdir / 'Temp').is_dir() else []:
        if piece not in report.relative_to(cdir).as_posix():
            continue
        try:
            data = json.loads(report.read_text(encoding='utf8'))
        except (OSError, ValueError):
            continue
        low = Path(data.get('low', ''))
        if data.get('schema') != 'part-bake-sets-v1' or not low.is_file():
            continue
        if not any(c == low or c.is_relative_to(report.parent.parent) for _i, c in cited):   # the piece's work folder
            continue
        maps = {k: {'normal': v.get('normal_map'), 'ao': v.get('ao_map')} for k, v in data.get('sets', {}).items()}
        reports.append((report.stat().st_mtime, low, maps, report))
    # Toolbox bakes (bake.maps, contract uzasset.bake/1) are the adopted bake route (AGENTS.override.md, Toolbox first)
    # and win over a Blender bake of the same piece.
    for report in (cdir / 'Temp').rglob('report.json') if (cdir / 'Temp').is_dir() else []:
        if piece not in report.relative_to(cdir).as_posix():
            continue
        try:
            data = json.loads(report.read_text(encoding='utf8'))
        except (OSError, ValueError):
            continue
        if not str(data.get('bake_contract', '')).startswith('uzasset.bake/') or not data.get('source_files'):
            continue
        low = Path(data['source_files'][0]['path'])
        normal, ao = report.parent / 'bake_1001_Normal.png', report.parent / 'bake_1001_AO.png'
        if not normal.is_file():   # maps renamed per set into the work folder's maps/ (10-Hat bells-v9)
            named = report.parent.parent / 'maps'
            normal = next(iter(sorted(named.glob('*_Normal.png'))), normal) if named.is_dir() else normal
            ao = next(iter(sorted(named.glob('*_AO.png'))), ao) if named.is_dir() else ao
        if not low.is_file() or not normal.is_file():
            continue
        if not any(c == low or c.is_relative_to(report.parent.parent) for _i, c in cited):
            continue
        reports.append((report.stat().st_mtime + 1e9, low, {'toolbox': {'normal': str(normal), 'ao': str(ao) if ao.is_file() else None}},
                        report))
    # A paint export cited by a current candidate (<prefix>_<set>_BaseColor/_Normal/_ORM.png, painter_export_maps.py)
    # is the painted look of the piece: shown on the baked low it was painted on.
    painted = next((c for _i, c in cited if c.name.endswith('_BaseColor.png') and c.is_file()), None)
    if reports:
        _m, low, maps, report = max(reports, key=lambda r: r[0])
        if painted:
            stem = painted.name[:-len('_BaseColor.png')]
            paint = {'basecolor': str(painted)}
            for kind, suffix in (('normal', '_Normal.png'), ('orm', '_ORM.png'), ('ao', '_AO.png')):
                if (painted.parent / f'{stem}{suffix}').is_file():
                    paint[kind] = str(painted.parent / f'{stem}{suffix}')
            return {'blend': low, 'maps': {'paint': paint}, 'label': 'painted low (UzPainter export)', 'registered': False,
                    'source': rel(painted.parent)}
        tool = 'toolbox bake' if 'toolbox' in maps else 'Blender bake'
        return {'blend': low, 'maps': maps, 'label': f'baked low (normal + AO, {tool})', 'registered': False,
                'source': rel(report.parent)}
    blends = [(occ, c) for occ, c in cited if c.suffix == '.blend' and c.is_file()]
    low = next(((occ, c) for occ, c in blends if 'low' in c.name.lower()), None)
    if low:
        return {'blend': low[1], 'maps': {}, 'label': f'{low[0]} low (no bake yet)', 'registered': '/Temp/' not in f'/{rel(low[1])}',
                'source': rel(low[1])}

    def runner_blend(stage, patterns):
        opened = next((e for e in reversed(prod.events) if e['action'] == 'open' and e['piece'] == piece
                       and e['stage'] == stage), None)
        d = ROOT / opened['data']['dir'] if opened and opened['data'].get('dir') else None
        for pattern in patterns:
            hit = next(iter(sorted(d.glob(pattern))), None) if d and d.is_dir() else None
            if hit:
                return hit, f'{stage} a{opened["data"]["attempt"]}'
        return None, None
    blend, label = runner_blend('low_uv', ('low/*.blend',))
    if blend:
        normals = [f for d in attempt_dirs(prod, piece, 'bake') for f in sorted(d.glob('maps/*_Normal.png'))]
        normal = next((f for f in normals if f.stat().st_mtime > blend.stat().st_mtime), None)   # an older bake is of another UV
        mesh = moving_mesh(cdir, prod, piece, blend)       # not painted, not even baked yet, but its rig and clips are already shown
        if normal:
            ao = normal.with_name(normal.name.replace('_Normal.png', '_AO.png'))
            return {'blend': mesh, 'maps': {'bake': {'normal': str(normal), 'ao': str(ao) if ao.is_file() else None}},
                    'label': 'baked low (normal + AO, runner)' + (f' · mesh {place(cdir, mesh)}' if mesh != blend else ''),
                    'registered': 'Temp' not in mesh.relative_to(cdir).parts[0], 'source': rel(normal.parent)}
        return {'blend': mesh, 'maps': {}, 'label': 'low (runner)' + (f' · mesh {place(cdir, mesh)}' if mesh != blend else ''),
                'registered': 'Temp' not in mesh.relative_to(cdir).parts[0], 'source': label if mesh == blend else rel(mesh.parent)}
    if blends:
        occ, hit = blends[0]
        return {'blend': hit, 'maps': {}, 'label': f'{occ} candidate', 'registered': '/Temp/' not in f'/{rel(hit)}',
                'source': rel(hit)}
    for stage, patterns, text in (('fit', ('fit/placed.blend',), 'fit placement (high)'),
                                  ('source', ('high/*.blend',), 'source high')):
        blend, label = runner_blend(stage, patterns)
        if blend:
            return {'blend': blend, 'maps': {}, 'label': text, 'registered': True, 'source': label}
    return None


VARIANT = 'uz.variant/1'


def variants(cdir):
    """{piece: {variant: its folder}} from Variants/<Name>/variant.json: another look of a piece, on the same mesh, UV,
    rig and clips."""
    out = {}
    for note in sorted((cdir / 'Variants').glob('*/variant.json')):
        data = json.loads(note.read_text(encoding='utf8'))
        if data.get('format') != VARIANT or not data.get('piece') or not data.get('name'):
            raise ValueError(f'{rel(note)}: needs format {VARIANT}, piece and name')
        if '/' in data['name'] or '@' in data['name'] or data['name'] in out.setdefault(data['piece'], {}):
            raise ValueError(f'{rel(note)}: the name is taken, or has a / or @ in it')
        out[data['piece']][data['name']] = note.parent
    return out


def variant_source(prod, piece, folder, base):
    """The piece's model with the variant's maps (Variants/<Name>/maps/<set>_<Map>.png) in place of its own; a map the
    variant does not have is the piece's. Maps named as the cards of the piece (Feathers_BaseColor.png) dress the cards. Maps
    older than the low belong to another UV: None, as for the piece."""
    low = next((f for d in attempt_dirs(prod, piece, 'low_uv') for f in sorted(d.glob('low/*.blend'))), None)
    since = low.stat().st_mtime if low else 0
    maps = {}
    for colour in sorted((folder / 'maps').glob('*_BaseColor.png')):
        stem = colour.name[:-len('_BaseColor.png')]
        own = {kind.lower(): folder / 'maps' / f'{stem}_{kind}.png' for kind in ('BaseColor', 'Normal', 'ORM', 'AO', 'Emissive', 'Opacity')}
        maps[stem] = {k: str(f) for k, f in own.items() if f.is_file()}
        if any(Path(f).stat().st_mtime <= since for f in maps[stem].values()):
            return None
    if not base or not maps:
        return None
    fur = base.get('hair') or {}
    if 'cards' in fur and fur['name'] in maps:
        base = {**base, 'hair': {**fur, 'maps': {**fur['maps'], **maps.pop(fur['name'])}}}
    if 'strands' in fur and (tint := json.loads((folder / 'variant.json').read_text(encoding='utf8')).get('hair_tint')):
        base = {**base, 'hair': {**fur, 'tint': {**fur['tint'], **tint}}}
    return {**base, 'maps': {k: {**base['maps'].get(k, {}), **maps.get(k, {})} for k in sorted({*base['maps'], *maps})},
            'label': f'variant {folder.name} · {base["label"]}', 'source': rel(folder)}


def dressed(cdir, prod, piece):
    """The model of a piece, a painted creature with its fur when that is made."""
    base = model_source(cdir, prod, piece)
    fur = strands(cdir) if base and piece == prod.pieces[0]['id'] and any(m.get('basecolor') for m in base['maps'].values()) else None
    return {**base, 'hair': fur} if fur else base


def source(cdir, prod, model):
    """The files of one model of the list: a piece, or "<piece>@<variant>"."""
    piece, _at, name = model.partition('@')
    base = dressed(cdir, prod, piece)
    return variant_source(prod, piece, variants(cdir)[piece][name], base) if name else base


MAP_SIZE = 2048   # the class resolution the maps are delivered at


def small_maps(key, maps, size=MAP_SIZE):
    """Copies of the baked maps at preview size, made with PIL (no colour management): the normal map as lossless 8-bit
    PNG, the AO as JPEG, an opacity map as the alpha of its base colour (PNG). The GLB takes them as they are."""
    from PIL import Image
    out = {}
    folder = GLB / 'maps'
    folder.mkdir(parents=True, exist_ok=True)
    for name, entry in maps.items():
        out[name] = {}
        for kind, path in entry.items():
            if not path or not Path(path).is_file():
                continue
            if kind == 'opacity':
                continue
            alpha = entry.get('opacity') if kind == 'basecolor' else None
            lossless = kind in ('normal', 'orm') or alpha   # vectors and packed channels stay exact; colour and AO as JPEG
            target = folder / f'{key}-{hashlib.sha1(name.encode()).hexdigest()[:8]}-{kind}.{"png" if lossless else "jpg"}'
            if not target.is_file():
                with Image.open(path) as im:
                    im = eight_bit(im).convert('L' if kind == 'ao' else 'RGB')
                    if alpha:
                        with Image.open(alpha) as mask:
                            im.putalpha(eight_bit(mask).convert('L').resize(im.size))
                    im = im.resize((size, size), Image.LANCZOS) if max(im.size) > size else im
                    im.save(target, 'PNG' if lossless else 'JPEG', **({} if lossless else {'quality': 92}))
            out[name][kind] = str(target)
    return out


def documents(blend):
    """The open documents that hold a .blend, the cheapest first: the one its writer laid beside it, then the one that UzToolbox writes
    once for this file and that lies in cache/scenes from then on."""
    if twin := glb_preview.document(blend):
        yield twin
    folder = GLB.parent / 'scenes'
    file = folder / (hashlib.sha1('|'.join(f'{f}:{stat_sig(f)}' for f in (blend, DOCUMENT_MAKER)).encode()).hexdigest() + '.uzsource')
    if file.is_file():
        os.utime(file)
    else:
        folder.mkdir(parents=True, exist_ok=True)
        half = file.with_stem(file.stem + '-new')
        try:
            blend_file.document(blend, half)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            raise glb_preview.Refused(f'no document of {Path(blend).name}: {str(exc)[-1500:]}') from exc
        os.replace(half, file)
        for old in sorted(folder.glob('*.uzsource'), key=lambda f: f.stat().st_mtime, reverse=True)[DOCUMENTS:]:
            old.unlink(missing_ok=True)
            shutil.rmtree(old.with_stem(old.stem + '-new').with_suffix(''), ignore_errors=True)   # the pictures that were packed in it
    yield file


def write_preview(source, out, maps, max_tris):
    """The model of the list from any source; what was done, for the log."""
    said = []
    if Path(source).suffix.lower() in glb_preview.KINDS:
        return f'{Path(source).name}: {glb_preview.make(source, out, maps, max_tris)}'
    try:
        for file in documents(source):
            try:
                return '\n'.join([*said, f'{file.name}: {glb_preview.make(file, out, maps, max_tris)}'])
            except (glb_preview.Refused, KeyError) as exc:
                said.append(f'{file.name}: {type(exc).__name__}: {exc}')
    except glb_preview.Refused as exc:
        said.append(str(exc))
    raise ValueError('\n'.join(said))


def build_glb(key, src, out, name):
    log, made = out.with_suffix('.log'), out.with_stem(out.stem + '-bald') if src.get('hair') else out
    try:
        maps = small_maps(key, src['maps'], src.get('map_size', MAP_SIZE))
        log.write_text(write_preview(src['blend'], made, maps, src.get('max_tris', 300_000)), encoding='utf8')
        if made != out and ready(made):
            grow(made, src, out, log)
        if out.is_file():
            finished(name, src, out)
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, glb_preview.Refused) as exc:   # ValueError, KeyError: a source replaced while it was read
        log.write_text(f'{type(exc).__name__}: {exc}', encoding='utf8')


def grow(bald, src, out, log):
    """The model with its fur in place of the one without; a fur that belongs to another mesh is left out and said in the log."""
    import card_mesh
    import hair_mesh
    stats, fur = json.loads(bald.with_suffix('.json').read_text(encoding='utf8')), src['hair']
    picture = next(m['basecolor'] for m in src['maps'].values() if m.get('basecolor'))
    try:
        if 'cards' in fur:
            stats['hair'] = card_mesh.add(bald, Path(fur['cards']), fur['maps'], name=fur['material'])
            for k in ('triangles', 'vertices', 'materials'):   # a part of the model that is delivered, unlike the strands
                stats[k] = stats.get(k, 0) + stats['hair'][k]
        else:
            stats['hair'] = hair_mesh.add(bald, Path(fur['strands']), picture, fur['tint'], fur['share'], fur['wide'])
    except (OSError, ValueError, KeyError) as exc:
        with open(log, 'a', encoding='utf8') as f:
            f.write(f'\nHAIR LEFT OUT {type(exc).__name__}: {exc}')
    os.replace(bald, out)
    bald.with_suffix('.json').unlink()
    write_json(out.with_suffix('.json'), stats)      # last: the model is complete


def textures(maps):
    """The source maps (the baked or painted files, not the preview copies): [{set, maps: [{kind, path, size}]}]."""
    from PIL import Image
    out = []
    for name, entry in maps.items():
        rows = []
        for kind in ('basecolor', 'normal', 'orm', 'ao', 'emissive', 'opacity'):
            if entry.get(kind) and Path(entry[kind]).is_file():
                with Image.open(entry[kind]) as im:   # reads the header only
                    rows.append({'kind': kind, 'path': rel(entry[kind]), 'size': f'{im.width} x {im.height}'})
        if rows:
            out.append({'set': name, 'maps': rows})
    return out


def model_key(src):
    """The name of the preview of these exact files."""
    parts = [str(src['blend']), str(stat_sig(src['blend'])), str(stat_sig(PREVIEW_MAKER)), str(src.get('map_size', MAP_SIZE))]
    parts += [f'{m}:{stat_sig(m)}' for v in src['maps'].values() for m in v.values() if m]
    if src.get('hair'):
        fur = src['hair']
        files = [fur['cards'], *fur['maps'].values(), CARD_MAKER] if 'cards' in fur else [fur['strands'], HAIR_MAKER]
        parts += [json.dumps(fur, sort_keys=True), *(str(stat_sig(f)) for f in files)]
    return hashlib.sha1('|'.join(parts).encode()).hexdigest()


def ready(out):
    return out.is_file() and out.with_suffix('.json').is_file()   # the exporter writes the .json last: the GLB is complete


def title(piece):
    """'14-Lanterna-Ritual' -> 'Lanterna Ritual'."""
    return re.sub(r'^\d+-', '', piece).replace('-', ' ')


# ---- the steps of a creature that is being made

# The runner's stages in the owner's words, and the pictures worth seeing of each, best first.
STEPS = {
    'source': ('High', ('review/clay-*.png',)),
    'regions': ('ID regions', ('regions/labels-*.png',)),
    'low_uv': ('Low and UV', ('review/layout-id.png', 'review/regions-three_quarter.png', 'review/checker-*.png')),
    'bake': ('Bake', ('maps/*_Normal.png', 'maps/*_AO.png', 'maps/*_ID.png', 'maps/*_Curvature.png', 'review/bake-*.png')),
    'paint': ('Paint', ('review/board-*.png', 'review/basecolor-three_quarter.png', 'review/close-*.png')),
    'rig': ('Rig', ('review/rom-*.png', 'rig/rom/*.png')),
    'engine_check': ('Animation and engine', ('unreal/review/clips/*.png', 'anim/review/anim-*.png', 'unreal/review/unreal-*.png',
                                              'review/engine-*.png')),
    'final': ('Final', ()),
}
VIEWS = ('three_quarter', 'front', 'side', 'left', 'back')
STEP_PICTURES = 8        # what fits in the middle of the window without a scroll bar
CONCEPT_DAYS = 30        # a concept nobody touched for longer is not a creature being made
PICTURES = ('.png', '.jpg')


def modified(path):
    try:
        return path.stat().st_mtime
    except OSError:      # a work file that was replaced while the list was read
        return 0


def ranked(files):
    """The whole creature from the known sides first, then the rest by name."""
    def rank(f):
        return VIEWS.index(view) if (view := f.stem.partition('-')[2]) in VIEWS else len(VIEWS), f.name
    return sorted(files, key=rank)


def shots(cdir, files):
    """[{name, path, width, height}] of the pictures of one step."""
    from PIL import Image
    out = []
    for f in dict.fromkeys(files):
        try:
            with Image.open(f) as im:   # reads the header only
                size = im.size
        except (OSError, ValueError):   # still being written
            continue
        name = f.stem.split('_')[-1] if f.parent.name == 'maps' else f.stem.removeprefix(cdir.name.replace(' ', '-'))
        name = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', re.sub(r'-v\d+$', '', name).lstrip('-0123456789')) or f.stem
        name = re.sub(r'^(clay|labels|board|rom|anim)[-_](detail[-_])?', '', name)   # the step already says it
        out.append({'name': re.sub(r'[-_]+', ' ', name).lower(), 'path': rel(f), 'width': size[0], 'height': size[1]})
        if len(out) == STEP_PICTURES:
            break
    return out


def concept_pictures(cdir, refs=(), piece=''):
    """The references the runner works from (those named after the piece, when there are any), else the newest version of
    every picture in Concept/."""
    chosen = [f for f in (cdir / r for r in refs) if f.suffix.lower() in PICTURES and f.is_file()]
    own = [f for f in chosen if piece and title(piece).replace(' ', '-').lower() in f.stem.lower()]
    if chosen:
        return own or chosen
    newest = {}
    for f in (cdir / 'Concept').glob('*'):
        if f.suffix.lower() in PICTURES:
            stem, _v, version = f.stem.rpartition('-v')
            stem, version = (stem, int(version)) if stem and version.isdigit() else (f.stem, 0)
            newest[stem] = max(newest.get(stem, (-1, f)), (version, f))
    return [f for _stem, (_version, f) in sorted(newest.items())]


def work_pictures(cdir, patterns, since):
    """The pictures of the step that is being worked on in Temp/, before the runner has them: those of the newest folder
    with files named like the step's own, when they are newer than `since`."""
    names = [n for n in (p.rsplit('/', 1)[1] for p in patterns) if not n.startswith('*')]
    folders = {}
    for folder, _dirs, files in os.walk(cdir / 'Temp') if names else ():
        found = [Path(folder, f) for n in names for f in ranked(Path(m) for m in fnmatch.filter(files, n))]
        if found:
            folders[max(map(modified, found))] = found
    newest = max(folders, default=0)
    return folders[newest] if newest > since else []


BESIDE = {'rig': 'rig.blend', 'engine_check': 'animations.blend'}   # steps that are made in Temp/ beside the paint and registered when their turn comes


def begun_in_temp(cdir, prod, piece, stage):
    """Whether the work of a step the runner has not opened yet is already there: a rig, or clips, in Temp/ for the low the piece has now."""
    low = next((f for d in attempt_dirs(prod, piece, 'low_uv') for f in sorted(d.glob('low/*.blend'))), None) if stage in BESIDE else None
    return bool(low) and any(modified(f) > modified(low) for f in (cdir / 'Temp').rglob(BESIDE[stage]))


WHOLE_SET = 50   # clips; the sets of the finished creatures have 53 to 86


def clips_in_temp(cdir):
    """How many clips the fullest set in Temp/ has: the owner sees that they are made while the runner still waits for the paint."""
    return max((len({f.name for f in (m.parent / 'fbx').glob('*.fbx')}) for m in (cdir / 'Temp').rglob('animations.blend')), default=0)


NOW_SECONDS = 900   # a note of what is being painted that is older was left by a paint that was stopped


def materials(cdir, since):
    """The materials of the paint that is being made, in the order they lie on each other: [{name, state: done | now | waiting}] (done: seen on
    the model; fresh: painted since then, and waiting for its export or in it), from the
    work folder of uz_paint.py (its stack, and what `progress` could show). [] before there is a stack."""
    try:
        stacks = [f for f in (cdir / 'Temp').rglob('stack.json') if (f.parent / 'lane.json').is_file() and modified(f) > since]
        if not stacks:
            return []
        work = max(stacks, key=modified).parent
        names = [r['name'] for r in json.loads((work / 'stack.json').read_text(encoding='utf8'))['regions']]
        versions = sorted((f for f in work.glob('progress/*/progress.json') if f.parent.name.isdigit()), key=lambda f: int(f.parent.name))
        done = json.loads(versions[-1].read_text(encoding='utf8'))['done'] if versions else []
        note = work / 'progress/now.json'
        note, age = json.loads(note.read_text(encoding='utf8')) if note.is_file() else {}, time.time() - modified(note)
        now, hidden = note.get('now', '') if age < NOW_SECONDS else '', note.get('painted', [])
        fresh = 'exporting' if note.get('export') else 'painted'
    except (OSError, ValueError, KeyError, TypeError):   # a file that is being written: the next list has it
        return []
    return [{'name': n, 'state': 'now' if n == now else 'done' if n in done else 'waiting', **({'fresh': fresh} if n in hidden and n != now else {}),
             **({'since': modified(work / 'progress/now.json')} if n == now or n in hidden and fresh == 'exporting' else {})} for n in names]   # since: it is at work now


def hair(cdir):
    """The step of the fur, only for a creature that gets it: Docs/hair.json = {kind: groom | cards | groom and cards, state: waiting |
    working | done, pictures: folder with the pictures worth seeing, started, ended: ISO times}. It is made beside paint and rig, so the runner's order does not
    hold it, and a complete Final/ does not make it done: the hair has to be in it. None without the file."""
    try:
        note = json.loads((cdir / 'Docs/hair.json').read_text(encoding='utf8'))
        stamp = lambda k: datetime.fromisoformat(note[k]).timestamp() if note.get(k) else 0
        state = note['state'] if note['state'] in ('waiting', 'working', 'done') else 'stopped'
        folder = cdir / note['pictures'] if note.get('pictures') else None
        found = sorted((f for f in folder.glob('*') if f.suffix.lower() in PICTURES), key=modified, reverse=True) if folder else []
        return {'id': 'hair', 'name': f"{note.get('name', 'Fur')}: {note['kind']}", 'state': state, 'attempt': 0, 'start': stamp('started'), 'end': stamp('ended') if state == 'done' else 0,
                'why': '', 'live': state == 'working' and bool(found), 'pictures': shots(cdir, found)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):   # no fur, or a note that is being written
        return None


def audio(cdir):
    """The step of the sounds, only for a creature that has a plan for them: Audios/plan.json (Pipeline/audio). They are made beside the
    animations, so the runner's order does not hold them, and a complete Final/ does not make them done: they have to be in it. None without the plan."""
    try:
        base, made = cdir / 'Audios', {}
        plan = json.loads((base / 'plan.json').read_text(encoding='utf8'))
        clips = json.loads((ROOT / plan['timing']).read_text(encoding='utf8'))['clips']
        if (base / 'sounds.json').is_file():
            made = json.loads((base / 'sounds.json').read_text(encoding='utf8'))
        there, final = {c for c, cues in made.get('clips', {}).items() if cues}, cdir / 'Final/Audios/sounds.json'
        done = len(there) == len(clips) and final.is_file() and final.read_bytes() == (base / 'sounds.json').read_bytes()
        return {'id': 'audio', 'name': f'Audio: {len(there)} of {len(clips)} clips', 'state': 'done' if done else 'working', 'attempt': 0, 'start': 0,
                'end': modified(final) if done else 0, 'why': '', 'live': False, 'pictures': []}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):   # no plan, or a file that is being written
        return None


def strands(cdir):
    """The fur that is put into the model of the viewer (hair_mesh.py): Docs/hair.json names it as strands: the lod0.npz of the groom, with tint: {group:
    factor}, and share and wide when fewer and wider hairs are enough; or as cards: the npz that card_mesh.py reads, with maps: their pictures
    as T_Feathers_{}.png and name: their material. None until it is there."""
    try:
        note = json.loads((cdir / 'Docs/hair.json').read_text(encoding='utf8'))
        if 'cards' in note:
            maps = {kind.lower(): cdir / note['maps'].format(kind) for kind in ('BaseColor', 'Normal', 'ORM')}
            there = all(f.is_file() for f in (cdir / note['cards'], *maps.values()))
            return {'cards': str(cdir / note['cards']), 'maps': {k: str(f) for k, f in maps.items()}, 'name': note.get('name', 'Cards'),
                    'material': 'preview_' + note.get('name', 'Cards')} if there else None      # the viewer finds the maps of a set by this name
        file = cdir / note['strands']
        return {'strands': str(file), 'tint': note.get('tint', {}), 'share': note.get('share', 1), 'wide': note.get('wide', 1)} if file.is_file() else None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def sketch(cdir):
    """The pre-high of a creature, its volumes in temporary paint, seen from the day it is made until the high replaces it: Docs/sketch/sketch.glb,
    or sketch.npz with the arrays of a stand-in of a map. None: this creature has none, and no such step."""
    return next((f for f in (cdir / 'Docs/sketch/sketch.glb', cdir / 'Docs/sketch/sketch.npz') if f.is_file()), None)


def sketch_step(cdir):
    file = sketch(cdir)
    return [{'id': 'sketch', 'name': 'Pre-high', 'state': 'done', 'attempt': 0, 'start': modified(file), 'end': modified(file), 'why': '', 'live': False,
             'pictures': shots(cdir, [f for f in (file.with_name('preview.png'),) if f.is_file()])}] if file else []


def sketch_scene(file):
    """The call that makes a GLB of a sketch.npz, and its key, as scenes() gives them."""
    parts = [str(file), *(str(stat_sig(f)) for f in (file, SKETCH_MAKER, SCENE_MAKER))]
    return {'call': [str(SKETCH_MAKER), str(file)], 'key': hashlib.sha1('|'.join(parts).encode()).hexdigest()}


def sketch_model(cdir, name):
    """What the viewer shows of a creature that has no high yet: its sketch; {} without one."""
    file = sketch(cdir)
    if not file:
        return {}
    note = file.with_name('sketch.json')   # {"label": ...}: what it is, when it is not the usual sketch (a high on trial)
    info = {'label': json.loads(note.read_text(encoding='utf8'))['label'] if note.is_file() else 'pre-high: a sketch in temporary paint', 'time': modified(file), 'sketch': True}
    if file.suffix == '.glb':
        return {**info, 'glb': rel(file), 'stale': False, 'key': ''}
    key, table = sketch_scene(file)['key'], previews()
    out, last = GLB / f'{key}.glb', table.get(name, {})
    if not ready(out):
        return {**info, 'glb': last['glb'] if last.get('sketch') and (ROOT / last['glb']).is_file() else None, 'stale': True, 'key': key}
    info.update(glb=rel(out), stats={k: v for k, v in json.loads(out.with_suffix('.json').read_text(encoding='utf8')).items() if k != 'scene'})
    if last != info:
        write_json(LAST, {**table, name: info})
    return {**info, 'stale': False, 'key': key}


def process(cdir, prod, piece):
    """The steps of a piece from its concept to its delivery, as the runner has them. A creature whose Final/ is complete is
    done, whatever the runner still holds open."""
    def stamp(events):
        return datetime.fromisoformat(events[-1]['utc']).timestamp() if events else 0
    manifest = cdir / 'Final/final-manifest.json'
    delivered = manifest.is_file()
    passed = [e for e in prod.events if e['action'] == 'references' and e['data'].get('passed')]
    drawn = sketch_step(cdir) if piece == prod.pieces[0]['id'] else []
    ready = delivered or bool(passed or drawn) or any(e['action'] == 'open' for e in prod.events)
    steps = [{'id': 'concept', 'name': 'Concept', 'state': 'done' if ready else 'working', 'attempt': 0, 'start': 0, 'end': stamp(passed),
              'why': '', 'live': False, 'pictures': shots(cdir, concept_pictures(cdir, prod.refs.values(), piece))}, *drawn]
    current = not ready
    for definition in prod.stages(piece):
        stage = definition['id']
        name, patterns = STEPS.get(stage, (stage.replace('_', ' ').capitalize(), ('review/*.png',)))
        st, life = prod.state(piece, stage), prod.lifetime(piece, stage)
        opened, ended = [e for e in life if e['action'] == 'open'], [e for e in life if e['action'] in ('result', 'review')]
        why = str((st['why'] or [''])[0])
        done = delivered or st['status'] == 'done'
        state = ('done' if done else 'waiting' if current else
                 {'pending': 'next', 'open': 'working', 'awaiting_review': 'review', 'failed': 'redo'}.get(st['status'])
                 or ('late' if why.startswith('time box') else 'stopped'))
        if state in ('waiting', 'next') and begun_in_temp(cdir, prod, piece, stage):   # a rig that has its clips is made
            state = 'done' if stage == 'rig' and begun_in_temp(cdir, prod, piece, 'engine_check') else 'working'
            count = clips_in_temp(cdir) if stage == 'engine_check' else 0
            if count:   # made, unless a fault of them has no corrected candidate yet or the set is not whole
                redo = any(i.get('status') == 'open' and i.get('piece') == piece and str(i.get('title')).lower().startswith('animation')
                           for i in occurrences.state(cdir).values())
                state = 'working' if redo or count < WHOLE_SET else 'done'
                name = f'Animation: {count} clips' + (', being fixed' if redo else '')
        pictures = []
        for folder in attempt_dirs(prod, piece, stage):   # the newest attempt that has something to see
            pictures = [f for p in patterns for f in ranked(folder.glob(p))]
            if pictures:
                break
        live = []
        if not done and (not current or state == 'working'):
            live = work_pictures(cdir, patterns, max([stamp(opened[:1]), *map(modified, pictures)]))
        if stage == 'final' and done and (cdir / 'preview.png').is_file():
            pictures = [cdir / 'preview.png']
        steps.append({'id': stage, 'name': name, 'state': state, 'attempt': st['attempt'] or 0, 'start': stamp(opened[:1]),
                      'end': stamp(ended) if st['status'] == 'done' else modified(manifest) if done and stage == 'final' else 0,
                      'why': '' if done or state in ('waiting', 'next', 'working', 'review') else why, 'live': bool(live),
                      'pictures': shots(cdir, live or pictures)})
        if stage == 'paint' and not done and not current:
            steps[-1]['materials'] = materials(cdir, stamp(opened[:1]))
        current = current or not done
    fur = hair(cdir) if piece == prod.pieces[0]['id'] else None
    if fur:   # beside the paint: behind it in the list, before the rig
        at = next((i for i, s in enumerate(steps) if s['id'] in ('rig', 'engine_check', 'final')), len(steps))
        steps.insert(at, fur)
    sounds = audio(cdir) if piece == prod.pieces[0]['id'] else None
    if sounds:   # beside the animations: behind them in the list, before the delivery
        steps.insert(next((i for i, s in enumerate(steps) if s['id'] == 'final'), len(steps)), sounds)
    return steps


def levels(cdir, prod, piece):
    """The delivered LOD1, LOD2... of a piece (GLB), of its newest delivery. Older than the low, they are of another UV."""
    low = next((f for d in attempt_dirs(prod, piece, 'low_uv') for f in sorted(d.glob('low/*.blend'))), None)
    folders = [d / 'deliver' for d in attempt_dirs(prod, piece, 'engine_check')]
    if piece == prod.pieces[0]['id']:   # the root of Final/ holds the body, a hand item has a folder of its own there
        folders.append(cdir / 'Final')
    sets = [files for files in (sorted(f.glob('*_LOD[1-9].glb')) for f in folders) if files]
    newest = max(sets, key=lambda files: modified(files[0]), default=[])
    return [rel(f) for f in newest] if low and newest and modified(newest[0]) > modified(low) else []


HELD = 1   # another number makes the views of held_views again


def held_views(cdir, prod, piece, key, lods):
    """The levels of a creature that holds something: {the delivered LOD of the body: (the view of it with the item in the hand, the LODs of
    that level that the item may have)}. The delivered body has no item: in the engine it is a piece of its own on a socket. Nothing for a
    creature without a hand item, or for the item itself."""
    items = [p['id'] for p in prod.pieces if p.get('kind') == 'hand_item']
    if not items or piece in items:
        return {}
    made = [f for folder in ('Final', 'Temp', 'Docs/sources') for f in (cdir / folder).rglob('SM_*_LOD[1-9].glb')]
    made += [f for item in items for f in (cdir / 'Project' / item).glob('Stages/*/a*/deliver/SM_*_LOD[1-9].glb')]
    views = {}
    for body in lods:
        level = Path(body).stem[-1]
        own = sorted((f for f in made if f.stem[-1] == level), key=modified, reverse=True)
        parts = [HELD, key, *(f'{f}:{stat_sig(f)}' for f in (ROOT / body, *own))]
        views[body] = (GLB / f'{hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()}-LOD{level}.glb', own)
    return views


def build_held_view(preview, body, own, out):
    """The body of a delivered LOD, with what the preview has in its hand. That mesh is the one of the preview, with the bones it moves with; one of
    the LODs `own` whose every corner is a corner of it gives it fewer triangles. No pictures: the viewer draws a level with the maps of the
    preview, found by the name of the material."""
    import numpy as np
    from Pipeline.engine.engine_export_stage import glb_document
    kinds, widths = {5121: '<u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}, {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}

    def read(file, index):
        doc, data = file
        a = doc['accessors'][index]
        view, kind, width = doc['bufferViews'][a['bufferView']], np.dtype(kinds[a['componentType']]), widths[a['type']]
        return np.ndarray((a['count'], width), kind, data, view.get('byteOffset', 0) + a.get('byteOffset', 0),
                          (view.get('byteStride') or kind.itemsize * width, kind.itemsize)).copy()

    def edges(points, faces):
        return np.linalg.norm(points[faces] - points[np.roll(faces, 1, axis=1)], axis=2)
    shown, level = glb_document(preview), glb_document(body)
    levels = [glb_document(f) for f in own]
    doc, blobs, views, accessors = level[0], [], [], []

    def write(values, like):
        values = np.ascontiguousarray(values)
        views.append({'buffer': 0, 'byteOffset': sum(map(len, blobs)), 'byteLength': values.nbytes})
        blobs.append(values.tobytes() + bytes(-values.nbytes % 4))
        accessors.append({**{k: v for k, v in like.items() if k in ('componentType', 'type', 'normalized')}, 'bufferView': len(views) - 1, 'byteOffset': 0,
                          'count': len(values), **({'min': values.min(0).tolist(), 'max': values.max(0).tolist()} if 'min' in like else {})})
        return len(accessors) - 1
    for i, a in enumerate(level[0]['accessors']):   # all of the body, in its order
        write(read(level, i), a)
    names = [m['name'] for m in doc['materials']]
    bones = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']]
    for node in shown[0]['nodes']:
        for part in shown[0]['meshes'][node['mesh']]['primitives'] if 'mesh' in node else ():
            material = shown[0]['materials'][part['material']]['name']
            if any(n in material for n in names):   # the body itself, as the viewer matches it
                continue
            at = {k: read(shown, v) for k, v in part['attributes'].items()}
            faces = read(shown, part['indices']).reshape(-1, 3).astype(np.int64)
            for item in levels:
                [own_part] = [p for m in item[0]['meshes'] for p in m['primitives']]
                corners, uv = read(item, own_part['indices']).reshape(-1, 3).astype(np.int64), read(item, own_part['attributes']['TEXCOORD_0'])
                same = np.concatenate([((uv[i:i + 512, None] - at['TEXCOORD_0'][None]) ** 2).sum(2).argmin(1) for i in range(0, len(uv), 512)])
                fits = np.abs(uv - at['TEXCOORD_0'][same]).max() < 1e-5 and np.abs(
                    edges(read(item, own_part['attributes']['POSITION']), corners) - edges(at['POSITION'], same[corners])).max() < 1e-3
                if fits:
                    faces = same[corners]
                    break
            used, faces = np.unique(faces, return_inverse=True)
            joints = shown[0]['skins'][node['skin']]['joints']
            bone = np.array([bones.index(n) if n in bones else -1 for n in (shown[0]['nodes'][j]['name'] for j in joints)])[at['JOINTS_0'][used]]
            bone[at['WEIGHTS_0'][used] == 0] = 0
            if bone.min() < 0:
                raise ValueError(f'{node["name"]} hangs on a bone that {Path(body).name} does not have')
            at = {**{k: v[used] for k, v in at.items()}, 'JOINTS_0': bone.astype(at['JOINTS_0'].dtype)}
            wide = {'componentType': 5125, 'type': 'SCALAR'}
            doc['meshes'].append({'name': node['name'], 'primitives': [{
                'attributes': {k: write(at[k], shown[0]['accessors'][v]) for k, v in part['attributes'].items()},
                'indices': write(faces.reshape(-1, 1).astype('<u4'), wide), 'material': len(doc['materials'])}]})
            doc['materials'].append({'name': material})
            doc['nodes'].append({'name': node['name'], 'mesh': len(doc['meshes']) - 1, 'skin': 0})
            doc['scenes'][doc.get('scene', 0)]['nodes'].append(len(doc['nodes']) - 1)
    for k in ('images', 'textures', 'samplers', 'extensionsUsed', 'extensionsRequired'):
        doc.pop(k, None)
    doc['materials'] = [{'name': m['name']} for m in doc['materials']]
    data = b''.join(blobs)
    doc.update(accessors=accessors, bufferViews=views, buffers=[{'byteLength': len(data)}])
    text = json.dumps(doc).encode()
    text += b' ' * (-len(text) % 4)
    tmp = out.with_suffix('.tmp')
    tmp.write_bytes(struct.pack('<4sIIII', b'glTF', 2, 28 + len(text) + len(data), len(text), 0x4E4F534A) + text
                    + struct.pack('<II', len(data), 0x004E4942) + data)
    os.replace(tmp, out)


def concept_model(piece, name, pictures, picture, touched, accepted=False):
    """A model that has only its concept: in progress, or accepted, and then the high comes next."""
    step = {'attempt': 0, 'start': 0, 'end': 0, 'why': '', 'live': False, 'pictures': []}
    steps = [{**step, 'id': 'concept', 'name': 'Concept', 'state': 'done' if accepted else 'working', 'end': touched if accepted else 0,
              'pictures': pictures}]
    steps += [{**step, 'id': stage, 'name': title, 'state': 'next' if accepted and stage == 'source' else 'waiting'}
              for stage, (title, _patterns) in STEPS.items()]
    return {'piece': piece, 'name': name, 'label': 'concept', 'glb': None, 'picture': picture, 'stale': False, 'key': '',
            'time': touched, 'process': steps, 'lods': []}


def concept_entry(cdir):
    """A creature that was asked for and has only its concept so far; None when nobody works on it (no picture for
    CONCEPT_DAYS, or its project is archived)."""
    files, drawn = concept_pictures(cdir), sketch_step(cdir)
    touched = max([*map(modified, files), *(s['end'] for s in drawn)], default=0)
    if touched < time.time() - CONCEPT_DAYS * 86400 or (ROOT / 'Archives' / cdir.relative_to(ROOT)).is_dir():
        return None
    model = concept_model('', cdir.name, shots(cdir, files), rel(files[0]) if files else None, touched, accepted=bool(drawn))
    model['process'][1:1] = drawn
    model.update(sketch_model(cdir, rel(cdir)))
    if model['glb']:
        model['picture'] = None
    return {'id': rel(cdir), 'name': cdir.name, 'family': cdir.parent.name, 'section': 'creatures', 'models': [model], 'time': touched}


INDEX = HERE / 'cache' / 'catalog.json'   # what the native catalogue (Toolbox/catalog) reads


def picture(folder):
    return rel(folder / 'preview.png') if (folder / 'preview.png').is_file() else None


def creature_entry(cdir):
    """A creature and its models, the whole creature first, each piece followed by its variants: the newest finished
    preview of each, whether a newer one has to be built (`stale`, with the key it will have), and the steps of the piece.
    A piece that was not begun is listed too: its steps say so."""
    models, done, prod, problems = [], previews(), production(cdir), []
    try:
        looks = variants(cdir)
    except (OSError, ValueError) as exc:   # the creature itself is still shown
        looks = {}
        problems.append(f'{type(exc).__name__}: {exc}')
    listed = []
    for piece in prod.pieces:
        base = dressed(cdir, prod, piece['id'])
        listed.append((piece['id'], None, base))
        for look, folder in looks.get(piece['id'], {}).items():
            src = variant_source(prod, piece['id'], folder, base)
            listed.append((f'{piece["id"]}@{look}', folder, src))
            if not src:
                problems.append(f'{rel(folder)}: no maps of the current UV')
    steps = {piece['id']: process(cdir, prod, piece['id']) for piece in prod.pieces}
    lods = {piece['id']: levels(cdir, prod, piece['id']) for piece in prod.pieces}
    for model, folder, src in listed:
        name = f'{rel(cdir)}/{model}'
        key = model_key(src) if src else ''
        held = held_views(cdir, prod, model.partition('@')[0], key, lods[model.partition('@')[0]]) if src else {}
        if src and ready(GLB / f'{key}.glb'):
            info, stale = finished(name, src, GLB / f'{key}.glb'), not all(view.is_file() for view, _own in held.values())
        else:
            info, stale = done.get(name, {}), bool(src)
        if not info.get('glb') or not (ROOT / info['glb']).is_file():
            info = {'glb': None, 'label': src['label'], 'time': src['blend'].stat().st_mtime} if src else None
        if not info and not folder:
            info = {'glb': None, 'label': '', 'time': 0}
        if model == prod.pieces[0]['id'] and (not info.get('glb') or info.get('sketch')) and (drawn := sketch_model(cdir, name)):   # until its high can be shown
            stale, key = stale or drawn['stale'], key or drawn['key']
            info = drawn
        if info:
            piece, _at, look = model.partition('@')
            if held:   # what fails is tried again when one of the files changes
                key = hashlib.sha1('|'.join([key, *(view.name for view, _own in held.values())]).encode()).hexdigest()
            models.append({**info, 'piece': model, 'name': look or title(piece), 'variant': look, 'stale': stale, 'key': key,
                           'picture': picture(folder) if folder else None, 'process': steps[piece],
                           'lods': [rel(held[f][0]) if f in held and held[f][0].is_file() else f for f in lods[piece]]})
    models.sort(key=lambda m: (not (m['label'] and m['piece'].startswith('Assembly')), m['piece']))
    for m in models:   # until there is a model, its concept is its picture
        if not m['glb'] and not m['picture'] and m['process'][0]['pictures']:
            m['picture'] = m['process'][0]['pictures'][0]['path']
    for m in models[:1]:   # the creature's own render shows the whole creature
        m['picture'] = picture(cdir) or (None if m['glb'] else m['picture'])
    if sum(not m['variant'] for m in models) == 1 < len(models):   # one piece and its variants
        models[0]['name'] = 'Original'
    return {'id': rel(cdir), 'name': cdir.name, 'family': cdir.parent.name, 'section': 'creatures', 'models': models,
            'time': max([m['time'] for m in models] + [0]) or modified(cdir / 'Concept'), 'problems': problems}


PROPS = {'scenes': [{'piece': 'Props', 'name': 'All props', 'unit': 'props', 'files': ['Project/kit/SM_Prop_*.npz']}]}


def scene_note(folder):
    return json.loads((folder / SCENES).read_text(encoding='utf8')) if (folder / SCENES).is_file() else PROPS


def scenes(folder, note=None):
    """The 3D scenes of an environment, each with the files it is made of, the call that makes it and its key, the name of the
    scene made of these exact files. Environments/<Name>/catalog.json lists them (Pipeline/panel/README.md); without it there
    is one, of the painted props. A piece of the kit is shown as the mesh the game gets of it (game_mesh.py). `pieces`: those of
    the scene that have steps of their own, by the name they are shown with."""
    note = note or scene_note(folder)
    if note is not PROPS and note.get('format') != 'uz.environment/1':
        raise ValueError('the format is not uz.environment/1')
    looks = sorted((folder / note['textures']).glob('*.png')) if 'textures' in note else []
    dressed = ['--textures', str(folder / note['textures'])] if looks else []
    low, props, sketched = [folder / d for d in note.get('low', [])], folder / note['props'] if 'props' in note else None, 'sketches' in note
    out = []
    for s in note['scenes']:
        own = {}
        if 'level' in s:
            kits = [folder / k for k in s['kit']]
            files = [f for f in [folder / s['level'], *(f for k in kits for f in sorted(k.glob('*.npz')))] if f.is_file()]
            call = [LEVEL_MAKER, '--level', files[0], *(a for k in kits for a in ('--kit', k)), *(a for d in low for a in ('--low', d)),
                    *(['--props', props] if props else []), *(['--sketched'] if sketched else []), *dressed] if files else []
            newest = [map_steps.newest(k.stem.removeprefix('SM_Prop_'), props, light=True) for k in files[1:] if k.stem.startswith('SM_Prop_')] if sketched and props else []
            files += [f for k in files[1:] for f in [game_mesh.low(k.stem, low), *game_mesh.prop(k.stem, props)] if f]
            files += [f for shown in newest if shown for f in map_steps.files(shown)]
        else:
            given = sorted({f for g in s['files'] for f in folder.glob(g)})
            own = {called(name): name for f in given for name in [map_steps.piece(f)] if name}
            pieces = [game_mesh.shown(f, low, props, sketched) for f in given]
            call = [SCENE_MAKER, *dressed, *pieces]
            files = [f for p in pieces for f in map_steps.files(p)]
        if files:
            parts = [f'{rel(f)}:{stat_sig(f)}' for f in [*files, *looks]] + [str(stat_sig(m)) for m in (SCENE_MAKER, LEVEL_MAKER, LOOK, GAME)]
            out.append({**s, 'files': files, 'pieces': own, 'call': [str(a) for a in call], 'key': hashlib.sha1('|'.join(parts).encode()).hexdigest()})
    return out


def scene_info(name, scene, out):
    """What the viewer shows of a finished scene; recorded as the newest one of its piece."""
    stats = json.loads(out.with_suffix('.json').read_text(encoding='utf8'))
    info = {'glb': rel(out), 'scene': stats.pop('scene'), 'stats': stats, 'time': max(p.stat().st_mtime for p in scene['files'])}
    table = previews()
    if table.get(name) != info:
        table[name] = info
        write_json(LAST, table)
    return info


def game_picture(folder, path, name):
    """A picture taken in the game, as the viewer reads it; nothing while it is missing."""
    found = shots(folder, [folder / path])
    return {'photo': {**found[0], 'name': name}} if found else {}


def called(name):
    """BarnDoor is the Barn Door, as props_scene.py writes it."""
    return re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name).replace('_', ' ')


# The steps of a map that its pieces go through one by one, and where the pictures worth seeing of each lie, the best place first.
MAP_STEPS = {'sketch': ('Pre-high', ()), 'high': ('High', ('Project/local/looks/*-high.jpg', 'Project/local/look-high.jpg')),
             'low_uv': ('Low and UV', ('Project/local/looks/*-islands.jpg', 'Project/local/look-islands.jpg', 'Props/*/Project/layout.png')),
             'bake': ('Bake', ('Props/*/Project/maps/*_Normal.png',)), 'paint': ('Paint', ('Props/*/Project/paint/out/*_BaseColor.png',)), 'final': ('Final', ('Props/*/preview.png',))}


def piece_shots(folder, files):
    """Pictures of the pieces of a map, each called as its piece."""
    named = {rel(f): called(parts[1]) for f in files for parts in [f.relative_to(folder).parts] if parts[0] == 'Props'}
    return [{**s, 'name': named.get(s['path'], s['name'])} for s in shots(folder, files)]


def map_process(folder, made, sketched):
    """The steps of a map from its concept to its level in the engine, as process() gives those of a creature. `made`: what map_steps.proofs says of each of its pieces; a step
    they go through one by one says how many have passed it, and `share` is that part of it. The level is delivered when the map has its preview.png."""
    def step(ident, name, times, total, pictures, share=True):
        done = len(times) == total
        state = 'done' if done else 'working' if times else 'next' if all(s['state'] == 'done' for s in steps) else 'waiting'
        steps.append({'id': ident, 'name': name, 'state': state, 'attempt': 0, 'start': min(times, default=0), 'end': max(times) if done else 0, 'why': '', 'live': False,
                      'pictures': pictures, **({'share': len(times) / total} if share and times and not done else {})})
    if not made:
        return []
    steps, total = [], len(made)
    at = lambda ident: [m[ident] for m in made.values() if ident in m]   # noqa: E731
    looks, own = concept_pictures(folder), at('picture')
    if looks or own:
        step('concept', 'Concept' + (f': {len(own)} of {total}' if 0 < len(own) < total else ''), own or [max(map(modified, looks))], total if own else 1, shots(folder, looks))
    for ident, (name, places) in MAP_STEPS.items():
        if ident == 'sketch' and not sketched:
            continue
        files = next((found for p in places for found in [sorted(folder.glob(p), key=modified, reverse=True)] if found), [])
        step(ident, f'{name}: {len(at(ident))} of {total}', at(ident), total, piece_shots(folder, files))
    level, seen = [modified(f) for f in (ROOT / 'Unreal/Content' / folder.name.replace(' ', '') / 'Scenes').glob('*.umap')], picture(folder)
    step('level', 'Level in engine', level[:1] + ([modified(ROOT / seen)] if level and seen else []), 2, shots(folder, [ROOT / seen] if seen else []), share=False)
    return steps


def placed(folder, note, made):
    """The pieces that the steps of a map count: all of them while it is made; once it is delivered, those its level places. What was added later for something else (the set for the
    pictures of a creature, among the props of a map) has its own state in the lists and does not make the map look unfinished."""
    plans = [(folder / s['level']).read_text(encoding='utf8') for s in note['scenes'] if 'level' in s] if picture(folder) else []
    return {name: steps for name, steps in made.items() if any(f'"SM_Prop_{name}"' in plan for plan in plans)} or made


def piece_state(folder, name, steps, order):
    """The step a piece of a map is in, for its row: its name, and how far that is on the way from the first to the last (1: finished); with its pictures, from the concept on,
    and `looks`, the files it is drawn from when it is looked at alone: they are made by piece_look.py once the catalogue asks for them (`folder` says of which piece)."""
    if not steps:
        return {}
    last, own = list(steps)[-1], folder / 'Props' / name
    files = {'concept': folder / f'Concept/Props/{name}.png', 'substances': folder / f'Concept/Props/{name}-ID.png', 'high': own / 'Project/look-high.jpg', 'finished': own / 'preview.png'}
    pictures = [{**s, 'name': title} for title, f in files.items() if f.is_file() for s in shots(folder, [f])]
    looks, first = piece_look.looks(own)
    looks = [{'name': look, 'glb': rel(file), **({'time': modified(file)} if file in made_of else {})} for look, (file, made_of) in looks.items()]
    return {'state': map_steps.STEPS[last], 'share': order.index(last) / (len(order) - 1), **({'pictures': pictures} if pictures else {}), **({'folder': rel(own), 'looks': looks, 'look': first} if looks else {})}


REST = 60   # seconds between two builds of the same scene, while its files are being made for hours


def rested(info):
    """When a scene may be built again, by its last preview."""
    return modified((ROOT / info['glb']).with_suffix('.json')) + REST if info.get('glb') else 0


def scenery_entry(folder):
    """An environment: the scenes it is made of, and the picture of its level until that is a scene too. Without any: the level, then each prop by
    its render or the GLB in its folder."""
    problems = []
    try:
        note = scene_note(folder)
        found = scenes(folder, note)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:   # the props are still shown
        note, found = PROPS, scenes(folder, PROPS)
        problems.append(f'{SCENES}: {type(exc).__name__}: {exc}')
    if found:
        props, sketches = folder / note.get('props', 'Props'), folder / note['sketches'] if 'sketches' in note else None
        made = {name: map_steps.proofs(name, props, sketches) for s in found for name in s['pieces'].values()}
        made = map_steps.passed(made)
        order = [k for k in map_steps.STEPS if k in ('high', 'low_uv', 'bake', 'paint', 'final') or any(k in m for m in made.values())]
        models = []
        for s in found:
            name, out = f'{rel(folder)}/{s["piece"]}', GLB / f'{s["key"]}.glb'
            stale = not ready(out)
            info = previews().get(name, {}) if stale else scene_info(name, s, out)
            if not info.get('glb') or not (ROOT / info['glb']).is_file():
                info = {'glb': None, 'time': max(p.stat().st_mtime for p in s['files'])}
            photos = s.get('photos', {})
            rows = [{**r, **(game_picture(folder, photos[r['id']], r['name']) if r.get('id') in photos else {}),
                     **(piece_state(folder, s['pieces'][r['name']], made[s['pieces'][r['name']]], order) if r['name'] in s['pieces'] else {})} for r in info.get('scene', [])]
            models.append({**info, **({'scene': rows} if rows else {}), **({'view': s['view']} if 'view' in s else {}),
                           'piece': s['piece'], 'name': s['name'], 'unit': s['unit'], 'picture': None, 'stale': stale, 'key': s['key'],
                           **({'after': rested(info)} if stale else {})})
            if 'level' in s and picture(folder):
                models[-1].update(picture=picture(folder), **game_picture(folder, 'preview.png', s['name']))
        if (level := picture(folder)) and all(m['piece'] != 'Level' for m in models):
            models.append({'piece': 'Level', 'name': 'The level', 'picture': level, 'glb': None, 'stale': False, 'key': '',
                           'time': (folder / 'preview.png').stat().st_mtime})
        if steps := map_process(folder, placed(folder, note, made), bool(sketches)):   # of the whole map: they lie with its first scene
            models[0]['process'] = steps
        return {'id': rel(folder), 'name': folder.name, 'family': 'Environments', 'section': 'scenery', 'models': models,
                'time': max(m['time'] for m in models), 'problems': problems}
    models = []
    for place in [folder, *sorted(p for p in (folder / 'Props').glob('*') if p.is_dir())]:
        glb = max(place.glob('*.glb'), key=lambda f: f.stat().st_mtime, default=None)
        files = [f for f in (glb, place / 'preview.png') if f and f.is_file()]
        if files:
            models.append({'piece': '' if place == folder else place.name, 'picture': picture(place), 'glb': rel(glb) if glb else None,
                           'name': 'Whole level' if place == folder else re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', title(place.name)), 'stale': False, 'key': '',
                           'time': max(f.stat().st_mtime for f in files)})
    return {'id': rel(folder), 'name': folder.name, 'family': 'Environments', 'section': 'scenery', 'models': models,
            'time': max((m['time'] for m in models), default=0), 'problems': problems}


RACES = 'Races/races.json'
RACE_GROUP = 'Races'


def portrait(file):
    """The head of a standing figure, for the small square of the list, which would cut out the middle of the body."""
    from PIL import Image
    out = ROOT / 'Pipeline/panel/cache/tiles' / f'portrait-{file.stem}.png'
    if modified(out) < modified(file):
        out.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(file) as im:
            side = min(im.width * 2 // 5, im.height)
            im.convert('RGB').crop(((im.width - side) // 2, 0, (im.width + side) // 2, side)).save(out)
    return rel(out)


def mark_skin(glb, sets):
    """Writes into a finished preview which of its materials have bare skin on them ({"skin": 1} in their extras): UzCatalog lights those by skin.hlsli. A second call finds nothing to do."""
    with open(glb, 'rb') as f:
        magic, version, _ = struct.unpack('<4sII', f.read(12))
        size, kind = struct.unpack('<II', f.read(8))
        if magic != b'glTF' or kind != 0x4E4F534A:
            raise ValueError(f'{glb.name} is no GLB')
        doc = json.loads(f.read(size))
        named = [m for m in doc.get('materials', []) if m.get('name') in {f'preview_{s}' for s in sets}]
        if len(named) < len(sets):
            raise ValueError(f'{glb.name} has no material for the skin of {", ".join(sets)}')
        if all(m.get('extras', {}).get('skin') for m in named):
            return
        for m in named:
            m.setdefault('extras', {})['skin'] = 1
        rest = f.read()
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    tmp = glb.with_suffix('.tmp')
    tmp.write_bytes(struct.pack('<4sIIII', b'glTF', version, 20 + len(text) + len(rest), len(text), 0x4E4F534A) + text + rest)
    os.replace(tmp, glb)


def race_high(race, name):
    """The accepted-or-waiting high of one model of a race, as `highs` of RACES names it ({"Male": {"blend": ..., "pictures": glob, "maps": folder, "map_size": pixels, "skin": [the sets with bare skin on them],
    "hair": {"strands": lod0.npz of its groom, "tint": {group: factor}} as in hair.json}}), or None."""
    high = race.get('highs', {}).get(name)
    if not high:
        return None
    blend = ROOT / race['folder'] / high['blend']
    if not blend.is_file():
        raise ValueError(f'{race["name"]} {name}: no high {rel(blend)}')
    maps, folder = {}, ROOT / race['folder'] / high['maps'] if high.get('maps') else None   # the maps of its paint, <set>_<Kind>.png
    for colour in sorted(folder.glob('*_BaseColor.png')) if folder else []:
        own = {kind.lower(): folder / colour.name.replace('_BaseColor', f'_{kind}') for kind in ('BaseColor', 'Normal', 'ORM', 'AO')}
        maps[colour.name.removesuffix('_BaseColor.png')] = {k: str(f) for k, f in own.items() if f.is_file()}
    note, hair = high.get('hair'), {}
    if note:
        file = ROOT / race['folder'] / note['strands']
        if not file.is_file():
            raise ValueError(f'{race["name"]} {name}: no hair {rel(file)}')
        hair = {'hair': {'strands': str(file), 'tint': note.get('tint', {}), 'share': note.get('share', 1), 'wide': note.get('wide', 1)}}
    return {'blend': blend, 'maps': maps, **hair, 'label': high.get('label', 'high'), 'max_tris': 1_200_000,
            'map_size': high.get('map_size', MAP_SIZE)}   # a painted high is looked at from near, before any delivery size exists


def race_entries():
    """The playable races of the tab Players: only the concepts the owner has accepted, as RACES names them, a model per sex."""
    if not (ROOT / RACES).is_file():
        return []
    data = json.loads((ROOT / RACES).read_text(encoding='utf8'))
    if data.get('format') != 'uz.races/1':
        raise ValueError('needs format uz.races/1')
    entries = []
    for race in data['races']:
        folder, models = ROOT / race['folder'], []
        for name, looks in race['models'].items():
            files = {look.lower(): folder / f for look, f in looks.items()}
            missing = [rel(f) for f in files.values() if not f.is_file()]
            if missing or not files:
                raise ValueError(f'{race["name"]} {name}: no picture {", ".join(missing)}')
            pictures = [{**shots(folder, [f])[0], 'name': look} for look, f in files.items()]
            model = concept_model(name, name, pictures, portrait(next(iter(files.values()))), max(map(modified, files.values())), accepted=True)
            src = race_high(race, name)
            if src:
                key = model_key(src)
                if ready(GLB / f'{key}.glb'):
                    mark_skin(GLB / f'{key}.glb', race['highs'][name].get('skin', []))
                done = finished(f'{race["folder"]}/{name}', src, GLB / f'{key}.glb') if ready(GLB / f'{key}.glb') else None
                model.update(done or {'label': src['label'], 'time': modified(src['blend'])}, key=key, stale=not done)
                model['process'][1].update(state='working', pictures=shots(folder, sorted(folder.glob(race['highs'][name].get('pictures', '-')))))
            models.append(model)
        entries.append({'id': race['folder'], 'name': race['name'], 'family': 'Playable race', 'section': 'creatures', 'area': 'Players',
                        'group': RACE_GROUP, 'models': models, 'time': max(m['time'] for m in models)})
    return entries


def photographs(cdir):
    """The pictures of a finished model on its own set, for advertising and the stores, in the order and with the titles of
    Screenshots/scene.json (Docs/Screenshots-Guide.md); after them those the owner took in the viewer (views.json). `set`: the
    3D set of the picture, where it has been made (compose.py); with it a picture is listed before it was taken. Empty: this
    model has no scene, or nothing of it is made."""
    out, folder, sets = [], cdir / 'Screenshots', SETS / cdir.relative_to(ROOT / 'Creatures')

    def listed(name, form, key):
        if not (folder / name).is_file():
            return []
        data = json.loads((folder / name).read_text(encoding='utf8'))
        if data.get('format') != form:
            raise ValueError(f'Screenshots/{name} needs format {form}')
        return data[key]

    def add(name, title, set_name, **more):
        file, made = folder / f'{name}.png', sets / f'{set_name}.uzset'
        on_set = {'set': rel(made)} if made.is_file() else {}
        taken = shots(cdir, [file]) or on_set and [{'path': rel(file), 'width': 1920, 'height': 1080}]
        if taken:
            out.append({**taken[0], 'name': title, **on_set, **more})
    scene = listed('scene.json', 'uz.photo-set/1', 'shots')
    for s in scene:
        add(s['name'], s['title'], s['name'])
    for s in listed('views.json', 'uz.views/1', 'views') if scene else ():
        add(s['name'], s['title'], s['set'], own=True, state=s['state'], lens=s['lens'])
    return out


def take_photograph(name, view):
    """The final picture of a kept view: its camera on the set of one of the pictures, in 4K by UzCatalog with all its
    rounds of light. It takes the place of the quick one the viewer kept. 0 made, 1 not."""
    folder = ROOT / name / 'Screenshots'
    listing = folder / 'views.json'
    wanted = next((v for v in json.loads(listing.read_text(encoding='utf8'))['views'] if v['name'] == view), None)
    if not wanted:
        return 1
    file = folder / f'{view}.png'
    before = stat_sig(file)
    os.environ['GPU_TURN_ALWAYS'] = '1'                          # who sits in front of UzCatalog has just asked for it
    gpu_turn.take(name='own view')
    try:
        run = subprocess.run([str(VIEWER), '--root', str(ROOT), '--screenshot', str(file), '--model', folder.parent.relative_to(ROOT / 'Creatures').as_posix(), '--shot', view, '--size', '3840x2160'], timeout=900)
    finally:
        gpu_turn.give()
    good = run.returncode == 0 and stat_sig(file) != before
    data = json.loads(listing.read_text(encoding='utf8'))      # read again: another view may have been kept meanwhile
    next(v for v in data['views'] if v['name'] == view)['state'] = 'done' if good else 'failed'
    write_json(listing, data)
    return 0 if good else 1


def photograph(entries):
    """Gives a finished creature of a biome that has a map its tab for the screenshots, once its scene is set up. Returns what could not be read."""
    problems, mapped = [], {e['group'] for e in entries if e['section'] == 'scenery'}
    for e in entries:
        steps = [s for m in e['models'] for s in m.get('process', [])]
        if e['section'] != 'creatures' or e['group'] not in mapped or not steps or any(s['state'] != 'done' for s in steps):
            continue
        try:
            if pictures := photographs(ROOT / e['id']):
                e['models'][0]['screenshots'] = pictures
        except (OSError, ValueError, KeyError, TypeError) as exc:
            problems.append(f'{e["id"]}: {type(exc).__name__}: {exc}')
    return problems


BIOMES = 'Environments/biomes.json'   # below Environments/ a change of it refreshes the open viewer
NO_BIOME = 'No biome yet'


def biomes():
    """{biome: the project folders of its creatures and maps, with * and ?}, in the order they are shown. Without the file nothing is grouped."""
    if not (ROOT / BIOMES).is_file():
        return {}
    data = json.loads((ROOT / BIOMES).read_text(encoding='utf8'))
    if data.get('format') != 'uz.biomes/1':
        raise ValueError('needs format uz.biomes/1')
    return {b['name']: b['members'] for b in data['biomes']}


def index():
    """Everything the catalogue lists, each in the first biome that names it. A creature whose record cannot be read is reported
    and does not hide the others."""
    entries, problems = [], []
    try:
        groups = biomes()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:   # the list is still shown, without groups
        groups = {}
        problems.append(f'{BIOMES}: {type(exc).__name__}: {exc}')
    begun = creature_dirs()
    asked = sorted(p.parent for p in ROOT.glob('Creatures/*/*/Concept') if p.parent not in begun)
    for make, folders in ((creature_entry, begun), (concept_entry, asked),
                          (scenery_entry, sorted(p for p in (ROOT / 'Environments').glob('*') if p.is_dir()))):
        for folder in folders:
            try:
                entry = make(folder)
            except (runner.Invalid, runner.Blocked, OSError, KeyError, ValueError) as exc:
                problems.append(f'{rel(folder)}: {type(exc).__name__}: {exc}')
                continue
            if not entry:
                continue
            problems += [f'{rel(folder)}: {p}' for p in entry.pop('problems', [])]
            if entry['models']:
                entry['group'] = next((name for name, members in groups.items() if any(fnmatch.fnmatchcase(entry['id'], m) for m in members)),
                                      NO_BIOME if groups else '')
                entries.append(entry)
    problems += photograph(entries)
    try:
        entries += race_entries()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:   # the rest is still shown
        problems.append(f'{RACES}: {type(exc).__name__}: {exc}')
    shown = [*groups, NO_BIOME, RACE_GROUP] if groups else []
    return {'format': 'uz.catalog/1', 'groups': [g for g in shown if any(e['group'] == g for e in entries)], 'entries': entries,
            'problems': problems}


def build_scene(scene):
    """One scene of an environment, made outside Blender: props_scene.py, or level_scene.py for a whole level."""
    out = GLB / f'{scene["key"]}.glb'
    if ready(out):
        return True
    log = out.with_suffix('.log')
    try:
        run = subprocess.run([str(ROOT / 'Tools/mesh-venv/Scripts/python.exe'), scene['call'][0], '--out', str(out), *scene['call'][1:]],
                             capture_output=True, text=True, timeout=900)
        log.write_text(run.stdout[-4000:] + run.stderr[-4000:], encoding='utf8')
    except (subprocess.TimeoutExpired, OSError) as exc:
        log.write_text(f'{type(exc).__name__}: {exc}', encoding='utf8')
    return ready(out)


def build(name):
    """Builds the newest preview of one model ("Creatures/<Family>/<Name>/<piece>", a variant with "@<variant>" after
    the piece) or one scene of an environment ("Environments/<Name>/<piece>"), one builder at a time on this PC.
    0 built (or already there), 1 failed, 2 not now: another build is running, or this scene was built less than REST seconds ago."""
    import msvcrt
    cdir, piece = ROOT / name.rsplit('/', 1)[0], name.rsplit('/', 1)[1]
    GLB.mkdir(parents=True, exist_ok=True)
    with open(GLB / 'build.lock', 'w') as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return 2
        if cdir.parent == ROOT / 'Environments':
            scene = next((s for s in scenes(cdir) if s['piece'] == piece), None)
            if scene and not ready(GLB / f'{scene["key"]}.glb') and time.time() < rested(previews().get(name, {})):
                return 2
            if not scene or not build_scene(scene):
                return 1
            scene_info(name, scene, GLB / f'{scene["key"]}.glb')   # recorded at once: while a map is being worked on, a file of it may have changed again
            return 0
        if cdir.parent == ROOT / 'Races':
            race = next((r for r in json.loads((ROOT / RACES).read_text(encoding='utf8'))['races'] if ROOT / r['folder'] == cdir), {})
            src = race_high(race, piece)
            if src and not ready(GLB / f'{model_key(src)}.glb'):
                build_glb(model_key(src), src, GLB / f'{model_key(src)}.glb', name)
            return 0 if src and ready(GLB / f'{model_key(src)}.glb') else 1
        begun = (cdir / 'Project/production.json').is_file()
        prod = production(cdir) if begun else None
        src = source(cdir, prod, piece) if begun else None
        if not src:
            file = sketch(cdir)
            return 0 if file and file.suffix == '.npz' and build_scene(sketch_scene(file)) else 1
        key = model_key(src)
        if not ready(GLB / f'{key}.glb'):
            build_glb(key, src, GLB / f'{key}.glb', name)
        if not ready(GLB / f'{key}.glb'):
            return 1
        body = piece.partition('@')[0]
        views = held_views(cdir, prod, body, key, levels(cdir, prod, body))
        for lod, (view, own) in views.items():
            if not view.is_file():
                try:
                    build_held_view(GLB / f'{key}.glb', ROOT / lod, own, view)
                except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
                    (GLB / f'{key}.log').write_text(f'{lod}: {type(exc).__name__}: {exc}', encoding='utf8')
        return 0 if all(view.is_file() for view, _own in views.values()) else 1


def eight_bit(im):   # toolbox AO is 16-bit grey, which convert() clips to white
    from PIL import Image
    return Image.eval(im, lambda v: v / 257).convert('L') if im.mode.startswith('I') else im


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument('--index', action='store_true', help='write cache/catalog.json')
    what.add_argument('--build', metavar='MODEL', help='build the newest preview of one model (a variant: PIECE@VARIANT)')
    what.add_argument('--photograph', metavar=('CREATURE', 'VIEW'), nargs=2, help='make the final picture of a view of Screenshots/views.json')
    args = parser.parse_args(argv)
    code = build(args.build) if args.build else take_photograph(*args.photograph) if args.photograph else 0
    if code != 2:   # after a build too: the list names the new preview (2: the other builder writes it)
        write_json(INDEX, index())
    sys.exit(code)


if __name__ == '__main__':
    main()
