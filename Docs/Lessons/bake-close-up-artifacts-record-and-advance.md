<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "bake-close-up-artifacts-record-and-advance",
 "title": "Close-up bake artifacts (specks in slits, a local shading line, a polygonal rim) are recorded, not chased",
 "stages": [
  "bake"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "lit full views of the baked low at game framing beside the clay high"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# Close-up bake artifacts (specks in slits, a local shading line, a polygonal rim) are recorded, not chased

**Symptom.** A creature's bake failed its review again and again on closes of the skull: dark specks inside the nasal slits, a straight shading line across the muzzle, a polygonal inner rim of the nostril, a crease on the cheek.

**Cause (measured).** The muzzle line came from the normal map interacting with shadows (a render without shadows removed it; nearest filtering did not). The polygonal rim is the low's own geometry. An AO audit of the muzzle found zero `AO == 0` texels on 2,744,971 used texels. None of these reads at game framing.

**Wrong turn.** Twelve bake attempts, then a day of diagnosis and three methods of refining the geometry, all for close-up items.

**Fix.** Judge the bake on lit full views at game framing. Record close-up items as known limitations and advance; paint covers most of them. A real defect (large ray misses, a wrong silhouette, a broken map) still goes back to its cause.

**Check.** Lit full views of the baked low beside the clay high, at the size the creature has in the game.
