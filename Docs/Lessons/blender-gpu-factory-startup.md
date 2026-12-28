<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "blender-gpu-factory-startup",
 "title": "Under --factory-startup, scene.cycles.device = 'GPU' renders and bakes on the CPU: set the compute device type first",
 "stages": [
  "bake",
  "render",
  "rig"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "the device recorded by the tool (render_device in rom-report.json, device in the AO bake report): OPTIX or CUDA when --gpu is given"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-13"
}
LESSON_JSON_END -->
# Under --factory-startup, scene.cycles.device = 'GPU' renders and bakes on the CPU: set the compute device type first

**Symptom.** A tool set only `scene.cycles.device = 'GPU'`, and every headless tool starts Blender with `--factory-startup`. A gate of 33 poses x 4 views (Cycles, 256 samples, 1200 px) would have taken one to two hours.

**Cause.** Factory settings leave the Cycles add-on's compute device type at NONE. With no GPU device enabled, Cycles silently falls back to the CPU whatever the scene's device says.

**Fix.** `use_gpu()` in `Pipeline/archive/blender/render/blender_render_standard.py`: set `preferences.addons['cycles'].preferences.compute_device_type` to OPTIX (else CUDA), call `get_devices()`, enable the devices of that type, then set the scene's device; it returns the device used, which the tools record. Measured: the gate's 132 renders in about 3 minutes on an RTX 4090 (OPTIX).

**Check.** The recorded device in the tool's report.
