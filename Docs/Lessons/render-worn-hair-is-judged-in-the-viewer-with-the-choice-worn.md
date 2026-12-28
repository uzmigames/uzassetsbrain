<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-worn-hair-is-judged-in-the-viewer-with-the-choice-worn",
 "title": "Hair that belongs to a skin is judged in the viewer with that choice worn",
 "stages": ["render", "qa"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "visual", "cost": "cheap", "scope": "pictures of the viewer with the choice worn and with nothing worn: the piece shows in the first and the hair it replaces in the second"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# Hair that belongs to a skin is judged in the viewer with that choice worn

**Symptom.** A short mane worn with an armour replaces the loose mane. The tool that pictures hair cards alone wants a packed map of occlusion, roughness and metal, and these hair sheets have none.

**Cause.** The piece is a choice of the viewer: what shows depends on what is worn. A picture of the cards alone does not show the armour they stand behind, nor that the loose hair is gone.

**Fix.** The pictures come from the viewer's own screenshot command with the choice named (`UzCatalog.exe --screenshot --wear "choice=label"`).

**Check.** Worn: the loose mane is gone and the new one shows. Nothing worn: the other way round. Look at stand, walk, gallop, graze and rear for hair through plates.
