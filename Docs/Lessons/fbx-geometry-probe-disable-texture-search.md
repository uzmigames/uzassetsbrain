<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "fbx-geometry-probe-disable-texture-search",
 "title": "Disable texture search in geometry-only FBX probes",
 "stages": [
  "tooling",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "a marker printed and flushed after export, after import and after the check, so that a later render is not mistaken for a stuck importer"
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
# Disable texture search in geometry-only FBX probes

**Symptom.** The reimport of an FBX in Blender with default options did not finish within the time box of the check, after an export that took 1.14 s.

**Cause.** The importer searches the disk for textures by name and builds the animation. The paths of the preview textures did not exist. Which of the two options costs the time was not measured apart.

**Fix.** For geometry and rig round trips, import with explicit flags. A new Blender process read the same file in 1.48 s:

```python
bpy.ops.import_scene.fbx(
    filepath=path,
    automatic_bone_orientation=False,
    use_custom_normals=True,
    use_image_search=False,
    use_anim=False,
)
```

**Check.** Flush a marker after the export, after the import and after the verification: they show which step is slow.

**Limit.** This checks neither textures nor animation; test those apart when they matter.
