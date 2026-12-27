<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "painting-material-mask-from-high-thickness",
 "title": "Separate materials on the high by thickness and bake the ID; never label the low by position boxes",
 "stages": [
  "painting",
  "bake"
 ],
 "archetypes": [
  "hand-accessory",
  "cloth-tunic"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "the high with its labels as colours and the thickness in bands, in a close-up of each junction next to the reference crop, before the ID is baked"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "after the ID bake, the share of each mask changed when the label changed; identical shares mean that an old high was baked"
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
# Separate materials on the high by thickness and bake the ID; never label the low by position boxes

**Symptom.** On a lantern, an iron post showed leather and a cloth was cut diagonally where cloth, leather lashing and post meet.

**Cause.** The material was given on the **low** by boxes of height and distance. The reduced low fuses cloth, lashing and post into one surface, and one triangle crosses all three. A box round the post on the high failed as well: the generated post is not a centred box.

**Fix.**
1. **Thickness on the high.** For each vertex a ray goes inward along the normal, and the distance to the next surface is the thickness (`Pipeline/creature/thickness_blender.py`, `Pipeline/archive/blender/painting/high_thickness_map.py`). Here: cloth under 2.2 mm, hinges and bars 6-15 mm, the solid post with its lashing over 15 mm.
2. **Label on the high.** Cloth = thin; leather = the solid stretch in the band of the lashing, plus the grip; iron = the rest. A small island surrounded by one label takes that label.
3. **Bake the ID** from the colours of the high and split it into masks by the colours measured in the baked map, not by those of the script: a colour-space conversion may have changed them.

**Check.** Each junction in close-up beside the reference. After a change of the label the shares of the masks must change; a bake tool may keep an old high in its cache under the same file name.
