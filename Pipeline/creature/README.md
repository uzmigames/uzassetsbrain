# From the accepted high to the painted low, from data

The scripts that every closed creature used to copy into its own folder: regions, low, UV, bake and paint. They are the same for every
creature. What changes from one to the next is data (JSON files and the part names), and it stays in the creature's folder.

**Do not copy these files into a creature.** Call them from here. If one lacks something, add the option here, with a test.

## Order

`B` is `blender.exe -b --factory-startup --python-exit-code 2 --python`; paths are from the repository root. `WORK` is a folder in the
creature's `Temp/`.

| Step | Command | Data |
|---|---|---|
| Eyes: one separate sphere in each socket of the high, before everything else | `B Pipeline/creature/eyes.py -- HIGH.glb OUT.glb PICKS.json VIEW_DIR` | `PICKS.json`: radius, how far it stands out, two pixels |
| High as arrays | `B Pipeline/archive/blender/creature/glb2npz.py -- IN.glb OUT.npz HEIGHT_M` | |
| Thickness per face (for the labels) | `B Pipeline/creature/thickness_blender.py -- MESH.npz OUT.npz` | |
| Labels on the registered high, ID views, report | `bash Pipeline/creature/regions.sh HIGH.blend BUILD.npz BUILD_LABELS.npy "dx,dy,dz" SETDIR OUT` | `legend.json`, `views.json` in SETDIR |
| Low | `PYTHONPATH=Tools/uv-relax-lib python Pipeline/creature/simplify.py PARTS.npz LOW.npz TRIS [MAX_EDGE_M]` | parts, optional weight |
| Needle triangles | `python Pipeline/creature/slivers.py LOW.npz` | |
| Counts per height, high against low | `python Pipeline/creature/check_low.py HIGH.npz LOW.npz` | |
| UV | `python Pipeline/creature/uz_uv.py LOW.npz OUT_DIR PACKED.npz UV.json` | `UV.json` |
| `low.blend`, report, checker and layout pictures, UV validation | `B Pipeline/creature/finalize_blender.py -- PACKED.npz HIGH.blend HIGH_OBJECT LEGEND.json STAGE_DIR NAME MATERIAL VIEWS.json [SHIFT_Z] [TRIM.npz]` | `VIEWS.json`; `TRIM.npz` only for a high with loose hair strands, which stay off the low |
| working `low.blend` for the rig, beside the registered one, which the guard keeps closed to Blender | `B Pipeline/creature/low_from_packed_blender.py -- PACKED.npz LEGEND.json <creature>/Temp/rig/low.blend NAME_Low MATERIAL` | none; the rig stage compares the rig with the registered low |
| Bake, seven maps and the review pictures | `python Pipeline/creature/bake_stage.py STAGE_DIR BAKE.json` | `BAKE.json`, `VIEWS.json` |
| Paint | `python Pipeline/creature/uz_paint.py WORK create maps poll id-export channels fallback region:NAME ... glow save export` | `lane.json`, `stack.json` in WORK |
| Repaired ID in a paint that is open | `... uz_paint.py WORK id-map`; painted regions follow the new borders | `id_map` in `lane.json` |
| Paint in UzCatalog while it is made | `... uz_paint.py WORK progress`; runs by itself after a call that paints and does not export | the same |
| Look at the paint | `python Pipeline/creature/paint_look.py WORK [VIEW ...]`; with `--final`, the pictures of the attempt | `VIEWS.json` |
| Record of the paint | `python Pipeline/creature/paint_record.py WORK` | `lane.json`, `stack.json` |
| Sheet of pictures | `python Pipeline/creature/sheet.py OUT.jpg WIDTH COLUMNS [--concept IMAGE] IMAGE ...` | |

Each script says in its first lines what it reads and writes. `meshlib.py` (mesh graph, normals, cheapest border, topology) and `masklib.py`
(texel to face, 3D noise, veins, cell nets) are imported by the scripts of the creature:

```python
import sys; sys.path.insert(0, 'Pipeline/creature')
from masklib import noise, raster, ss
```

## The data of a creature

**`VIEWS.json`**, one table for the low, the bake and the paint: `{"name": [azimuth, elevation, centre, width]}`. Azimuth 0 is the front, 90
its left side; degrees and metres; `null` for centre and width is the whole body. A name that starts with `close` is a close look.

```json
{"front": [0, 4, null, null], "side": [90, 4, null, null], "game": [40, 50, null, 9.0], "close-head": [28, 22, [0, -1.55, 0.85], 1.7]}
```

**`UV.json`**, rules by part name. Each value of a part comes from the first rule that matches and has that value.

```json
{"rules": [
  {"part": "*_under", "density": 0.4},
  {"part": "claw*", "density": 1.4, "seen_from": [1, -0.3, 0.5], "outward": true},
  {"part": "belly", "density": 0.6, "up": [0, -1, 0], "seen_from": [0, -0.3, 1]}]}
```

**`BAKE.json`**: the files, the distances and two options that came from real defects.

```json
{"low": ".../low.blend", "high": ".../high.blend", "high_object": "...", "regions": ".../regions", "packed": ".../packed.npz",
 "name": "DemonX", "views": ".../views.json", "rays_m": [0.008, 0.03], "ao_cm": 60, "curvature_radius_cm": 1.5, "thickness_cm": 15,
 "kin": {"Flesh": ["Flesh", "Rim"]}, "loose": "Plate"}
```

- `kin`: one part of the low that shows several materials of the high (the dome quadruped's dome holds flesh, rims and membranes).
- `loose`: the material of sheets that hang free over other pieces (the hooked serpent's slabs): the ray that meets one in front counts as a miss.

**`lane.json`** and **`stack.json`**: the paint. Keys in `uz_paint.py`; `library` names the materials of `SmartMaterials/` each region starts
from, `low` and `views` serve `paint_look.py`. The layer kinds: `.claude/skills/pbr-painting/SKILL.md`.

## What stays in the creature's folder

The labels of its regions and parts, the feature masks (`masks.py`), the layer stack (`make_stack.py`), the relief of the high (`relief.py`),
the vertices to protect in the low, and its data files. They describe that creature; making them general would only hide it.

## Tests

`python -m unittest discover -s Pipeline/creature/tests`. After a change to one of these files, run the stage again on a creature that is finished, in a scratch folder, and compare: the UV, the ID map and the bake must come out the same.
