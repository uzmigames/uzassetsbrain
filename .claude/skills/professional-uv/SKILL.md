---
name: professional-uv
description: Process for making and validating a professional UV of a low poly before bake and painting - split by object, islands that follow the construction, sewing-pattern panels for garments, construction panels for rigid pieces, strips and tubes for belts and bracers, one texture set, measured stretch, overlap and padding, checker and layout looked at. Use when making, reviewing or fixing a UV, deciding seams, packing islands, choosing a map size, judging a low before its UV, or validating a piece for bake and paint. A pass in numbers is not yet a pass for the eye.
---

# Professional UV

**No validated UV, no painting.** If the UV fails, the UV is what gets fixed, never with a mask, a projection, paint or a larger map. Every change of the UV means new bakes and new masks. Formulas, scripts and the pitfalls of Blender are in
[REFERENCE.md](REFERENCE.md); the house rules are `AGENTS.override.md` section 3.

**Time.** Low and UV: 0.5 h expected, 1.5 h at most, two attempts. Two failures of the same kind change the technique.

## 1. The rules

1. **UV is split by object, never by face.** Each physical piece (hair, face, eyes, gloves, pauldrons, chest, trousers, boots, belt, claws) is its own object with its own islands. All pieces are packed on the one sheet of the texture set. This is
   what makes a sheet readable for the painter and professional to look at.
2. **No automatic chart soup.** Smart UV, xatlas charts or cuts at the sharp edges of a decimated low give hundreds of small islands (439 to 1,687 on the pieces of one outfit, 997 on a tunic) while every number passes. That fails, on any
   piece.
3. **Islands follow the construction** and the per-face region ID: sewing seams on cloth, plates and rims on armour, one shell per finger and hand, strips on belts. Oriented with their own up pointing up, packed **without rotation**, 40 px between
   islands at 4096.
4. **One opaque 4K set per piece, UV in 0-1, no UDIM.** A second set only for another shader (hair with alpha, eyes, the bare skin of a near-human) or a hero face declared in the brief. No extra set to reach a density number.
5. **Gates and diagnostics are two things.** Gates: exact overlap, flips, zero area, bounds, measured padding, stretch. Diagnostics: density, occupancy, number of islands. For props and scenery the density is a rule of its own: at least 10 pixels a
   centimetre (`AGENTS.override.md` section 3).
6. **Every check includes the picture of the layout and a checker on the low.** The numbers never replace that look.
7. **Reuse the proven chain.** A new method only after two failures of the same kind of the proven one.

**The quality floor**, by the eye, against a professional game character:

- a hand is one coherent shell with its fingers and a deliberate opening at the thumb; plates are broad shells; trims and straps are continuous strips; garments are sewing panels; hair is treated as what it is (cards, or locks cut lengthwise);
- evidence: seams named by their construction, the panels before packing, the packed layout, the checker in 3D;
- a low distortion does not excuse fragmented charts: 475 charts at p90 1.216 are worse than 40 at 1.28;
- there is no universal number of islands. A cuff is not a glove, and a whole character is not a single attachment;
- finished games mirror and stack islands on purpose. This pipeline does not by default: left and right have their own space, because they are painted differently.

## 2. Before the UV: is the low worth unwrapping?

A UV gate does not validate shape. Look at the high, the fitted high and the low side by side in clay, same orthographic camera, front, back and sides, beside the reference.

- **List the layers of the high and find each one on the low:** folded collar or lapel, inner layer or underskirt, overlapping ruffles, sashes and ties, raised trims, frayed edges. Every opening of the low exists on the high. A single-shell low once
  passed every UV number after losing the lapel, the tie, the inner layer and a ruffle and gaining a side opening; two rounds of paint were lost on it. Card: [geometry-layers-before-uv](../../../Docs/Lessons/geometry-layers-before-uv.md).
- **Distorted armholes, pinched folds, melted layers, missing thickness and wrong proportions** fail here, even with a valid topology. Correct the geometry where it was made, not with the UV or the normal map.
- **A close look before the UV,** in clay with the edges drawn: an edge along every line where two materials meet, or the border is saw-toothed in every map (card [low-edges-where-materials-meet](../../../Docs/Lessons/low-edges-where-materials-meet.md)); joints and nails of the hands, open and
  closed (card [low-hands-need-joints-and-nails](../../../Docs/Lessons/low-hands-need-joints-and-nails.md)); lids clear of the ball; whether the head will speak. After that the points are frozen.
- **How few triangles can this part be reduced to?** Ask it first at every rough place: a part that stops early hides strands with tiny tunnels. Card [low-tiny-tunnels-stop-the-reduction](../../../Docs/Lessons/low-tiny-tunnels-stop-the-reduction.md).
- **Counts:** fingers, toes, horns, straps, the same on the low as on the high (`python Pipeline/production/run.py count`).
- **Real defects only.** Do not remesh a healthy low as a routine.
- **Test for self-intersections explicitly.** Closed, manifold and without zero areas does not mean free of crossings. After any reconnection check the whole changed surface: protected points do not keep the faces between them valid. Card:
  [geometry-intersections-explicit-coverage](../../../Docs/Lessons/geometry-intersections-explicit-coverage.md).
- **Compare a reduction in both directions** (low to high and high to low), by p99 and maximum and by what got worse, not by one section or a p95: one collapse that looked fine from the low had erased a backing support. Card:
  [low-bilateral-distance-regressions](../../../Docs/Lessons/low-bilateral-distance-regressions.md).

**How the low is made**

| Piece | Low |
|---|---|
| Closed creature | `Pipeline/creature/simplify.py`, which keeps the border of every physical part; then `slivers.py` and `check_low.py` |
| Garment | a smooth low, never a plain decimation of the high (section 5) |
| Belt, buckle, keeper, strap, armour | built by parameters (`Pipeline/archive/blender/retopology/belt_low_parametric.py`, `buckle_frame.py`, `strap_band_builder.py`, `strap_tongue.py`, `pauldron_shell.py`), never voxel and decimation of a fused front: a belt decimated as one solid came out with shards and closed holes, twice |
| Organic, noisy high | `geometry.remesh`, `geometry.simplify` and `geometry.lay_on` of UzToolbox: voxel remesh, collapse, laying the vertices back on the high. Direct decimation inherits the creases of the high and every UV folds on them |
| Rigid piece with fused submillimetre passages | voxel about 1.5 mm, split non-manifold edges and fans, triangulate, collapse, project back on the high by at most 3 mm; the distance to the high is measured (0.18 mm median, 0.69 p99 and 2.0 at most on a good one) |

## 3. Closed creature

The low and the UV run from [Pipeline/creature/](../../../Pipeline/creature/README.md), the same scripts for every creature:

1. `simplify.py` makes the low;
2. `uz_uv.py LOW.npz OUT_DIR PACKED.npz UV.json` gives **one chart per physical part** with `UzPainter.exe uv unwrap`; `UV.json` holds the densities and directions of this creature: `density` (claws and face more, undersides less), `up`, `seen_from` (the
   seams go to the other side), `cuts`, `open_borders`;
3. `finalize.py` writes `low.blend` and `low.uzsource`, the report, the pictures of layout and checker, and runs the validator.

A good result: 47 islands, stretch p90 1.28, 41 px between islands, 64 % of the sheet. `UzPainter.exe uv check LOW --parts parts.json` measures any mesh. Do not copy the scripts into the creature's folder.

## 4. The proven chain (rigid pieces, and the end of every other route)

```sh
blender -b PIECE.blend --python Pipeline/uv/uv_construction_panels.py -- --object LOW --output A.blend --report panels.json
blender -b A.blend --python Pipeline/uv/uv_fold_repair_pack.py -- --object LOW --output B.blend --mode repair
blender -b B.blend --python Pipeline/uv/normalize_uv_islands.py -- LOW 4096 TARGET_PX_CM C.blend [FLOOR_PX_CM]
blender -b C.blend --python Pipeline/uv/uv_fold_repair_pack.py -- --object LOW --output D.blend --mode pack --resolution 4096 --margin-px 21 --no-rotate
blender -b D.blend --python Pipeline/uv/validate_uv_mesh.py -- LOW 4096
```

1. **Panels:** faces by dominant axis; a small panel joins the neighbour with the longest common border, so rims, rivets and straps stay in the surface they belong to; cuts to a disk; ANGLE_BASED, then SLIM without flips. For a book, a chest, an armour
   plate. The panel stays on the faces as `UV_panel`.
2. **Repair:** triangles that still cover each other become pieces projected flat along their axis.
3. **Normalise:** every island, single triangles included, to one density by its area in the world. `average_islands_scale` is not enough: it skips single triangles. With a floor, an island whose most compressed triangle would fall under it is enlarged.
4. **Pack** without rotation. The margin counts per side: 21 px give 40 between islands.
5. **Validate** with the independent audit.

A bound book went through it with 51 islands, p90 1.068 and no overlap. `Pipeline/archive/blender/uv/uv_by_construction.py` ran the right method per material of one low (`pattern` for cloth, `panels` for rigid, `strips` for sculpted hair) and joins them on one sheet;
`uv_weld_micro.py` (same folder) put islands of one to three triangles back into a neighbour when the result does not fold.

**When the panels have to be chosen by hand** (a hat, a mixed piece):

- Classify the faces by material (that of the nearest face of the high) and by zone of the piece (on a hat: crown, band, upper and lower brim, front and back). A curved border between materials comes from a contour fitted to the high.
- Merge splashes of fewer than 16 faces into the neighbour that surrounds them. Seam = border between panels, plus open edges.
- **Cut handles as little as possible:** a spanning forest on the dual graph that keeps long, flat edges whole (weight = length x (0.2 + 0.8 x max(0, n1·n2))); each edge that closes a loop is a candidate; dangling cuts are pruned.
- `uv.unwrap(method='ANGLE_BASED')`, then `uv.unwrap(method='MINIMUM_STRETCH', no_flip=True, iterations=100)`. SLIM without that start gave p90 7.0 where both together gave 1.27.

## 5. Garments: the sewing pattern

For every garment and cloth piece (trousers, tunic, robe, sleeves, cape, hood, hat, boots, gloves). Reference: [Reallusion, clothing UV guidelines](https://wiki.reallusion.com/Content_Dev:CC_Clothing_UV_Guidelines), and the practice of Marvelous Designer.

1. **A smooth low.** Folds and wrinkles go to the normal map from the untouched high. Layers that stay apart (lapel, lining, ruffle) get their own shells.

   ```sh
   UzAsset3D.exe op geometry.remesh --source input=HIGH.glb --output-dir remesh --voxel-size-m 0.008
   UzAsset3D.exe op geometry.simplify --source input=remesh/remeshed.glb --output-dir low --ratio R
   ```

   Voxel of about 8 mm on a garment of human size.
2. **Write the pattern**, `PATTERN.json`: the front of the garment, `min_faces`, and one axis per part (each leg, the torso, each sleeve) in world metres, with `"split": "frontback"` where it has front and back panels, or `"none"`:

   ```json
   {"front": [0, -1, 0], "min_faces": 40, "parts": [
     {"name": "leg_l", "segment": [[0.09, -0.05, 1.07], [0.13, -0.01, 0.20]], "split": "frontback"},
     {"name": "leg_r", "segment": [[-0.09, -0.05, 1.07], [-0.13, -0.01, 0.20]], "split": "frontback"}]}
   ```

   Curved parts take more points; a wide part a `radius`; more keys in the first lines of the script.
3. **Unwrap by panels:**

   ```sh
   blender -b LOW.blend --python Pipeline/uv/uv_garment_pattern.py -- --object LOW --config PATTERN.json --output OUT.blend --resolution 4096 --margin-px 40 --report pattern-report.json
   ```

   Faces go to the nearest axis, the borders of the panels are the seams, a panel over the stretch limit or folded on itself is split once, every island is turned upright, brought to one density and packed without rotation. The geometry is not touched.
4. **Validate, then look:** few large upright panels on the sewing lines, flow parallel to hems, cuffs and collar, left and right not stacked, nothing on the border of the sheet, no fragments. A pair of trousers of 4,500 triangles: 17 islands (4 main panels
   and 13 small fold repairs), p90 1.146.
5. **Bake** layered cloth with a cage of 6 mm and a ray of 14 mm from the original high; 3 and 6 mm miss it.

- **Seams of a sewn garment:** centre back, both sides, a ring at the waist hidden under the belt.
- **The grain follows the construction,** checked with U and V stripes on the surface; it follows drape and folds, not Z everywhere. A rotation of 90 degrees swaps warp and weft.
- **A hidden layer is never removed by the share of rays that escape:** slits open.
- **Radial grid** (`Pipeline/archive/blender/retopology/retopo_radial_grid.py`) gives quads with loops for a garment that bends, but samples one outer shell per ring: overlapping layers need their own shells, and the nearly flat strip over the shoulder has to be bridged by hand
  onto the high.

Card: [uv-garment-sewing-pattern-not-chart-soup](../../../Docs/Lessons/uv-garment-sewing-pattern-not-chart-soup.md).

## 6. Belts, sashes, tubes, heads, skeletons

- **Belt or strap with holes:** strips by construction, not by unwrap. Each strip (outer, inner, top, bottom) gets arc length by height, straight from the parameters; SLIM folds a long thin strip at its holes (p90 of about 8, flips). Separate the segments between
  two cuts by an offset in V, or continuity joins the islands. Holes, tip, keeper and buckle go through the unwrap; a chamfered loop needs a cut at every corner. No cross-section inside the cell of a hole, or the ellipse folds outward: that is geometry, not UV. Good:
  52 islands, p99 1.08.
- **A profile that changes along its length** shears in a layout by formula: use ANGLE_BASED and SLIM there. Card [uv-variable-profile-slim](../../../Docs/Lessons/uv-variable-profile-slim.md). Panels that hang side by side share the heights of their rows. Card
  [low-shared-lines-per-panel](../../../Docs/Lessons/low-shared-lines-per-panel.md).
- **Wrapped sash with knot and tails:** `Pipeline/archive/blender/uv/uv_ring_garment_seams.py`: the ring outer and inner by the smoothed radial normal, cut at 0, 90, 180 and -90 degrees; the knot in two charts; the two sides of the tails told apart by thickness. A voxel low fuses the
  folded layers of thin tails and no cut brings them under p90 1.8: rebuild the tails as clean cloth first.
- **Tube (bracer, greave, cuff):** `Pipeline/archive/blender/uv/uv_tube_seams.py`: outer and inner shell, cuts along the axis on the side that faces the body; straps that close a loop get their own disk cuts. Good: 17 to 49 islands, p90 1.16 to 1.21; xatlas gave 105 to 112.
- **Fused stylised head:** `Pipeline/archive/blender/uv/uv_crease_regions.py` found face, ears, neck and each lock by the creases, `uv_region_unwrap.py` gave one upright island per region; seams that are given go through `uv.charts_locked` of UzToolbox.
- **Whole skeleton in one fused surface** (200 bones and more): the one case where about 1,200 islands are inherent. Voxel low (1.2 mm at 1.80 m), then `uv_xatlas_apply.py export`, `uv_xatlas_charts.py`, `uv_xatlas_apply.py apply`, and the chain from the repair on.
  Panels by axis gave 2,150, geodesic charts 1,455, Smart UV 3,766. Occupancy ends near a third because of the margins; write it down and do not shrink the gap. Pitfalls of xatlas: [REFERENCE](REFERENCE.md#xatlas).
- **Handles** on a skeleton or a cage: card [uv-handles-one-island-per-component](../../../Docs/Lessons/uv-handles-one-island-per-component.md).

## 7. What must pass

`Pipeline/uv/validate_uv_mesh.py -- LOW TEXTURE_PX`, on the evaluated mesh:

| Measure | Pass |
|---|---|
| Exact overlap, by clipping, neighbouring faces **included** | 0 |
| Flipped UV | 0 |
| UV of zero area | 0 |
| Bounds | inside 0-1 |
| Stretch (area-weighted anisotropy) | p50 about 1, p90 at most about 1.3; over 2 only in folds and narrow strips, with their share of the surface written down |
| Gap between islands and distance to the border, measured | 40 px and 20 px at 4096; never under 16 and 8 at the final size |
| Density p10, p50, p90 | a wide spread means uneven islands; read it, do not chase it |
| Islands, and triangles per island | islands of 1 to 3 triangles are seams in the bake and fragments in the paint: count them even when all else passes |

- **Judge margins by the measured gap,** not by the parameter of the packer. Card [uv-measured-margins-resolution](../../../Docs/Lessons/uv-measured-margins-resolution.md). `uv_tight_islands.py` names the pairs that are too close.
- **An isolated triangle is a last resort** for a fold; first cut the faces and their neighbours out as a small relief island.
- **Normalising does not cure** fragmentation, distortion, bad cuts or a wrong grain.
- **Several objects on one sheet:** validate each before joining, then the whole sheet.

**Then the eye:** the layout, coloured by panel, and a `COLOR_GRID` checker (its letters show rotation and mirroring) from front, back, side, **below** and into the hidden places. Squares of one size, unbroken over the main panels.

**Map size.** The set is authored at 4K and delivered at the size of its class. The side needed for a density is `density_px_per_cm x 100 x sqrt(surface_m2 / occupancy)`. Measure the width in texels of the finest thing that must read (stitch, weave, scratch) at the size that
is delivered; enlarging the map does not cure stretch, and detail under a texel only shimmers. When the density is too low, give the area to what is looked at (face, hands) and take it from hidden faces.

**A finer paint surface** (a mid or the high that is painted and then transferred) needs its own UV, validated the same way. A high that only gives its shape to the bake needs none.

## 8. Afterwards

- **Freeze shape and UV for the bake.** Deforming the low changes stretch and density even when no UV coordinate moves: check again.
- **After the bake, the low with its normal is compared with the high** (skill [pbr-painting](../pbr-painting/SKILL.md), section 5). Without that the paint does not start.
- **Compare two UVs corner by corner**, allowing a rotation of the corners inside a triangle; sorting U and V apart from each other proves nothing.
- **Masks that protect used surface** use the test of triangle against the square of the pixel; testing only pixel centres misses thin islands.
- **Record** the measures, the pictures seen, the decision and what is still open. The owner's approval is written only when the owner gave it.
