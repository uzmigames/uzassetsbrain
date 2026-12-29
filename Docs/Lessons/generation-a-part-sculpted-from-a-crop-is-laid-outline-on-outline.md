<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-a-part-sculpted-from-a-crop-is-laid-outline-on-outline",
 "title": "A generator completes what a crop cuts off: a part sculpted from a crop of the concept is laid on the model outline on outline inside the crop, never box on box",
 "stages": ["generation", "fit"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "outline of the laid sculpture on the outline in the picture, counted inside the window of the crop only"},
  {"check": "visual", "cost": "cheap", "scope": "the laid sculpture with the model from the front, the side, behind and above, the far side included, before anything is built on it"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A generator completes what a crop cuts off: a part sculpted from a crop of the concept is laid on the model outline on outline inside the crop, never box on box

**Symptom.** The mane of a horned quadruped was sculpted by a local image-to-3D generator from a crop of the three-quarter concept (head and neck) and had to be laid on the approved high. Laid box
on box, the outline of the sculpture agreed with the outline in the crop by .68.

**Cause.** The generator does not stop where the crop stops: it closes the neck and whatever else the crop cut through. The box of the sculpture is therefore not the box of the crop. The concept also
shows the head turned, so the scale of the sculpture differs from the scale in the picture by about 1 / cos of that turn.

**Fix.** In the picture first: outline on outline, counted inside the window of the crop only (.68 became .91). Then in 3D, head and neck against the approved model, with starts at several turns of
the head and nearest points counted both ways: a single start settles in the nearest wrong turn.

**Check.** The agreement of the outlines inside the crop, as a number; then the laid part with the model from four sides and from above, before anything is built on it.

**Limit.** The 3D fit was measured and not looked at from every side. It is weak where concept and approved model differ: the approved horns stood steeper than the drawn ones, and the mane sat lower
against them. The far side and the front of the sculpture were not looked at, and its crown turned out much too narrow across the head, which a three-quarter picture does not show
([hair-a-mass-carries-its-crown-only-under-a-broad-roof](hair-a-mass-carries-its-crown-only-under-a-broad-roof.md)). What such a sculpture does give, at 1024 from a crop: the locks as relief,
enough to read the run of the locks as a field of directions over the mass; not the hair itself.
