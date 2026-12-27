"""The scene document of UzToolbox (.uzsource) as Python reads and writes it: numpy, no Blender.

    scene = uzsource.read(path)      the JSON as a dict; every array in it is a numpy array, rows as the format defines them
    uzsource.write(path, scene)      the reverse: every numpy array goes into the block with the type it has

The format: Toolbox/docs/source-document.md. This module checks the container only; the content is checked by whoever
takes it, such as `UzAsset3D op export.fbx`.
"""
import json
import struct
from pathlib import Path

import numpy as np

MAGIC = b"UZSOURCE"
KINDS = {"f32": "<f4", "f64": "<f8", "i32": "<i4", "u32": "<u4", "u8": "|u1"}
WIDTH = {"positions": 3, "corner_normals": 3, "vertex_normals": 3, "corner_tangents": 4, "translation": 3, "rotation": 4, "scale": 3}


def read(path):
    data = memoryview(Path(path).read_bytes())
    if bytes(data[:8]) != MAGIC:
        raise ValueError(f"{path}: not a .uzsource file")
    length, = struct.unpack("<Q", data[8:16])
    if length > len(data) - 16:
        raise ValueError(f"{path}: the JSON runs out of the file")
    block = data[16 + length:]

    def fill(value, key=""):
        if isinstance(value, list):
            return [fill(v, key) for v in value]
        if not isinstance(value, dict):
            return value
        if value.keys() != {"type", "offset", "count"}:
            return {k: fill(v, k) for k, v in value.items()}
        kind = np.dtype(KINDS[value["type"]])
        if value["offset"] + value["count"] * kind.itemsize > len(block):
            raise ValueError(f"{path}: {key} runs out of the block")
        return np.frombuffer(block, kind, value["count"], value["offset"])

    scene = fill(json.loads(bytes(data[16:16 + length])))
    for owner in (*scene.get("meshes", ()), *scene.get("clips", ())):
        for key, width in WIDTH.items():
            if key in owner:
                owner[key] = owner[key].reshape(-1, width)
        for key, width in (("uv", 2), ("colors", 4)):
            for layer in owner.get(key, ()):
                layer["values"] = layer["values"].reshape(-1, width)
    if "rest" in scene:
        scene["rest"] = scene["rest"].reshape(-1, 4, 4)
    for clip in scene.get("clips", ()):
        for key in ("translation", "rotation", "scale"):
            if key in clip:
                clip[key] = clip[key].reshape(clip["frames"] + 1, -1, WIDTH[key])
    return scene


def write(path, scene):
    block = bytearray()
    names = {np.dtype(v): k for k, v in KINDS.items()}

    def store(value):
        if isinstance(value, dict):
            return {k: store(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [store(v) for v in value]
        if isinstance(value, np.generic):
            return value.item()
        if not isinstance(value, np.ndarray):
            return value
        kind = names.get(np.dtype("u1") if value.dtype == bool else value.dtype)
        if kind is None:
            raise TypeError(f"no array type for {value.dtype}")
        block.extend(b"\0" * (-len(block) % 8))
        out = {"type": kind, "offset": len(block), "count": int(value.size)}
        block.extend(np.ascontiguousarray(value).tobytes())
        return out

    head = json.dumps(store(scene)).encode()
    head += b" " * (-len(head) % 8)
    Path(path).write_bytes(MAGIC + struct.pack("<Q", len(head)) + head + block)
