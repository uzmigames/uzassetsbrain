<!-- LESSON_JSON_BEGIN
{
 "schema": 2,
 "id": "operation-substance-painter-by-script",
 "title": "Substance Painter driven by script: seven ways in which \"done\" was not done",
 "stages": [
  "operation",
  "painting",
  "export"
 ],
 "archetypes": [],
 "cause": "confirmed",
 "fix": "pending",
 "checks": [
  {
   "check": "manual-measurement",
   "cost": "cheap",
   "scope": "hash of the exported maps against the round before: it has to change when the stack changed"
  },
  {
   "check": "visual",
   "cost": "cheap",
   "scope": "path of the open project, unsaved state, and a picture taken now, before save, export or render"
  }
 ],
 "rule": null,
 "sources": [],
 "recurrences": 1,
 "status": "active",
 "author": "UzAssetsBrain",
 "date": "2026-12-26"
}
LESSON_JSON_END -->
# Substance Painter driven by script: seven ways in which "done" was not done

For who still paints there; the route of this repository is UzPainter. Seen with version 12.1.

| Seen | Cause | What to do |
|---|---|---|
| A fill made by script comes out white | `active_channels` set after `set_source` puts the sources back to their defaults | switch the channels on first, then set the colours; read both back |
| Maps equal byte for byte to the round before, although the stack changed | addresses of resources belong to the open session; after closing and opening they are dead, and a filter on the output hid the error | look every resource up in the open project and import it again when it is not there; never filter the output for success only |
| A bake on the old mesh | the status of an older job was read; a backup that existed had blocked the reload | follow the `job_id` of this reload, and look at the mesh in the project afterwards |
| Resources missing after a crash | addresses kept outside were taken as proof that the file held them | open the saved file and check what is in it; only then import again |
| An old camera, or a black picture | the picture was taken before the change was applied, or by a method that cannot see Vulkan | wait for the change in a call of its own, then take a live picture; the value of a list box proves nothing |
| "Preset environment is not available" | the preset points to a picture in another project | import the HDRI into this project first, then apply the preset with its new address |
| A crash while layers change, or a render mode that stops the computing | two sessions used one window; the Iray mode pauses the engine | one user at a time, and the edit mode before saving, exporting or rendering |

**Not proved.** The program closed once while it exported a virtual map `Mixed_AO`; without that entry the same project exported well. Deliver the baked occlusion itself.
