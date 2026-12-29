<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "export-look-at-every-picture-before-a-package-leaves",
 "title": "A check of names does not see what a picture shows: look at one sheet of all pictures before a package leaves",
 "stages": [
  "export",
  "operation"
 ],
 "archetypes": [
  "all"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-visual",
   "cost": "cheap",
   "scope": "one contact sheet of every picture in the list of the package, before packing: photographs from the internet, pictures of other games, unreleased work"
  },
  {
   "check": "manual-measurement",
   "cost": "expensive",
   "scope": "the package unpacked in a place of its own: every file equal by hash, every engine asset loads in an empty project"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-29"
}
LESSON_JSON_END -->
# A check of names does not see what a picture shows: look at one sheet of all pictures before a package leaves

**Symptom.** The originals of a finished animal were packed for somebody else. The check for keys, accounts, absolute paths, names of other creatures and foreign clips passed. In the package lay about twenty files too many, among them photographs from the internet and pictures of another game that had served as comparison.

**Cause.** The check reads names, paths and text. A comparison picture with a harmless name in the scratch folder of the animal looks to it like work of our own.

**Fix.**
- Make one contact sheet of every picture in the list, look at it, and take the foreign ones out by path; then pack.
- Keep comparison pictures from outside in one folder with a clear name from the first day, and shut that folder out of every package.

**Check.** After packing, unpack into an empty place, compare every file by hash, open the engine assets in an empty project and look at them. An engine file that is only for the editor may be missing from the asset register: it is missing only when loading the package by its name fails too.

**Limit.** The sheet shows pictures only. Foreign meshes and sounds need their source written down when they come in.
