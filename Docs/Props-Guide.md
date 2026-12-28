# Props: from a photograph to the level

How a prop or a scenery piece goes from a picture to files for any engine. The level it stands in: [Environment-Guide.md](Environment-Guide.md). Every script with its command:
[Pipeline/environment/README.md](../Pipeline/environment/README.md).

| | |
|---|---|
| **Objective** | realistic props in one style, geometry from the generator, paint always ours |
| **A new piece** | is made by Direct3D-V3 1.1 on your own computer, each piece from its own pictures ([local3d](../Pipeline/generation/local3d/README.md)); what is square or repeats is built by script |
| **Trigger** | a room or a region needs an object that the stone kit cannot build |
| **Evidence** | the picture and its prompt record, `layout.png`, the pictures of `prop_look.py`, `preview.png` beside the photograph |
| **Done when** | `Props/<Name>/Final/` is complete, its picture was judged beside the photograph, and it is in the catalogue |

## 1. The photograph

One picture per piece, by GPT; a large piece is divided first, one picture per part (`Pipeline/generation/local3d/scale_check.py`: at most 1.0 cm a pixel beside the player, 1.5 cm from afar). `pictures.py [Name ...]` writes `Concept/Props/<Name>.png` with a record of its prompt; `--id` makes the colour map from it: the same picture, each substance one flat colour. What the
prompt says of each piece stands in the table `PICTURES`.

What turns the result from toy to real is the brief, not the generator:

| Brief that gives toys | Brief that works |
|---|---|
| "a sculpted clay model with strong large forms" | a photograph for a museum archive, of a full-size object several hundred years old |
| several objects in one picture | one object, filling the frame. Objects in one picture share the detail of one generation |
| style taken from the concept | only substance, age and mood taken from the concept |
| - | true dimensions written out (bars as thin as a smith makes them) and a list of what is forbidden: fat bevels, oversized rivets, decorative spikes, perfect symmetry |

The rest of the brief serves the generator: plain light grey ground, long lens, 12 to 15 degrees down, front and one side visible, the object whole, one connected body, no fire and no glow.

When the piece also gets its left, back and right side, that three-quarter picture stays the one for the owner and for the look; the four for the generator are straight views from the height of the object. From one picture taken from above a well came out leaning by 10.9 degrees. Words such as "every opening is really open" also make the picture pierce walls that are closed (a tub, a chest, a coffin), so the text names which walls are closed as well as which openings are open. Look at each side for the ground showing through a closed wall before the 3D is made from it.

**The pictures are shown to the owner before anything is generated.** Lesson: [props from photographs of real objects](Lessons/props-from-photographs-of-real-objects.md).

## 2. The high

```bash
PROPS_HOME=Environments/<Name> python Pipeline/generation/local3d/make_props.py Chest Barrel
```

1. The generator makes the raw mesh from the picture; geometry only, never a texture.
2. `prop_high.py` sizes it in metres, turns its front to -Y and puts the origin on the ground, or on the flat back of a wall piece: one line per prop in the table `P`.
3. The full source stays in `Props/<Name>/Project/high.npz`: that is the high of the bake.
4. A lighter mesh that remembers hollows and edges of the full source (`Project/kit/raw/`, at most 420,000 triangles) is what the stand-in and the quick looks use.
5. The substances (`props_id.py`): the camera of the photograph is found from the outline of the piece, the colour map is read through it, and every region between creases votes. What the photograph does not show
   copies its mirror side. **No colour is taken from the picture**, only "this region is iron".

It goes on by itself to the low, its UV and the substances. **Look at the four pictures in `Project/local/`:** the form, the front, level.

## 3. The stand-in paint

A script paints the mesh itself; no paint project, no texture of its own per prop. It exists so that the level can be built and lit with something believable. **It is called a stand-in, to the owner too.**

`python Pipeline/environment/props/props.py paint Name ...` writes `Project/kit/SM_Prop_<Name>.npz`. Each substance is built in layers from what the point is: hollow, open edge, facing up or down, height, what stands above it
(rust, wax and blood run down from there), grain direction, and noise in 3D that never shows a seam. Contact dirt, soot and dust come last, over everything. It lies on the vertices: colour in sRGB; UV1 = roughness and
metal; UV2 = openness and heat; UV0 = metres along the grain, for a tiling detail.

**Why it is not the final paint**

- colour is no finer than the vertices, about 7.5 mm;
- 90,000 to 420,000 triangles per prop: it lives only on Nanite, so Godot and Unity cannot use it;
- nothing can be adjusted by hand, layer by layer, as in a paint project.

## 4. The final route: low, UV, bake, UzPainter, files for any engine

Each prop ends as one mesh with four LODs, one UV sheet and its own maps, so that it is usable in engines without Nanite.

Run from `Pipeline/environment/props/`, with `PROPS_HOME` set. A name or several; `-j N` = how many at once. Every step ends in a picture, and the picture is looked at before the next step.
The steps marked * need `PYTHONPATH=Tools/uv-relax-lib` (a full path; a relative one breaks after a change of folder).

| # | Step | Command | What it does | Look at |
|---|---|---|---|---|
| 0 | High, for a new piece | `python Pipeline/generation/local3d/make_props.py Name ...` from the root | from `Concept/Props/Name.png` to the high in metres; it goes on by itself through steps 1 and 2 | its four pictures in `Project/local/`: the form, the front, level |
| 1 | Low and UV | `python prop_low.py Name ...` | high (up to 2 million triangles) to a clean 60,000, cut into physical parts, collapsed to the budget, one island per part, packed without rotation of the texture grain, 40 px apart at 4096 | `layout.png`: few whole islands; `prop_look.py wire` |
| 2 | Substances | `python areas.py Name ...` | cleans the regions of `props_id.py` on the high: whole planks, hoops, straps by construction, no specks; the rules of `props_tables.py` on top | its picture: is anything read as the wrong substance? Then `areas.py Name --seen` |
| 3 | Bake | `python prop_bake.py Name ...` | Normal, AO, WorldNormal, Curvature and ID at 4096 in UzPainter, from the full high | the hit fraction (over .998); `prop_look.py baked` beside `high` |
| 4 | Paint * | `python prop_paint.py Name ...`, or `prop_refine.py` for a piece named in `REFINED` | writes the masks per texel, builds the UzPainter project and exports BaseColor, Normal, ORM and Emissive | the picture of step 5 beside the photograph |
| 5 | Files * | `python prop_final.py Name ...` | LODs at 1/2, 1/4 and 1/8 on the same UV; `Props/<Name>/Final/` with the files below | then `publish.py Name` makes the prop's `preview.png` |

- `python prop_look.py MODE OUT.jpg Name ...` * draws the check pictures without a window: islands, checker, wire, id, high, low, baked, base, lit.
- **Colours before the bake:** `tones.py` reads the dark, middle and light tone of each substance on the picture, `match_tones.py` * brings the finished colours to those of the picture, `try_paint.py` * lays them on the raw high beside it, in seconds.
- **Many pieces:** `make_all.py` (picture to low) and `finish_all.py` (bake, paint, delivery) work package by package; `packs.py` says what is open.

**Budgets** (`TRIS` in `props_tables.py`): 6,000 for blocks of stone, 9,000 for most, 12,000 for statues and small ironwork, 16,000 for open lattices and bone. Where the form is round, an edge of about 3 cm: rope, buckets and
wells need more.

**The paint:** `paint.py` says what each substance is (rust where water runs, chipped edges, lime runs, soot over a fire), asked per texel of the sheet, with the hollows and edges of the bake, and each of its colour steps
becomes **one layer with its mask in the UzPainter project**. Under them lies a real texture of the substance (`Concept/Swatches/`, made by GPT with `swatches.py`), whose relief and roughness show
through. So every layer can be changed by hand in `<Name>.uzp`. The numbers of a substance (size of its texture, how much of it shows, relief) are the table `SKIN`.

**Options of one piece** (last place of its line in the table `P`): `'tile'` changes the size of every swatch, `'swatch': {'stone': 'stone_lime'}` gives a substance another photograph. All of them, with their meaning:
[examples/props_tables.py](../Pipeline/environment/props/examples/props_tables.py).

**The refined paint** (`prop_refine.py`), for a piece that is seen from close or has a story. The plain route has many flat tones over the photograph; here they tint it and do not cover it; every layer has its own
roughness; relief at several scales; marks of use of the piece (cuts, stains, grease, worn edges); 4096. On one table: 87 layers against 41, roughness of the wood from .26 to .79 (5th to 95th percentile) against .77 to .86,
about 4 minutes. Full recipes: wood, iron, meat, bone, hide; the other substances get their old steps as tints. Marks of use are a short function for each piece (`STORY`). Compare two paints on the same mesh and in the same
light: write the piece once with each set of maps (`prop_export.py PROP_DIR NAME OUT_DIR`, the maps in `OUT_DIR/Textures`) and photograph both files with
`UzCatalog --screenshot OUT.png --model OUT_DIR/SM_<Name>.glb --side quarter --size 1600x1200`.

**In an engine without Nanite:** import `SM_<Name>.fbx` (LOD0-3 under one root: Unity makes its LOD Group from the names, Unreal its LODs) or `SM_<Name>.glb`
(LOD0 with its maps, for Godot, which makes its own LODs). `T_<Name>_ORM` holds occlusion, roughness and metal in R, G and B. The normal maps are OpenGL
(green up), as Godot and Unity want them; in Unreal tick Flip Green Channel. A step that an island cannot take is left out: such a piece has three LODs.

**What `Final/` holds:** `SM_<Name>.fbx`, `SM_<Name>.glb`, `<Name>_High.fbx` (the source of the bake), `Textures/`, `<Name>.uzp` (the paint project) and `uzengine/`
(`.uzmesh`, `.uzmat`, `.uztexture`, cooked by UzToolbox).

**The substances go into the library too:** [SmartMaterials](../SmartMaterials/README.md), for a creature or a weapon that needs them.

### Pieces of many substances

Where flesh, hide, bone and iron lie side by side, the vote of a region goes wrong: a cleaver on a table gets the wood of the table, because one region between creases holds both.

- **Say it by measure:** the function `rules` of `props_tables.py` gives a substance to a box, a ring or a height in metres. Read the numbers on `grid_view.py` (the whole piece with a grid in metres) and `close_view.py`
  (a box of it), try them with `rule_view.py`, then run `areas.py`.
- **Barrels, tubs, stumps:** `ROUND` names their axis; hoops are what stands out of the curve of the barrel, is 4 to 10 cm high and goes round.
- **Poles and ropes:** click their ends on the grid (`CLICKS`), then `areas.py --fit`.
- **Flesh:** `paint_flesh.py` has meat, gut, organ, hide, horn, roast and stew; no dust settles on what is wet.
- **Grain of the wood:** a leg, a stave and a board that came out as one region get one grain, and it lies across them. `BARS` names the bars of such a piece (start, end, half width and half height, in metres); every
  point takes the way of the nearest one. `GRAIN`, `UPRIGHT` and the function `way` say the rest.
- **What the perspective of a photograph did** is mended on the high, before the low: feet that do not stand level (`TURN`), a post that came short, a missing leg copied from a good one.

## 5. In the level

A prop is a placement in the plan of the level: `{"mesh": "SM_Prop_Chest", "loc", "rot", "scale"}` ([Environment-Guide.md](Environment-Guide.md), "The plan as a file"). A prop that burns knows where: `fire` in its options, the places
in `Project/kit/props-report.json`, so the level puts the flame and its light there. Ruin is strewn over open floor, away from the walk lines.

Then `Pipeline/environment/settle.py` fixes it to what carries it.

## 6. What went wrong, so that it does not again

| What happened | Cause | Now |
|---|---|---|
| Toy-like props | the brief asked for a clay sculpt with strong forms | photograph of a real object, true dimensions, list of what is forbidden |
| A prop red and green in the engine | the new material was there before the new meshes: it showed as colour what the old meshes stored as masks | mesh and material change together; a prop is checked in the engine before it is shown |
| Paint on the vertices shown as if it were paint | a stand-in was not called one | it is called a stand-in, everywhere |
| Coal and charred staves confused | the colour map confuses two black things | told apart by construction: what lies on the cone is iron |
| A piece counted as done after its unwrap had crashed | the script printed the failure and still ended as a success | `prop_low.py` ends with an error if any prop failed |
| Soft pieces (cloth, resin, bone) cut into hundreds of islands | the parts were found by creases, and these are all crease | `prop_charts.py` finds them by shape on the clean mesh; `prop_uv.py` cures the one part that overlaps, not the whole prop |
| Half of a shell painted as the web behind it | the photograph shows one side only | rules by form; the photograph only confirms them. Look at the regions from behind too |
| Iron spread over the belly of a barrel | hoops were read as "wider than the wood round it", and so is the belly | `ROUND`, above |
| Glowing pieces shone in one colour and lost their skin | the glow was stronger than the colour under it | compare it with the BaseColor before the picture; the glow follows the colour |
| Bake rays up to twice too long | the distance was measured to the vertices of the high, and a flat side has few | measured to 600,000 points spread over its surface |
| UzEngine cook refused normal maps | single texels leaned under the surface; the format keeps only X and Y | `prop_final.py` lays them flat before the export |
| UzPainter refused a whole piece for one tangent | a triangle that the normal of its corner sees edge-on | `check_tangents.py` finds it before the bake |
| The catalogue went on showing millions of triangles after the props were finished | its list named the sculptures | `low` and `props` in `catalog.json`: every scene takes the mesh of the game by itself (`Pipeline/panel/game_mesh.py`) |
| A head in stone, a rod in wax | what lies deep in a niche was taken for its wall | the regions of all pieces are looked at from two sides **before** the first bake |
| Straps read as wood, all numbers green | the checks measure the UV, not whether the substance is right | `parts.png` and the substances are looked at on the piece, never only the report ([lesson](Lessons/props-look-at-substance-and-parts.md)) |
| A black spot in the bake of a closed form | the high has a hole there and the bake looks through it | `patch_high.py` closes it a little lower than the surface round it |
| Two bodies joined by a tube a finger thick; the unwrap falls on itself | they touch at one place in the generation | `cut_necks.py`, after the islands and before the UV |
| Thin threads and twigs gone in the low | they are under 1 cm on a piece of several metres | hang them again as cards or thin tubes, if they are missed |
