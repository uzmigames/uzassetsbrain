<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-hair-tools-import-order-and-order-of-answers",
 "title": "Three slips in calling the hair tools cost a run each: the settling module comes before NumPy, a look needs lines or cards, and the clearing answers in its own order",
 "stages": ["tooling", "geometry"],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "points of hair lines inside the body by place along the line (root, second point, farther along) after every clearing, with the deepest in millimetres"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# Three slips in calling the hair tools cost a run each: the settling module comes before NumPy, a look needs lines or cards, and the clearing answers in its own order

**Symptom.** A script that used the hair tools stopped at once: numba refused the NumPy that was loaded. The look tool would not render a body alone. And after the clearing step a script printed
"moved 0" while 388 of 25,278 points lay inside the body: the clearing seemed not to work, and a round ended with that fault open.

**Cause.**
1. `Pipeline/hair/settle.py` brings the numba of the project and the NumPy that fits it. A script that imports NumPy, cv2 or scipy before it has another NumPy loaded already.
2. `Pipeline/hair/look.py` asks for `--lines` or `--cards` in every call.
3. `clear_of` in `Pipeline/hair/smooth_lines.py` answers the control points, how many lines it moved, and how many are still inside. The script read the last two the other way round: its "moved 0"
   was "still inside 0". Most of the points it counted were the given roots, which lie in the skin and are never moved.

**Fix.** Import the settling module, or a module that imports it, first. Give the look a file of lines also when only the body matters. Name the answers where they are read, and count the points
inside the body by place along the line: at the root, at the second point, farther along (369, 7 and 2 here, 3.7 mm at the deepest past the root). What then still lay inside past the root came from
the growing, not from the clearing: a line that slides over the skin while it grows leaves little for the clearing to do.

**Check.** The count by place after every clearing. A number that says "nothing moved" beside one that says "hundreds inside" is read again before it is believed.

**Limit.** Not looked for: why the look needs lines for a body alone, and whether the order of the imports can be taken out of the caller's hands.
