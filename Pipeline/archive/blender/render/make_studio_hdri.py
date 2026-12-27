"""Make a studio light as an equirectangular OpenEXR (scene-linear). Inside Blender, in the background.

  blender -b --python Pipeline/render/make_studio_hdri.py -- --camera-look 0 -5 1 0 0 1 --out Pipeline/render/HDRI/NAME.exr
      [--width 2048] [--scale 1.0] [--key 22 16 -0.55 0.75 -0.35] [--fill 1.6 26 0.8 0.15 -0.55]
      [--rim 10 10 0.3 0.6 0.75] [--sky 0.14] [--horizon 0.12] [--floor 0.08] [--backdrop 0.32 40]
      [--key-color 1.0 1.0 1.0]

blender_render_standard.py calls make() by itself for a light of Render-Comparison-Standard.json whose file is not there yet
(the EXR is not in the repository, its arguments are).

Each light is "intensity sigma_deg right up toward_subject": its direction is built from the axes of the given camera, so
the studio is placed relative to the view: a negative "toward_subject" puts the light on the camera's side (front light), a
positive one behind the subject (rim). Pixels are filled through the exact inverse of the mapping of the render standard
(Blender's World Normal, which points back along the ray, transformed by diag(1,1,-1)); --debug-directions checks it.
Ambient: a dim neutral gradient floor -> horizon -> sky, so that the key shapes the object; a large soft "backdrop" behind
the subject (camera forward) gives the light grey ground of a photograph.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--camera-look", type=float, nargs=6, metavar=("EX", "EY", "EZ", "TX", "TY", "TZ"), required=True,
                   help="the camera the lights are placed by: eye position and target point in the Blender world")
    p.add_argument("--out", required=True)
    p.add_argument("--width", type=int, default=2048)
    p.add_argument("--scale", type=float, default=1.0, help="global radiance multiplier")
    p.add_argument("--key", type=float, nargs=5, default=[22.0, 16.0, -0.55, 0.75, -0.35])
    p.add_argument("--fill", type=float, nargs=5, default=[1.6, 26.0, 0.8, 0.15, -0.55])
    p.add_argument("--rim", type=float, nargs=5, default=[10.0, 10.0, 0.3, 0.6, 0.75])
    p.add_argument("--sky", type=float, default=0.14)
    p.add_argument("--horizon", type=float, default=0.12)
    p.add_argument("--floor", type=float, default=0.08)
    p.add_argument("--backdrop", type=float, nargs=2, default=[0.32, 40.0], help="intensity sigma_deg behind the subject")
    p.add_argument("--key-color", type=float, nargs=3, default=[1.0, 1.0, 1.0])
    p.add_argument("--debug-directions", action="store_true", help="write world direction*0.5+0.5 as colour (mapping test)")
    return p.parse_args(argv)


def look_axes(eye, target):
    f = np.asarray(target, float) - np.asarray(eye, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, [0.0, 0.0, 1.0])
    r /= np.linalg.norm(r)
    return r, np.cross(r, f), f


def make(argv):
    """Write the light of the command line argv (a list of texts)."""
    a = arguments(argv)
    right, up, forward = look_axes(a.camera_look[:3], a.camera_look[3:])
    W, H = a.width, a.width // 2
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H                # Blender image rows: v = 0 at the bottom
    uu, vv = np.meshgrid(u, v)
    theta, phi = -(uu - 0.5) * 2 * np.pi, (vv - 0.5) * np.pi
    tex = np.stack([np.cos(theta) * np.cos(phi), np.sin(theta) * np.cos(phi), np.sin(phi)], -1)
    # Blender's world "Normal" points back along the camera ray (N = -D, measured), and the comparison world
    # samples t = diag(1,1,-1) N. A light seen by rays going towards world direction D is therefore painted at
    # t = (-Dx, -Dy, Dz); inverting: D = (-tx, -ty, tz). Verified with --debug-directions (image centre = camera forward).
    world = tex * np.array([-1.0, -1.0, 1.0])
    t = np.clip((world[..., 2] + 0.35) / 0.7, 0, 1)
    t = t * t * (3 - 2 * t)
    amb = np.where(world[..., 2] >= 0,
                   a.horizon + (a.sky - a.horizon) * np.clip(world[..., 2] / 0.6, 0, 1),
                   a.floor + (a.horizon - a.floor) * t)
    rgb = np.repeat(amb[..., None], 3, -1)
    lights = {}
    for name, spec_, color in (("key", a.key, a.key_color), ("fill", a.fill, [1, 1, 1]), ("rim", a.rim, [1, 1, 1])):
        inten, sigma, r, up_, toward = spec_
        d = r * right + up_ * up + toward * forward
        d = d / np.linalg.norm(d)
        ang = np.arccos(np.clip(world @ d, -1, 1))
        rgb += inten * np.exp(-(ang / math.radians(sigma)) ** 2)[..., None] * np.asarray(color)
        lights[name] = {"direction_world": d.round(4).tolist(), "intensity": inten, "sigma_deg": sigma}
    ang_b = np.arccos(np.clip(world @ forward, -1, 1))             # backdrop: light grey behind the subject
    rgb += a.backdrop[0] * np.exp(-(ang_b / math.radians(a.backdrop[1])) ** 2)[..., None]
    lights["backdrop"] = {"direction_world": np.round(forward, 4).tolist(), "intensity": a.backdrop[0], "sigma_deg": a.backdrop[1]}
    rgb *= a.scale
    if a.debug_directions:
        rgb = world * 0.5 + 0.5
    img = bpy.data.images.new("studio_hdri", W, H, alpha=False, float_buffer=True)
    px = np.ones((H, W, 4), np.float32)
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.data.scenes.new("studio_hdri")          # its own scene: the caller's output settings stay as they are
    scene.view_settings.view_transform = "Standard"     # EXR stays scene-linear; no view transform baked in
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.exr_codec = "ZIP"
    img.save_render(str(out), scene=scene)
    bpy.data.scenes.remove(scene)
    bpy.data.images.remove(img)
    print("STUDIO_HDRI", json.dumps({"out": str(out), "size": [W, H], "scale": a.scale, "lights": lights,
                                     "ambient": {"sky": a.sky, "horizon": a.horizon, "floor": a.floor}}))


if __name__ == "__main__":
    make(sys.argv[sys.argv.index("--") + 1:])
