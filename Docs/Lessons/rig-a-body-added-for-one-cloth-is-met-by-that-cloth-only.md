<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-a-body-added-for-one-cloth-is-met-by-that-cloth-only",
 "title": "A collision body added for one cloth makes another one leap: it says for whom it is",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "cloth-tunic",
  "plate-armour"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "leaps of the sheets that were not meant to change, before and after a body is added, also in the saddle: `Pipeline/rig/cloth_leaps.py`"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2027-01-01"
}
LESSON_JSON_END -->

# A collision body added for one cloth makes another one leap: it says for whom it is

**Symptom.** Capsules were added on the shoulders for a mantle. The approved cape under it, which nobody had touched, then leapt four times as often in the saddle (110 against 26 in 120 ticks) and was the same as before on foot.

**Cause.** A cloth that names no bodies meets all of them. The cape is laid out behind him when he sits, and there it ran against the capsule of the lower shoulder plates.
A capsule for the scabbard, added at the same time, cost the cape a sixth more leaps at a run and still did not keep the scabbard inside it. Found by taking the bodies out one at a time.

**Fix.** A body carries a mark (`named_only`) and is met only by a sheet that names it. The cape is again the same as before to the last leap. A body that does not do what it was added for is taken out.

**Check.** After a body is added, the count of the other sheets is exactly the old one, on foot and riding. Program and data with a new key go together: an older program does not know the mark and shows the fault again.
