# Reference: metrics, scripts and pitfalls

The method is in [SKILL.md](SKILL.md).

## Metrics

All of them are measured on triangles; a quad counts as two.

**Stretch (anisotropy).** For each triangle build an orthonormal 2D basis in its own plane: `e1 = (P1-P0)/|P1-P0|`, coordinates `(|P1-P0|, 0)` for P1 and `(x, y)` for P2, with `x = (P1-P0)·(P2-P0)/|P1-P0|` and `y = sqrt(|P2-P0|² - x²)`. The Jacobian is
`J = [U1-U0, U2-U0] · inv([[L, x], [0, y]])`. With its singular values `s1 >= s2`, the stretch is `s1/s2` (1 = none). Quantiles are **weighted by the area in 3D**: sort by stretch, add up the area, read the value at `q x total area`.

**Density.** Per triangle `sqrt(area_UV / area_3D) x side` in pixels a metre; divide by 100 for pixels a centimetre. Report the area-weighted p10, p50, p90. Of the whole set: `sqrt(sum area_UV / sum area_3D) x side / 100`.

**Area ratio.** `(area_UV / area_3D) / (sum area_UV / sum area_3D)`: p5, p50, p95, and the faces outside 0.5 to 2.

**Exact overlap.** Put the UV triangles into the cells of a grid (80 by 80 is enough). For each pair in one cell whose boxes meet, clip one triangle by the other (Sutherland-Hodgman). A common area over 1e-12 is an overlap. **Neighbouring faces are included**: a shared edge has no area and gives
no false alarm, while skipping pairs that share a vertex hides folds and local flips (it once let 2 overlaps and a flip through). Look at the sign of each triangle's UV area too. A raster of owners per pixel (2048) is a second opinion; alone, it takes a shared edge for an overlap.

**Islands.** Two faces belong together when they share an edge with the same vertices **and** the same UVs, rounded to 1e-6. Union-find over the edges.

**Zero area.** Under 1e-12 of the sheet; there must be none.

**Map size for a density.** `side = px_per_m x sqrt(area_3D / occupancy)`, to a power of two. About 0.48 m2 at 60 % occupancy needs 915 px for 10.24 pixels a centimetre.

The numeric gate covers overlap, zero area, bounds, flips, gaps and p90 stretch. Density, grain, choice of the cuts and what stretch is left are judged by the eye. The hash of the evaluated mesh in the world and the hash of the local mesh are two different things: compare only what was made the same way.

## Scripts

`B` is `blender -b FILE.blend --python Pipeline/uv/<script> --`. Each script explains its options in its first lines.

| Script | For |
|---|---|
| `Pipeline/archive/blender/uv/uv_construction_panels.py` (record) | rigid pieces: panels by dominant axis |
| `Pipeline/archive/blender/uv/uv_garment_pattern.py` (record) | cloth: sewing panels from `PATTERN.json` |
| `Pipeline/archive/blender/uv/uv_by_construction.py` (record) | one low with several materials: the right method for each, one sheet |
| `Pipeline/archive/blender/uv/uv_crease_regions.py`, `uv_region_unwrap.py` (records) | fused stylised heads: regions by the creases, one upright island each |
| `uv_ring_garment_seams.py`, `uv_tube_seams.py` | sash with knot and tails; bracers, greaves, cuffs |
| `uv_strict_regions_blender.py` | unwrap labelled regions without changing topology or labels |
| `uv_xatlas_charts.py`; records: `Pipeline/archive/blender/uv/uv_organic_charts.py`, `uv_xatlas_apply.py` | skeletons and other branching shapes only |
| `Pipeline/archive/blender/uv/uv_fold_repair_pack.py` (record) | folds repaired, islands packed |
| `Pipeline/archive/blender/uv/normalize_uv_islands.py` (record) | one density for every island, on an evaluated copy without modifiers or shape keys; it does not pack |
| `Pipeline/archive/blender/uv/uv_weld_micro.py` (record) | islands of 1 to 3 triangles back into a neighbour |
| `uv_tight_islands.py` | pairs of islands closer than a gap |
| `uv_free_space_pack.py`, `uv_pack_new_islands.py` | new islands into the free space of a finished sheet, the old ones untouched |
| `retopo_uv_unwrap.py` | seams that are already marked: unwrap, measures, checker, layout |
| `uv.audit` of UzToolbox, run by `Pipeline/creature/finalize.py` | the independent audit: overlap, flips, zero area, bounds, stretch |

**A set by region**, only when the brief allows a second set: `Pipeline/archive/blender/uv/uv_split_texture_sets.py` (record) gave each whole island to a set by its place, no seam is cut again; each object is normalised, packed and validated **before** `uv_join_texture_sets.py` joins them, because joined sets lie over each other in 0-1. A humanoid is split into
upper, left and right, not into bands by height: each leg is one chart and both have their centre at the same height.

If the recipe of a piece lacks a tool, write the problem down and take the closest proven method; no tool is built during a creature.

## A UV that was rejected, and why

A tunic with 997 automatic islands passed overlap, flips and bounds. Normalising it and merging 566 compatible edges (difference of scale at most 3 %, no positive intersection) brought it to 431 islands, of them 145 single triangles, with cuts across the cloth and no grain. It was still not professional: the paint had one or
two texels for a braid. The cure is not more merging, it is the sewing pattern.

## xatlas

Only for skeletons and the like.

- It mirrors about half of the charts: flip them back by the sign of the UV area, or the audit counts flips and the normal map breaks in the engine.
- The Python binding writes its options in camelCase (`bruteForce`); `utilization` is a fraction.
- With an input UV `texels_per_unit` is per metre of the surface in 3D.
- Its own atlas is not square and its gap dominates with small islands (5 % of real occupancy): take only the charts and pack in Blender.
- `max_cost` did not change the charts on small meshes of a few thousand triangles.

## Lows: pitfalls

- **Voxel low:** a voxel closes gaps smaller than itself; look at the fidelity afterwards. It is what leaves relief of 1 to 2 mm to the normal map instead of turning it into charts: a direct decimation of a relief piece gave over 800.
- `--feature-weight 1` in `Pipeline/archive/blender/retopology/retopo_voxel_low.py` stopped the decimation, because vertices of weight 1 never collapse. A weight under 1 reaches the target but does not keep cut-outs: the opening of a buckle has to be modelled.
- Decimation with weights per region broke on a skeleton (a spike of 18 mm).
- **Normals that came with a GLB** can leave wedges in the shading. Look, and clear them on the copy the low is made from; do not wipe valid normals from every asset.
- **QuadriFlow** refuses edges with more than two faces, loose edges, inconsistent normals and **edges under 0.1 mm**, of which a voxel remesh has hundreds. On a thin cloth shell it jumps between the inner and the outer face.
- **Certify a repair of the low by region**, with the same samples in both directions, p99 and maximum.

## Blender pitfalls

- **Background context.** `quadriflow_remesh`, `surfacedeform_bind`, `uv.*` and others read the **active object of the view layer**, not only `temp_override`. Deselect everything, set `view_layer.objects.active = obj`, then `obj.select_set(True)`.
- **UV selection.** `BMLoopUV.select` does not exist any more; `uv.select_overlap` runs, but its result cannot be read by bmesh. Measure overlaps yourself.
- **Shape keys.** `mesh.vertices` ignores them. Use the evaluated mesh (`evaluated_get(depsgraph).to_mesh()`).
- **Backslashes.** The Blender MCP turns `'\\'` around; write paths with `/`.
- **Exporters** clean the mesh in memory (a microscopic triangle disappeared, coincident ones were dropped). Export from copies, import again, and compare positions, topology, UV and normals. Card
  [export-round-trip-normals-microfaces](../../../Docs/Lessons/export-round-trip-normals-microfaces.md).
- **Saving.** `preferences.filepaths.save_version = 0` and `file_preview_type = 'NONE'`; without them backups and folders with broken names appear.
- **Checker and clay views** may use Workbench; do not compare their tone with a painted render. The common light: [Render-Comparison.md](../../../Pipeline/render/Render-Comparison.md).
- A change of shape, UV, triangulation or normal makes every later picture and measure old: repeat them.
