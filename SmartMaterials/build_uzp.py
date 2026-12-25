"""A SmartMaterials recipe as a UzPainter project: one group of editable layers on the ball of _ball/, swatches inside the file.
  python SmartMaterials/build_uzp.py [--swatches DIR] Name [Name ...]      finds the material in its theme and writes there <Name>.uzp, <Name>.glb and preview.png (the picture is UzCatalog's) and uzp-report.json
Before the first one: python SmartMaterials/_ball/make_ball.py makes the ball. The swatches are not in the repository: <swatch>_tile.png, _rough.png and _height.png are looked for in --swatches,
else in the folder "swatches" of the material (README.md, "The swatches").
material.json stays the source: UzPainter has no smart material format yet, and a .uzp cannot be inserted into another project.
Layer calls are those of the accepted creature paints (paint.py, REGION). A mask UzPainter does not have is left out and written down with its layer, which stays black; nothing takes its place.
A mask the creature supplies (slot) is a black mask with no effect on a layer named "[slot key] Label"."""
import argparse, json, os, shutil, subprocess
from pathlib import Path
import make_index
HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; EXE = str(ROOT / 'Tools/uzpainter/zig-out/bin/UzPainter.exe'); BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'; CATALOG = ROOT / 'Toolbox/out/catalog/Release/UzCatalog.exe'; BALL = json.loads((HERE / '_ball/ball.json').read_text())
u = lambda p: Path(p).resolve().as_posix()
CODE = r'''
import json, os, time
from uzpainter import NotYetSupported
import substance_painter.project as project, substance_painter.layerstack as ls, substance_painter.textureset as ts, substance_painter.resource as rs, substance_painter.colormanagement as cm, substance_painter.export as ex, substance_painter.levels as lv
A = json.loads(ARGS); M = A["material"]
def idle(s=90):
    t = time.time()
    while project.is_busy() and time.time() - t < s: time.sleep(.1)
project.create(mesh_file_path=A["mesh"], settings=project.Settings(normal_map_format=project.NormalMapFormat.OpenGL, default_texture_resolution=A["size"], import_cameras=False)); idle()
s = ts.all_texture_sets()[0]; stack = s.get_stack()
for usage, f in A["maps"].items(): s.set_mesh_map_resource(ts.MeshMapUsage.__members__[usage], rs.import_project_resource(f, rs.Usage.TEXTURE, "Ball_" + usage, "mesh_maps").identifier())
if not {"Emissive", "EmissionColor"} & {str(c).split(".")[-1] for c in stack.all_channels()}: stack.add_channel(ts.ChannelType.Emissive, ts.ChannelFormat.sRGB8)
have = {str(c).split(".")[-1]: c for c in stack.all_channels()}; CT = dict(ts.ChannelType.__members__)
for a, b in (("Roughness", "SpecularRoughness"), ("Metallic", "BaseMetalness"), ("Emissive", "EmissionColor")):
    if b in have: CT[a] = CT[b]
srgb = lambda c: cm.Color(*[v / 255 for v in c], color_space=cm.GenericColorSpace.sRGB); grey = lambda v: cm.Color(v, v, v); _res = {}
def res(path):
    if path not in _res: _res[path] = rs.import_project_resource(path, rs.Usage.TEXTURE, path.rsplit("/", 1)[1].rsplit(".", 1)[0], M["name"]).identifier()
    return _res[path]
def find(name, kind):
    try: found = rs.search(name)
    except NotYetSupported: found = []      # what the search says when none of its own assets has the name
    for r in found:
        if r.identifier().name.split("/")[-1].lower() == name.lower() and kind in str(r.type()): return r.identifier()
    raise LookupError("UzPainter has no " + name)
def space(src, names):
    for c in src.list_available_color_spaces():
        if getattr(c, "name", str(c)) in names: src.set_color_space(c); return
    raise RuntimeError("no colour space " + str(names))
def triplanar(node, tile_cm):
    node.set_projection_mode(ls.ProjectionMode.Triplanar); p = node.get_projection_parameters(); p.uv_transformation.scale = [A["ball_cm"] / tile_cm] * 2; node.set_projection_parameters(p)
def levels(n, m):
    if "levels" in m: ls.insert_levels_effect(ls.InsertPosition.inside_node(n, ls.NodeStack.Mask)).set_parameters(lv.LevelsParamsMono(input_min=m["levels"][0], input_max=m["levels"][1], clamp=True))
base = ls.insert_fill(ls.InsertPosition.from_textureset_stack(stack)); base.set_name("Base of the ball, not of the material"); base.active_channels = {CT[c] for c in ("BaseColor", "Roughness", "Metallic", "Emissive")}      # the emissive channel starts white
for c, v in (("BaseColor", srgb((62, 46, 44))), ("Roughness", grey(.7)), ("Metallic", grey(0.0)), ("Emissive", srgb((0, 0, 0)))): base.set_source(CT[c], v)
g = ls.insert_group(ls.InsertPosition.above_node(base)); g.set_name(M["name"]); prev, made, left_out = None, [], []
for L in M["layers"]:
    m = L.get("mask") or {}; label = ("[slot %s] " % m["name"] if m.get("type") == "slot" else "") + L["label"]
    n = ls.insert_fill(ls.InsertPosition.above_node(prev) if prev is not None else ls.InsertPosition.inside_node(g, ls.NodeStack.Substack)); prev = n; n.set_name(label)
    if L["type"] == "swatch":
        ch = {CT[c] for c in L.get("channels", ["BaseColor", "Roughness", "Metallic", "Height"])} | ({CT["Emissive"]} if L.get("emissive") else set()); n.active_channels = ch; S = A["swatches"] + "/" + L["swatch"]
        if CT["BaseColor"] in ch:
            if L.get("base_darken"): n.set_source(CT["BaseColor"], srgb(L["base_darken"]))
            else: space(n.set_source(CT["BaseColor"], res(S + "_tile.png")), ("sRGB",))
        if L.get("emissive"): space(n.set_source(CT["Emissive"], res(S + "_tile.png")), ("sRGB",))
        if CT["Roughness"] in ch: space(n.set_source(CT["Roughness"], res(S + "_rough.png")), ("Raw", "raw"))
        if CT["Height"] in ch: space(n.set_source(CT["Height"], res(S + "_height.png")), ("Raw", "raw"))
        if CT["Metallic"] in ch: n.set_source(CT["Metallic"], grey(0.0))
        triplanar(n, L["tile_cm"])
        if CT["Height"] in ch: n.set_blending_mode(ls.BlendingMode.LinearDodge, CT["Height"]); n.set_opacity(L.get("height_op", .3), CT["Height"])
        for c in ch - {CT["Height"]}: n.set_opacity(L.get("op", 1.0), c)
    elif L["type"] == "relief":
        n.active_channels = {CT["Height"]}; n.set_source(CT["Height"], grey(1.0)); n.set_blending_mode(ls.BlendingMode.LinearDodge, CT["Height"]); n.set_opacity(L["op"], CT["Height"])
    else:
        ch = L.get("channels", ["BaseColor", "Roughness"]); n.active_channels = {CT[c] for c in ch} | ({CT["Emissive"]} if "emissive" in L else set())
        if "BaseColor" in ch: n.set_source(CT["BaseColor"], srgb(L["color"]))
        if "Roughness" in ch: n.set_source(CT["Roughness"], grey(L["rough"]))
        if "emissive" in L: n.set_source(CT["Emissive"], srgb(L["emissive"]))
        for c in n.active_channels: n.set_opacity(L.get("op", 1.0), c)
    if m:
        n.add_mask(ls.MaskBackground.Black); at = ls.InsertPosition.inside_node(n, ls.NodeStack.Mask)
        try:
            if m["type"] == "slot": pass
            elif m["type"] == "smart_mask": ls.insert_smart_mask(at, find(m["name"], "SMART_MASK"))
            elif m["type"] == "grunge":
                r = find(m["name"], "SUBSTANCE"); f = ls.insert_fill(at); f.set_source(None, r); triplanar(f, m["tile_cm"]); levels(n, m)
            elif m["type"] == "generator": ls.insert_generator_effect(at, find(m["name"], "SUBSTANCE")); levels(n, m)
            else: raise LookupError("UzPainter has no " + m["type"] + " " + m["name"])
            if "blur" in m: ls.insert_filter_effect(ls.InsertPosition.inside_node(n, ls.NodeStack.Mask), find("Blur", "SUBSTANCE")).get_source().set_parameters({"intensity": float(m["blur"])})
        except LookupError as e: left_out.append({"layer": label, "mask": m, "reason": str(e)})
    made.append(label)
idle(); project.save_as(A["uzp"], project.ProjectSaveMode.Full); idle()
def ch(dst, typ, name, src="L"): return {"destChannel": dst, "srcChannel": src, "srcMapType": typ, "srcMapName": name}
em = "emissive" if "Emissive" in have else "emissioncolor"; ro, me = ("specularRoughness", "baseMetalness") if "SpecularRoughness" in have else ("roughness", "metallic")
maps = [{"fileName": "BaseColor", "channels": [ch(c, "documentMap", "baseColor", c) for c in "RGB"]}, {"fileName": "Normal", "channels": [ch(c, "virtualMap", "Normal_OpenGL", c) for c in "RGB"]},
        {"fileName": "ORM", "channels": [ch("R", "meshMap", "ambient_occlusion"), ch("G", "documentMap", ro), ch("B", "documentMap", me)]}, {"fileName": "AO", "channels": [ch(c, "meshMap", "ambient_occlusion") for c in "RGB"]}, {"fileName": "Emissive", "channels": [ch(c, "documentMap", em, c) for c in "RGB"]}]
r = ex.export_project_textures({"exportShaderParams": False, "exportPath": A["out"], "defaultExportPreset": "m", "exportPresets": [{"name": "m", "maps": maps}], "exportList": [{"rootPath": s.name()}],
    "exportParameters": [{"parameters": {"fileFormat": "png", "bitDepth": "8", "sizeLog2": A["log2"], "paddingAlgorithm": "infinite", "dithering": False}}]})
result = {"layers": made, "left_out": left_out, "channels": sorted(have), "export": str(r.status), "message": r.message, "file": project.file_path()}
print("RESULT" + json.dumps(result))
'''
def swatches_of(d, M, folder):
    folder = Path(folder) if folder else d / 'swatches'
    missing = [f'{s}{end}.png' for s in sorted({x['swatch'] for x in M['layers'] if x.get('swatch')}) for end in ('_tile', '_rough', '_height') if not (folder / f'{s}{end}.png').exists()]
    if missing: raise SystemExit(f"{M['name']}: no swatches in {folder}: {', '.join(missing)}. Make them (SmartMaterials/README.md, \"The swatches\") or name their folder with --swatches")
    return folder


def build(name, folder=None):
    d = make_index.find(name); M = json.loads((d / 'material.json').read_text(encoding='utf8'))
    if not (HERE / '_ball/Ball.obj').exists(): raise SystemExit('no ball yet: python SmartMaterials/_ball/make_ball.py')
    folder = swatches_of(d, M, folder); size = BALL['size']; out = ROOT / '_tmp/uzp-materials' / name; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True); uzp = d / f'{name}.uzp'; uzp.unlink(missing_ok=True); quiet = dict(capture_output=True, text=True, encoding='utf8', errors='replace', creationflags=0x08000000)
    args = {'material': M, 'mesh': u(HERE / '_ball/Ball.obj'), 'maps': {k: u(HERE / f'_ball/Ball_{k}.png') for k in ('AO', 'Curvature', 'Normal')}, 'swatches': u(folder), 'uzp': u(uzp), 'out': u(out), 'size': size, 'log2': size.bit_length() - 1, 'ball_cm': BALL['extent_cm']}
    (out / 'run.py').write_text('ARGS = ' + repr(json.dumps(args)) + '\n' + CODE, encoding='utf8'); p = subprocess.run([EXE, 'run', str(out / 'run.py'), '--evaluator-profile', 'uzp-production-1'], **quiet); text = p.stdout
    reply = json.loads(text[text.index('UZP_JSON:') + 9:]) if 'UZP_JSON:' in text else {'status': 'no reply', 'stderr': p.stderr[-2000:]}; line = next((l for l in (reply.get('stdout') or '').splitlines() if l.startswith('RESULT')), None)
    if p.returncode or not line: raise SystemExit(f'{name} FAILED {p.returncode} ' + json.dumps({k: reply.get(k) for k in ('status', 'error', 'stderr')}, indent=1)[:4000])
    r = json.loads(line[6:]); (d / 'uzp-report.json').write_text(json.dumps({'tool': 'UzPainter, evaluator profile uzp-production-1', 'size': size, **{k: r[k] for k in ('layers', 'left_out')}}, indent=1) + '\n', encoding='utf8')
    maps = {'Body': {k.lower(): u(out / f'{k}.png') for k in ('BaseColor', 'Normal', 'ORM', 'AO') + (('Emissive',) if any('emissive' in l for l in M['layers']) else ())}}; glb = d / f'{name}.glb'
    for cmd in ([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', str(ROOT / 'Pipeline/panel/glb_preview_blender.py'), '--', '--blend', str(HERE / '_ball/Ball.glb'), '--out', str(glb), '--maps', json.dumps(maps), '--texture-size', str(size)],
                [str(CATALOG), '--screenshot', str(d / 'preview.png'), '--model', str(glb), '--size', '1200x1200']):
        p = subprocess.run(cmd, **quiet)
        if p.returncode: raise SystemExit(f'{name} FAILED {Path(cmd[0]).name} ' + (p.stdout + p.stderr)[-2500:])
    glb.with_suffix('.json').unlink(missing_ok=True)  # the exporter's own note, of no use here
    print(f'{name}: {len(r["layers"])} layers, {uzp.stat().st_size / 1e6:.1f} MB, left out:', [x['layer'] + ': ' + x['reason'] for x in r['left_out']], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('names', nargs='+', metavar='Name'); parser.add_argument('--swatches', help='folder of the swatches, for example Concept/Swatches of a creature')
    a = parser.parse_args(); failed = []
    for n in a.names:
        try: build(n, a.swatches)
        except SystemExit as e: failed.append(n); print(e, flush=True)
    make_index.main()
    if failed: raise SystemExit('FAILED: ' + ' '.join(failed))
