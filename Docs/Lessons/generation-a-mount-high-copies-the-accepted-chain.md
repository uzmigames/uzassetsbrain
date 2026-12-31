<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "generation-a-mount-high-copies-the-accepted-chain",
 "title": "A mount high copies the accepted chain: the same clean, then the mesh look after the part is placed",
 "stages": [
  "generation"
 ],
 "archetypes": [
  "quadruped"
 ],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the clean line matches the accepted mount high chain, with no --closed, and the pictures are mesh_look.py after place"
  }
 ],
 "rule": "Docs/Rules/References-and-High.md",
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# A mount high copies the accepted chain: the same clean, then the mesh look after the part is placed

**Symptom.** A mount head was cleaned with the plate flag `--closed`, and the open jaw was looked at with a picture script written for that turn.

**Cause.** The plate queue keeps inner walls because those pieces are cut and joined as armour. A creature does the opposite on purpose: `clean.py` without `--closed`, then `close_slits.py` on the eyes, the nostrils and the mouth, then `mesh_look.py` once the part is placed. That chain already exists for the accepted mount, and the next quadruped copies it.

**Fix.** Stop the plate clean before it writes a mesh. Run `clean.py --resolution 1536 --triangles 3000000` on the head. Do not write a new look. The pictures wait until `mesh_look.py` runs after place, as in the accepted mount's `Docs/analysis/high/scripts/high_chain.sh`.

**Check.** Before a clean or a picture of a mount, the command is that line. `--closed` is a plate piece. A new script that draws the mesh is not the look.
