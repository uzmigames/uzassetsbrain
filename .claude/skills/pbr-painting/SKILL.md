---
name: pbr-painting
description: Process for painting a game model from its accepted high and validated UV - material regions and ID from the high, bake checks, masks computed in 3D, layered materials in UzPainter by command line, wet creature flesh, a coat of short hair, teeth and claws, cloth, leather, metal, wood and bone, measured gloss and detail, and judging the exported maps. Use when texturing a creature, character, garment, prop or weapon, when fixing colour, relief, dirt, roughness or a material border, when running UzPainter, when checking maps or a painted render, or when making showcase stills.
---

# PBR painting

The paint is an editable stack of layers in **UzPainter**, driven by data files from the command line. It is never a flat fill, never a picture projected from the concept, and never a composite made in Blender. Exact values,
recipes per material and the bake helpers are in [REFERENCE.md](REFERENCE.md). The house rules behind this skill are `AGENTS.override.md` section 3.

**The paint is AAA, in 4K, and goes on until it stands beside the approved pieces.** At every round one sheet: concept, new paint, an approved piece of the same kind (one the owner has named as good; numbers do not put a piece on that list), same height and light. Name the three biggest differences, cure them, look again. Start from the layers of the approved piece
and keep its structure: a photographic texture in colour, relief and shine and a grunge mask under every large material, 30 to 50 layers on it, its own wet and dry shine at the end. `python Pipeline/creature/paint_bar.py FOLDER` splits colour and roughness into bands of size. On seven approved
creatures the middle band of the colour was 7.5 (a smooth shell) to 12.9 and that of the roughness 12.3 to 15.8; a refused flat one had 5.7 and 6.8. It finds flat paint and proves nothing else. Card [process-start-from-the-approved-piece](../../../Docs/Lessons/process-start-from-the-approved-piece.md).

**Near-human skin has a route of its own,** and the advice of this skill about dirt, occlusion in the colour, photographs, grunge and change in the roughness does not hold for it: [Near-Human-Guide](../../../Docs/Near-Human-Guide.md), light first.

**Time.** Bake 0.5 h expected, 1.5 h at most. Check one bake before a second full one. What is only seen in a close-up never blocks: write it
down and go on. Two failures of the same kind change the technique, never a third patch of the same method.

## 1. Before the first layer

All of this must be true. A paint cannot repair any of it.

- **The shape is right.** Look yourself at the saved high, the low, the comparison with the reference, the checker and the low with its normal. A poor or deformed high, low or fit is a failure of construction even when the UV and
  bake scripts pass; neither texture detail nor a good match with a defective high releases it.
- **The UV is validated** by the skill [professional-uv](../professional-uv/SKILL.md): density normalised per island, coherent cuts, checker and layout looked at. Fragmented cuts block the paint even with approved numbers.
- **The low with its baked normal is identical or very close to the high**, in neutral material, same camera, light and scale, from several views. A UV check alone once let through a garment low that had lost the lapels and layers
  of its high. Missing layers, a changed silhouette and wrong openings are geometry faults that no normal map gives back.
- **The normal map holds the detail of a real high.** A bake of "the low as its own high" reads flat, and so will the paint.
- **The shape is frozen.** High and low correspond in the evaluated position. A change of shape afterwards means new bakes, masks and checks of density, even when the UV coordinates stay.
- **A reference is named per material**: the picture or accepted model whose cloth, iron, leather or skin this paint must equal, and the materials of the library [SmartMaterials](../../../SmartMaterials/README.md) it starts from.

**An accepted paint is protected together with its geometry and UV.** Do not stretch a painted garment to fit an accessory and then repaint to hide the damage. Keep the accepted version, work in a new one, touch only what was
asked for.

A character made with the runner is painted only inside its open paint attempt (`Pipeline/production/run.py`); the paint tool checks that by itself.

## 2. The tool: UzPainter

- **Where:** `Tools/uzpainter/zig-out/bin/UzPainter.exe` (`--help` lists every command). Open source, Apache-2.0, https://github.com/uzmigames/uzpainter, Windows x64; the installation builds it
  (`zig build painter -Doptimize=ReleaseFast`). It has no window and does not touch the mouse, the keyboard or the focus.
- **The paint, one step after the other:**

  ```sh
  python Pipeline/creature/uz_paint.py WORK create maps poll id-export channels fallback region:NAME ... glow save export
  ```

  WORK is a folder in the piece's `Temp/` with `lane.json` (where the bake, the legend and the attempt are) and `stack.json` (the paint). The script is the same for every model and is never copied into its folder. It stops at the
  first step that fails. The keys of both files are in its first lines; the steps before and after it are in [Pipeline/creature/README.md](../../../Pipeline/creature/README.md).
- **`stack.json`:** `{"tolerance": .., "regions": [{"name", "id", "layers": [..]}], "glow": [{"name", "emissive", "mask", "op"}]}`, layers from bottom to top. `id` is a name of the legend of the ID:

  | `type` | What it paints |
  |---|---|
  | `swatch` | `<swatch>_tile.png`, `_rough.png`, `_height.png` of the swatch folder, laid on the three planes, one tile every `tile_cm`, turned `rot` degrees. `height_op` is the strength of its relief; `base_darken` puts one colour in place of the picture, so that only its relief and roughness are used |
  | `fill` | `color` and `rough`; with `channels` only the ones named, each with its value (for example `["Roughness"]` and `rough`, or `["BaseColor", "Roughness", "Metallic"]` with `metal` too); `emissive` when it glows |
  | `relief` | `map`: a height picture in the UV, added to the height with the strength `op` |

  Every layer has a `label` and may have `op` (opacity) and a `mask`: `{"type": "map", "name": "M_rim.png"}` (your own mask in the UV; pictures of masks and reliefs lie in the folder `work` of the open paint attempt), `{"type": "smart_mask", "name": "Dirt Cavities"}`, or
  `{"type": "grunge", "name": "grunge_leaks", "tiling": 4}`. Without a mask it covers the whole region. Example: [recipes/wet-flesh.json](recipes/wet-flesh.json).
- **Profile `uzp-production-1`:** `uz_paint.py` asks for it. A script of your own must too (`UzPainter.exe run SCRIPT --evaluator-profile uzp-production-1`); it is not the default.
- **Accepted by the profile:** triplanar colours, pictures and grunges; colour selection on the ID; smart masks `Dirt Cavities`, `Edges Uber`, `Occlusion Strong`, `Water Drips`; grunges `grunge_dirt_large`, `grunge_dust_small`,
  `grunge_humidity`, `grunge_leaks`, `veins`, `veiny`, `noise_clouds_1`, `noise_clouds_2`, `noise_clouds_3`, `cracks_leather`; the generator `Ambient Occlusion`, the filter `Blur` and `Levels` inside a mask.
- **Refused:** strokes, anchors, compare masks, triplanar pictures on Normal (use Height), smart materials, and every other smart mask, generator, filter or grunge. Compute the mask instead (section 4) and give it as a `map`.
- **The generator `Ambient Occlusion` is white where the surface is OPEN.** A shadow asked with it darkens the whole piece: use `Occlusion Strong`, or set `global_invert` to 1.
- **Parallel work:** a region takes 10 to 30 s and less than 1 GB, so several pieces are painted at once; an export takes minutes and up to about 13 GB, so exports run side by side only while the free memory holds one more. Paint and
  correct all the materials of a round in one call, with one export at its end.
- **Since version 0.2.0** there are commands beside the paint; each prints its use when it is called without arguments, and the guides lie beside the source of UzPainter:

  | Command or key | What it is for | The trap |
  |---|---|---|
  | `"maps": [.., "Height"]` and `"height"` in the bake plan; `"height"` in the paint plan | the way from the low to the high as a map, for the relief of the engine (section 5) | it only sinks, and its depth in cm has to travel with it |
  | `"own_first": true` in the bake plan | where the short ray meets another region (a bent plate over the core), the first longer ray that meets an allowed one goes first | it needs the parts file and `kin`; without an allowed hit the first one stays |
  | `id-map MESH --id ID.png --out DIR` | lists the small patches of the ID, mostly wrong labels; with `--fill`, `--smooth` or `--boxes` it writes a repaired copy | on a large model the 2 cm2 of `--smallest` are too little |
  | `"marks"` in the plan of `UzPainter.exe paint` | one scar, mole, bruise or stroke of war paint at a point, from a library of 24 | the point lies within 10 mm of the mesh; parts that share their UV share the mark; an empty list takes the marks away, a missing key leaves the old layer |
  | `detail --plan PLAN --out DIR` | fine grain of shared tiles (skin, horn, crust, vessels, muscle) over a finished set, so that small maps hold close up | every ID colour over 1 % needs a region; four tiles at most |
  | `eye SETTINGS --out DIR` | the maps of an eye from numbers | the blue of its ORM is height, not metal: a common material shows it as metal |
  | `merge PLAN --out DIR` | several materials of a merged mesh into one sheet, near and far | the finest cloth loses first: read the texels a centimetre in its report |

  Tried on finished pieces: Height, `own_first`, `merge`. Only read or drawn in trials so far: `marks`, `detail`, `eye`.
- **An old project keeps its old masks.** A project remembers the version of each smart mask it was painted with, also when a newer UzPainter exports it. `UzPainter.exe update OLD.uzp --out NEW.uzp --maps DIR --against OLD_MAPS`
  writes a copy with every mask at its current version and says per region what changed.
- **Read the export receipt:** `uncertified` lists the layers painted by UzPainter's own rules.
- **Isolate a layer** instead of guessing which one causes a defect: `UzPainter.exe maps PROJECT.uzp --out DIR --layer "Name"` gives one root layer alone, and `UzPainter.exe review` (section 9) says what covers what.

The low, the bake checks and the pictures are made by `Pipeline/creature/`, without Blender. `garment_material_masks.py composite` is a private check of a mask; do not iterate the paint in it and do not show it as paint.

## 3. The ID comes from the high

A paint is only as clean as its borders. **Take the material IDs from the high, never from the faces of the low**: the triangles of a decimated low cross the borders of cloth, leather and metal. And never classify the colours of a
reference picture projected on the low and fill them flat; that way ended in a rejected paint every time.

1. **Cut the high into physical regions first.** Region growing by the angle between normals (30 to 45 degrees, the way sculpting programs group by normals), creases as barriers, connected pieces, thickness (section 4).
2. **Give each region its material.** The construction seen in the reference decides. A colour-ID picture painted over the clay views only *proposes* a material, by majority vote.
3. **Keep the barriers.** Every later change of the labels respects them.
4. **Look at the ID in a lit render**, one flat colour per material, front, back and 3/4 of every junction. An unlit ID hides the shape and with it the mistakes.
5. **Bake it from a copy of the high** with one material per region: UzPainter's ID baker, colour source = the material's colour, 4x4 subsampling, diffusion off, dilation 2 to 4. In the creature route the labels go through
   `Pipeline/creature/regions.sh` and the bake through `Pipeline/creature/bake_stage.py`.
6. **Masks are colour selections on that ID.** Then check the masks and the exported channels, not only the ID.

**The gates of the ID.** Contours failed whenever one of them was skipped:

| Gate | What must hold |
|---|---|
| **R1 The construction owns the labels** | A feature contract from the reference: every trim, strap, rivet, boss, cuff, collar, buckle, sole, face graphic and left/right pair has a material and faces of the high that carry it, or a written verdict "missing" or "hidden". No label update crosses a crease barrier; no orphan pieces outside a written list |
| **R2 Thin features come from lists of faces** | Anything under 8 pixels wide at 4K is never voted, smoothed or flipped by size. Its border lies within 2 texels at p95 and 4 at most; no broken trim, no lost hardware, no spur |
| **R3 The ID survives into the masks** | No disagreement between the high and the baked ID inside the regions; every mask is made from the current ID. Outside a band of 2 texels each texel has one owner (at least 254 of 255, the others at most 1); no texel of the surface is without one |
| **R4 No guessing in UV space** | No relabelling by contour, blotch or nearest fill, ever. A correction after the bake is a named, bounded mask with a picture before and after. A tint changes only colour: no roughness, metal, height or normal. A material that should vary fails when one RGB value covers more than 98 % of its core and its roughness (p95 - p5) varies by less than 1 code |
| **R5 The maps are healthy** | No texel of the normal map with blue at or under 127, padding included; no unexplained error of metal; no seam, no leak of an effect into another material, no drift of the UV |
| **R6 Judged on the exported maps** | The unlit BaseColor AND the lit PBR under the common light, from front, back, both sides and close. A good lit picture alone never passes |

If the ID of a painted project has to be repaired, name the repaired copy as `id_map` in `lane.json` and run the step `id-map`: the painted regions follow the new borders.

## 4. Masks: from thickness, geometry and 3D position

**Thickness finds where a layer begins and ends.** For every piece with overlapping layers (cloth over leather over iron, straps, ties, linings):

- Measure on the high, per face, the distance to the next surface behind it (`Pipeline/creature/thickness.py`). Cloth and loose leather are thin sheets; the structure is solid. Look at the map in bands at each junction, beside
  the reference, before choosing a threshold.
- Never label material on the low with position boxes: a merged low gives leather on the iron and cloth cut diagonally.
- Distance to an assumed shape (a box, a plane) does not work on a generated high: its pieces are neither straight nor centred.
- Label by thickness, plus the band of the construction read in the reference, plus a clean-up of islands on the graph of the vertices.
- Give a labelled high a new file name for each version, so that no program bakes an older one from its cache.
- Card: [painting-material-mask-from-high-thickness](../../../Docs/Lessons/painting-material-mask-from-high-thickness.md).

**Metal on a high that is one fused surface** has no ID and irregular relief. Describe the parts in 3D (`Pipeline/archive/blender/painting/high_part_labels.py`): buckle bars as polylines (a vertex within the axis tolerance **and** with its normal
pointing away from the axis, which leaves out the strap under the bar), rivets as domes (a sphere fitted to the top, shell only). Look at it up close with one colour per label: a dome found by height alone leaves a skirt of metal on
the strap.

**The mask belongs to the geometry of this version.** Height bands taken from another version drift when the geometry changes: a scale of 1.18 moved the borders of a staff by 1.5 cm and wood was painted as metal. Measure the bands on
the current low. For a tilted or one-sided piece use the closed contour in the baked normal as the wall of the region. Card:
[painting-material-mask-from-geometry](../../../Docs/Lessons/painting-material-mask-from-geometry.md).

**Never trust a mask projected from the front only.** Sides, thickness and cavities come out wrong. Check in clay and ID views from the front, the sides and above.

**Compute the masks in 3D, texel by texel.** Every value comes from the 3D position and normal of the texel, so a pattern crosses the cuts and rotations of the islands without a seam. This is the standard way for cloth with a pattern,
for bands and trims, and for any UV with many islands. UzPainter then receives plain fills, each with one mask picture: the stack stays editable per layer and can be made again by script.

| Tool | For |
|---|---|
| `UzPainter.exe masks LOW --recipe masks.json --out DIR` | any mesh: way along a part (`along`), distance to parts (`near`), worn rims (`rim`), noise, relief of the high, cracks (`cells`), vessels (`veins`), eyes (`around`); sizes in centimetres |
| `Pipeline/archive/blender/painting/feature_masks_blender.py -- SPEC.json` | height bands, slabs, noise, spots, crack lines, material slots and their combinations; its report marks a mask that is empty or full |
| `Pipeline/painting/garment_io.py`, `garment_material_masks.py` | garments: weave pores, threads, fading, stains, bands, trims, hem, fraying, cavities ([REFERENCE](REFERENCE.md#cloth-the-3d-mask-method)) |
| `Pipeline/painting/leather_metal_masks.py`, `normal_detail_masks.py` | leather with metal: stitches, furrows, rolled edges, holes, crackle, patina |
| `Pipeline/painting/bone_material_masks.py`, `book_material_masks.py` | bone; bound books |
| `Pipeline/creature/masklib.py` | noise, veins and cell nets for the masks of one creature |

- **Prove the sign of a relief mask before painting with it.** Read it at points that stand out by construction (points of teeth, spines, claws). A field in "hollow, mm" read as a height once gave every ridge the dark of the furrows, on
  eight materials, and passed its numeric gate.
- **Check the scale of a projection on an exported mask and on the mesh** before tuning depth. A factor of 100 is easy to miss: below a texel the pattern vanishes, above it turns into broad spots.
- **A cylindrical projection needs a whole number of repeats per turn**, or a seam appears at the back. A side projection collapses on the end caps: check them apart.
- **Bind masks and lookups to the triangles of the saved file.** The same polygons can be split into other triangles when a vertex moves. Card:
  [bake-evaluated-triangulation-saved](../../../Docs/Lessons/bake-evaluated-triangulation-saved.md).

## 5. Bake

All maps come from the high in one run of UzPainter, a single pair of high and low too: `Pipeline/creature/bake_stage.py` starts it and bakes Normal, World Space Normal, AO, Curvature, Position, Thickness and ID, and Height when `maps` names it (`UzPainter.exe bake` by hand).
OpenGL normals, BaseColor in sRGB, everything else raw.

- **Distances fit the piece.** Test cage and ray on a small bake first. On thin clothing check for hits on the opposite face and for AO between shell and lining.
- **A ray that misses is counted, not hidden.** AO = 0 or a flat normal on used surface is not a shadow, it is a miss. A miss on used surface has a cause (overlapping part, ray distance, cage, normals): cure the cause, never fill it with
  the average of its neighbours. Only the padding is repaired. How the helper reports it: [REFERENCE](REFERENCE.md#normal-and-ao-of-one-pair).
- **Before baking, assert healthy corner data:** finite, non-zero normals, tangents and bitangents, consistent handedness, no two opposite faces in the same place. One such pair gave thousands of black texels in the exported normal. Card:
  [bake-per-corner-normals-tbn](../../../Docs/Lessons/bake-per-corner-normals-tbn.md).
- **Height, when the engine has surface relief:** `"height": {"limit_cm": [OUT, IN], "regions": {"Teeth": 0}}`. White is the outermost surface, and the relief only sinks from the mesh: keep OUT small and let the low lie outside. Thin things (fins,
  teeth, eyes, whiskers) get 0. All sheets of a model get the same limits, or they do not meet at their border. The depth in cm stands in the report and goes with the map into the material; with the paint's own relief it is the sum of both. No wall
  steeper than 1 cm down for 1 cm aside. Card: [bake-relief-only-sinks-from-the-mesh](../../../Docs/Lessons/bake-relief-only-sinks-from-the-mesh.md).
- **Then compare:** the low with that normal and the high, both in neutral material without paint or procedural weave, from front, back, sides and the open parts. Silhouette, layers, openings, folds, projection faults. Without that picture
  the paint does not start. Repeat it after any change of geometry, UV, triangulation or bake.

Cards: [bake-raw-and-coverage-stages](../../../Docs/Lessons/bake-raw-and-coverage-stages.md), [bake-invalid-when-mesh-or-uv-changes](../../../Docs/Lessons/bake-invalid-when-mesh-or-uv-changes.md),
[painting-ao-ray-misses-and-definition](../../../Docs/Lessons/painting-ao-ray-misses-and-definition.md).

## 6. How a material is built

**One material at a time:** mask checked, material built, compared with its reference, corrected, then the next one. Paint every region once before the owner sees the model as painted: a region left on the flat fallback colour is an
unpainted region.

Bottom to top, each region inside its own mask: base (swatch or fill), broad variation, relief at three scales, variation of the roughness, AO and cavities in the colour, edge wear, dirt in its hierarchy, accents.

### Depth and detail

The failure that comes back most often is a paint that works technically and has no depth. Valid files, bakes and exports are not a finished paint.

- **Name the broad, the medium and the fine features of the reference** before painting: where they are and how large they are against the piece. Detail belongs to its material; do not carry one noise over cloth, iron, leather and bone.
- **20/80:** about 80 % of what the eye reads comes from medium and large shapes (stains, dyeing, blotches), 20 % from fine detail. Fine noise over a flat colour does not replace the medium scale.
- **Relief is measured, not assumed.** The look of plastic comes from an almost empty Height. Measure, per material, the angle between the exported normal and the normal baked from the mesh alone. Leather read as leather at a median of about
  5 degrees; 0 to 2.6 was smooth plastic, 20 was tree bark; felt needed about 17. A Height of 0.002 to 0.006 in a fill is next to nothing; fibres, nap, grain and cracks need 0.01 to 0.03, set by that angle and by a close-up under
  grazing light.
- **Pits, cavities and scratches must read in Normal and Height**, with their own colour, roughness and metal. A dark spot without depth is not a pit. Grime in a recess supports depth; it does not create it.
- **When the low still looks shallow**, look at the active channels, the strength and mask of the Height, the normal in use, the scale of the pattern and the real size of the export. Do not answer with darker light, heavy bump, dense dots,
  repeating tiles, sharpened glitter or oversized cracks.
- **A colour picture never becomes Height by itself**, and the same relief enters the normal once: card [painting-height-in-normal-only-once](../../../Docs/Lessons/painting-height-in-normal-only-once.md).

### Dirt, wear, value

- **Dirt is a hierarchy**, each layer with its own colour, roughness and mask, over the clean material:
  - dust: light, grey-beige, matte, on faces that look up and on ridges; it shows more in roughness than in colour;
  - earth in the recesses: medium brown, led by the AO;
  - old grime: dark, oily (lower roughness), at the bottom of creases and furrows;
  - particles: specks, lint, grains, in colour, roughness and height.

  A dust tint and darker creases are not a hierarchy; that is what makes a piece look too clean.
- **Subtract convex curvature from the dirt**, so that corners and ridges stay clean or worn and recesses dirty. That contrast gives depth.
- **Dirt is brown or grey, not a darker shade of the material.** Dark wine stains on wine felt leave it red, light and saturated.
- **Wear has a history, and only the one the reference shows:** hand grime where hands go, earth in folds and next to bindings, pale fibres on ridges. Invented sweat marks turned into white worms, water rings into false circles, dust into
  clouds; they were taken out.
- **Roughness varies per layer** (dust rougher; grime and touched places smoother), and a damage is consistent in colour, roughness and height. Dirt over metal has metallic 0.
- **Value is measured:** luminance p10, p50 and p90 per region against the reference under the common light. Darks that are too high (p10 of 42 to 53 where the reference has 27 to 29) are the signature of a washed-out look. Darken the base and
  make material shadows; do not touch the light. Card: [painting-washed-out-colour-diagnosis](../../../Docs/Lessons/painting-washed-out-colour-diagnosis.md).
- **AO has three uses:** the exported AO map in the occlusion slot, which the engine applies to ambient light only; fine cavity multiplied into the colour; and a moderate AO in the colour, as a layer of its own. AO in the colour also darkens
  direct light, so it stays moderate and editable. The model must have definition whatever the light.
- **Clean borders:** cloth does not invade leather or metal, in colour or in relief. A base without its mask leaks Height and Normal under the other materials; isolation holds for every channel. Card:
  [painting-material-isolation-all-channels](../../../Docs/Lessons/painting-material-isolation-all-channels.md).
- **Groups with complementary masks leak the default grey** at the transition, a light line on every edge: the lower group has no mask.
- **A batch of paint steps stops at the first failure and prints it.** One that shows only the last line "repaints" nothing, renders the old maps, and sends you after a cause that does not exist. After a repaint read one texel of the exported
  map where the change must show, before judging the render.

### Blending

- **Fills blend in linear light:** a dark layer needs an opacity of 0.85 to 0.95 to read, a pale one 0.08 to 0.12. A mask tuned in a preview that blends in sRGB comes out up to 33 of 255 paler: work it out again for linear light.
- **Blood, veins and copper over a pale base: opacity 1.0 and a mask that reaches 1.0.** At 0.94 the ivory below still turned the blood into matte pink; at 0.74 the veins vanished. The softness goes into a second, thicker and darker layer
  further in, not into the opacity.
- **Worn edges on a dark material:** `Edges Uber` at 0.17 of a pale colour turns burnt bone khaki; 0.09 keeps it dark.
- **Triplanar swatches have a direction.** Fibres run along one axis; on a limb that runs along another turn the projection 90 degrees, or they cross the muscle and read as wrinkles.

Sources of the method: [80.lv, Realistic Damage Texturing](https://80.lv/articles/breakdown-precision-milling-drilling-machine-made-with-zbrush-substance-3d) (3 to 7 dirt layers, subtracted curvature, 20/80, roughness per layer);
[80.lv, Antique Leather-Bound Book](https://80.lv/articles/how-to-model-texture-antique-leather-bound-book) (cracks at three scales, history);
[polycount, AO and albedo](https://polycount.com/discussion/233724/why-ambient-occlusion-vs-baking-into-diffuse), [cavity map](http://wiki.polycount.com/wiki/Cavity_map);
[Adobe, Dirt generator](https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/effects/generators/dirt).

## 7. Creature flesh: the wet standard

The default for every creature with flesh, skin, muscle, chitin or bone. A dry first pass looks simple and unreal; wet, dark and saturated is what reads as alive. A dry material in the concept is the exception, and the record says so. Clean near-human skin is the other one: [Near-Human-Guide](../../../Docs/Near-Human-Guide.md).

- **Start from** [recipes/wet-flesh.json](recipes/wet-flesh.json) (regions Skin, Muscle, Carapace, Bone, Core) and from the materials of `SmartMaterials/`.
- **What makes it wet and real:** flesh relief from a swatch of striated muscle, never a noisy skin swatch (it reads as tree bark); a dark saturated red base; a violet shift in the occlusion (`Occlusion Strong`); veins (`veiny`, `veins`); a wet
  base roughness of 0.26 to 0.34 with near-mirror patches of 0.05 to 0.1 (`grunge_humidity`, `grunge_leaks`, `Water Drips`); blood in the grooves at 0.1; chitin at 0.42 with polished edges at 0.22, never matte at 0.9.
- **Values to reach.** Measured on creatures of AAA games: colour value median 0.18 to 0.29; gloss (1 - roughness) p90 of 0.61 to 0.84 in patches. Maps of an accepted creature of this standard: value p5/50/95 of 0.12/0.29/0.53, saturation p50/90
  of 0.50/0.82, gloss p10/50/90 of 0.33/0.58/0.84. A viewer with studio light washes dark materials out: compare numbers of the textures, not screenshots.
- **Gloss per material (median):** skin 0.66 to 0.69, no dry zone under 0.58; muscle 0.83 to 0.88; teeth 0.78, with 60 % of them under roughness 0.25; claws and horn 0.73 to 0.76, polished on ridges and tips.
- **Detail:** relief of the skin in the four bands of the normal at least 29/19/18/12, the finest band of the colour about 1.5 (accepted wet creatures: 1.4 to 2.5). Section 9 says how to measure.
- **Ready-made smart masks can cost fine detail.** `Occlusion Strong`, `Dirt Cavities` and `Edges Uber` cut into the shadow. For a skin that must be rich, contact shadow and cavity dirt come from your own masks at 4096, with grain over the whole
  transition; pictures, swatches and own masks lose nothing.

**Teeth, claws, small bone**

- A flat ivory base (`base_darken`), swatch relief at 0.08 and a small tile, dark gum roots by occlusion, dried blood in the recess at 0.4. A strong swatch relief feeds the cavity mask and paints black stripes.
- They are measured in colour too. Lightness L* (p5 / median / p95) of an accepted set: teeth 9 / 47 / 63, claws and horn 6 / 18 / 58 at chroma 14. A set with the right gloss but 14 / 36 / 62 and 9 / 28 / 42, the claws at chroma 23, looked flat,
  and the claws read as flesh.
- Ivory stays clear on most of the tooth, dentine only near the gum. A claw is dark horn at the root, striated in colour and normal, and turns ragged into deep wet blood at the point; the pale worn line is narrow.
- **Blood on a row of teeth:** two gradients along each tooth, one from the point (25 to 40 % of its length) and one from the gum (10 to 25 %), each with a reach of its own per tooth; the edge broken by streaks that run along the tooth; ivory always
  visible between the two and warmer towards the root; cracks at 30 %. The same combed blood on every tooth reads as a pattern, patches with a hard edge read as paint. The masks need the length of each tooth, one at a time (`along` in
  `UzPainter.exe masks`).

**Bone:** joint grime follows true recesses (the concave relief of the high plus deep AO), not AO alone: on fingers and other thin, close parts AO comes from the neighbours and paints a ring at every joint. For eye sockets measure the depth behind a
closed front envelope; it grades the dark into the cavity and keeps the rim light. More values: [REFERENCE](REFERENCE.md#aged-bone).

**Taut membrane and burnt crust:** the same recipe on a pale bruised membrane, with a deep net of vessels, raised veins, blood at the folds, a charcoal crust, and light that shines through the thin places.

**A wide thin sheet (wing, membrane) is painted rough: 0.8, not 0.55.** A wet roughness over the whole sheet lays a pale highlight on it: dried-blood skin turns pink and burnt borders concrete grey, while the BaseColor is right. Before darkening a
colour compare the unlit render with the reference; if that one matches, the fault is the roughness. Wet stays on the vessels (0.42) and where the flesh begins (0.5). Soot has to fade 2 to 8 cm out of every cut to be seen with the whole creature in
view; a rim alone is not. Card: [painting-wide-thin-sheet-is-rough](../../../Docs/Lessons/painting-wide-thin-sheet-is-rough.md).

**A glow is carried from its source:** card [painting-glow-is-cast-from-its-source](../../../Docs/Lessons/painting-glow-is-cast-from-its-source.md).

## 7b. A coat of short hair

A horse, ox, goat, dog or lion is not flesh and not leather. What the eye has to see: from ten metres one calm colour with the muscles in soft light; from one metre fine hairs that follow the body; nowhere a stain, a cloud or an edge that no
photograph has. Numbers are from five accepted coats of one horse 1.7 m at the withers, 4096 map. The method holds for any such coat, the values are measured on the animal in hand. Hair with geometry is the skill `hair-and-fur`.

**In this order**

1. **Photographs first.** At least four of that coat, in shade or under a cloudy sky. Read Lab at named places: trunk, shoulder, back, croup, flank, neck, forearm, cannon. Sources differ, take the middle. Bay: hue 50 to 65 degrees, chroma 18 to
   43; palomino: 63 to 80 and 23 to 44. They give colour values only and are never projected, and a repaint never starts from the hues of the refused piece (two trials kept its fault that way).
2. **One colour field.** The colour of every texel is counted from its distance in 3D to named landmarks (eye, nostril, elbow, groin, knee, hock, fetlock), as weights that add up to one. No layer ends at a border. A brown leg goes to black over
   about 50 cm, not 14; the edge of a white sock or blaze is broken hair by hair. Card: [painting-coat-counted-from-landmarks](../../../Docs/Lessons/painting-coat-counted-from-landmarks.md).
3. **Calm in the large, variety in the single hair.** Measure the spread of lightness on the trunk, in percent, after a blur of 15 cm, 4 cm and 1.2 cm, and from hair to hair:

   | Coat | 15 cm | 4 cm | 1.2 cm | hair to hair |
   |---|---|---|---|---|
   | white, accepted | 5 | 2 | 2 | 2 |
   | dapple grey, accepted | 5 | 3 | 5 | 6 |
   | brown, projected from painted views, made again | 20 | 11 | 5 | 4 |

   Projected views bring their light and shade along as clouds ([card](../../../Docs/Lessons/painting-projected-views-bring-clouds-measure-the-calm.md)). But calm is not empty: Lab values laid at 35 places came out even, without muscles.
4. **Single hairs** are 1 to 2 texels wide and 6 to 8 L from dark to light, along the lie of the coat. Strokes 5 to 20 mm wide in the colour read as camouflage or as a shaggy dog.
5. **Relief as height under the hair,** over all materials: muscle, tendon, vein. A vein has to stand 2 to 2.8 mm to be seen through the coat. The relief of bare skin (pores, creases) stays out where hair grows
   ([card](../../../Docs/Lessons/painting-smooth-animal-relief-of-skin-left-out.md), its cure is still pending).
6. **Roughness carries the shine, on the crowns of the muscles only;** in the rest it moves by .05 at most. Measured (5th, 50th, 95th of 100): bay .41/.56/.71, white .43/.66/.75. Shine over everything looks like milk or oil; fine gloss reads as
   white specks ([card](../../../Docs/Lessons/painting-white-specks-are-fine-gloss.md)). Dust lies as soft clouds in the hollows, weak; a constant layer of it is grey.
7. **The way to the bare skin** (muzzle, eyelid, inside of the ear): every layer runs over the edge or fades over about 10 cm, or the muzzle looks like a cap put on. Compare the medians of every channel on both sides of the edge.
8. **Few marks,** only where the photographs have them. Dapples have no edge: about 1 cm of blur, broken by single hairs. Brown chestnuts on a white leg read as dirt.

**White.** Pale hair over dark skin: paint the skin (Lab L about 33) and lay the hair over it as cover (L 80, b 4). The skin shows at muzzle, eye, inside of the ear, groin, knees and hocks; without those places the animal is plaster. L 83 burns
out under a studio lamp, b 6 is beige.

**Black.** BaseColor about 21/20/20 of 255 on the body, 14/9/7 on the legs with lighter single hairs. Of a black coat one sees only the reflection. Matt, it returns a grey veil as strong as its own colour; roughness alone made it grey clay. What
was accepted: roughness .43/.65/.76 together with a coloured share (metal) of .65. At .34/.47/.64 it looked wet. In a renderer that reads other channels the same maps look oiled
([card](../../../Docs/Lessons/hair-in-a-renderer-without-hair-light-looks-wet.md)).

**Several coats of one animal.** Same mesh, UV, relief and laid hairs; only colour, roughness and the dye of the long hair change, and each coat is recoloured in its layers, never a tint over the finished map
([card](../../../Docs/Lessons/painting-variant-is-a-recoloured-stack.md)). **Paint the white one first:** it hides nothing, every fault of relief and hair is seen on it.

**How it is checked**

- Trials at 2048 (one or two minutes each) beside an accepted coat: the same cameras (side, quarter, foreleg, hoof, behind), two lights. Then 4096.
- **Compare the rendered picture with the photograph, not the map:** the light of our viewer takes about a third of the chroma. A colour that is right in the map is too weak in the picture.
- `Pipeline/creature/paint_bar.py` calls a good short coat flat: the accepted ones have 6.6 to 7.0 in the middle band of colour (floor 10) and 10.7 to 12.1 of roughness (floor 15). A coat is not repainted for that number; lay it beside
  the accepted ones.
- Refused, to know them again: an even brown with an orange belly and a milky shine; a dark cap on the muzzle; an orange palomino with a cream fringe.
- Still weak on the accepted coats: the shine on the back is a little broad, and between 3 and 15 mm there is little to see.

## 8. Cloth, leather, metal, wood, books

Values and layer tables: [REFERENCE.md](REFERENCE.md).

**Steel plates:** the room has one lamp, and an upright plate made smoother turns black. Open plate at roughness .48 to .64, only rims and ridges down to .27, metal 1, bare tone ([card](../../../Docs/Lessons/painting-steel-is-tuned-to-the-lamp-of-the-room.md)). One material for the whole suit.

- **Cloth.** Colour and roughness apart from relief: a textile layer of its own for the Height. A directional weave follows the grain of the UV panels, checked with stripes; triplanar is for felt and other grain without a direction. The cloth mask
  minus the stitching mask, so that fibres do not invade the seams. A tint uses the mask of the cloth only.
- **Felt and nap:** short, dense, separate fibres at true scale, in two or three populations (light, dark, pale), short curves on the tangent plane, plus fine nap and dark gaps. Long lines of noise turn into marble veins. Try it on a flat swatch at
  true size beside a crop of the reference.
- **Fibrous cloth under a studio light gets a grey veil** from the default specular (F0 about 4 %), +20 to +30 in green and blue: washed out and plastic with the right colour. Proof: one render with the specular at 0. Cure: specular weight 0.5 for
  felt, 1.0 for leather and metal. A sheen over everything washes it out again; the velvety look comes from the light fibres. Card: [painting-felt-specular-veil](../../../Docs/Lessons/painting-felt-specular-veil.md).
- **Do not erase relief while softening colour contrast.** Check in a close-up under oblique light and once without the BaseColor, same camera and light: painted colour must not be the only thing that says "cloth".
- **Hems, trims and stitching on torn clothing:** a smoothed guide per panel, at true scale; the tear cuts the finish but does not define every curve of the stitching. Leave out holes and inner cuts before measuring the band: the distance to the
  nearest edge draws false loops round them. Band, embroidery and stitch line share the same guide, without a jump between the guides of overlapping panels. Look at the flat mask from front, back and close before the full material.
  `Pipeline/painting/regularize_garment_hem.py` and `regularize_garment_trim.py`; card [painting-hems-guided-per-panel](../../../Docs/Lessons/painting-hems-guided-per-panel.md).
- **Leather:** a pebble of about 1 mm; without grain and at roughness 0.62 it looks like plastic. Its age is a fine net of cracks and light scratches, mostly in colour and roughness, with almost no Height. Light wear over 35 % of the surface turned
  into camouflage at game distance: 10 % at most, clustered where hands go. Stitching: a dark line everywhere, light only where it is worn. Large blotches are usually the *sum* of several low-frequency masks; take them out instead of tuning them. Card:
  [painting-leather-stains-and-crackle](../../../Docs/Lessons/painting-leather-stains-and-crackle.md).
- **Dark leather under the common light** is greyed by the highlight of the studio dome: judge hue, order of values and the difference to the metal, do not chase the RGB of the photo. On thick flaps raising the roughness from 0.68 to 0.85 cured it without
  touching the colour. A layer that lies recessed under another can be black with the right colour: that one is geometry (card [geometry-layer-under-overhang-shadow](../../../Docs/Lessons/geometry-layer-under-overhang-shadow.md)).
- **Metal:** dark iron base, wear and oxide, lighter exposed corners, soot in the recesses. Rust grunge at a high tiling repeats visible dimples, and hard edge masks give the wear of a peeling wall: the period of a texture is not the width of a pit. Use the
  pattern's own scale and disorder with independent tonal masks, and look at the BaseColor at 1K.
- **Wood:** grain as lines of noise stretched along the axis, cracks and knots on the plane of the cylinder, silver where it is worn. On twisted roots the fibres follow each strand, along the direction read from the baked normal.
- **Bound book:** labels from measured geometry (bottom of the groove, foot of the rim, angle by angle), not from ellipses and rectangles, which leak on rims and ribs. Lines and grooves dark from the negative divergence of the normal, a halo of dirt round
  the fittings, broken wear on the corners, marbled oxidation with pits only inside it; hard black dots do not work.
- **Swatch colours:** a flat BaseColor swatch made for the material and projected in 3D per texel was a bigger jump in quality than any procedural colour; relief and roughness stay procedural. Set its gain per channel to the measured median of the
  reference. Card: [painting-swatch-colour-not-procedural](../../../Docs/Lessons/painting-swatch-colour-not-procedural.md).

**Making a swatch:** a GPT picture, flat, top-down, neutral even light, with a declared size in centimetres, seamless (template in [REFERENCE](REFERENCE.md#prompt-of-a-swatch)). Describe the construction seen in the reference. It gives colour; it is not
measured PBR.

**Resolution before paint.** A whole skeleton on one 4K sheet at 19 pixels a centimetre had a blurry skull that no layer could cure. The house budget is one texture set per piece, so the area goes, in the UV and before painting, to what is looked at: face
and hands larger, hidden faces smaller.

## 9. Look, measure, compare

1. **See it as it grows.** `python Pipeline/creature/paint_look.py WORK [VIEW ...]` renders the paint; `UzPainter.exe look MESH_OR_PROJECT --maps DIR --out DIR` does it for any mesh; UzCatalog shows it while it is made. First a preview of about 1K and a
   close-up of the changed place, the large render only then.
2. **Judge under one light.** All pieces and stages use the same preset, `ref_match` of [Render-Comparison-Standard.json](../../../Pipeline/render/Render-Comparison-Standard.json), as [Render-Comparison.md](../../../Pipeline/render/Render-Comparison.md) says. Do
   not give each piece its own exposure. A warm presentation light hides faults: cloth drifting from wine to rust, earth spread too widely, fibres too large, pale lines on the folds.
3. **Two pictures always:** the unlit BaseColor and the lit PBR of the *exported* maps, on the low, from the angles of the reference, at game framing and in the close-ups that matter (face, buckle, collar, cuffs, hands). List what is worse than the reference in
   depth, detail, contrast, distribution and character. A match of colour statistics is not enough, and "the owner has not seen it yet" does not excuse a fault you can see.
4. **Measure before the review:**

   ```sh
   UzPainter.exe review CREATURE.uzp --out DIR --maps MAPS --names names.json [--accepted ranges.json] [--layers off]
   ```

   Per region: colour, value, roughness p10/50/90 (the gloss is 1 less that), `wet` (share at or under roughness 0.25), and `detail` in four bands of colour, roughness and normal. It also lists the layers that others hide, and with `--accepted` every number
   outside the range of an accepted paint. Compare two creatures by the `cm` bands, claws and eyelids by `whole`. `--layers off` is quick, for tuning.
5. **Compare numbers of the same kind.** Ratios of medians between a photo and a render are a diagnosis, not a target; the response of leather to a light does not hold for brass. Say the colour space and the sampled regions.
6. **One round at a time.** Light and camera stay fixed between versions and only what was asked for changes. When a round changes only relief, BaseColor, metal and roughness of the export must come out the same, and the other way round.
7. **Go back to the reference every round,** not only to the last remark: a garment once went from pinkish to brown to smooth, one correction after another, until it was laid beside its reference.

If depth or richness is visibly below the reference the paint is not done. A remark such as "no cavities, no detail" opens the paint again, in a new version; it never opens an accepted geometry or UV. Card:
[painting-visual-not-technical-quality](../../../Docs/Lessons/painting-visual-not-technical-quality.md).

**Art direction.** Keep dark weights where the concept has them: fibres, ochre dirt and rubbing must not whiten a dark cloth. Dark accents on edges, stitches and junctions; local contrast (lighter metal corners, darker cavities, readable stitching), not global.
Take the line of the stitching out of the dark accents and of the dirt, so that it stays readable.

## 10. Export and record

- **Export** writes `<Set>_BaseColor`, `Normal` (OpenGL, the painted height included), `ORM`, `AO` and `Emissive`, 8 bit, padded. Do not add the same Height again as a bump in the shader. For an engine that wants the DirectX convention:
  `UzPainter.exe maps PROJECT.uzp --out DIR --normal directx`.
- **Everything of one delivery comes from the same round:** project, maps, `.blend`, GLB or FBX and pictures. If one is older, say it and cure it before calling them the same.
- **Record:** `python Pipeline/creature/paint_record.py WORK` writes the stack with its inputs and measures. A list of layer names is not enough to paint it again: parameters, masks, opacities, projections and sources belong to it.
- **The library:** an accepted paint leaves its new or better materials in `SmartMaterials/<Theme>/<Name>/material.json`, and the next paint starts there.
- **A changed mesh or UV** means a new project on the new mesh, new bakes and new masks. Then compare old and new maps where the geometry did not change: they must be almost equal. An automatic curvature range is computed per texture set, so new islands can
  shift the curvature, and every mask made from it, on the whole sheet; keep the old range.
- A lesson that serves other models becomes a card in `Docs/Lessons/`.

## 11. Showcase stills

Scripts in `showcase/`. The first two are plain Python and draw with UzToolbox on the processor; the other two trace paths of light in headless Blender (`blender -b --factory-startup --python <script> -- ...`), on the graphics card:

1. `python pose_export.py ANIM OUT clip:frame ...`: the vertices of the skinned low at the chosen frames of its clips (a `.uzsource` or a `.blend`; the first frame is 0), with a thumbnail of each. A technical rest pose is a bad picture.
2. `python angle_sheet.py --low LOW --pose POSE.npy --out DIR`: twelve angles. **Choose the camera from the sheet, never by guess.**
3. `render_art.py -- --low LOW.blend --maps DIR --out DIR --pose POSE.npy`: four stills (low angle, head close-up, silhouette, game view) with haze (off in the game view), a cool rim, a warm key and, with `--glow`, the light of a glowing core. AgX Punchy, dither
   1.5: 8-bit haze shows bands without it. The low must have the vertex order of the posed mesh; the script checks it and refuses otherwise.
4. `render_showcase.py -- --low LOW.blend --maps DIR --out DIR`: two plain views in game light.

**A close-up asks for more pixels than the game map has.** At 9 pixels a centimetre a shot with an 85 mm lens asks for about 19.5. For the stills only, pass `--detail DETAIL.json`: the relief of each region's swatch is projected at its true size (60 to 100 pixels a
centimetre), with fine pores on the flesh. The game maps stay as they are. Sets with scenery and light are put together in UzCatalog: skill [creature-screenshots](../creature-screenshots/SKILL.md).
