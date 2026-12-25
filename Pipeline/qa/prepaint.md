# Prepaint gate (B/C)

`gate_prepaint.py` audits a frozen evaluated low/UV/basis and its baked maps. It writes
`verdict.json`, the exact `spec-at-run.json`, full-resolution miss masks, UV atlases,
normal-seam diagnostics and four orthographic mesh views. It never paints, repairs,
saves Blender scenes or changes the source asset. Exit codes: 0 = painting allowed,
1 = fail/pending or diagnostic-only, 2 = input/adapter error. Input errors also write
`input-error.json` when the spec provides a readable output path.

## Commands

```powershell
python Pipeline/qa/gate_prepaint.py --spec '<piece>/qa/prepaint-spec.json'
python -m unittest discover Pipeline/qa/tests
```

For a Blender source, first copy the scene to a private work directory, then extract:

```powershell
& $env:UZ_BLENDER -b --factory-startup --python Pipeline/qa/prepaint_blender.py -- jobs.json
```

The adapter accepts a JSON list. Each job has `blend`, `low`, `output`, and optional
`maps` entries with `name`, `path` or embedded `image`, and `scalar`. Optional `probe`
has `high`, `resolution`, `cage`, `ray`; it calls the existing normal baker unchanged.
The adapter does not open a GUI or save a blend. Scene units become metres.
Optional `high_mesh` names a high object exported to geometry-only `high-mesh.npz`;
the high does not need UV. Both exports retain vertex groups and numeric face labels.
The legacy `probe` baker still targets one atlas: prepare one explicit low/set copy
per probe. The validator accepts independent already-baked maps for every set.

Dependencies: Python, NumPy, SciPy, Pillow; Blender for extraction and the actual
synthetic bake test. OpenCV is optional for reading RGB16 PNGs directly. Without it,
use the adapter's lossless float32 NPY maps. RGB16 is never silently reduced to RGB8.
NPY row origin must be declared: adapter output uses `bottom`; ordinary PNGs use `top`.

## Input contracts

Use the pilot specs in the three piece `qa/` directories as complete examples.
Freeze tolerances before execution. A different spec cannot reuse an output directory
containing `spec-at-run.json`; create a new run directory. Specs and all source files
are recorded by SHA-256. No historical hash is copied into measured evidence.

The mesh NPZ contains:

| Key | Shape / meaning |
|---|---|
| `vertices` | V x 3 evaluated world positions in metres |
| `indices` | T x 3 vertex indices, preserving winding |
| `uv` | T x 3 x 2 per-corner UV tuples |
| `normals`, `tangents` | T x 3 x 3 per-corner world-space vectors |
| `bitangent_sign` | T x 3 MikkTSpace handedness |
| `basis` | Scalar string `MikkTSpace` |
| `attr_NAME` | T values for named region selectors |
| `material_slots` | T zero-based Blender material-slot indices; required for material-set selectors |
| `vg_NAME` | V vertex-group weights; used to select complete covered high triangles |

Regions select triangle centroids by `bounds_m`, explicit `triangles`, or an
`attribute` with `values`. Every triangle must have a named region. `visible` remains
descriptive metadata: the 30 px/cm floor applies to **all surviving low triangles**.
An intentionally removed high region uses `covered_regions`, never `visible=false`
to bypass density or bake misses. Named island IDs are the local root triangle
identifiers returned by the shared auditor, not sequential chart numbers or global
source IDs. Multi-set verdicts include `source_face_ids` for local-to-source mapping.
A mesh/UV change invalidates
region/island declarations as well as bake evidence.

### Multi-set contract (G2)

See [examples/multi-set-garment.json](examples/multi-set-garment.json) for a complete
four-set garment template with authoring maps at 4096 and delivery at 2048. Its
prerequisites are intentionally `pending`; replace paths and freeze actual review
decisions and tolerances before production use. It is a template, not an evaluated
asset or a claim that four sets fit every garment.

`texture_sets` replaces the legacy top-level `authoring_resolution` and single
`bake` atlas. Each entry declares:

| Field | Contract |
|---|---|
| `name` | Unique nonempty set name |
| `material_slots` | Optional nonempty list of zero-based slot indices |
| `udim_tile` | Optional integer 1001 or higher; U=(tile-1001)%10, V=floor((tile-1001)/10) |
| `authoring_resolution` | Square map side in pixels, normally 4096 |
| `delivery_resolution` | Square delivery side; each mip uses this set's resolution |
| `delivery_mips` | Optional per-set override of common `uv.delivery_mips`, using `level` and `min_padding_per_side_px` |
| `bake` | Per-set paths/receipt plus optional overrides of common bake metadata/settings |

At least one selector is required; when both are present, their intersection
selects faces. Material-only sets use tile 1001. Every face must belong to exactly
one set. Ambiguous declarations are input errors. Undeclared faces, empty sets,
corners outside the assigned tile and continuous islands crossing tile boundaries
fail `uv.texture_set_partition`. Tile assignment uses triangle centroids only for
diagnosis; every corner certifies containment. No UV wrapping or modulo repair
occurs. The auditor subtracts only the declared integer tile offset in memory.

Density, islands, named regions, overlap, occupancy, padding, normal/UV basis and
bake maps are checked separately inside each set. Identical local UV positions in
different sets are valid. Positive overlap within one set fails; old
`declared_stacks` authoring exemptions are rejected. Use separate sets for unique
authoring surface. Mirroring declarations still control orientation separately.
Density is never averaged across sets to release a failing set. Material/UDIM seam
edges are also checked across maps, decoded through each side's tangent basis,
green convention and resolution.

The root verdict includes `texture_sets`, `piece_summary` (total surface, combined
area-weighted density, set count, occupancy by set), and `authoring_budget`.
`set-000`, `set-001`, etc. hold independent atlases/verdicts with the **original**
spec snapshot. Subset verdicts always have `painting_allowed=false`: only the
piece verdict releases painting. All receipts hash the original full NPZ, plus
an exact `texture_set` binding containing that entry's `name` and declared selector
keys (`material_slots` / `udim_tile`). A receipt for one partition cannot release
another. Common bake settings may be inherited; map paths belong in each set.

### Pre-unwrap authoring budget

```powershell
python Pipeline/qa/gate_prepaint.py --budget-mesh '<piece>/game-surface.npz' --density-px-cm 30 --target-occupancy 0.75
```

Only `vertices` and `indices` are needed; no UV, normal map or Blender process.
The command prints computed JSON. Every regular verdict also includes this budget,
using the higher of policy density and measured reference density, with
`uv.target_occupancy` (default 0.75):

`required_4k_sets = ceil(surface_m2 * (density_px_cm * 100)^2 / (4096^2 * target_occupancy))`

This is an area lower bound before packing. Chart shapes, grain, margins and
material partitions can need more sets. `target_occupancy` estimates capacity;
`min_occupancy` remains the separate acceptance threshold on actual raster union.
Use the surface intended to survive in the game low when budgeting covered cuts.

### Covered high regions and correspondence

`high_mesh` names a geometry NPZ in metres. `covered_regions` uses the same fields
as [README-preservation.md](README-preservation.md#declared-covered-high-regions-g2):
`id`, `covering_piece` or `reason`, `region`, optional `surface_tolerance_m`.
Selectors are `vertex_group`, face `label`, `box_m`, or
`distance_to_covering_mesh`. For B/C the latter's `mesh` is a geometry NPZ path,
not an A0 Blender descriptor. High and covering source hashes are recorded.
Missing declarations mean zero excluded area; coverage without `high_mesh` is an
input error. Only complete selected high triangles are excluded, with union and
per-declaration areas reported in `geometry.covered_regions`.

Optional `preservation` adds A0-compatible high-to-low distances and features:

```json
{
  "high_mesh": "garment-high.npz",
  "covered_regions": [{
    "id": "under_belt", "covering_piece": "belt",
    "region": {"label": {"attribute": "coverage_region", "values": [1]}}
  }],
  "preservation": {
    "distance_mm": {"p50_mm": 0.8, "p95_mm": 2, "p99_mm": 3, "max_mm": 5},
    "barycentric": [[0.3333333333333333, 0.3333333333333333, 0.3333333333333333]],
    "ray_epsilon_mm": 0.00001,
    "features": {"openings": [], "layers": [], "thin_parts": [], "landmarks": []}
  }
}
```

Feature record fields and mm coordinates match A0. Covered landmarks/seeds/probe
hits are excluded individually; visible boundary vertices and remaining witnesses
stay checked. No declaration excuses distortion outside its selected high domain.
This optional NumPy correspondence adapter uses linear triangle queries and suits
small interchange fixtures; use A0's private Blender BVH for dense production highs.
Without `preservation`, B/C reports coverage area only and relies on the independent
A0 geometry prerequisite. It never labels that area report as a distance pass.

An omitted high cap has no low UV texels to bake. Coverage therefore does **not**
mask projection misses, bad AO or invalid normals on a surviving low triangle.
Such defects remain failures even when nearby high geometry is declared covered.

`reference` optionally names a silhouette `mask`, `axis`, `physical_extent_mm` and
`scale_source`. The tool measures the mask extent and divides by the declared physical
extent. This is a framing-scale estimate, not a perspective calibration of each region.

`bake.normal` requires `path`, `row_origin`, `basis: MikkTSpace` and `green: +Y` (OpenGL)
or `-Y` (DirectX). `bake.hits` requires its map, channel, threshold, provenance and cage/ray
settings. The standard baker's coverage PNG uses R=hit, G=pixel centre, B=conservative
surface; select channel 0. UzPainter opacity can be used when documented as projection
coverage. With supersampling, partial hits count as incomplete projection at the
declared threshold. Dilated padding is never counted as a surface miss.

AO needs its own hit record, or an explicit `same_projection_as_normal: true` backed
by the bake recipe. A normal bake with a different cage, ray, part isolation or high
cannot stand in for AO hit data. A new projection probe is useful diagnostic evidence;
it does not magically recreate an undocumented old bake. The hat pilot documents
the exact mesh/UV correspondence and the small normal difference separately.

## Checks and decisions

- UV measurements reuse the numerical body of `Pipeline/uv/validate_uv_mesh.py` via
  an AST adapter. Its Blender/file I/O is excluded; triangle clipping, SVD,
  per-corner connectivity, padding and quantiles are not duplicated. The legacy
  `numerical_gate_pass` is evidence, not this gate's verdict.
- Pixel-centre and conservative coverage reuse functions from
  `Pipeline/painting/bake_normal_pair.py`. The actual high-hole regression uses
  that baker in private Blender and reads its saved coverage PNG.
- Density is area-weighted per island and named region. Authoring minimum is
  30 px/cm, increased when measured reference framing requires more. Native map
  density is recorded separately; a 2K bake cannot pass a declared 4K authoring gate.
- Overlaps include adjacent mesh faces within each set. `declared_mirrored_islands`
  controls sign exceptions separately. Within-set overlaps, flips and zero-area UV
  cannot be allowed by a production tolerance.
- Anisotropy reports area-weighted p50/p90/p95/p99 and surface fraction above 2.
  Occupancy is raster union area plus summed triangle area; the latter alone would
  overcount stacked/overlapping charts.
- Padding uses exact chart-boundary distances, converted to each declared delivery
  resolution/mip. Both half the inter-chart gap and the tile border must meet the
  fixed pixel requirement. This is a geometric clearance certificate, not an
  emulation of an engine's texture filtering or exporter dilation algorithm.
- Basis checks cover finite, unit, orthogonal T/N/B, determinant and handedness.
  Normal-map checks cover finite/range/unit vectors; negative tangent Z is reported
  but is not automatically called invalid.
- Seam checks compare decoded world-space normals along corresponding smooth edges,
  half a pixel inward. Hard normal edges are excluded and counted. Angle outliers
  and unavailable samples have separate thresholds. Tiny triangles and imperfect
  bake/source correspondence need review; these scores cannot prove artistic seams.
- AO classification is entirely hit-driven. A dark successful hit is occlusion.
  A bright failed hit is still a projection miss. Used-centre misses and filtering
  edge rings remain separate. Undeclared hidden/real-hole misses conservatively block.
- Optional `raw` and `stages` records enforce unchanged hit vectors and no used-centre
  fallback/repair. Missing records stay pending, never pass.

`status` and `technical_status` are `pass`, `fail` or `pending`. Painting is allowed
only when every required technical and prerequisite check passes and
`diagnostic_only` is false. Geometry and visual prerequisites are external gate
declarations; this tool does not manufacture visual approval. Every pilot remains
blocked where those records are absent.

## Bake dependency receipt

For production, `bake.receipt` names a bake-time JSON record with:

```json
{
  "schema": "prepaint-bake-receipt-v1",
  "producer": "pipeline bake job identifier",
  "high": {"path": "frozen-high-source.blend", "sha256": "computed-at-bake"},
  "sha256": {
    "mesh": "computed-at-bake",
    "normal": "computed-at-bake",
    "hits": "computed-at-bake",
    "ao": "computed-at-bake",
    "ao_hits": "computed-at-bake",
    "raw": "computed-at-bake",
    "stages": "computed-at-bake"
  }
}
```

The mesh digest includes geometry, triangulation, per-corner UV and basis. Every
required digest and the current high source are recomputed. Changes block release.
Creating a retrospective receipt does not establish original bake lineage; the
historical pilots intentionally leave it pending. A boolean lineage claim cannot
replace this receipt. An optional legacy `binding` checks the supplied mesh/normal/hit
hash tuple but does not release source lineage by itself.

## Pilot acceptance caveat

Tunic v10's artistic approval predates the 30 px/cm rule. Its report explicitly
retains a failed production UV gate and microdetail/grain limits. The unchanged
copy measures about 10.24 px/cm at 4K. Therefore the requested positive-control
expectation conflicts with the mandatory spec. Do not lower density until it passes.
Use the synthetic complete-evidence positive control to test release behavior;
retain tunic as a historical compatibility case with an explained failure.

G2 updates both gates and their shared contracts in this directory. Tests write
unique synthetic runs beneath `_tmp/gates/tests/`; no production assets are
needed. Discovery includes private factory-startup Blender extraction/A0 checks
and the existing actual high-hole bake when Blender is installed. These tests
skip with an explicit reason if Blender is absent; use `PREPAINT_BLENDER` to supply
another installed executable. `QA_TEST_OUTPUT` may override the legacy B/C fixture
root. No fixtures are deleted automatically.
