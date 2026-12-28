# Reference: values, bake helpers, recipes per material

The method is in [SKILL.md](SKILL.md). Here are measured values and worked recipes. They fit the piece they were measured on; carry the *construction* to the next piece and measure its values again. Colours are sRGB from 0 to 1, distances are metres unless
another unit is named, `B` is `blender -b --factory-startup --python-exit-code 2 --python`.

## Normal and AO of one pair

`Pipeline/painting/bake_normal_pair.py` bakes the tangent normal (OpenGL, 16 bit) of one high onto one low, geometry only: the material of the high is neutral during the bake, so no painted relief gets in.

```sh
blender -b PIECE.blend --python Pipeline/painting/bake_normal_pair.py -- --high HIGH --low LOW --output normal.png \
    --resolution 4096 --ray-distance 0.004 --cage-extrusion 0.002 --margin 16 --repair-min-z 0.15 --report report.json
```

The AO of the pair comes from `Pipeline/creature/bake_stage.py`. The old `Pipeline/archive/blender/painting/bake_ao_pair.py` took the same pair, distances and margin (plus `--ao-distance`, `--samples`, `--gpu`), so that the AO misses where the normal misses. Needs a frozen low with a validated UV, without modifiers or shape keys.

| Value | Used on |
|---|---|
| ray 0.004, cage 0.002, margin 16 px at 4096 | a small rigid or felt piece whose low follows the high closely |
| cage 0.006, ray 0.014, AO at 2K with 96 samples | a garment of several layers |
| `rays_m: [0.008, 0.03]` in `BAKE.json` | a whole creature (`Pipeline/creature/bake_stage.py`) |

**What it writes, and how to read it**

- `*_raw.png` is the bake before anything is done to it. `*_coverage.png`: red = the ray hit, green = centre of the pixel on the surface, blue = used surface. `*_stages.png`: red = left flat, green = filled at the edge, blue = repaired.
  `*_invalid_mask.png`: red = used surface, blue = padding. The colours of the last one lie over each other: count with coverage, stages and `used_surface_summary`, not with it.
- It bakes with margin 0 on a transparent image, so it knows which texels the ray really hit. A used texel without a hit becomes a flat normal and is counted, instead of inheriting its neighbour through the margin of Blender; on one belt that margin had hidden misses on
  14 % of the surface. The margin comes afterwards, only in the padding.
- With margin 0 Blender bakes by pixel centres. The texels at the edge of an island that the triangle touches without covering their centre are filled from neighbouring hits and counted apart; never flatten that ring.
- `--repair-min-z 0.15` marks normals that look inward, from rays that started inside the high (a face hidden under a strap, the walls of a hole). By default only the padding is repaired; those on the surface stay and are counted.
  `--repair-scope all` is for diagnosis and proves nothing. Z under 0.15 only marks a texel: steep but valid normals are marked too.
- **Overlapping parts, one fused high:** `--parts PARTS.json` bakes each part of the low only from its own part of the high, so a ray cannot reach another layer. It does not prove that the high was split correctly.
- **Low with hard edges:** `cage_fill` per part (`{"extrusion": m, "ray_distance": m}`) fills only what the straight ray missed, and its texels are counted apart; they are marked as inverted far more often (10 % against 0.2 % on one belt).
- **Buried surface** goes into `--hidden-mask` with `--hidden-evidence` (faces, what covers them, how it was seen). The file proves nothing by itself: look at the geometry before accepting it.
- A finished bake is not yet a good one: the comparison of high and low is made by eye (SKILL, section 5).

**Masks high to low in Blender:** Cycles, 1 sample, `bake(type='EMIT', use_selected_to_active=True)`, the same distances, Non-Color image at the final size, one per material; the label's material emits white and the others black, or an Attribute node feeds weights per vertex.

- **Stitches:** baked from sparse curves with margin 0. With 16 px of margin each white hit grew and the stitches merged into a stripe. `Pipeline/archive/blender/painting/bake_garment_edge_masks.py`; values that worked on a garment: 10 mm from the edge, radius 0.65 mm, one stitch every 8 mm, 4 mm
  long, with jitter and gaps. Look at the stitches in a render, not only at the success of the bake.
- **Earth at a hem:** `Pipeline/painting/bake_garment_contact_mask.py`, by the distance to the chosen lower edges times noise on the 3D position, which avoids an even gradient by height.
- **Collections switched off** in the view layer hide the high from a selected-to-active AO bake: switch them on first (`garment_blender_io.py extract` does).

## Prompt of a swatch

```text
Use case: photorealistic-natural. Asset type: seamless PBR base color texture for <piece>, not a rendered object.
Square flat top-down orthographic view of a 15 cm patch of <material, colour, age>.
<physical details: fibres or grain, wear, cracks, % of the surface with wear>.
Even neutral diffuse illumination; no highlights, shadows, folds, seams or objects.
Fine detail distributed throughout, physically credible scale, no vignette or gradient.
It must read as <material>, not <common confusions>. Seamless horizontally and vertically. No text or watermark.
```

The size in the prompt is the `tile_cm` of the layer. Say what the material is made of: a prompt for felt excludes a weave, one for a knit asks for it.

## Cloth: the 3D mask method

The way to the best cloth so far: a knitted, torn garment with trims and a lining, computed texel by texel from the 3D position and normal of the low, so that its many islands show no seam.

1. **Read the enlarged reference** (4 times or more) and write down the construction: kind of weave and its true scale, bands, braid trims, lace, lining. Its colours guide the eye; they contain light and camera and are not a measured albedo.
2. **Extract** (Blender), then **fields** and **masks** (a Python with NumPy, SciPy and Pillow):

   ```sh
   blender -b PIECE.blend --python Pipeline/painting/garment_blender_io.py -- extract --low-object LOW --out WORK/fields \
       --normal-image HIGH_LOW_NORMAL --high-object HIGH
   python Pipeline/painting/garment_material_masks.py fields --work WORK/fields
   python Pipeline/painting/garment_material_masks.py masks --work WORK/fields --out ATTEMPT/work [--recipe RECIPE.json]
   ```

   `ATTEMPT/work` is the folder of the open paint attempt from which `uz_paint.py` reads the masks. The point attribute `LiningMask` (1 = lining) parts the outer cloth from the lining. `--recipe` overrides the values in `DEFAULTS` of the script, which are those of the garment below.
3. **Look at the masks** one by one, flat, front and back and close, before any colour.
4. **Paint** them as plain fills in `stack.json`, one mask picture per layer.

**Fields**

| Field | How it is computed | Used in |
|---|---|---|
| Raster | the low triangulated on the final UV: triangle, barycentrics, position, corner normal and island per texel | all |
| `ridge` | divergence of the high-to-low normal, Gaussian band of 0.8 to 6 px inside each island | the braid trims that the high really has |
| `rim_sd` | signed distance over the surface to the border of cloth and lining (Dijkstra on the vertices) | edge band, fraying, lining |
| `sd_hem` | the true hem: border vertices with the cloth above them and nothing below on at least 4 of 5 rays, grown 3 steps along the sides of the teeth, runs of 10 cm or more | lace band, eyelets, hem line |
| `conv` | how far the low stands out of itself after 8 steps of smoothing, along the normal | worn crests, dark valleys |
| AO | Cycles, high to low, 2K, 96 samples, cage 0.006, ray 0.014 | cavities |

**Masks:** honeycomb pores (4.6 mm apart, 13 projection directions with weight `|n·d|^28`, 3 mm of deformation, a random strength per pore), light threads, broad fading (noise at 5 per metre), stains with vertical drips and specks, an edge band of 2.6 cm with zigzag embroidery (period
2.1 cm), braid trims (ridge 0.11 to 0.24, at least 4.5 mm from the edge), a lace band of 6.2 cm with eyelets on a grid of 13.5 mm and a stitch line at 5.5 cm, fraying of 3.5 to 12 mm, hem earth by height, cavities, crests.

**The stack** (bottom to top). `op` is the opacity of the colour; Height is added. The outer cloth has no group mask; the lining lies over it with `M_lining` and replaces what is below.

| Layer | Mask | Colour | op | Rough | Height |
|---|---|---|---|---|---|
| Cloth: dyed thread, base | none | (0.37, 0.105, 0.1) | 1.0 | 0.86 | 0 |
| Weave: pores of the knit | M_pores | (0.05, 0.02, 0.018) | 0.9 | 0.95 | -0.035 |
| Weave: light threads | M_fiber | (0.5, 0.17, 0.15) | 0.5 | | |
| Dye: uneven fading | M_dyeinv | (0.26, 0.075, 0.072) | 1.0 | | |
| Stains, drips and specks | M_stains | (0.1, 0.035, 0.033) | 0.6 | | |
| Edge band: tone | M_band | (0.44, 0.27, 0.22) | 0.5 | | |
| Edge band: worn embroidery | M_embro | (0.58, 0.45, 0.37) | 0.55 | | 0.012 |
| Braid trims: pale line | M_piping | (0.62, 0.54, 0.39) | 0.85 | 0.7 | 0.04 |
| Hem: lace band | M_hemband | (0.27, 0.195, 0.155) | 0.8 | | |
| Hem: embroidered eyelets | M_lacerings | (0.42, 0.33, 0.26) | 0.55 | | 0.01 |
| Hem: holes of the lace | M_laceholes | (0.025, 0.016, 0.012) | 0.92 | | -0.05 |
| Hem: stitch line | M_hemline | (0.55, 0.47, 0.34) | 0.75 | | 0.03 |
| Frayed edges | M_fray | (0.33, 0.24, 0.18) | 0.8 | 0.95 | -0.01 |
| Hem: ingrained earth | M_hem | (0.13, 0.09, 0.07) | 0.55 | 0.96 | |
| Folds: grime | M_cav | (0.09, 0.03, 0.028) | 0.75 | | |
| Folds: worn thread on the crests | M_ridgewear | (0.52, 0.19, 0.17) | 0.35 | | |
| Lining: dark knit | none | (0.16, 0.1, 0.075) | 1.0 | 0.9 | 0 |
| Lining: pores | M_pores | (0.045, 0.028, 0.02) | 0.8 | | -0.02 |
| Lining: faded stitching | M_piping | (0.3, 0.25, 0.19) | 0.6 | | |
| Lining: worn edges | M_fray | (0.17, 0.12, 0.09) | 0.6 | 0.95 | |
| Lining: dirty hem | M_hem | (0.055, 0.04, 0.03) | 0.6 | | |
| Lining: shadow of the folds | M_cav | (0.022, 0.015, 0.012) | 0.65 | | |

**Trims on a torn edge.** The distance to a toothed edge copies every tooth into the lace. `regularize_garment_hem.py` and `regularize_garment_trim.py` replace it by a guide per connected panel: for the hem a smoothed envelope over the angle round the body, for ruffles a curve smoothed
over 25 mm, curves shorter than 250 mm left out. The new masks stay inside the area that was painted as trim before, so they do not reach the cloth under a flap. When two layers use a mask of the same name and only one is regularised, give the masks two names.

**Mistakes of this method**

- A gathered pleat is not a braid trim: the curvature lights up there too. Suppress it by a height band or a local mask.
- Raising the contrast of low-frequency noise turns airbrush stains into camouflage. Reduce size and contrast before raising opacity. A mask by height is not dirt by contact.
- Embroidery that is even and light looks new: vary strength and colour and break it, without losing all the points.
- Sharpness ends at the UV. At 10 pixels a centimetre there is one texel per millimetre, so a braid gets one or two. Fewer islands and more area for the outer cloth help; measure it.
- The metal of a preview comes from the composed Metallic map, not from the metal mask.

## Felt and wool

- Base (0.255, 0.066, 0.087), roughness 0.94, on a wool swatch at opacity 0.36; a Multiply tint (0.74, 0.66, 0.73) at 0.86 with the mask of the cloth only.
- **Relief in a layer of its own**, cloth mask minus stitching. A felt piece was rejected as "not cloth" while its colour was right: the Height was at 0.007 with opacity 0.70 and the Normal was not among the active channels, although the parameter of the pattern was on. Check the channel,
  not the parameter. A Height of 0.024 cured it; 0.08 was coarse.
- Specular weight 0.5; no sheen over the whole surface (0.025 was too much, 0.004 the most).
- Fibres as short 3D curves in two or three populations; median relief angle about 17 degrees.

## Leather with metal

- **Layers, bottom to top:** leather base, for example (50, 33, 22) of 255, with a grain of 1.5 to 3 mm cells or a pebble of 1 mm; crackle (`cracks_leather`, triplanar, with Levels from 0.55 to 0.8, opacity 0.5; without Levels it is mid grey and lightens everything, and the levels depend on
  the scale: on a smaller piece 0.42 to 0.6 was needed); patches of tone; worn edges; grime in the recesses; stitching with a dark line everywhere and light only where worn; dark holes.
- **Bronze or brass:** base about (150, 118, 72), edges (200, 168, 110), patina and grime from masks. An edge layer that *adds* light left the brass cream-coloured: use the normal blend.
- **Relief:** the median angle went from 20.7 degrees (tree bark) to 5 by lowering the Height of the grain to 0.025 and that of the damages to 0.3. Less relief also lightens the leather in the render, because it shades itself less.
- **Details from the baked normal** (`normal_detail_masks.py`): the positive band of the divergence of the normal (0.7 to 2.5 px) gives clean stitch beads, the negative band the furrows; the convex ridge minus the beads gives rolled edges; strap holes are small spots of low AO, painted dark.
- **Crackle and scratches** (`crackle` rule): borders of 3D cells at two sizes (2.6 and 1.3 mm), broken by noise; scratches as short segments on the tangent plane, because a segment in space only pierces the surface in one point. Almost all of it in colour and roughness.
- **Blotches are found in a band:** look at the clean leather in a Gaussian band of 8 to 40 px at 1K; the band of 3 to 15 px did not see them.
- Veins of ridged noise look like contour lines; they are not a crackle.

## Aged bone

- Warm ivory base about (212, 194, 164) of 255, (194, 180, 162) where the reference is greyer; roughness 0.7; broad variation, fine mottling, brown stains, small dark specks, fine scratches, dust.
- Relief small, -0.02 to -0.06; at -0.12 to -0.25 it turned into sponge and covered the teeth.
- Sharp cracks and concrete-like mottling read as stone or camouflage. Masks of gaps and cavities at 1.0 turned into brown smudges on a high-resolution skull: 0.55 at most.
- Dirt at the joints with `Occlusion Strong`: 0.35 on the skull, 0.65 on the trunk, 0.8 on the limbs; the skull stays cleaner.
- Leopard spots on a skull came from two layers of cavity dirt over the small cavities of the high; lowering a third layer changed nothing. Find the layer by isolating it.
- **Compare at the framing of the reference**, orthographic, and per region: median, green minus blue, deviation. A render 15 to 20 % too light with the right hue needs a darker base, not another colour.
- When a pass on the geometry moves teeth or gums, take the height of the gum from that pass; an old mask box painted bone as enamel.

`Pipeline/painting/bone_material_masks.py` computes cavities, halo, stains, specks, pores, sutures, gaps, teeth and deep cavities.

## Heavy cloth, linen, dark accents

- A coarse sash: burlap base (44, 30, 22) of 255 with the weave at true size (the pattern as supplied was six times too small), light threads over it with a linen pattern at Levels 0.6 to 0.8 and opacity 0.45, stains, fibres at 15 % at most.
- Aged linen of a seam (0.535, 0.455, 0.345), roughness 0.88. Subtract the mask of the seam from the dark accents (0.90), the soot (0.70) and the earth (0.65), so that it stays readable.
- Contact earth (0.25, 0.205, 0.166) at 0.58, dry earth (0.22, 0.174, 0.14) at 0.45; soot in recesses (0.082, 0.060, 0.044), roughness 0.94.
- Dark iron (0.21, 0.23, 0.24), roughness 0.43, metal 0.95; exposed corners (0.89, 0.902, 0.915), roughness 0.29, opacity 0.91.
- Layers of light rubbing over cloth make it whitish and take its weight away.

## Paint surface: the low, or something finer

The high is the source of shape and detail; the low is the contract of the game (silhouette, openings, UV, triangles and tangents, two-sided material). Quality is always judged on that low.

- **The normal way** is to paint on the low with the maps of the high.
- **A finer paint surface** (a mid or the high) needs its own validated UV and a transfer of the channels (`UzPainter.exe transfer LOW --from PAINTED --maps DIR --out DIR`):
  - colour, roughness, metal and masks are carried over as they are, colour in sRGB and the others raw;
  - a tangent normal is **not** copied as RGB between different UVs and tangents: it is made again on the low from the normal of the high plus the painted relief, and the same relief counts once;
  - a carried Height is shading; it gives back no silhouette and no slit.
- **Diagnose before blaming the low:** a low without its normal looks smooth. Compare it with the normal on, and look at active channels, bakes and density, before changing the surface.
- Never decimate the painted high blindly and throw the validated low away.

## Comparing renders

- One preset, its HDRI and its exposure for all pieces; the conversion of light and camera between programs and its remaining difference are in [Render-Comparison.md](../../../Pipeline/render/Render-Comparison.md). Do not cure that difference by changing colour or exposure.
- `Pipeline/creature/check_views.py` (`painted`) draws the low with its maps in UzCatalog; export GLB and FBX from copies, because the GLB exporter cleans the shared mesh.
- `blender_render_standard.base_color_diagnostic` is a context manager: without `with` it does nothing, and the "BaseColor" picture comes out equal to the lit one.
- Relief: a coloured close-up with light from the side and a pair in clay before and after, same camera.
- The recipe of a piece must allow it to be made again without anything in `_tmp/` or `Temp/`.
