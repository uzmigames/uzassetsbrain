<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fit-a-lining-comes-through-its-cloth-when-a-net-carries-both",
 "title": "A lining comes through its cloth when a net carries both: fit one skin, by one smooth movement",
 "stages": [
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
   "cost": "cheap",
   "scope": "after every step that moves a worn garment: share of the picture in which a back lies in front (chest, sides, back, four views of the armpits, collar), against the generated model in the same views"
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
# A lining comes through its cloth when a net carries both: fit one skin, by one smooth movement

**Symptom.** A generated quilted robe was clean by itself. Put on the body it was full of small faults: dark specks at the armpits, by the closing and along the quilting. No count of holes named them.

**Cause.** The generated garment is a wall with two skins, cloth and lining, about 3 mm apart. The fitting net moves each of its cells by itself, and two skins that near get moves that differ by more than their distance: the lining lies in front of the cloth. Share of the picture that shows a back: generated model 0.0 %, after the net 5 to 7.6 % at the armpits and 2.8 % at the closing. The later step that lifts the garment out of the skin changed nothing of it. Evening the move along the mesh does not cure it, because cloth and lining are neighbours in space and not along the mesh.

**Fix.**
- Cloth and lining are told apart by regions: the room inside the garment's wall is closed on a grid, each point looks along its normal, the answer is evened over the surface and small patches follow their surroundings. Triangle by triangle it leaves holes.
- Only the cloth goes through the net. The net then says where the cloth goes, not the way of each point: its move is averaged in space by a bell of 3 cm and given to everything there, so that what lies near together keeps its order.
- The later moves (gathered into the cuff, pressed under the mantle) are evened the same way, by 1 cm.
- The lining stays only as a strip where one looks in: 3 cm at a hem under a belt, 12 cm at collar and sleeve ends. 3 cm at the collar still showed 1.3 % of backs there.

Result against the generated model: edges grown by more than 3 mm 0, triangles turned over 277 of 2,091,491, backs 0.00 % at chest, back, collar and the front of both armpits, 0.03 % at most behind them.

**Check.** The same views of the generated model and of the worn one side by side, backs in red with their share. A share that is zero in the generated model and not after the fit was born in the fit; the same count after every step names the step.

**Where it stops being true.** A garment that is seen from inside (an open coat, a hood) needs its lining: then the lining is made anew from the fitted cloth, moved inwards by the thickness, and not fitted beside it. A garment that has to change its shape within less than the bell loses that change.
