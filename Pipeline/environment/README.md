# Places and props: every script with its command

The method, its order and its mistakes: [Docs/Environment-Guide.md](../../Docs/Environment-Guide.md) (levels, open maps, light, engine) and [Docs/Props-Guide.md](../../Docs/Props-Guide.md) (one piece from its picture to
`Final/`). This page only lists what lies here. Every script says at its top what it reads, writes and takes.

## Before the first call

- **Whose pieces:** `PROPS_HOME` names the folder of the biome, `Environments/<Name>`. Without it every script of `props/` stops and says so. No script is copied into a biome: it holds tables, pictures and results.
- **The tables:** copy [`props/examples/props_tables.py`](props/examples/props_tables.py) to `Environments/<Name>/Project/props_tables.py`. A chest, a barrel and a beam show every key; only the table `P` has to be there.
- **Which Python:** the commands below run from the root of the repository. `NUMBA` in the table means: with `PYTHONPATH=Tools/uv-relax-lib` before the command. Two scripts run in `Tools/mesh-venv/Scripts/python.exe`.
  FBX files and tangents are the work of UzToolbox (`UZASSET3D` names another build of it); nothing here needs Blender.
- **The processor does it.** Only the generators in [`../generation/local3d/`](../generation/local3d/README.md) need the graphics card.

## `props/`: the chain, in its order

`PROPS_HOME=Environments/<Name> python Pipeline/environment/props/<script>`

| Step | Script | Does |
|---|---|---|
| 1 Pictures | `pictures.py [--codex] [Name ...]` | one picture per piece by GPT. `--id`: the same picture in flat colours, for a piece of several substances. `--sheet`: all side by side, to show them |
| | `swatches.py [--codex] [name ...]` | the photograph of each substance with its seamless tile, relief and roughness |
| 2 Generation to low | `../../generation/local3d/make_props.py Name ...` | high, low with UV and substances in one command; it calls `prop_high.py`, `prop_low.py`, `uv_halves.py` |
| | `prop_low.py Name ... [--from mid\|charts\|uv]` | the low and its UV again from the high: `prop_mid.py`, `prop_charts.py`, `prop_uv.py` |
| | `cut_necks.py Name ... [--write]` | cuts the thin tubes between two bodies that no unwrap can lay flat |
| | `patch_high.py Name [--try]` | shuts a hole of the high in a face one sees, before it becomes a black spot in the bake |
| 3 Substances | `NUMBA` `areas.py Name ... [--seen]` | the substances by the picture and by your rules, drawn. `--seen`: looked at and good, the bake may take it. `--fit`: clicked poles to centre lines |
| | `NUMBA` `prop_id.py Name ...` | the labels alone |
| 4 Colours | `tones.py [Name ...]` | dark, middle and light tone of every substance, read on the picture |
| | `NUMBA` `match_tones.py [Name ...]` | the finished colours brought to those of the picture |
| | `NUMBA` `try_paint.py OUT.jpg Name ...` | the colours on the high beside the picture, in seconds, before any bake |
| 5 Bake | `prop_bake.py Name ... [-j N] [--size 12]` | normal, AO, world normal, curvature and ID in UzPainter (12 = 4096) |
| | `check_tangents.py Name ...` | corners of a low that UzPainter would refuse the whole piece for |
| 6 Paint | `NUMBA` `prop_paint.py Name ... [--log2 12]` | masks, UzPainter project, BaseColor, Normal, ORM, Emissive |
| | `NUMBA` `prop_refine.py Name ... [--into FOLDER]` | the refined paint for pieces seen from close or with a story; the table `REFINED` makes it the paint of a piece |
| 7 Delivery | `NUMBA` `prop_final.py Name ...` | `Final/`: FBX low with LODs and high, GLB, textures, `.uzp`, the set for UzEngine |
| | `publish.py [Name ...]` | `preview.png` of finished pieces |

**Whole packages,** so that nothing waits for a hand:

| Script | Does |
|---|---|
| `packs.py` | which package is open and what it still lacks (table `PACKS`) |
| `make_all.py [Name ...]`, beside it `make_all.py --low` | pictures to lows, piece by piece; needs the graphics card. To stop it: create the file `Tools/local3d/work/stop` |
| `finish_all.py [Name ...] [--match]` | tones, bake, paint, delivery and preview of every piece whose substances were looked at |

**Looking:**

| Script | Shows |
|---|---|
| `NUMBA` `prop_look.py MODE OUT.jpg Name ...` | islands, checker, wire, id, high, low, baked, base or lit |
| `NUMBA` `grid_view.py OUT.jpg NAME "az,el" ...` | the whole piece with a grid in metres, to read where a border runs |
| `NUMBA` `close_view.py OUT.jpg NAME "az,x0,x1,z0,z1" ...` | a box of the high up close, with the grid |
| `NUMBA` `rule_view.py OUT.jpg NAME az[,el] ...` | what your functions `rules` and `way` do, before anything is written |
| `slices.py OUT.png NAME AXIS at,at,...` | cuts through high, middle mesh and low |
| `prop_export.py PROP_DIR NAME OUT_DIR` | the piece with the maps of `OUT_DIR/Textures`: written once for each of two paints, UzCatalog photographs both in the same light |

**Not called by hand:** `prop_home.py` (paths, tables, which Python), `props.py` (metres, front, camera of the picture; its `paint` makes the stand-in of a level), `props_id.py` (picture to mesh), `prop_parts.py` and
`prop_unwrap.py` (islands), `paint.py`, `paint_country.py`, `paint_flesh.py` (the recipes of the substances), `prop_fbx.py` (the FBX of the low and of the high).

## Levels

| Command | Does |
|---|---|
| `Tools/mesh-venv/Scripts/python.exe Pipeline/environment/level/settled.py Environments/<Name> [--ground 0]` | sets every piece of `Project/level/level.json` on what carries it, writes `level-settled.json`, names what hangs in the air and then ends with 1 |
| `settle.py` | the same as a module, for a level of several parts or on hills: `settle.settle(rows, shape, ground, how, iron, beside)` |
| `python Pipeline/environment/level/measure.py PICTURE.png ...` | brightness of a reference or a photo of the level, from the hero to the edge of the screen |
| `Tools/mesh-venv/Scripts/python.exe Pipeline/environment/texel.py <Name>` | pixels per centimetre of every finished prop, the dullest first; at least 10 |
| `Tools/mesh-venv/Scripts/python.exe Pipeline/panel/level_scene.py --out SCENE.glb --level PLAN.json --kit DIR --props DIR` | the whole level as one scene for UzCatalog |

The form of the plan: [Docs/Environment-Guide.md](../../Docs/Environment-Guide.md), "The plan as a file".

## Plants

| Command | Does |
|---|---|
| `python Pipeline/environment/foliage/sheet.py <recipes.py> [summer autumn]` | the sheets of twigs, leaves and grass of a place, one set for all its plants |
| `python Pipeline/environment/foliage/make.py <recipes.py> [Name ...]` | trees, bushes, ivy, grass and flowers with their levels of detail and wind weights: `.glb`, `.fbx` |

How to start, what the channels mean and what went wrong: [`foliage/README.md`](foliage/README.md).

## Tests

```bash
Tools/mesh-venv/Scripts/python.exe -m unittest discover -s Pipeline/environment/tests
```

They cover `settle.py` and `settled.py`. The chain of the props has no tests of its own: the UV is refused on overlaps and a sheet left empty, `maps/bake.json` says how much of the low met its high (`hit`, .998 or more), and the pictures are looked at.
