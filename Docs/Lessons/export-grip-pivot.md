<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-grip-pivot",
 "title": "Hand equipment is exported with the pivot at the grip; head equipment, at the centre of the opening",
 "stages": [
  "export",
  "fit"
 ],
 "archetypes": [
  "hand-accessory"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "reimport the GLB: origin at the grip centre (on the piece's axis), piece axis along glTF +Y toward the tip or head, front at +Z, identity transform, metres; per-corner normals consistent with the faces as in the previous version"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "render with a marker at the origin: it falls in the middle of the handle; in the hand, the piece goes in with only t = palm point and q = hand orientation"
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
# Hand equipment is exported with the pivot at the grip; head equipment, at the centre of the opening

**Symptom.** A staff had its origin at the foot, a wand lay along the X axis with its origin in the middle, a book had it at its centre. Putting each one in a hand needed its own computed offset, and that offset did not work for another character.

**Cause.** Origin and axis came from modelling the piece, not from its use.

**Fix.**
- *Hand:* origin at the grip centre, on the piece's axis, and the axis along +Z Blender / +Y glTF toward the working end. A staff: the middle of its grip. A short wand: the middle of the handle. A book: 1 cm inside the spine, at half height, standing upright.
- *Head:* the equipped size already applied, and the origin at the centre of the opening, where a hat rests on the head.
- *All:* front at −Y Blender / +Z glTF and identity transform.
- Each change makes a new version by a rigid move (shape, UV, normals and texture identical), with [equip_pivot.py](../../Pipeline/archive/blender/assembly/equip_pivot.py).

**Check.** The per-corner normals still agree with the faces as in the version before; the marker at the origin falls in the middle of the grip; each item goes in with `t` = palm point and `q` = hand orientation.

**Limit.** The final fit depends on the hand socket of the rig. In an A-pose the hand sits lower than in use, so a long staff seems to pass through the floor or the palm there: judge it in a holding pose.
