"""Render baseline and restrained glare candidates for one scene mode.

Run through run_all_mode_effect_diagnostics.py. This diagnostic imports the
production scene setup but does not alter production render defaults.
"""

import csv
import os
import re
from pathlib import Path

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


SCRIPT_DIR = Path(__file__).resolve().parent
GENERATOR_PATH = SCRIPT_DIR / "generate_dataset_video.py"
MODE = int(os.environ["SPACE_DATASET_SCENE_MODE"])
OUT = Path(os.environ["SPACE_EFFECT_DIAGNOSTIC_DIR"])
OUT.mkdir(parents=True, exist_ok=True)

source = GENERATOR_PATH.read_text(encoding="utf-8")
setup_source = source.split("# 17. CSV", 1)[0]
setup_source = setup_source.replace(
    "RANDOMIZE_STARFIELD_EACH_RUN = True",
    "RANDOMIZE_STARFIELD_EACH_RUN = False",
    1,
)
output_block = re.compile(
    r"if IS_BATCH_MODE_RUN:\n    OUTPUT_DIR = os\.path\.join\([\s\S]*?\nelse:\n    OUTPUT_DIR = os\.path\.join\(PROJECT_ROOT, \"data\", MODE_OUTPUT_FOLDERS\[SCENE_MODE\]\)"
)
setup_source, replacements = output_block.subn(
    "OUTPUT_DIR = r\"" + str(OUT).replace("\\", "\\\\") + "\"",
    setup_source,
    count=1,
)
if replacements != 1:
    raise RuntimeError("Could not redirect generator setup to the diagnostic output folder")
exec(compile(setup_source, str(GENERATOR_PATH), "exec"), globals(), globals())


def set_glare_variant(variant, strength=0.0):
    scene.render.use_compositing = variant != "baseline"
    if variant == "baseline":
        scene.compositing_node_group = None
        return

    tree = bpy.data.node_groups.new(f"Diagnostic_{MODE}_{variant}", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 1.0
    glare.inputs["Size"].default_value = 0.15
    glare.inputs["Strength"].default_value = strength
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], output.inputs["Image"])


target_point = root_target.matrix_world.translation.copy()
root_target.rotation_quaternion = initial_quaternion
bpy.context.view_layer.update()
target_point = root_target.matrix_world.translation.copy()
range_m = 50.0
cam_midpoint = target_point + Vector((0.0, -range_m, 0.0))
earth_collection.hide_render = False

scene.cycles.samples = min(RENDER_SAMPLES, 48)
scene.render.resolution_percentage = min(RENDER_PERCENTAGE, 25)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = EXPOSURE_EV
scene.view_settings.gamma = 1.0

variants = [("baseline", 0.0), ("fog_glow_subtle", 0.20), ("fog_glow_stronger", 0.50)]
rows = []
for optical_name in ("wide", "tele550", "tele1300"):
    camera = cameras[optical_name]["left"]
    camera.location = cam_midpoint + Vector((-STEREO_BASELINE_M / 2.0, 0.0, 0.0))
    right_camera = cameras[optical_name]["right"]
    right_camera.location = cam_midpoint + Vector((STEREO_BASELINE_M / 2.0, 0.0, 0.0))
    point_cameras_parallel(camera, right_camera, target_point)
    bpy.context.view_layer.update()
    camera_rotation = camera.matrix_world.to_quaternion()
    scene.camera = camera
    camera.data.dof.focus_distance = range_m
    set_earth_position(
        earth_root, target_point, cam_midpoint, camera_rotation,
        MODE_CONFIG["earth_off_axis_deg"],
    )
    set_sun_direction(
        sun_obj, sun_disc_obj, target_point, cam_midpoint, camera_rotation,
        MODE_CONFIG["sun_aspect_deg"],
    )
    bpy.context.view_layer.update()

    sun_uv = world_to_camera_view(scene, camera, sun_disc_obj.location)
    earth_uv = world_to_camera_view(scene, camera, earth_root.matrix_world.translation)
    sun_in = 0.0 <= sun_uv.x <= 1.0 and 0.0 <= sun_uv.y <= 1.0
    earth_center_in = 0.0 <= earth_uv.x <= 1.0 and 0.0 <= earth_uv.y <= 1.0
    print(
        f"mode={MODE} optic={optical_name} SunUV=({sun_uv.x:.4f},{sun_uv.y:.4f}) "
        f"SunInFrame={sun_in} EarthCenterUV=({earth_uv.x:.4f},{earth_uv.y:.4f}) "
        f"EarthCenterInFrame={earth_center_in}",
        flush=True,
    )

    for variant, strength in variants:
        set_glare_variant(variant, strength)
        output_path = OUT / f"mode{MODE}_{optical_name}_{variant}.png"
        scene.render.filepath = str(output_path)
        print(f"Rendering {output_path.name}", flush=True)
        bpy.ops.render.render(write_still=True)
        rows.append([
            MODE, MODE_CONFIG["name"], optical_name, OPTICS[optical_name]["lens_mm"],
            MODE_CONFIG["sun_aspect_deg"], f"{sun_uv.x:.6f}", f"{sun_uv.y:.6f}",
            sun_in, f"{earth_uv.x:.6f}", f"{earth_uv.y:.6f}", earth_center_in,
            variant, strength, output_path.name,
        ])

with (OUT / f"mode{MODE}_projection_log.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "mode", "mode_name", "optic", "lens_mm", "nominal_sun_aspect_deg",
        "sun_u", "sun_v", "sun_center_in_frame", "earth_center_u", "earth_center_v",
        "earth_center_in_frame", "effect_variant", "glare_strength", "image",
    ])
    writer.writerows(rows)

(OUT / "README.txt").write_text(
    f"Scene mode {MODE}: {MODE_CONFIG['name']}\n"
    f"{MODE_CONFIG['description']}\n\n"
    "Three optics (35, 550, 1300 mm) rendered at 50 m using the production scene setup.\n"
    "Each image compares plain AgX output with two generic Fog Glow strengths.\n"
    "Fog Glow variants are diagnostic alternatives only; the production generator was not changed by this script.\n"
    "Projection CSV records Sun and Earth-center image coordinates. A bright Earth limb can intersect the frame even when its center is outside.\n",
    encoding="utf-8",
)

# Remove the three empty output folders created by the shared setup.
for empty_name in ("_video_tmp", "images", "videos"):
    empty_dir = Path(OUTPUT_DIR) / empty_name
    try:
        empty_dir.rmdir()
    except OSError:
        pass

print(f"Mode {MODE} diagnostic complete: {OUT}", flush=True)
