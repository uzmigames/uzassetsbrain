<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "low-tails-and-fringes-voxel",
 "title": "Thin tails and fringe did not converge through the voxel UV",
 "stages": [
  "geometry",
  "low_uv"
 ],
 "archetypes": [
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "separation of layers and threads and the checker of the tails on the saved low against the high and the reference"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# Thin tails and fringe did not converge through the voxel UV

**Symptom.** A wrapped sash with a knot and fringed tails: the tails of the low do not flatten (stretch p90 1.8-1.95) and the fringe loses its loose threads.

**Cause.** A 1.5 mm voxel fuses the folded layers of thin tails and the threads of a fringe into one irregular block. No unwrap brings the construction back.

**What did not converge.** xatlas (cost ignored), Smart UV (fragments), k-means, tube and strip cuts, smoothing, tails decimated from the high (holes), a finer voxel (faceted), automatic alpha cards (opaque). The sash itself, in strips with half-plane cuts, works well (`Pipeline/archive/blender/uv/uv_ring_garment_seams.py`).

**Fix.** Build a thin tail as clean cloth (a sheet with thickness) and a fringe as hand-placed cards, instead of insisting on the voxel low.

**Check.** Layers, threads and checker of the tails on the saved low beside the high.

**Limit.** The cure is the recommendation that came out of the failures; it was not carried through on that piece.
