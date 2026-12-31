<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-paint-upside-down-is-found-by-the-symmetry-of-the-body",
 "title": "A paint that lands on the wrong limbs after an export has v the wrong way up: the symmetry of the body finds it without the engine",
 "stages": [
  "export",
  "engine"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "automated-test",
   "cost": "cheap",
   "scope": "tone of the colour map at each point against its mirror point: over 0.8 on a symmetrical paint; upside down it was 0.19, right 0.95"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the bare body in the engine beside its picture in the viewer, whole, before anything is worn over it"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-31"
}
LESSON_JSON_END -->
# A paint that lands on the wrong limbs after an export has v the wrong way up: the symmetry of the body finds it without the engine

**Symptom.** A plain body with dark and light panels stood in the engine with the panels torn across chest, head and legs. Under armour only a hand and the head were seen, and three rounds passed it as "a mannequin".

**Cause.** The body came out of an array of our own that counts v upwards; all worn parts came out of GLB files, where v runs down. The one writer of the FBX turned both alike, so the parts were right and the body was upside down.

**Fix.** Turn v where the array is read, so that everything in the program has one convention, not in the writer.

**Check.** Take the colour at each point and at its mirror point on the other side of the body: on a symmetrical paint they agree only the right way up. No engine and no picture needed. And look at the bare body beside its accepted picture before it is dressed.
