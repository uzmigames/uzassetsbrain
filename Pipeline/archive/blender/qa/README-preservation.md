# A0 feature preservation

`gate_preservation.py` is a read-only, spec-driven high-to-low gate. It produces
technical evidence before UV, bake and paint. A technical pass does not release
the project's artistic geometry gate. Independent review against the reference
and approved checkpoint remains required.

## Run

```powershell
python Pipeline/qa/gate_preservation.py `
  --spec "<piece>/qa/preservation-spec.json" `
  --output _tmp/gates/new-review `
  --runtime-dir _tmp/gates/new-runtime

python -m unittest discover Pipeline/qa/tests
```

Default Blender path is the project's installed executable. Override it with
`--blender`. The launcher supplies `-b --factory-startup`, an isolated writable
runtime directory and no bridge. Ordinary Python needs NumPy; worker needs
Blender's bundled NumPy. No network or package installation is needed.

Direct Blender invocation is supported:

```powershell
& $env:UZ_BLENDER -b --factory-startup `
  --python-exit-code 2 --python Pipeline/qa/gate_preservation.py -- `
  --worker --spec SPEC.json --output OUTPUT
```

Prefer the Python launcher for process exit status: `0` = technical pass,
`1` = measured fail, `2` = invalid spec or runtime error. A direct Blender worker
writes the same verdict but Blender can exit zero after a caught error; consumers
must read `verdict.json`. A missing/error verdict is never a pass.

## Spec contract

The two pilot specs are examples. `schema` is `preservation/1`. Paths resolve
against `root`, relative to the spec's directory. Explicit source object names
avoid scene-selection and hidden-object ambiguity. World transforms are applied;
`units.meters_per_unit` is explicit. Every feature coordinate and length is in
millimetres in Blender world Z-up. No automatic alignment or scale fitting occurs.
Objects with modifiers, shape keys, constraints or parents are rejected: callers
must supply an explicit baked geometry copy, preserving the source as history.

- `high`, `low`: `.blend` path and nonempty `objects` list. Multiple meshes are
  concatenated without welding. Geometric intersections still inspect all pairs.
- `features.openings`: `boundary_loop` labels a high/low boundary by center,
  center tolerance and radius/perimeter ratios. `aperture` declares finite clear
  segments through a solid-rim opening. The high must satisfy every segment first.
  Optional `low_boundary` additionally protects a labelled low boundary with fixed
  center and perimeter bounds. This is useful when the high's construction is
  solid but the low intentionally uses open sheets.
- `features.layers`: at least two surface seeds, surface-distance tolerance and
  optional fixed `region_mm` AABB. Triangle centroids select the regional domain;
  all three triangle vertices participate in connectivity. Seeds are located on
  triangle interiors/edges, not nearest-vertex proxies. A point bridge also fails.
  Regional sheets may join outside the domain, as a thick brim does at its rim.
- `features.thin_parts`: finite through-surface segments plus minimum and maximum
  thickness. Exactly two hits are required per segment on both high and low.
  Missing skin, an extra obstruction, or undersized thickness fails. Invalid
  high probes are `spec_error`, never silently skipped.
- `features.landmarks`: fixed surface anchor, high-anchor tolerance and low
  position tolerance. These are geometric surface witnesses, not semantic feature
  recognition or guaranteed homologous correspondences.
- `features.protected_neighbors`: approved source descriptor, expected local
  vertex SHA-256 per object, and optional file/geometry SHA-256. Pilot specs use
  both vertex and complete file hashes. Vertex arrays are little-endian float32,
  in original index order, without sorting. Full geometry hash combines world
  positions as little-endian float64 millimetres and triangle indices as int32.
- `tolerances`: fixed bilateral distance p50/p95/p99/max, topology/intersection
  budgets, normal dot threshold, zero-area epsilon, intersection epsilon, and
  silhouette symmetric difference divided by union. Feature tolerances remain
  in their feature records and are copied into `spec_snapshot` in the verdict.
- `sampling`: the same strictly interior barycentric samples for every high and
  low triangle, plus every vertex. Ray marching epsilon is fixed here.
- `review`: explicit camera direction, up, roll, target and orthographic scale
  for front/back/both sides/three-quarter; fixed resolution and deviation scale.
  Optional `ref_views` imports the checked file's direction/up/roll using
  glTF `(x,y,z)` to Blender `(x,-z,y)`. Its hash and calibration flag are recorded.
  Framing is fixed in the spec, shared by high and low; no per-low auto-fit.

Author and freeze the spec before evaluating candidates. Do not widen tolerances
in response to a failed verdict. A new contract is a separately versioned policy
decision, with rationale; it does not erase the earlier failure.

### Declared covered high regions (G2)

`covered_regions` is optional; absence means no exclusions. Each entry requires
unique `id`, nonempty `covering_piece` or `reason`, and `region`. Selectors within
one region intersect; multiple declarations form a union. Coordinates in these
shared selectors are **metres**, even though A0 feature witnesses remain in mm.

```json
{
  "covered_regions": [
    {
      "id": "inside_head_cap",
      "covering_piece": "head",
      "reason": "Inside cap rests on the head in the equipped variant",
      "surface_tolerance_m": 0.000001,
      "region": {"vertex_group": {"name": "covered_cap", "min_weight": 0.5}}
    },
    {
      "id": "body_under_garment",
      "covering_piece": "outer_garment",
      "region": {"label": {"attribute": "coverage_region", "values": [2]}}
    }
  ],
  "intersections": {"exact_verifier": true}
}
```

| Field | Contract |
|---|---|
| `region.vertex_group` | `name`, optional `min_weight` (default 0.5); all three high vertices must qualify |
| `region.label` | `attribute`, `values`; numeric high FACE attribute copied through triangulation |
| `region.box_m` | `[[xmin,ymin,zmin],[xmax,ymax,zmax]]`, inclusive; all triangle vertices inside |
| `region.distance_to_covering_mesh` | `mesh: {file, objects}`, `max_distance_m`; source uses A0 units and world transform |
| `surface_tolerance_m` | Default 0.000001; fixed high-surface correspondence tolerance for feature/intersection witnesses |

Example distance rule:

```json
{"id":"under_pad", "covering_piece":"shoulder_pad", "region":{
  "box_m":[[-0.3,-0.2,1.3],[0.3,0.2,1.7]],
  "distance_to_covering_mesh":{
    "mesh":{"file":"shoulder-pad.blend","objects":["ShoulderPad"]},
    "max_distance_m":0.002
  }
}}
```

Declarations are explicit intent, not automatic proof of occlusion. Empty, unknown,
unmatched or missing-label declarations are invalid inputs. A box crossing part of
a triangle excludes none of that triangle. Distance rules require every triangle
vertex within the threshold of **one common covering triangle**, which bounds the
whole source triangle by convexity. This is conservative on coarse meshes over
many covering triangles; split the selection mesh or use authored labels when
needed. Three isolated vertex hits around a hole are insufficient.

High-to-low statistics exclude selected face samples and vertices used exclusively
by selected faces. Vertices shared with visible faces remain checked. Saved NPZ
includes `excluded_covered` alongside raw distances; raw evidence is retained.
`covered_regions` reports per-declaration area and triangle count, union excluded
area without double-counting, retained area and total high area, in m2.

Landmarks and fully covered boundary witnesses report `excluded_covered`. Layer
checks remove covered high triangles/seeds and retain all other seed requirements.
Aperture rays ignore covered high hits and corresponding low hits. Thickness
probes touching removed high surfaces retain nearest-low checks on every remaining
visible hit under the frozen maximum distance. Uncovered probes keep the complete
thickness check. Protected neighbors, low topology, low-to-high distance, visible
normal checks and full high/low silhouettes remain enforced. Coverage is never a
global tolerance increase or permission to distort visible geometry.

For a multi-set garment, use [examples/multi-set-garment.json](../../../qa/examples/multi-set-garment.json)
as the B/C companion contract. Its same `covered_regions` block can be copied into
A0; replace a distance selector's NPZ path with the explicit `.blend` descriptor.
Material and UDIM set allocation belongs to B, independent of A0's geometry proof.

## Evidence and decision

Each run records spec snapshot/hash, source files and vertex hashes, tool hashes,
Blender version, timestamps, every feature result, and the failure list. Source
file hashes are computed before and after the complete run; protected vertex
buffers are reloaded from disk afterwards. The tool never saves a source blend.

`high-to-low-deviation.npz` and `low-to-high-deviation.npz` retain every sample's
world position, source face ID (`-1` for vertices), distance and nearest-normal
dot product. `measurements.json` survives a later rendering error. Per-face color
uses the **maximum** of its vertex/interior distances, on a fixed blue/cyan/yellow/
red ramp. A small error is not averaged away. These images are unlit diagnostic
passes, not painted material or artistic acceptance.

Every inspection camera saves high/low silhouette masks, a difference overlay
(cyan = high-only, red = low-only), and the low deviation render. Optional
`ref_match_clay` saves the high/low reference-camera clay pair using the unchanged
project `ref_match` preset, including its sampling/resolution and environment.
Reference-view metadata preserves `medida=false` for the tunic; this gate does not
invent landmark calibration or compare against segmented reference artwork.

Topology reports boundary edges separately from edges with more than two incident
faces. Intentional open boundaries are valid; named opening checks protect them.
Winding conflicts, zero-area faces, multi-fan vertices and opposing high normals
are separate findings. A normal mismatch is a candidate flip, not proof of an
unambiguous thin-sheet correspondence.

Intersection coverage includes non-adjacent, adjacent, coplanar and zero-length
unshared contacts. An inclusive float64 AABB sweep provides candidates; all
vertex-adjacent pairs are added. Legal shared vertices/edges remain excluded.
`self-intersections.json` retains face IDs, geometric `kind`, policy `class`,
overlap length/area, crossing segment, and covering declaration IDs:

| Class | Default decision |
|---|---|
| `visible_crossing` | Positive noncoplanar overlap length outside certified covered surface; fails the crossing budget |
| `covered_crossing` | Entire crossing segment certified inside the union of declared high regions; reported |
| `contact` | Coplanar overlap/contact or zero-length unshared contact; reported, does not fail crossing budget |

`failing_pairs` / `visible_crossing_pairs` alone are compared with existing
`tolerances.self_intersection_pairs` (normally zero). `intersection_pairs` remains
the count of all reported pairs; consumers must no longer use it as failure count.
Coplanar positive area remains visible as `kind=coplanar_overlap`, never discarded.
Coverage certification unions segment intervals inside selected triangle-normal
prisms at the declared surface tolerance. Any uncovered interval leaves the pair
failing; touching visible high surface also remains conservative.

`intersections.exact_verifier=true` runs an independent `Fraction` plane-cut proof
only on failing pairs, using exact values of the saved binary coordinates. Each
pair records `confirmed`, exact projected interval and squared length as rational
strings. A disagreement remains a float failure requiring review; verification
never silently overrides classification. This verifier is optional because its
rational arithmetic is more expensive than the default float64 predicate.

Sampled maxima are not continuous Hausdorff bounds. Percentiles weight samples
equally, not by surface area. Finite aperture/thickness witnesses cannot protect
an undeclared part of an opening. A regional selection near a join can split a
sheet artificially; inspect the labelled domain. New bridges outside labelled
domains are detected only if another geometry check catches them. These limits
are explicit in verdicts; no uncomputed artistic pass is issued.

## Blender integration tests

`tests/blender_preservation_checks.py` verifies aperture rays, measured thickness,
coplanar-inclusive broad phase, repeatable library loading, spec immutability,
world units and unchanged source-file hashes. Run in factory-startup Blender,
passing a private writable output directory after `--`. The Python unit suite
covers labelled open-cylinder/capped-cylinder and separate/bridged-sheet cases,
including legal adjacency and illegal adjacent overlap.

## Lessons from this implementation

1. Blender library loading replaces assigned object-name list entries with
   datablocks. Give it a separate list; keep the spec and name snapshot immutable.
   Repeated read-back is covered by an integration regression test.
2. `BVHTree.overlap` omitted a synthetic coplanar overlap in installed Blender.
   It cannot substantiate complete self-intersection coverage. Use the inclusive
   sweep broad phase; keep the regression in both Python and Blender tests.
3. Fault injection must prove that it altered the intended feature. The first
   brim injector selected one sheet twice when requiring all triangle vertices
   inside a narrow region. The rejected copy remains in private evidence. The
   corrected injector uses the gate's documented centroid domain, asserts
   distinct sheet vertices, and verifies a real bridge before saving its copy.
4. Blender startup stalled with default runtime paths in this sandbox. Explicit
   workspace config/temp/data/scripts paths allowed factory-startup to run.
   Runtime isolation belongs in the reusable launcher, not a user's shared app.
5. An appended object not linked to an evaluated scene can expose an identity
   `matrix_world` even when its saved location is nonzero. For the supported
   parent/constraint-free objects, use `matrix_basis`, which includes delta
   transforms. The complete positive-control test uses two translated shells;
   evaluating only identity-transform pilot meshes would not have caught this.

The tunic pilot exposes a baseline-contract mismatch: its existing artistic
approval is not certification of zero geometric intersections. A strict zero
budget is not a valid expectation of that checkpoint. Genuine measured crossings
on visible surface remain a failure under G2; do not relabel them as numerical
noise or widen the threshold just to make the positive control green. Approval,
preservation of named features, and a clean construction audit are separate claims.

Pilot verdicts and interpretation are in the piece `qa` folders and
`RESULT.md`. No delivered geometry, textures, reports or
exports are edited by the gate or pilot preparation.
