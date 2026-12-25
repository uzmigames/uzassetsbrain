# B/C validator lessons

1. **An approved appearance is not a density positive control.** The tunic pilot
   carries an explicit failed production UV gate and legacy 10.24 px/cm UV. Requiring
   that unchanged asset to pass a new 30 px/cm spec is an acceptance-spec conflict.
   Keep the visual approval and measured technical failure separate. Never tune the
   required density to fit the positive control.

2. **AO darkness is not a ray result.** The hat crown spot is confirmed with an
   independently repeated projection; dark band/buckle hits remain occlusion. Keep
   AO and normal ray recipes separate. The old AO source has exact vertex, triangle
   and per-corner UV correspondence to the copied production low, but slightly
   different corner normals; report that limit instead of claiming byte-identical
   reproduction of the historical ray field.

3. **Diagnostic input binding is not historical bake provenance.** Source copies,
   hashes and map equality establish the measured dataset. Only a bake-time receipt
   binds the exact high, evaluated low/UV/basis and maps for production release.
   Missing raw/stages/high provenance remains pending even when a numerical metric
   passes. No boolean assertion can release lineage.

4. **Preserve PNG precision and row origin.** Pillow's RGB16 path can reduce normals
   to 8-bit. The private Blender adapter exports float32 arrays in bottom-origin UV
   order; declared PNGs use top-origin order. Refuse unsupported native precision
   rather than letting quantization or row inversion masquerade as bake defects.

5. **Use saved coverage and exact corner tuples.** The high-hole regression proves
   centre misses separately from conservative edge extension. Reusing the original
   auditor and baker avoids a second, subtly different overlap/coverage rule. Test
   shared-vertex folds, mirrored TBN, rotated seam frames and changed UV receipts.

These lessons stay inside the task's permitted `Pipeline/qa/` write scope. No shared
lesson cards or skills were edited by this scoped job.
# G2 contract lessons

1. The 30 px/cm authoring floor applies to every surviving low surface. A large
   garment needs enough material/UDIM sets; `visible=false`, global averages or
   inherited artistic approval cannot exempt low-density regions. Report the
   area-derived 4K budget before unwrapping, with the assumed target occupancy.
2. UV partitioning must check every corner and continuous island boundary, not
   only a triangle centroid. Otherwise a face or chart straddling UDIM tiles can
   disappear from overlap, padding or map coverage checks. Keep cross-set normal
   seams and bind every receipt to its exact material/tile selector. Check named
   regions before partitioning: an empty region inside one set is expected, but a
   globally unmatched declaration must fail instead of disappearing silently.
3. Intentional high omissions require named geometric declarations. A centroid
   box test or three isolated nearest-cover vertex hits can excuse visible area
   across a gap. Select whole high triangles conservatively, retain shared visible
   boundary vertices, and report the union area without double-counting labels.
4. Count intersection classes separately. Coplanar overlap and zero-length contact
   remain evidence; positive visible crossings alone consume the default failing
   budget. Covered classification must certify the complete crossing segment,
   including intervals spanning several high triangles, not one sampled midpoint.
5. Blender cannot library-load its currently open saved file. The first G2
   integration fixture reached this guard after export. Reset the private scene
   with factory settings before readback; the corrected test checks both actual
   adapter metadata and complete declared/undeclared A0 cap verdicts.

