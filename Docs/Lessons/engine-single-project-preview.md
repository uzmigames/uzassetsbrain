<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "engine-single-project-preview",
 "title": "Unreal, one project for all assets: preview on the Basic template, verify with Movie Render Queue, import Blender FBX with real units and normals",
 "stages": [
  "export",
  "engine"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "validated",
 "checks": [
  {
   "check": "visual",
   "cost": "medium",
   "scope": "Movie Render Queue frames of each Preview level (front, three-quarter, back) through a temporary spawnable-camera sequence"
  },
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "imported static mesh bounds in cm against the asset height"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-10-12"
}
LESSON_JSON_END -->
# Unreal, one project for all assets: preview on the Basic template, verify with Movie Render Queue, import Blender FBX with real units and normals

**Symptom.** Building the first preview levels:
- lights written by script (key, sky, manual exposure) gave a poor scene;
- a character came in 100 times too large (174 m), then flat-coloured and faceted;
- headless checks misled: SceneCapture2D frames were blown out or dark, and `get_num_uv_channels` returned 0 even for the engine cube.

**Cause.**
1. The scripts invented lighting instead of using Unreal's Basic template.
2. The mesh stored centimetre values in Blender data (inherited from an Unreal FBX), and Blender's FBX exporter converts metres to centimetres on top of that.
3. The export used `mesh_smooth_type="FACE"` with flat faces; Interchange prefers smoothing groups over the normals in the file, so the mesh came out faceted.
4. The 4K textures were still compiling when the capture ran, so the material showed the lowest mip (the mean colour).
5. `-ExecutePythonScript` closes the editor as soon as the script returns, which cancels ticks and Movie Render Queue jobs. SceneCapture is not the viewport: no Lumen warm-up, no sky capture, separate exposure. In a NullRHI commandlet, render data (UV count) is not available.

**Fix.**
1. Preview = `LevelEditorSubsystem.new_level_from_template(path, "/Engine/Maps/Templates/Template_Default")` plus the character at the origin; no scripted lights (`Pipeline/engine/ue_preview.py`). A level somebody has edited by hand is never overwritten.
2. Export the FBX from metre geometry (`transform_apply` of a 0.01 scale), `mesh_smooth_type="OFF"` (normals only), and import through the Interchange pipeline with imported normals and MikkTSpace tangents. Check the bounds in cm.
3. Verify with Movie Render Queue launched with `-ExecCmds="py <script>"`, so the editor stays open, quitting from `on_executor_finished`. Use a temporary sequence with spawnable cameras and delete it afterwards.

**Check.** Movie Render Queue frames of each preview level: Basic sky, floor and light; the character textured, smooth and at its real height in cm.
