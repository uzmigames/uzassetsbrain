"""Apply the light of Render-Comparison-Standard.json to a scene, inside Blender in the background.

apply() creates no geometry, material, camera, floor or .blend. It replaces the world of the scene, hides the other lights
and turns off post effects. Use a scene of its own or a copy: an emissive material or a floor that is there still lights the
asset. The studio follows the camera, so front, back and side views get the same light.

From Blender Python::

    import blender_render_standard as standard
    evidence = standard.apply(config_path)
    with standard.base_color_diagnostic():
        bpy.ops.render.render(write_still=True)

Command (load the review .blend before --python)::

    blender -b review.blend --python blender_render_standard.py -- \
        --config Render-Comparison-Standard.json --render review.png

The light is an environment picture (HDRI). It is not in the repository: when it is missing it is made here once, with the
arguments the JSON records (make_studio_hdri.py, under a second).

base_color_diagnostic() renders the BaseColor unlit, as emission at exposure 0, with the source of colour and alpha that the
Principled shader has. It is a context manager: without "with" it does nothing. A surface it cannot read stops it.
"""

from contextlib import contextmanager
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_turn  # noqa: E402


def use_gpu(scene=None):
    """Cycles on the GPU (OptiX, else CUDA); returns the device used ('CPU' when none). The device only: light and
    samples are the preset's. Under --factory-startup the compute device type is NONE, so setting scene.cycles.device
    alone renders and bakes on the CPU without a word."""
    scene = scene or bpy.context.scene
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            gpu_turn.queue()
            return kind
    return 'CPU'


def _number(value, name, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be <= {maximum}")
    return value


def _integer(value, name, minimum=0):
    result = _number(value, name, minimum)
    if result != int(result):
        raise ValueError(f"{name} must be an integer")
    return int(result)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _srgb_to_linear(value):
    value = value / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _matrix3(rows, name):
    if len(rows) != 3 or any(len(row) != 3 for row in rows):
        raise ValueError(f"{name} requires three rows of three values")
    return [[_number(v, name) for v in row] for row in rows]


def _light(folder, environment):
    """The environment picture of a preset; made with its recorded arguments when it is not there. Two sessions that make it
    at once each write a file of their own, and the last rename wins: both are the same picture."""
    hdri = folder / environment["path"]
    made = environment.get("generator")
    if not hdri.is_file() and made:
        import make_studio_hdri
        part = hdri.with_name(f"{hdri.stem}.{os.getpid()}.exr")
        make_studio_hdri.make([*made["args"], "--out", str(part)])
        part.replace(hdri)
    return hdri.resolve(strict=True)


def _load(config_path, preset="ref_match"):
    """The settings of ``presets[preset].blender``, checked."""
    path = Path(config_path).resolve()
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    block = config.get("presets", {}).get(preset)
    if block is None:
        raise ValueError(f"Unknown preset {preset!r} in {path}")
    settings = block["blender"]
    environment = settings["environment"]
    hdri = _light(path.parent, environment)
    digest = _sha256(hdri)
    expected = environment.get("sha256")
    if expected and digest.lower() != expected.lower():
        raise ValueError(f"HDRI SHA256 mismatch: {hdri}")
    strength = _number(environment["strength"], "environment.strength", 0)
    vector_matrix = environment.get("vector_matrix_3x3")
    if vector_matrix is not None:
        vector_matrix = _matrix3(vector_matrix, "environment.vector_matrix_3x3")
    # Camera-relative studio: the world direction is first taken into the
    # active camera's space (Vector Transform World->Camera), then into the frame
    # the HDRI was authored for (camera_frame_matrix_3x3), then vector_matrix.
    camera_relative = environment.get("camera_relative", False) is True
    if camera_relative:
        if vector_matrix is None:
            raise ValueError("camera_relative requires vector_matrix_3x3")
        frame = _matrix3(environment["camera_frame_matrix_3x3"], "environment.camera_frame_matrix_3x3")
        vector_matrix = [[sum(vector_matrix[i][k] * frame[k][j] for k in range(3)) for j in range(3)]
                         for i in range(3)]
    rotation = environment.get("mapping_rotation_degrees_xyz")
    if rotation is None:
        rotation = [0, 0, environment.get("rotation_degrees_z", 0)]
    if len(rotation) != 3:
        raise ValueError("mapping_rotation_degrees_xyz requires three values")
    rotation = [_number(v, "environment.rotation") for v in rotation]
    if vector_matrix is not None and any(rotation):
        raise ValueError("Use either nonzero Euler rotation or vector_matrix_3x3, not both")
    color = settings["color_management"]
    # The plain sRGB transform: the backdrop comes out exactly as given.
    required_color = {"display_device": "sRGB", "view_transform": "Standard", "look": "None"}
    for key, required in required_color.items():
        if color[key] != required:
            raise ValueError(f"Comparison baseline requires {key}={required!r}")
    exposure = _number(color["exposure_ev"], "color_management.exposure_ev", -32, 32)
    gamma = _number(color["gamma"], "color_management.gamma", 0.001)
    if gamma != 1:
        raise ValueError("Comparison baseline requires gamma=1")
    render = settings["render"]
    if render["engine"] != "CYCLES" or render["device"] not in ("CPU", "GPU"):
        raise ValueError("Expected Cycles and an explicit CPU/GPU device")
    resolution = render["resolution"]
    if len(resolution) != 2:
        raise ValueError("render.resolution requires [width, height]")
    resolution = [_integer(v, "render.resolution", 4) for v in resolution]
    samples = _integer(render["samples"], "render.samples", 1)
    seed = _integer(render["seed"], "render.seed")
    if settings["renderer_light_policy"] != "hide_scene_lights":
        raise ValueError("Expected renderer_light_policy=hide_scene_lights")
    background = settings["background"]
    stops = background.get("screen_gradient_srgb8")
    if stops is not None:
        # Camera-only backdrop given as displayed sRGB8 at screen heights (0 bottom,
        # 1 top); exact under the Standard view, so linear = decode / 2**exposure.
        if len(stops) < 2:
            raise ValueError("background.screen_gradient_srgb8 requires at least two stops")
        stops = [(_number(y, "background.screen_gradient_srgb8 height", 0, 1),
                  [_srgb_to_linear(_number(c, "background.screen_gradient_srgb8", 0, 255)) / 2 ** exposure
                   for c in rgb]) for y, rgb in stops]
        rgba = stops[len(stops) // 2][1] + [1]
    else:
        rgba = background["color_linear"]
        if len(rgba) != 4 or rgba[3] != 1:
            raise ValueError("background.color_linear requires opaque linear RGBA")
        rgba = [_number(v, "background.color_linear", 0, 1) for v in rgba]
    if background["neutral_camera"] is not True:
        raise ValueError("Comparison baseline requires a neutral camera background")
    if render.get("transparent", False):
        raise ValueError("Comparison baseline requires transparent=false")
    return config, settings, {
        "path": str(hdri), "sha256": digest, "strength": strength,
        "rotation_degrees_xyz": rotation, "vector_matrix_3x3": vector_matrix,
        "camera_relative": camera_relative, "exposure_ev": exposure,
        "gamma": gamma, "resolution": resolution, "samples": samples,
        "seed": seed, "background": rgba, "background_screen_gradient_linear": stops,
    }


def apply(config_path, scene=None, preset="ref_match"):
    """Configure current/dedicated scene and return the applied state as a dict.

    Does not save files or change the camera. Model orientation, scale, floor and
    material export conventions remain explicit caller responsibilities.
    """
    config, settings, values = _load(config_path, preset)
    scene = scene or bpy.context.scene
    if bpy.app.background:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = "NONE"

    scene.render.engine = "CYCLES"
    scene.cycles.device = settings["render"]["device"]
    gpu_turn.queue()
    scene.cycles.samples = values["samples"]
    scene.cycles.seed = values["seed"]
    scene.cycles.use_animated_seed = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = bool(settings["render"]["denoise"])
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 0
    scene.cycles.sample_clamp_direct = 0
    scene.cycles.sample_clamp_indirect = 0
    scene.cycles.light_sampling_threshold = 0
    scene.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
    scene.cycles.filter_width = 1.5
    scene.render.resolution_x, scene.render.resolution_y = values["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    scene.render.use_motion_blur = False
    scene.render.dither_intensity = 0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.color_management = "FOLLOW_SCENE"
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = values["exposure_ev"]
    scene.view_settings.gamma = values["gamma"]
    scene.view_settings.use_curve_mapping = False
    scene.view_settings.use_white_balance = False
    hidden_lights = []
    for obj in scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
            hidden_lights.append(obj.name)

    # Reuse only our unshared world; never edit a caller's existing world nodes.
    world = scene.world
    if world is None or not world.get("comparison_world") or world.users > 1:
        world = bpy.data.worlds.new(f"Comparison {preset}")
        scene.world = world
    world["comparison_world"] = True
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputWorld")
    coordinates = tree.nodes.new("ShaderNodeTexCoord")
    if values["vector_matrix_3x3"] is None:
        mapping = tree.nodes.new("ShaderNodeMapping")
        mapping.vector_type = "VECTOR"
        mapping.inputs["Rotation"].default_value = [math.radians(v) for v in values["rotation_degrees_xyz"]]
        tree.links.new(coordinates.outputs["Normal"], mapping.inputs["Vector"])
        environment_vector = mapping.outputs["Vector"]
        mapping_description = "World Normal -> Mapping VECTOR (Euler XYZ radians) -> equirectangular HDRI"
    else:
        # Explicit row-major direction transform; no implicit convention/sign.
        direction = coordinates.outputs["Normal"]
        mapping_description = "World Normal -> explicit row-major matrix3x3 -> equirectangular HDRI"
        if values["camera_relative"]:
            # Rotation-only transform into the active camera's space, so the studio
            # follows whichever camera renders (same light for every view).
            to_camera = tree.nodes.new("ShaderNodeVectorTransform")
            to_camera.vector_type = "VECTOR"
            to_camera.convert_from = "WORLD"
            to_camera.convert_to = "CAMERA"
            tree.links.new(direction, to_camera.inputs["Vector"])
            direction = to_camera.outputs["Vector"]
            mapping_description = ("World Normal -> Vector Transform World->Camera -> "
                                   "(vector_matrix @ camera_frame_matrix) -> equirectangular HDRI")
        combined = tree.nodes.new("ShaderNodeCombineXYZ")
        for index, row in enumerate(values["vector_matrix_3x3"]):
            dot = tree.nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = row
            tree.links.new(direction, dot.inputs[0])
            tree.links.new(dot.outputs["Value"], combined.inputs[index])
        environment_vector = combined.outputs["Vector"]
    texture = tree.nodes.new("ShaderNodeTexEnvironment")
    texture.projection = "EQUIRECTANGULAR"
    texture.interpolation = "Linear"
    texture.image = bpy.data.images.load(values["path"], check_existing=True)
    # Radiance EXR values are scene-linear; Raw/Non-Color performs no transform.
    texture.image.colorspace_settings.name = "Non-Color"
    background = tree.nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = values["strength"]
    backdrop = tree.nodes.new("ShaderNodeBackground")
    backdrop.inputs["Color"].default_value = values["background"]
    backdrop.inputs["Strength"].default_value = 1
    if values["background_screen_gradient_linear"]:
        # Screen-space vertical gradient (photo sweep); camera rays only.
        window = tree.nodes.new("ShaderNodeTexCoord")
        split = tree.nodes.new("ShaderNodeSeparateXYZ")
        ramp = tree.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "LINEAR"
        stops = sorted(values["background_screen_gradient_linear"])
        elements = ramp.color_ramp.elements
        elements[0].position, elements[0].color = stops[0][0], list(stops[0][1]) + [1]
        elements[-1].position, elements[-1].color = stops[-1][0], list(stops[-1][1]) + [1]
        for height, rgb in stops[1:-1]:
            elements.new(height).color = list(rgb) + [1]
        tree.links.new(window.outputs["Window"], split.inputs["Vector"])
        tree.links.new(split.outputs["Y"], ramp.inputs["Fac"])
        tree.links.new(ramp.outputs["Color"], backdrop.inputs["Color"])
    path = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixShader")
    # In a World shader, Normal is the world-space ray direction. Generated
    # coordinates describe geometry and are not this baseline's contract.
    tree.links.new(environment_vector, texture.inputs["Vector"])
    tree.links.new(texture.outputs["Color"], background.inputs["Color"])
    tree.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(background.outputs["Background"], mix.inputs[1])
    tree.links.new(backdrop.outputs["Background"], mix.inputs[2])
    tree.links.new(mix.outputs["Shader"], output.inputs["Surface"])

    evidence = {
        "preset": preset,
        "blender_version": bpy.app.version_string,
        "environment": values, "color_management": {
            "display_device": scene.display_settings.display_device,
            "view_transform": scene.view_settings.view_transform,
            "look": scene.view_settings.look, "exposure_ev": scene.view_settings.exposure,
            "gamma": scene.view_settings.gamma, "white_balance": False, "curves": False,
        },
        "render": {
            "engine": scene.render.engine, "device": scene.cycles.device,
            "samples": scene.cycles.samples, "seed": scene.cycles.seed,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "denoise": scene.cycles.use_denoising, "adaptive_sampling": False,
            "output": "16-bit RGBA PNG; sRGB Standard", "compositor": False,
            "sequencer": False, "camera": scene.camera.name if scene.camera else None,
        },
        "scene_light_objects_disabled": sorted(hidden_lights),
        "environment_mapping": mapping_description,
        "floor_created": False,
    }
    scene["comparison_preset"] = json.dumps(evidence, ensure_ascii=False)
    return evidence


def _diagnostic_material(source):
    if not source.use_nodes:
        raise ValueError(f"{source.name}: base-color diagnosis requires node material")
    outputs = [node for node in source.node_tree.nodes
               if node.type == "OUTPUT_MATERIAL" and node.is_active_output]
    if len(outputs) != 1 or not outputs[0].inputs["Surface"].is_linked:
        raise ValueError(f"{source.name}: expected one connected active material output")
    shader = outputs[0].inputs["Surface"].links[0].from_node
    if shader.type != "BSDF_PRINCIPLED":
        raise ValueError(f"{source.name}: only directly connected Principled BSDF is supported")
    material = source.copy()
    material.name = source.name + " - BaseColor diagnostic"
    tree = material.node_tree
    shader = tree.nodes[shader.name]
    output = tree.nodes[outputs[0].name]
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Strength"].default_value = 1
    base_color = shader.inputs["Base Color"]
    if base_color.is_linked:
        tree.links.new(base_color.links[0].from_socket, emission.inputs["Color"])
    else:
        emission.inputs["Color"].default_value = base_color.default_value
    alpha = shader.inputs["Alpha"]
    if alpha.is_linked or alpha.default_value < 1:
        transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
        mix = tree.nodes.new("ShaderNodeMixShader")
        if alpha.is_linked:
            tree.links.new(alpha.links[0].from_socket, mix.inputs[0])
        else:
            mix.inputs[0].default_value = alpha.default_value
        tree.links.new(transparent.outputs[0], mix.inputs[1])
        tree.links.new(emission.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], output.inputs["Surface"])
    else:
        tree.links.new(emission.outputs[0], output.inputs["Surface"])
    # Displacement changes shape; preserve it. Volume is not a base-color channel.
    for link in list(output.inputs["Volume"].links):
        tree.links.remove(link)
    return material


@contextmanager
def base_color_diagnostic(scene=None, objects=None):
    """Temporarily render resolved base-color sources unlit, then restore exactly.

    Run apply() first. Preserves slot links/materials and original exposure. This
    mode excludes illumination, roughness, normal, metallic, sheen and emission.
    """
    scene = scene or bpy.context.scene
    if scene.view_settings.view_transform != "Standard" or scene.view_settings.gamma != 1:
        raise ValueError("Apply the Standard/sRGB comparison preset first")
    objects = list(objects if objects is not None else scene.objects)
    saved_slots, materials = [], {}
    exposure = scene.view_settings.exposure
    try:
        # Validate/build all candidates before replacing any slots.
        for obj in objects:
            if obj.hide_render:
                continue
            for slot in obj.material_slots:
                if slot.material and slot.material not in materials:
                    materials[slot.material] = _diagnostic_material(slot.material)
        for obj in objects:
            if obj.hide_render:
                continue
            for slot in obj.material_slots:
                if slot.material:
                    original = slot.material
                    saved_slots.append((slot, slot.link, original))
                    slot.link = "OBJECT"
                    slot.material = materials[original]
        scene.view_settings.exposure = 0
        yield {"mode": "base_color_unlit", "exposure_ev": 0,
               "materials": len(materials), "slots": len(saved_slots)}
    finally:
        for slot, link, material in reversed(saved_slots):
            slot.material = material
            slot.link = link
        scene.view_settings.exposure = exposure
        for material in materials.values():
            bpy.data.materials.remove(material)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--preset", default="ref_match", help="a name under 'presets' of the JSON")
    parser.add_argument("--render", help="Render PNG to this path; requires existing camera")
    parser.add_argument("--report", help="Write applied-state evidence JSON")
    parser.add_argument("--base-color", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    scene = bpy.context.scene
    result = apply(args.config, scene, args.preset)
    if args.render:
        if not scene.camera:
            raise ValueError("Review scene has no camera; this adapter never guesses framing")
        scene.render.filepath = str(Path(args.render).resolve())
        if args.base_color:
            with base_color_diagnostic(scene) as diagnostic:
                result["diagnostic"] = diagnostic
                bpy.ops.render.render(write_still=True)
        else:
            bpy.ops.render.render(write_still=True)
    if args.report:
        Path(args.report).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
