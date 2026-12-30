<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "render-a-trial-in-the-shared-cache-gets-the-old-maps",
 "title": "A trial piece in the cache of the finished sets is newer than the delivered one, so it stays there and is drawn with the old maps",
 "stages": ["render", "operation"],
 "archetypes": ["props"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "a crop of every prop that was changed that day, in the first picture of a set, beside the prop's own preview"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-30"
}
LESSON_JSON_END -->
# A trial piece in the cache of the finished sets is newer than the delivered one, so it stays there and is drawn with the old maps

**Symptom.** In a series of photographs the candles were black and broken, though the delivered candles and their preview were whole. Nobody had touched the set.

**Cause.** The script that looks at a trial had written its packed mesh into the folder from which the finished sets are built. A set packs a piece again only when the delivered file is newer than the packed one. The trial was newer, so it stayed; its UV belonged to a new layout and its maps came from the delivery, with the old layout.

**Fix.** A trial is packed into a folder of its own; only the delivered piece writes into the shared one. What a trial left there is packed again from the delivery before the next picture.

**Check.** Before a series is released, crop every prop that was changed that day and lay it beside its own preview. Whole at the size of a thumbnail says nothing about it.
