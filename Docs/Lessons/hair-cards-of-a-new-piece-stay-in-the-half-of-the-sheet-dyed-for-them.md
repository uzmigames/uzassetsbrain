<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "hair-cards-of-a-new-piece-stay-in-the-half-of-the-sheet-dyed-for-them",
 "title": "A colour variant dyes only a part of the hair sheet: cards of a new piece have to lie in the part that is dyed for them",
 "stages": ["geometry", "painting"],
 "archetypes": ["quadruped"],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {"check": "manual-measurement", "cost": "cheap", "scope": "the script that lays the cards ends with an error if a card has v over 0.5"}
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-28"
}
LESSON_JSON_END -->
# A colour variant dyes only a part of the hair sheet: cards of a new piece have to lie in the part that is dyed for them

**Symptom.** A new short mane was to be worn with every coat colour of the animal, on the same hair sheet as the long hair.

**Cause.** The short cells of the sheet lie in its lower half, and the dye of every coat writes the tail colour over that half.

**Fix.** The short cards go on the outer half of long cells in the upper half of the sheet.

**Check.** The script ends with an error if a card has v over 0.5.

**Limit.** Which half is dyed, and from which side v is counted, belong to this sheet. Read them from the dye step of the sheet in hand.
