<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "rig-pose-coupled-converging-fingers",
 "title": "Hand pose by optimization: DIP coupled to PIP and fingers converging on the scaphoid; free joints give a fan and a claw",
 "stages": [
  "rig"
 ],
 "archetypes": [
  "humanoid"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "closes of the hand from 8 sides and from below: neighbouring fingers parallel when closing, tips pointing at the base of the thumb, no fan, no finger bent sideways or through its neighbour"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "power grip: palm and proximal/middle phalanges on the handle (distance to the real surface), no bone inside the item; contact by the fingertip pad alone is not a grip"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-10"
}
LESSON_JSON_END -->
# Hand pose by optimization: DIP coupled to PIP and fingers converging on the scaphoid; free joints give a fan and a claw

**Symptom.** A hand optimizer met its numbers (each finger 0.2-1 mm from the handle, no bone inside the item, knuckles at the position of the reference), but the fingers were spread in a fan, each bent another way, and the handle was held by the tips with the palm 34 mm away: a claw, not a fist.

**Cause.** Each joint was a free parameter with weak priors. The optimizer used that freedom to meet contact and image position with combinations no human hand makes. "Contact per finger" was already satisfied by a fingertip.

**Fix.**
- Per finger only three parameters: flexion of the MCP, flexion of the PIP and spread. The DIP is tied to the PIP by the ratio measured per finger in a CT study (Shimawaki 2019, table 2), at the diameter of the grip.
- Flexed fingers converge on the scaphoid tubercle: with MCP and PIP flexed the tips point at it. This is the clinical test of rotational alignment.
- Neighbouring fingers do not pass through each other, and flexion varies smoothly from the index to the little finger.
- Power grip: the proximal and middle phalanges of each finger and the palm sit on the handle, not just the tip.

**What finally solved it.**
- **Separate the shape of the fist from its position in the image.** Solving fingers, contact and image targets together still gave a claw. The fist is solved on the hand alone, with anatomy and contact only; the image only orients arm and hand and picks the tilt of the handle in a sweep.
- **Read the fist in the reference at 6×.** The row of knuckles that had been taken for the PIP was the DIP.
- **Check with exact triangle crossings on the deformed mesh.** Clearances on samples or proxies had let through 210 pairs of hand and book and 86 of thumb and index.
- A mirrored hand has the sign of its flexion turned round: use anatomical limits there. A supporting hand is laid on the surface, without the optimizer.

**Check.** The two checks above. The ratios and limits are in `Pipeline/rig/grip_angles.py`; the solver around them has to be written for your own hand.

**Limit.** There are no angle data for the thumb in a closed fist; it follows the tip seen in the reference and the contact.

References: Shimawaki et al. 2019 (https://pmc.ncbi.nlm.nih.gov/articles/PMC6339738/); clinical sign of convergence on the scaphoid (https://www.orthobullets.com/hand/6008/physical-exam-of-the-hand).
