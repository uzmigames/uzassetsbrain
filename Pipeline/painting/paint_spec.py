"""Spec of the feature masks computed in 3D per texel on the low (stdlib only; shared by the Blender mask baker and its tests):
where a feature lies is decided on the body, never drawn in the UV.

Feature-mask spec (feature_masks_blender.py):
  {"low": "path/low.blend", "object": "Body_Low" (optional: first *_Low mesh), "materials": ["Bone"] (optional filter),
   "resolution": 4096, "out": "dir",
   "masks": [{"name": "hoof", "type": "height_band", "axis": "z", "from": 0.108, "to": 0.100},
             {"name": "broad", "type": "noise", "size_cm": 11, "lo": 0.36, "hi": 0.72},
             {"name": "hoof_cracks", "type": "combine", "op": "multiply", "inputs": ["cracks", "hoof"]}]}
  Types (positions in world metres, sizes in centimetres):
    height_band  axis, from, to: 0 at `from`, 1 at `to` (either direction)
    band         axis, lo: [0 at, 1 at], hi: [1 at, 0 at]: a slab with soft edges
    noise        size_cm, stretch [x,y,z] (1 = isotropic), detail, lo, hi: thresholded noise
    spots        size_cm (cell), radius (0-1 of the cell): round Voronoi spots
    cell_edges   size_cm, stretch, width [full, zero] (distance-to-edge units): crack lines
    material     names: 1 on faces with those material slots (legacy: slots before single-set consolidation)
    geometry_id  names: 1 on faces whose retained FACE INT id_layer is one of those legend names; needs the spec's
                 "id_manifest" (part_low_uv_blender.py --single-set id-manifest.json). The baker verifies the low's
                 face-ID and per-corner UV/ID hashes against the manifest before baking. Never painted colour.
    combine      op multiply|max|min|subtract, inputs: names of earlier masks
  Any mask may set "invert": true and "export": false (an intermediate used only by combine).
"""
MASK_TYPES = {
    "height_band": ("axis", "from", "to"),
    "band": ("axis", "lo", "hi"),
    "noise": ("size_cm", "lo", "hi"),
    "spots": ("size_cm", "radius"),
    "cell_edges": ("size_cm", "width"),
    "material": ("names",),
    "geometry_id": ("names",),
    "combine": ("op", "inputs"),
}
COMBINE_OPS = ("multiply", "max", "min", "subtract")


class SpecError(ValueError):
    pass


def _need(entry, keys, where):
    missing = [k for k in keys if k not in entry]
    if missing:
        raise SpecError(f"{where}: missing {missing}")


def blender_scale(size_cm):
    """Blender noise/Voronoi Scale over world metres for a feature of `size_cm` centimetres."""
    if size_cm <= 0:
        raise SpecError(f"size_cm must be > 0, got {size_cm}")
    return 100.0 / size_cm


def validate_masks(spec):
    _need(spec, ("low", "out", "masks"), "mask spec")
    if not spec["masks"]:
        raise SpecError("mask spec: no masks")
    seen = set()
    for m in spec["masks"]:
        where = f"mask {m.get('name', '?')}"
        _need(m, ("name", "type"), where)
        if m["type"] not in MASK_TYPES:
            raise SpecError(f"{where}: unknown type {m['type']}")
        if m["name"] in seen:
            raise SpecError(f"{where}: duplicate name")
        _need(m, MASK_TYPES[m["type"]], where)
        if m["type"] in ("height_band", "band") and m["axis"] not in ("x", "y", "z"):
            raise SpecError(f"{where}: axis must be x, y or z")
        if m["type"] == "band" and (len(m["lo"]) != 2 or len(m["hi"]) != 2):
            raise SpecError(f"{where}: lo and hi are [a, b] pairs")
        if m["type"] in ("noise", "spots", "cell_edges"):
            blender_scale(m["size_cm"])
        if m["type"] == "geometry_id" and "id_manifest" not in spec:
            raise SpecError(f"{where}: geometry_id needs the spec's id_manifest")
        if m["type"] == "combine":
            if m["op"] not in COMBINE_OPS:
                raise SpecError(f"{where}: op must be one of {COMBINE_OPS}")
            unknown = [i for i in m["inputs"] if i not in seen]
            if len(m["inputs"]) < 2 or unknown:
                raise SpecError(f"{where}: combine needs at least 2 earlier masks; unknown {unknown}")
        seen.add(m["name"])
    if not any(m.get("export", True) for m in spec["masks"]):
        raise SpecError("mask spec: nothing exported")
    return spec


def id_lookup(manifest, names):
    """Legend names -> retained integer IDs of a piece-id-manifest-v1; unknown names are refused."""
    if manifest.get("schema") != "piece-id-manifest-v1":
        raise SpecError(f"id manifest schema {manifest.get('schema')!r} is not piece-id-manifest-v1")
    by_name = {layer["name"]: layer["id"] for layer in manifest["layers"]}
    unknown = [n for n in names if n not in by_name]
    if unknown:
        raise SpecError(f"not in the id manifest legend: {unknown} (known {sorted(by_name)})")
    return sorted(by_name[n] for n in names)
