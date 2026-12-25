"""Pack named outfit dye regions into one game-ready dye mask (colour variants as material instances on the same UV,
00-plan premise 12). Regions come only from geometry/material-ID masks baked by feature_masks_blender.py (listed in
its mask-report.json); painted colour is never a region classifier.

  python Pipeline/painting/dye_mask_pack.py --spec DYE.json          pack, write the mask, preview and manifest
  python Pipeline/painting/dye_mask_pack.py --verify MANIFEST.json [--mask-report OTHER_REPORT.json]
        re-hash the sources and the output; with --mask-report, prove the mask is reusable on that low (same UV hash)

Regions may be legacy material-slot masks or retained geometry-ID masks ("geometry_id", single-set lows); the
manifest carries the id manifest's hash and the face-ID / per-corner UV-ID hashes, and --verify rechecks them.

Spec: {"mask_report": "masks/mask-report.json", "out": "T_Outfit_Dye.png", "resolution": 1024,
       "channels": {"R": "cape_cloth", "G": "tunic_cloth", "B": "hat_patch_a", "A": "hat_patch_b"},
       "exclude": ["skin", "hair", "eyes"], "overlap": "error" | "first_wins"}
Channels without a region are 0, A included: the mask is always RGBA, because a missing alpha reads as 1 in
Unreal and would tint every texel through Tint_A. A is a dye selector, never transparency.
Engine use: BaseColor_out = BaseColor * lerp(1, Tint_c, mask_c) for each channel c, so a white tint (1, 1, 1) on every
channel returns the source BaseColor unchanged (neutral). Relative paths resolve against the spec's folder.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np

CHANNELS = ("R", "G", "B", "A")
EPS = 1.0 / 255.0


class DyeError(ValueError):
    pass


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_mask(path):
    a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if a is None:
        raise DyeError(f"cannot read {path}")
    if a.ndim == 3:
        a = a[..., 0]
    return a.astype(np.float32) / (65535.0 if a.dtype == np.uint16 else 255.0)


def apply_tints(base, mask, tints):
    """base HxWx3 linear 0-1, mask HxWxC 0-1, tints C x 3: BaseColor * prod_c lerp(1, tint_c, mask_c)."""
    out = base.astype(np.float32).copy()
    for c in range(mask.shape[-1]):
        out *= 1.0 + mask[..., c:c + 1] * (np.asarray(tints[c], np.float32) - 1.0)
    return out


def validate(spec, report):
    channels = spec.get("channels") or {}
    if not channels or set(channels) - set(CHANNELS):
        raise DyeError(f"channels must be a non-empty subset of {CHANNELS}")
    regions = list(channels.values())
    if len(set(regions)) != len(regions):
        raise DyeError("a region is assigned to two channels")
    known = report["masks"]
    unknown = [r for r in regions + list(spec.get("exclude", [])) if r not in known]
    if unknown:
        raise DyeError(f"not in the geometry mask report (painted colour is not a classifier): {unknown}")
    clash = set(regions) & set(spec.get("exclude", []))
    if clash:
        raise DyeError(f"a region is also excluded: {sorted(clash)}")
    if spec.get("overlap", "error") not in ("error", "first_wins"):
        raise DyeError("overlap must be error or first_wins")
    res = int(spec.get("resolution", 1024))
    if res <= 0 or res & (res - 1):
        raise DyeError("resolution must be a power of two")
    return channels, res


def pack(spec_path):
    spec_path = Path(spec_path).resolve()
    base = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    report_path = (base / spec["mask_report"]).resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    channels, res = validate(spec, report)
    mdir = report_path.parent
    used = read_mask(mdir / report.get("used_file", "used.png")) > 0.5
    order = [c for c in CHANNELS if c in channels]
    layers = {c: read_mask(mdir / report["masks"][channels[c]]["file"]) for c in order}
    excl = np.zeros_like(used, dtype=np.float32)
    for name in spec.get("exclude", []):
        excl = np.maximum(excl, read_mask(mdir / report["masks"][name]["file"]))
    stats = {}
    for c in order:
        before = layers[c][used] > 0.5
        layers[c] = layers[c] * (1.0 - excl)
        stats[c] = {"region": channels[c], "excluded_texels": int((before & ~(layers[c][used] > 0.5)).sum())}
    total = sum(layers.values())
    over = used & (total > 1.0 + EPS)
    if over.any():
        if spec.get("overlap", "error") == "error":
            raise DyeError(f"{int(over.sum())} used texels belong to more than one dye region "
                           f"({', '.join(channels[c] for c in order)}); fix the regions or set overlap first_wins")
        taken = np.zeros_like(total)
        for c in order:
            layers[c] = np.minimum(layers[c], 1.0 - taken)
            taken += layers[c]
    for c in order:
        cover = float((layers[c][used] > 0.5).mean())
        if cover == 0.0:
            raise DyeError(f"dye region {channels[c]} ({c}) is empty on the used texels")
        stats[c]["coverage"] = round(cover, 5)
    planes = [layers.get(c, np.zeros_like(total)) for c in CHANNELS]
    img = np.stack(planes, -1)
    img = cv2.resize(img, (res, res), interpolation=cv2.INTER_AREA) if img.shape[0] != res else img
    img8 = np.clip(np.rint(img * 255.0), 0, 255).astype(np.uint8)
    out = (base / spec["out"]).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bgr = img8[..., [2, 1, 0, 3]] if img8.shape[-1] == 4 else img8[..., ::-1]
    if not cv2.imwrite(str(out), bgr):
        raise DyeError(f"cannot write {out}")
    back = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    if back.shape != (res, res, img8.shape[-1]) or back.dtype != np.uint8:
        raise DyeError(f"written mask is {back.shape} {back.dtype}, expected {(res, res, img8.shape[-1])} uint8")
    preview = preview_image(img8, used, res)
    prev_path = out.with_name(out.stem + "_preview.png")
    cv2.imwrite(str(prev_path), preview[..., ::-1])
    manifest = {
        "out": out.name, "out_sha256": sha256(out), "resolution": res, "channels_in_file": img8.shape[-1],
        "bit_depth": 8, "overlap_policy": spec.get("overlap", "error"), "overlap_texels": int(over.sum()),
        "channels": stats, "exclude": spec.get("exclude", []),
        "neutral": "BaseColor * lerp(1, Tint_c, mask_c); white tints return the source BaseColor",
        "sources": {"mask_report": str(report_path), "mask_report_sha256": sha256(report_path),
                    "low": report.get("low"), "low_sha256": report.get("low_sha256"), "uv_sha256": report.get("uv_sha256"),
                    "geometry_ids": report.get("geometry_ids"),
                    "masks": {n: sha256(mdir / report["masks"][n]["file"])
                              for n in list(channels.values()) + list(spec.get("exclude", []))}},
        "preview": prev_path.name}
    man_path = out.with_suffix(".json")
    man_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest, man_path


def preview_image(img8, used, res, size=256):
    """Regions in fixed display colours on grey (R red, G green, B blue, A yellow) through the neutral formula, with
    the unused atlas black: a reviewer sees region shapes, overlaps and gaps at a glance."""
    u = cv2.resize(used.astype(np.float32), (res, res), interpolation=cv2.INTER_AREA)[..., None]
    base = np.full((res, res, 3), 0.6, np.float32) * u
    tints = [(1.0, 0.15, 0.15), (0.15, 1.0, 0.15), (0.2, 0.3, 1.0), (1.0, 0.95, 0.1)][:img8.shape[-1]]
    out = apply_tints(base, img8.astype(np.float32) / 255.0, tints)
    out = cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def verify(manifest_path, other_report=None):
    manifest_path = Path(manifest_path).resolve()
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems = []
    if sha256(manifest_path.parent / m["out"]) != m["out_sha256"]:
        problems.append("output changed")
    rep_path = Path(m["sources"]["mask_report"])
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    for name, digest in m["sources"]["masks"].items():
        if sha256(rep_path.parent / rep["masks"][name]["file"]) != digest:
            problems.append(f"source mask {name} changed")
    ids = m["sources"].get("geometry_ids")
    if ids and sha256(ids["id_manifest"]) != ids["id_manifest_sha256"]:
        problems.append("id manifest changed")
    reuse = None
    if other_report:
        other = json.loads(Path(other_report).read_text(encoding="utf-8"))
        reuse = other.get("uv_sha256") == m["sources"]["uv_sha256"] and other.get("uv_sha256") is not None
        if not reuse:
            problems.append("different UV: the dye mask is not reusable on that low; pack it from its own masks")
        if ids:
            theirs = (other.get("geometry_ids") or {}).get("per_corner_uv_id_sha256")
            if theirs != ids["per_corner_uv_id_sha256"]:
                reuse = False
                problems.append("different retained geometry IDs or corner UVs: not reusable on that low")
    return {"ok": not problems, "problems": problems, "reusable_on_other": reuse}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--spec")
    g.add_argument("--verify")
    ap.add_argument("--mask-report")
    a = ap.parse_args()
    try:
        if a.spec:
            manifest, path = pack(a.spec)
            print(json.dumps({"manifest": str(path), "channels": manifest["channels"],
                              "overlap_texels": manifest["overlap_texels"]}, indent=1))
        else:
            r = verify(a.verify, a.mask_report)
            print(json.dumps(r, indent=1))
            sys.exit(0 if r["ok"] else 1)
    except DyeError as e:
        raise SystemExit(f"DYE MASK REFUSED: {e}")


if __name__ == "__main__":
    main()
