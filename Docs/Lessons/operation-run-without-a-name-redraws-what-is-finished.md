<!-- LESSON_JSON_BEGIN
{
  "schema": 2,
  "id": "operation-run-without-a-name-redraws-what-is-finished",
  "title": "Operation: a run without a name draws finished pictures again",
  "stages": ["operation", "render"],
  "archetypes": [],
  "cause": "confirmed",
  "fix": "validated",
  "checks": [
    {"check": "manual-measurement", "cost": "cheap", "scope": "a script that writes results is started without a name in a folder that holds finished ones: it has to stop and name the option that allows it"}
  ],
  "rule": null,
  "sources": [],
  "recurrences": 1,
  "status": "active",
  "author": "UzAssetsBrain",
  "date": "2026-12-27"
}
LESSON_JSON_END -->

# Operation: a run without a name draws finished pictures again

**Symptom.** A script that draws the pictures of a set was started with the creature alone, to try something else. It drew all pictures of the list again, over accepted ones that were in no version control.

**Cause.** Without a name the script took "all", and all includes what is finished. The shortest command was the one that destroys most.

**Fix.** Without a name the script looks at what exists and stops before the first change, with the list of what it would draw again and the two ways on: the names that are meant, or an option that says "all" on purpose (`--all`). A named result is written again without a question, and a run where nothing exists goes through.

**Check.** Start it without a name in a folder with a finished picture: it ends with an error, the bytes of the picture are the same, the option is named in the message. A test holds the three cases: refused, allowed, nothing there yet.

**Limit.** It protects from a careless start, not from a wrong name. Accepted results still belong into version control or a second place.
