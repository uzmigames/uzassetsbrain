<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-split-by-rig-unit",
 "title": "Generate a skeleton per rig unit: neither the whole body at once nor one bone at a time",
 "stages": [
  "generation",
  "geometry"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "each generated piece is one closed mesh (components, open edges, non-manifold) and, assembled only by position, rotation and uniform scale, has a clearance of 0.3-2.5 mm and zero overlaps with its neighbours"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "board of the clay assembly (ref_match) next to the reference at its framing: dorsal, 3/4 and side"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-11"
}
LESSON_JSON_END -->
# Generate a skeleton per rig unit: neither the whole body at once nor one bone at a time

**Symptom.** A skeleton generated as one body came as a single component with melted hands, feet and skull. The first cure went to the other extreme, one bone per generation: about 200 generations, different styles and a fitting nightmare.

**Cause.** The generator delivers a closed shell, so bones that touch inside the same picture fuse. That is only a problem between pieces that move against each other in the rig.

**Fix.** One generation per rigid group of the rig:
- **hand:** palm (carpus and metacarpals 2-5, on `hand`); proximal, middle and distal phalanges as template pieces reused on the four fingers with each finger's length; thumb in three pieces. About seven generations per hand, and the other hand is the mirror.
- **foot:** tarsus and metatarsals (`foot`) and toes (`ball`).
- **head:** skull and jaw.
- **Assembly:** only position, rotation and uniform scale; the metacarpal heads are measured on the generated palm; each finger slides along its own axis to 0.6 mm from the palm.

**Check.** On the pilot hand: 13 pieces, zero overlaps, clearances of 0.58-1.23 mm, knuckles at 16.7-17.7 mm.

**Limit.** Checked on one hand, without the thumb. A parametric blockout fixes joints and lengths, not the final shape: used as the picture it comes out lathe-turned, like beads.
