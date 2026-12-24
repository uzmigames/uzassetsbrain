<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-unreal-59-package-refusals",
 "title": "Physics asset, blend spaces and import from Python in Unreal 5.9: five refusals and their fixes",
 "stages": [
  "engine"
 ],
 "archetypes": [
  "tailed_biped"
 ],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "ue_creature_live.py: live.json with no failure, the ragdoll sheet looked at"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-22"
}
LESSON_JSON_END -->
# Physics asset, blend spaces and import from Python in Unreal 5.9: five refusals and their fixes

**Symptom.** The package step of a creature stopped, or passed with something missing.

**Cause.** Five separate limits of the engine and its Python, one per row.

**Fix.**

| What was refused | Cause | Fix |
|---|---|---|
| `Cannot compile material: no renderer` in the import | the import ran with `-NullRHI` | `-AllowCommandletRendering` in its place |
| `unreal has no attribute 'SkeletalBodySetup'` when the bodies get their friction | the class is not exposed to Python | `set_body_physical_material` of the Physics Asset Editor subsystem |
| `Y=90.140 lies outside axis 1 [0, 90.14]` in a blend space | the axis end is a rounded float | `AXIS_SLACK`, a thousandth added to both ends |
| nothing: the sockets of the rig (rider, mouth) were simply not there | the export carries only bones with skin | the job `sockets` of `Pipeline/engine/ue_creature_live.py`, from `rig-report.json` |
| no mesh found by the package step | `engine_check.py` imports into `/Game/<Name>/Checks/<tag>` | the job `import` of `ue_creature_live.py`, which fills the folders of the creature |

**Check.** One failing step hides the next ones (no Blueprint, so no ragdoll and no idle test). Run the steps as separate jobs of `ue_creature_live.py` and read `failures` first. Compiling is not enough: look at the ragdoll sheet and run `ue_gait_live.py`.
