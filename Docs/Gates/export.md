# Checks: export

`Pipeline/engine/engine_export_stage.py` and `Pipeline/engine/final_delivery_stage.py` write what is delivered.

What went wrong here before, and how to see it in time. The cheap checks come first; an expensive one is run only when what it depends on has changed. The card holds the cause and the cure. A new card adds its line here.

| Cost | How | What to look at | Card |
|---|---|---|---|
| cheap | measure | Compare the file/object/UVMap, transforms, triangulation and source of the bake/masks with the current round's dependencies. | [bake-invalid-when-mesh-or-uv-changes](../Lessons/bake-invalid-when-mesh-or-uv-changes.md) |
| cheap | measure | imported static mesh bounds in cm against the asset height | [engine-single-project-preview](../Lessons/engine-single-project-preview.md) |
| cheap | measure | height of the pelvis on the first key of every exported FBX against the same clip in the .blend; loops in the air have the same height as the hover they join | [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md) |
| cheap | measure | paths, hashes and rounds of the paint project, .blend, maps, GLB/FBX and review pictures in the manifest | [export-coherent-round](../Lessons/export-coherent-round.md) |
| cheap | measure | reimport the GLB: origin at the grip centre (on the piece's axis), piece axis along glTF +Y toward the tip or head, front at +Z, identity transform, metres; per-corner normals consistent with the faces as in the previous version | [export-grip-pivot](../Lessons/export-grip-pivot.md) |
| cheap | by eye | render with a marker at the origin: it falls in the middle of the handle; in the hand, the piece goes in with only t = palm point and q = hand orientation | [export-grip-pivot](../Lessons/export-grip-pivot.md) |
| cheap | measure | bounding box in metres, scene unit/scale_length, matrix/scale and export/reimport axes against the size in the contract and the reference | [export-physical-scale-of-source](../Lessons/export-physical-scale-of-source.md) |
| cheap | measure | import the skeletal FBX in Unreal (headless, Interchange) and read the reference pose: root local transform identity with scale 1; pelvis, head, hands and feet at the Blender rest positions mapped (x, -y, z) x 100 within 0.05 cm | [export-skeletal-fbx-root-scale](../Lessons/export-skeletal-fbx-root-scale.md) |
| cheap | measure | a marker printed and flushed after export, after import and after the check, so that a later render is not mistaken for a stuck importer | [fbx-geometry-probe-disable-texture-search](../Lessons/fbx-geometry-probe-disable-texture-search.md) |
| cheap | measure | engine_export_stage.py lods: triangles under the target and largest distance under the limit of each level | [low-one-lod-maker-per-level](../Lessons/low-one-lod-maker-per-level.md) |
| cheap | measure | after each export: the file exists, size > 0, the right object, new maps (hash different from the previous round when the paint changed) | [operation-background-paths-and-saving](../Lessons/operation-background-paths-and-saving.md) |
| cheap | measure | used texels with AO < 0.02 grouped into spots and crossed with the coverage of the normal bake and the distance to the high; hidden faces, ray misses and real holes of the high told apart | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| cheap | measure | the same view under ref_match with Specular IOR Level 0 (diagnostic only): RGB median, L p10/p50/p90 and saturation per region against the normal render and the reference; if the albedo matches without specular, the veil is the cause | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | by eye | reference beside render: the felt reads as saturated and matte, with no grey film on the areas facing the light | [painting-felt-specular-veil](../Lessons/painting-felt-specular-veil.md) |
| cheap | by eye | re-import the exported GLB in Blender and render the same raking-light close as the source low with its baked normal map; the two must match | [preview-normal-map-colour-managed-reencode](../Lessons/preview-normal-map-colour-managed-reencode.md) |
| medium | measure | every corner normal/tangent/bitangent is finite and non-zero; the TBN rank and handedness; no coincident faces with opposite winding | [bake-per-corner-normals-tbn](../Lessons/bake-per-corner-normals-tbn.md) |
| medium | measure | compare UV per corner with (u,v) pairs, cyclic rotation and the same winding; do not use np.sort(axis=0) | [bake-per-corner-normals-tbn](../Lessons/bake-per-corner-normals-tbn.md) |
| medium | by eye | Movie Render Queue frames of each Preview level (front, three-quarter, back) through a temporary spawnable-camera sequence | [engine-single-project-preview](../Lessons/engine-single-project-preview.md) |
| medium | measure | engine_check.py on the delivered FBX files: bone positions of every clip, not only their rotations | [export-clip-keeps-the-place-of-the-clip-before](../Lessons/export-clip-keeps-the-place-of-the-clip-before.md) |
| medium | measure | bytes and native pixels of two exports against the delivery frozen by hash; identity told apart from equivalence | [export-maps-native-precision](../Lessons/export-maps-native-precision.md) |
| medium | by eye | framing and position after the round trip, without compensating with the camera | [export-physical-scale-of-source](../Lessons/export-physical-scale-of-source.md) |
| medium | measure | reimport the exported copy and compare geometry, UV per corner, triangulation, normals and microfaces with the saved source | [export-round-trip-normals-microfaces](../Lessons/export-round-trip-normals-microfaces.md) |
| medium | by eye | every input of the piece has a durable copy before any cleanup; nothing in a record points into a scratch folder | [operation-recovery-before-cleanup](../Lessons/operation-recovery-before-cleanup.md) |
| medium | measure | regenerate the whole chain only from durable files and compare byte by byte with the outputs in use before deleting the caches | [operation-recovery-before-cleanup](../Lessons/operation-recovery-before-cleanup.md) |
| medium | by eye | ref_match render and unlit BaseColor: no dark spot where the AO missed; folds, joints and stitching have definition even without directional light | [painting-ao-ray-misses-and-definition](../Lessons/painting-ao-ray-misses-and-definition.md) |
| medium | by eye | the normal input of the material traced back to its maps and round; clay with and without the fine relief under a fixed light | [painting-height-in-normal-only-once](../Lessons/painting-height-in-normal-only-once.md) |
| medium | by eye | texels per size of the detail, filtering, direction and projection, and mips at the delivery resolution, in close-up and at viewing distance | [painting-texels-projection-resolution](../Lessons/painting-texels-projection-resolution.md) |
