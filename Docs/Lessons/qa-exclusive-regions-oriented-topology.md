<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "qa-exclusive-regions-oriented-topology",
 "title": "Region masks require exclusivity and a bidirectional proof",
 "stages": [
  "geometry",
  "qa",
  "fit"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "medium",
   "scope": "regions disjoint and complete, counts in total and per region; equality of faces and vertices in both directions, with winding and multiplicity"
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
# Region masks require exclusivity and a bidirectional proof

**Symptom.** A mask for the hands swallowed the feet, and "the new mesh contains all old triangles" was taken as proof that nothing else had changed.

**Cause.** The mask was a half-space along the axis of the forearm without a lower end, and it came before the rule for the feet. The proof looked in one direction only and ignored winding, repeated faces and extra ones.

**Fix.** Regions with limits on every side, or an order of precedence with a proof that each vertex has exactly one region. Compare topology in both directions, with orientation.

**Check.** Regions disjoint and complete; counts in total and per region (after the repair the feet went from 144 to 1,592 vertices); old and new faces equal both ways in the regions that must not change.

**Limit.** A total that is right does not show that the parts are right. A fixed height or axis value belongs to one body.
