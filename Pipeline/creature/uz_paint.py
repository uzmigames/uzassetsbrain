"""Paint of one texture set in UzPainter, by command line, from data: python Pipeline/creature/uz_paint.py WORKDIR STEP[:REGION] ...
Runs the steps one after the other and stops at the first failure:
  create | maps | poll | id-export | channels | fallback | region:NAME | glow | save | export | progress | id-map
`progress` shows the paint as it is in UzCatalog: light maps in WORKDIR/progress/, what is not painted yet in grey. It runs by itself after the
last region or glow of a call that does not export, and never stops the paint.
Only progress, export and id-export wait for a place of the machine (turn()); painting runs beside another creature's export. Paint many regions
in one call: a region takes 10 to 30 s, an export minutes.
WORKDIR holds lane.json and stack.json (PAINT_STACK names another stack file); replies, logs and the UzPainter session are written there.
  lane.json: name, attempt (folder of the open paint attempt), bake (bake attempt), legend, extent_m; optional set ("Body"), piece ("00-Body"),
             swatches (default <creature>/Concept/Swatches), emissive_map ("emissive"),
             id_map (a repaired copy of the baked ID; `maps` loads it, and `id-map` puts it into a project that is already painted:
             every mask is a colour selection on the ID, so the painted regions follow the new borders),
             map_fix ({map name of the bake: a repaired copy}, for Normal, WorldNormal, AO, Curvature, Thickness; the baked files are never changed),
             fbx (the mesh that `create` opens; without it the *_Low.fbx of the bake)
  A colour variant of a finished paint is made outside the runner: `attempt` is a folder of its own in <creature>/Temp/painter-preview/, `fbx` a copy
  of the low in it, and owner-preview.json there holds the owner's words that ordered it (run.owner_preview_paint).
  stack.json: tolerance, regions [{name, id, layers}], glow; the layer kinds are those of .claude/skills/pbr-painting/SKILL.md
The guard and its token come from Pipeline/painting/painter_mcp_client.py: a production character is painted only inside its open attempt.
The ID and the other mesh maps come from the bake stage (bake_stage.py)."""
import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UZ = ROOT / 'Tools/uzpainter'
u = lambda p: Path(p).as_posix()

IDLE = '''
import time, substance_painter.project as project
def idle(s=90):
    t = time.time()
    while project.is_busy() and time.time() - t < s: time.sleep(0.5)
    return not project.is_busy()
'''


def one(folder, pattern):
    hits = sorted(Path(folder).glob(pattern))
    if len(hits) != 1:
        raise SystemExit(f'{folder}/{pattern}: {len(hits)} files, expected 1')
    return hits[0]


def lane(work):
    """lane.json of the work folder with its paths made absolute; `creature` is the folder that holds Project/."""
    L = json.loads((Path(work) / 'lane.json').read_text(encoding='utf-8'))
    for k in ('attempt', 'bake', 'legend'):
        L[k] = ROOT / L[k]                                                                 # an absolute path stays as it is
    L['creature'] = next((p.parent for p in L['attempt'].parents if p.name == 'Project'), None) or next(
        (p.parent.parent for p in L['attempt'].parents if p.name == 'painter-preview' and p.parent.name == 'Temp'), None)
    if L['creature'] is None:
        raise SystemExit(f'lane.json: the attempt is not inside a Project folder or Temp/painter-preview: {L["attempt"]}')
    L['swatches'] = ROOT / L['swatches'] if 'swatches' in L else L['creature'] / 'Concept/Swatches'
    L.setdefault('set', 'Body'); L.setdefault('piece', '00-Body')
    return L


def id_picture(L):
    """The ID the paint works with: the baked one, or the repaired copy that lane.json names as `id_map` (the baked file is never changed)."""
    if 'id_map' not in L:
        return one(L['bake'] / 'maps', '*_ID.png')
    if not (ROOT / L['id_map']).is_file():
        raise SystemExit(f'lane.json: no id_map {ROOT / L["id_map"]}')
    return ROOT / L['id_map']


def send(code, name, work, L):
    """Run Python in UzPainter through the guarded client (Pipeline/painting/painter_mcp_client.py): route_guard checks that the
    project is the copy inside the open paint attempt. Before the project is saved there, only `create` and `maps` run, with the
    lane the runner itself reports."""
    sys.path.insert(0, str(ROOT / 'Pipeline/painting'))
    import painter_mcp_client as tool
    if name == 'create' or name == 'maps' and tool.owner_preview_paint(L['attempt']):
        token = None                                    # nothing is saved yet, or it goes into the folder of the owner's order
    else:
        token = tool.runner_paint_lanes(L['creature'])['lanes'][L['piece']]['token'] if name == 'maps' else tool.route_guard(L['set'])
    text = json.dumps(tool.execute(IDLE + code, token), indent=1, ensure_ascii=False)
    (work / f'reply-{name}.json').write_text(text, encoding='utf-8')
    print(text[:5000])


CREATE = '''
if project.is_open(): raise RuntimeError("a project is already open: " + str(project.file_path()))
project.create(mesh_file_path=r"%(fbx)s", settings=project.Settings(normal_map_format=project.NormalMapFormat.OpenGL,
               default_texture_resolution=4096, import_cameras=False, tangent_space_mode=project.TangentSpace.PerFragment))
result = {"is_open": project.is_open()}
'''
MAPS = '''
import substance_painter.resource as rs, substance_painter.textureset as ts
if not idle(): raise RuntimeError("project still busy")
s = ts.TextureSet.from_name("%(set)s"); out = {}
for usage, f in %(maps)r.items():
    r = rs.import_project_resource(f, rs.Usage.TEXTURE, "%(set)s_" + usage, "mesh_maps")
    s.set_mesh_map_resource(ts.MeshMapUsage.__members__[usage], r.identifier())
    got = s.get_mesh_map_resource(ts.MeshMapUsage.__members__[usage]); out[usage] = {"source": f, "resource": got.url() if got else None}
f = r"%(spp)s"                                          # repaired maps into a project that is open: it is saved, not saved as itself
project.save() if project.file_path() == f else project.save_as(f, project.ProjectSaveMode.Full)
idle()
result = {"sets": [x.name() for x in ts.all_texture_sets()], "mesh_maps": out, "file": project.file_path(), "resolution": str(s.get_resolution())}
'''
ID_MAP = '''
import substance_painter.resource as rs, substance_painter.textureset as ts
if not idle(): raise RuntimeError("project still busy")
s = ts.TextureSet.from_name("%(set)s"); was = s.get_mesh_map_resource(ts.MeshMapUsage.ID)
r = rs.import_project_resource(r"%(file)s", rs.Usage.TEXTURE, "%(set)s_ID_repaired", "mesh_maps")
s.set_mesh_map_resource(ts.MeshMapUsage.ID, r.identifier()); idle()
got = s.get_mesh_map_resource(ts.MeshMapUsage.ID)
result = {"source": r"%(file)s", "before": was.url() if was else None, "now": got.url() if got else None}
'''
POLL = '''
import substance_painter.textureset as ts
done = idle(100); s = ts.TextureSet.from_name("%(set)s")
result = {"idle": done, "maps": {k: (lambda r: r.url() if r else None)(s.get_mesh_map_resource(ts.MeshMapUsage.__members__[k]))
          for k in ("ID", "Normal", "AO", "WorldSpaceNormal", "Position", "Curvature", "Thickness")}}
'''
EXPORT = '''
import os, substance_painter.export as ex
def ch(dst, typ, name, src="L"): return {"destChannel": dst, "srcChannel": src, "srcMapType": typ, "srcMapName": name}
idle(); out = r"%(out)s"; os.makedirs(out, exist_ok=True)
r = ex.export_project_textures({"exportShaderParams": False, "exportPath": out, "defaultExportPreset": "%(preset)s",
    "exportPresets": [{"name": "%(preset)s", "maps": %(maps)s}], "exportList": [{"rootPath": "%(set)s"}],
    "exportParameters": [{"parameters": {"fileFormat": "png", "bitDepth": "8", "sizeLog2": %(size)d, "paddingAlgorithm": "%(pad)s", "dithering": False}}]})
result = {"status": str(r.status), "message": r.message, "files": [f for v in (r.textures or {}).values() for f in v]}
'''
PROGRESS = EXPORT + '''
import substance_painter.layerstack as ls, substance_painter.textureset as ts
result["roots"] = [n.get_name() for n in ls.get_root_layer_nodes(ts.TextureSet.from_name("%(set)s").get_stack())]
'''
LOOK = 2048       # the size of the maps of `progress`, evaluated at that size: colour, roughness and glow as at 4096, fine relief only close to it
UNPAINTED = 153   # sRGB of .32 linear, the grey UzCatalog gives a model without paint
ID_MAPS = '[{"fileName": "$textureSet_PainterID", "channels": [ch(c, "meshMap", "id", c) for c in "RGB"]}]'
ALL_MAPS = '''[{"fileName": "$textureSet_BaseColor", "channels": [ch(c, "documentMap", "baseColor", c) for c in "RGB"]},
  {"fileName": "$textureSet_Normal", "channels": [ch(c, "virtualMap", "Normal_OpenGL", c) for c in "RGB"]},
  {"fileName": "$textureSet_ORM", "channels": [ch("R", "meshMap", "ambient_occlusion"), ch("G", "documentMap", "specularRoughness"), ch("B", "documentMap", "baseMetalness")]},
  {"fileName": "$textureSet_AO", "channels": [ch(c, "meshMap", "ambient_occlusion") for c in "RGB"]},
  {"fileName": "$textureSet_Emissive", "channels": [ch(c, "documentMap", "%(emissive)s", c) for c in "RGB"]}]'''
COMMON = '''
import dataclasses, json, zlib
import substance_painter.layerstack as ls, substance_painter.textureset as ts, substance_painter.resource as rs, substance_painter.colormanagement as cm
stack = ts.TextureSet.from_name("%(set)s").get_stack(); ts.set_active_stack(stack)
have = {str(c).split(".")[-1]: c for c in stack.all_channels()}
CT = dict(ts.ChannelType.__members__)
for a, b in (("Roughness", "SpecularRoughness"), ("Metallic", "BaseMetalness"), ("Emissive", "EmissionColor")):
    if b in have: CT[a] = CT[b]
srgb = lambda c: cm.Color(*[v / 255 for v in c], color_space=cm.GenericColorSpace.sRGB)
grey = lambda v: cm.Color(v, v, v)
_res = {}
def res(path):
    # the content is part of the name, so the project says which version of a mask a layer uses
    if path not in _res: _res[path] = rs.import_project_resource(path, rs.Usage.TEXTURE, path.rsplit("/", 1)[1].rsplit(".", 1)[0] + "_%%08x" %% zlib.crc32(open(path, "rb").read()), "%(preset)s").identifier()
    return _res[path]
def find(name, kind):
    for q in (name, name.replace("_", " ")):
        for r in rs.search(q):
            n = r.identifier().name
            if n.split("/")[-1].lower() == name.lower() and kind in str(r.type()): return r.identifier()
    raise RuntimeError("resource not found: %%s (%%s)" %% (name, kind))
def space(src, colour):
    names = ("sRGB",) if colour else ("Raw", "raw")
    for s in src.list_available_color_spaces():
        if getattr(s, "name", str(s)) in names: src.set_color_space(s); return str(s)
    return None
def triplanar(node, scale, rot=0):
    node.set_projection_mode(ls.ProjectionMode.Triplanar); pp = node.get_projection_parameters()
    pp.uv_transformation.scale = [scale, scale]; pp.uv_transformation.rotation = float(rot); node.set_projection_parameters(pp)
def drop(names):
    for n in ls.get_root_layer_nodes(stack):
        if n.get_name() in names: ls.delete_node(n)
def top():
    roots = ls.get_root_layer_nodes(stack)
    return ls.InsertPosition.above_node(roots[0]) if roots else ls.InsertPosition.from_textureset_stack(stack)
'''
CHANNELS = COMMON + '''
if not {"Emissive", "EmissionColor"} & set(have): stack.add_channel(ts.ChannelType.Emissive, ts.ChannelFormat.sRGB8)
idle(); result = {"channels": [str(c) for c in stack.all_channels()]}
'''
FALLBACK = COMMON + '''
drop(["Seam fallback"]); roots = ls.get_root_layer_nodes(stack)
f = ls.insert_fill(ls.InsertPosition.below_node(roots[-1]) if roots else ls.InsertPosition.from_textureset_stack(stack)); f.set_name("Seam fallback")
f.active_channels = {CT["BaseColor"], CT["Roughness"], CT["Metallic"], CT["Emissive"]}
f.set_source(CT["BaseColor"], srgb((62, 46, 44))); f.set_source(CT["Roughness"], grey(.7)); f.set_source(CT["Metallic"], grey(0.0)); f.set_source(CT["Emissive"], srgb((0, 0, 0)))
idle(); result = {"roots": [n.get_name() for n in ls.get_root_layer_nodes(stack)]}
'''
REGION = COMMON + '''
R = json.loads(%(region)r); SW = "%(swatches)s"; WORK = "%(work)s"; EXTENT_CM = %(extent)r * 100
drop([R["name"]]); g = ls.insert_group(top()); g.set_name(R["name"]); g.add_mask(ls.MaskBackground.Black)
cs = ls.insert_color_selection_effect(ls.InsertPosition.inside_node(g, ls.NodeStack.Mask))
enc = lambda v: 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055       # UzPainter converts the colour from sRGB before matching
cs.set_parameters(dataclasses.replace(cs.get_parameters(), colors=[cm.Color(*[enc(v / 255) for v in R["id_rgb"]])], tolerance=%(tol)r, hardness=1.0, output_value=1.0))
prev, made = None, []
for L in R["layers"]:
    node = ls.insert_fill(ls.InsertPosition.above_node(prev) if prev is not None else ls.InsertPosition.inside_node(g, ls.NodeStack.Substack))
    prev = node; node.set_name(L["label"]); info = {"label": L["label"]}
    if L["type"] == "swatch":
        chans = {CT["BaseColor"], CT["Roughness"], CT["Metallic"], CT["Height"]} | ({CT["Emissive"]} if L.get("emissive") else set())
        if L.get("channels"): chans = {CT[c] for c in L["channels"]}
        node.active_channels = chans; uv = L.get("uv"); S = (WORK if uv else SW) + "/" + L["swatch"]      # uv: photographs laid over the body beforehand, one sheet in the UV of the low, in the work folder
        if "BaseColor" not in L.get("channels", ["BaseColor"]): pass
        elif L.get("base_darken"): node.set_source(CT["BaseColor"], srgb(L["base_darken"]))
        else: info["colour_space"] = space(node.set_source(CT["BaseColor"], res(S + "_tile.png")), True)
        if L.get("emissive"): space(node.set_source(CT["Emissive"], res(S + "_tile.png")), True)
        if CT["Roughness"] in chans: info["rough_space"] = space(node.set_source(CT["Roughness"], res(S + "_rough.png")), False)
        if not uv or CT["Height"] in chans: info["height_space"] = space(node.set_source(CT["Height"], res(S + "_height.png")), False)
        if CT["Metallic"] in chans: node.set_source(CT["Metallic"], grey(0.0))
        if uv: node.set_projection_mode(ls.ProjectionMode.UV)
        else: triplanar(node, EXTENT_CM / L["tile_cm"], L.get("rot", 0))
        node.set_blending_mode(ls.BlendingMode.LinearDodge, CT["Height"]); node.set_opacity(L.get("height_op", .3), CT["Height"])
        for c in chans - {CT["Height"]}: node.set_opacity(L.get("op", 1.0), c)
    elif L["type"] == "relief":
        node.active_channels = {CT["Height"]}; space(node.set_source(CT["Height"], res(WORK + "/" + L["map"])), False); node.set_projection_mode(ls.ProjectionMode.UV)
        node.set_blending_mode(ls.BlendingMode.LinearDodge, CT["Height"]); node.set_opacity(L["op"], CT["Height"])
    else:
        chans = L.get("channels", ["BaseColor", "Roughness"])
        node.active_channels = {CT[c] for c in chans} | ({CT["Emissive"]} if "emissive" in L else set())
        if "BaseColor" in chans: node.set_source(CT["BaseColor"], srgb(L["color"]))
        if "Roughness" in chans: node.set_source(CT["Roughness"], grey(L["rough"]))
        if "Metallic" in chans: node.set_source(CT["Metallic"], grey(L["metal"]))
        if "emissive" in L: node.set_source(CT["Emissive"], srgb(L["emissive"]))
        for c in node.active_channels: node.set_opacity(L.get("op", 1.0), c)
    m = L.get("mask")
    if m:
        node.add_mask(ls.MaskBackground.Black); at = ls.InsertPosition.inside_node(node, ls.NodeStack.Mask)
        if m["type"] == "smart_mask": ls.insert_smart_mask(at, find(m["name"], "SMART_MASK"))
        elif m["type"] == "map": f = ls.insert_fill(at); space(f.set_source(None, res(WORK + "/" + m["name"])), False); f.set_projection_mode(ls.ProjectionMode.UV)
        else:
            f = ls.insert_fill(at); f.set_source(None, find(m["name"], "SUBSTANCE")); triplanar(f, m["tiling"])
    made.append(info)
idle(); result = {"region": R["name"], "made": made, "roots": [n.get_name() for n in ls.get_root_layer_nodes(stack)]}
'''
GLOW = COMMON + '''
G = json.loads(%(glow)r); drop([G["name"]]); f = ls.insert_fill(top()); f.set_name(G["name"]); f.active_channels = {CT["Emissive"]}
f.set_source(CT["Emissive"], srgb(G["emissive"])); f.set_opacity(G["op"], CT["Emissive"]); f.add_mask(ls.MaskBackground.Black)
m = ls.insert_fill(ls.InsertPosition.inside_node(f, ls.NodeStack.Mask)); space(m.set_source(None, res("%(mask)s")), False); m.set_projection_mode(ls.ProjectionMode.UV)
f.set_blending_mode(ls.BlendingMode.LinearDodge, CT["Emissive"]); idle(); result = {"roots": [n.get_name() for n in ls.get_root_layer_nodes(stack)]}
'''
SAVE = '''
idle(); project.save(project.ProjectSaveMode.Full); idle(); result = {"file": project.file_path(), "needs_saving": project.needs_saving()}
'''


def step(work, cmd, names):
    work = Path(work).resolve(); L = lane(work)
    stack = json.loads((work / os.environ.get('PAINT_STACK', 'stack.json')).read_text(encoding='utf-8'))
    legend = {l['colour']: l['rgb'] for l in json.loads(L['legend'].read_text(encoding='utf-8'))['layers']}
    base = {'set': L['set'], 'preset': L['name'].split()[-1].lower()}; go = lambda code, name: send(code, name, work, L)
    if cmd == 'create':
        return go(CREATE % {'fbx': u(ROOT / L['fbx'] if 'fbx' in L else one(L['bake'] / 'export', '*_Low.fbx'))}, cmd)
    if cmd == 'maps':
        fix = L.get('map_fix', {})
        lost = [q for q in fix.values() if not (ROOT / q).is_file()]
        if lost:
            raise SystemExit(f'lane.json: no map_fix {lost}')
        m = {k: u(ROOT / fix[v] if v in fix else one(L['bake'] / 'maps', f'*_{v}.png')) for k, v in (('Normal', 'Normal'), ('AO', 'AO'), ('WorldSpaceNormal', 'WorldNormal'),
             ('Position', 'Position'), ('Curvature', 'Curvature'), ('Thickness', 'Thickness'))}
        m['ID'] = u(id_picture(L))
        return go(MAPS % {**base, 'maps': m, 'spp': u(L['attempt'] / f'{L["name"]}.uzp')}, cmd)
    if cmd == 'id-map':
        return go(ID_MAP % {**base, 'file': u(id_picture(L))}, cmd)
    if cmd in ('id-export', 'export', 'progress'):
        scratch = cmd == 'id-export'
        out = work / 'progress/raw' if cmd == 'progress' else L['attempt'] / ('work' if scratch else 'maps')
        return go((PROGRESS if cmd == 'progress' else EXPORT) % {**base, 'out': u(out), 'size': 11 if cmd == 'progress' else 12, 'pad': 'passthrough' if scratch else 'infinite',
                            'maps': ID_MAPS if scratch else ALL_MAPS % {'emissive': L.get('emissive_map', 'emissive')}}, cmd)
    if cmd == 'region':
        for n in names:
            r = next(x for x in stack['regions'] if x['name'] == n)
            go(REGION % {**base, 'region': json.dumps({**r, 'id_rgb': legend[r['id']]}), 'swatches': u(L['swatches']),
                         'extent': L['extent_m'], 'work': u(L['attempt'] / 'work'), 'tol': stack['tolerance']}, f'region-{n}')
        return None
    if cmd == 'glow':
        for g in stack['glow']:
            go(GLOW % {**base, 'glow': json.dumps(g), 'mask': u(L['attempt'] / 'work' / g['mask'])}, cmd)
        return None
    simple = {'poll': POLL, 'channels': CHANNELS, 'fallback': FALLBACK, 'save': None}
    return go(SAVE if cmd == 'save' else simple[cmd] % base, cmd)


def painted_roots(value):
    """The layer groups `progress` found in the project, wherever the adapter puts the result in its reply."""
    if isinstance(value, dict):
        return value['roots'] if 'roots' in value else next((r for r in map(painted_roots, value.values()) if r is not None), None)
    return None


def publish(work, maps=None):
    """`maps`: the folder of an export, which stays as it is. Without it WORKDIR/progress/raw/ becomes WORKDIR/progress/<n>/, which UzCatalog shows by itself (Pipeline/panel/portal.py): the regions without paint
    are grey, by the ID, and progress.json says which are done. The colour map comes last, so nobody finds half a version."""
    import shutil
    import cv2
    import numpy as np
    work = Path(work).resolve(); L = lane(work); folder = work / 'progress'; raw = Path(maps) if maps else folder / 'raw'
    regions = json.loads((work / os.environ.get('PAINT_STACK', 'stack.json')).read_text(encoding='utf-8'))['regions']
    if maps:                                                 # an export is the whole paint
        done = [r['name'] for r in regions]
    else:
        roots = painted_roots(json.loads((work / 'reply-progress.json').read_text(encoding='utf-8'))) or []
        done = [r['name'] for r in regions if r['name'] in roots]
    legend = {l['colour']: l['rgb'] for l in json.loads(L['legend'].read_text(encoding='utf-8'))['layers']}
    shown = {r['id'] for r in regions if r['name'] in done}
    def light(path):
        im = cv2.imread(str(path))
        return cv2.resize(im, (LOOK, LOOK), interpolation=cv2.INTER_AREA) if im is not None and max(im.shape) > LOOK else im
    colour = light(raw / f'{L["set"]}_BaseColor.png')
    ids = cv2.imread(str(id_picture(L)))
    if colour is None or ids is None:
        raise RuntimeError(f'no colour map in {raw}, or no ID')
    ids = cv2.resize(ids, colour.shape[1::-1], interpolation=cv2.INTER_NEAREST).astype(np.int32)
    nearest, bare = np.full(ids.shape[:2], 1 << 30, np.int32), np.zeros(ids.shape[:2], bool)
    for name, rgb in legend.items():
        d = ((ids - rgb[::-1]) ** 2).sum(2); hit = d < nearest
        nearest[hit] = d[hit]; bare[hit] = name not in shown
    colour[bare & ids.any(2)] = UNPAINTED
    versions = sorted((int(d.name) for d in folder.iterdir() if d.name.isdigit()), reverse=True)
    target = folder / f'{(versions or [0])[0] + 1:03d}'; target.mkdir()
    for f in raw.glob(f'{L["set"]}_*.png'):
        if not f.name.endswith('_BaseColor.png'):
            cv2.imwrite(str(target / f.name), light(f))
    (target / 'progress.json').write_text(json.dumps({'done': done, 'total': len(regions)}), encoding='utf-8')
    cv2.imwrite(str(target / 'writing.png'), colour); os.replace(target / 'writing.png', target / f'{L["set"]}_BaseColor.png')
    for old in [folder / 'raw', *(folder / f'{v:03d}' for v in versions[1:])]:      # the version before stays: the catalogue may be reading it
        shutil.rmtree(old, ignore_errors=True)
    return f'{len(done)} of {len(regions)} materials'


def painting_now(work, region, painted=None, export=False):
    """What UzCatalog names as being painted (empty: nothing), and the regions that are painted and not seen on the model yet: `painted` adds one,
    [] takes them all out (the model shows them now)."""
    note = Path(work) / 'progress/now.json'; note.parent.mkdir(exist_ok=True)
    before = json.loads(note.read_text(encoding='utf-8')).get('painted', []) if note.is_file() else []
    hidden = [] if painted == [] else [n for n in before if n != painted] + ([painted] if painted else [])
    note.write_text(json.dumps({'now': region, 'painted': hidden, 'export': export}), encoding='utf-8')


def with_progress(steps):
    """The steps of a call, with `progress` after its last paint when nothing exports it."""
    names = [s.split(':')[0] for s in steps]
    last = max((i for i, n in enumerate(names) if n in ('region', 'glow')), default=None)
    return list(steps) if last is None or {'progress', 'export'} & set(names[last:]) else [*steps, 'progress']


HEAVY = ('progress', 'export', 'id-export')      # up to PEAK_GB and many cores for minutes; every other step takes seconds and less than 1 GB
PEAK_GB, SPARE_GB, PLACES = 14, 3, 3      # what one export takes at its highest; what stays free for the desktop; exports side by side at most
LOCKS = ROOT / 'Pipeline/render/__pycache__'


def memory():
    """(GB that Windows can still give, GB that the running UzPainter programs hold)."""
    import ctypes, re                             # here: this file also runs inside UzPainter, which has no use for them

    class Status(ctypes.Structure):
        _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('ram', 'ram_free', 'commit', 'commit_free', 'v', 'v_free', 'x')]
    m = Status(size=ctypes.sizeof(Status)); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq UzPainter.exe', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace', creationflags=subprocess.CREATE_NO_WINDOW)
    held = sum(int(re.sub(r'\D', '', line.split('","')[-1]) or 0) for line in r.stdout.splitlines() if line.startswith('"'))
    return min(m.ram_free, m.commit_free) / 2 ** 30, held / 2 ** 20


def fits(others):
    """Whether one more export fits beside `others` that run: they may still grow to their peak."""
    free, held = memory()
    return free >= PEAK_GB + SPARE_GB + max(0, others * PEAK_GB - held)


@contextlib.contextmanager
def turn(name, work, wait=3600):
    """A heavy step takes one of the machine's places for an export and gives it back; from the second place on only while the memory holds one more.
    The light steps never wait, so several creatures are painted at the same time. A place is a lock of Windows on a file, as in
    Pipeline/render/gpu_turn.py: a program that is killed gives it back by itself."""
    if name not in HEAVY:
        yield
        return
    sys.path.append(str(ROOT / 'Pipeline/render'))      # here: this file also runs inside UzPainter
    import gpu_turn

    def take():
        for i in range(PLACES):
            if i and not fits(i):
                return None
            place = gpu_turn.grab(LOCKS / f'uzpainter-{i + 1}.lock')
            if place:
                return place
    t = said = time.time(); place = take()
    while not place:
        if time.time() - t > wait:
            raise SystemExit(f'{name} {work}: no place for an export after {time.time() - t:.0f} s: other exports hold them all')
        if time.time() - said > 60:
            said = time.time(); print(f'{name} {work}: {said - t:.0f} s in the queue for an export', flush=True)
        time.sleep(8); place = take()
    try:
        yield
    finally:
        place.close()


@contextlib.contextmanager
def card_and_place(name, work):
    """The turn of the graphics card, then a painter place, for one run of UzPainter; both go back the moment it ends. Always in this order: two programs
    that take them crosswise would wait for each other."""
    sys.path.append(str(ROOT / 'Pipeline/render'))
    import gpu_turn
    gpu_turn.take()
    try:
        with turn(name, work):
            yield
    finally:
        gpu_turn.give()


def main():
    """One step inside the UzPainter adapter: argv is this file, WORKDIR, STEP, regions."""
    step(sys.argv[1], sys.argv[2], sys.argv[3:])


def run(work, steps):
    """Every step in its own adapter process, with no window and below normal priority."""
    work = Path(work).resolve(); L = lane(work)
    env = dict(os.environ, UZP_ASSETS3D_SESSION=str(work / 'uz-session.json'),
               UZP_ASSETS3D_SCRATCH=str(work / 'uz-scratch'), PYTHONUTF8='1')
    (work / 'work').mkdir(exist_ok=True)
    for name in with_progress(steps):
        if name.startswith('region:'):
            painting_now(work, name.partition(':')[2])
        with turn(name, L['name']):
            if name in ('progress', 'export'):
                painting_now(work, '', export=True)
            (work / 'uz-scratch').mkdir(exist_ok=True)                                       # here, not once at the start: the cleanup takes the empty folder while a step waits
            t = time.time()
            uz = UZ
            r = subprocess.run([sys.executable, '-m', 'adapters.assets3d', 'paint', str(Path(__file__).resolve()), str(work), *name.split(':')], cwd=uz,
                               env={**env, 'UZPAINTER_EXE': str(uz / 'zig-out/bin/UzPainter.exe')},
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace',
                               creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW)
        (work / 'work' / f'uz-{name.replace(":", "-")}.log').write_text(r.stdout + '\n---\n' + r.stderr, encoding='utf-8')
        bad = r.returncode or any(w in r.stdout for w in ('"error"', 'ROUTE BLOCKED', 'Traceback', '"ok": false'))
        print(name, 'FAILED' if bad else 'ok', f'{time.time() - t:.0f} s', flush=True)
        if name == 'progress':                                                               # only a look: the paint goes on without it
            try:
                print('in UzCatalog:', publish(work) if not bad else 'not updated, see work/uz-progress.log', flush=True)
                if not bad:
                    painting_now(work, '', [])
            except (OSError, ValueError, RuntimeError, SystemExit) as exc:
                print(f'in UzCatalog: not updated, {type(exc).__name__}: {exc}', flush=True)
            painting_now(work, '')
            continue
        if bad:
            painting_now(work, '')
            print(r.stdout[-1500:] + r.stderr[-1500:])
            return 1
        if name.startswith('region:'):
            painting_now(work, '', name.partition(':')[2])
        if name == 'export':      # the list stood at the first part of the paint although all of it was ready
            try:
                print('in UzCatalog:', publish(work, L['attempt'] / 'maps'), flush=True)
                painting_now(work, '', [])
            except (OSError, ValueError, RuntimeError, SystemExit) as exc:
                print(f'in UzCatalog: not updated, {type(exc).__name__}: {exc}', flush=True)
    painting_now(work, '')
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2:]))
