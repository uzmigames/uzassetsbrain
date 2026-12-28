<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-invalid-when-support-changes",
 "title": "When the support changes, the fit of the piece resting on it becomes invalid",
 "stages": [
  "fit"
 ],
 "archetypes": [
  "leather-strap-belt",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "manifest check: the sha256 of the file with the role \"support\" is still the recorded one; if not, the fit gate reopens"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 3,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-09"
}
LESSON_JSON_END -->
# When the support changes, the fit of the piece resting on it becomes invalid

**Symptom.** Chest straps floated in the air.

**Cause.** They had been built on a version of the tunic that was later rejected and that sat up to 58 mm in front of the approved one. When the tunic went back to the approved version, nobody reopened the fit of the straps.

**Fix.** Write down, with every fit, which support file it was made on, with its sha256. If the support changes, the fit gate of the pieces resting on it reopens. Reopening does not mean redoing the whole piece: if placing it again or cutting the coverage solves it without changing the shape, that is enough.

**Check.** Compare the hash of the support that is in the assembly with the one written down for each piece that rests on it. If they differ, the fit is reviewed before any other stage.

**Seen again on a clothed character.** A cape was generated and fitted again after the fits of tunic and pants had passed, and a stale cut stayed on the sleeves while the layers crossed. Every fit that changes a layer others touch reopens the covered cuts that depend on it; the whole assembly is then audited in one flat-colour scene ([assembly-flat-colour-overlap-audit](assembly-flat-colour-overlap-audit.md)).

**Seen again with weights.** A piece that takes the weights of a cloth, made by another worker, is stale when those weights change. The page of the piece names the file of the weights and its time.
