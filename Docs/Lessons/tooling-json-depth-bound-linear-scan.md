<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "tooling-json-depth-bound-linear-scan",
 "title": "Bound JSON nesting with one linear scan before a plain parse; nlohmann's parse callback is 44 times slower",
 "stages": [
  "tooling"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "time of one job on a grid of 32,768 triangles, through the service and direct"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-24"
}
LESSON_JSON_END -->
# Bound JSON nesting with one linear scan before a plain parse; nlohmann's parse callback is 44 times slower

**Symptom.** One `asset.inspect` job took 4.3 s through the service against 0.35 s direct. The glTF importer accepted 100,000 nested arrays and took 8.6 s.

**Cause.** The service bounded the nesting with the parse callback of nlohmann/json: on a report of 8 MB it took 3.2 s against 73 ms for a plain parse. The tokenizer of cgltf has no bound on the depth and grows faster than linearly.

**Fix.** Scan the text once (brackets outside strings) and refuse deep input, then parse plainly. glTF/GLB: at most 64 levels in the JSON chunk; job documents: 32. Result: 0.63 s per job, and the deep file is refused at once.

**Check.** The time of the same job through the service and direct, and a deeply nested file in the tests.
