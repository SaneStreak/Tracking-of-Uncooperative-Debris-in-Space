"""Render Sun and Earth source-position sweeps for a single scene mode."""

import csv
import math
import os
import re
from pathlib import Path

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


SCRIPT_DIR = Path(__file__).resolve().parent
GENERATOR_PATH = SCRIPT_DIR / "generate_dataset_video.py"
MODE = int(os.environ["SPACE_DATASET_SCENE_MODE"])
EARTH_ONLY = os.environ.get("SPACE_EFFECT_EARTH_ONLY") == "1"
OUT = Path(os.environ["SPACE_EFFECT_DIAGNOSTIC_DIR"])
OUT.mkdir(parents=True, exist_ok=True)
source = GENERATOR_PATH.read_text(encoding="utf-8")
setup_source = source.split("# 17. CSV", 1)[0].replace(
    "RANDOMIZE_STARFIELD_EACH_RUN = True",
    "RANDOMIZE_STARFIELD_EACH_RUN = False",
    1,
)
output_block = re.compile(
    r"if IS_BATCH_MODE_RUN:\n    OUTPUT_DIR = os\.path\.join\([\s\S]*?\nelse:\n    OUTPUT_DIR = os\.path\.join\(PROJECT_ROOT, \"data\", MODE_OUTPUT_FOLDERS\[SCENE_MODE\]\)"
)
setup_source, count = output_block.subn(
    "OUTPUT_DIR = r\"" + str(OUT).replace("\\", "\\\\") + "\"",
    setup_source,
    count=1,
)
if count != 1:
    raise RuntimeError("Could not redirect setup output to diagnostic directory")
exec(compile(setup_source, str(GENERATOR_PATH), "exec"), globals(), globals())


def make_glare_compositor():
    tree = bpy.data.node_groups.new(f"SourcePositionDiagnostic_{MODE}", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 1.0
    glare.inputs["Size"].default_value = 0.15
    glare.inputs["Strength"].default_value = 0.20
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], output.inputs["Image"])
    return tree, glare


def earth_center_uv(camera):
    return world_to_camera_view(scene, camera, earth_root.matrix_world.translation)


def render_variant(path, use_glare, glare_node):
    scene.render.use_compositing = use_glare
    if use_glare:
        glare_node.inputs["Strength"].default_value = 0.20
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


target_point = root_target.matrix_world.translation.copy()
root_target.rotation_quaternion = initial_quaternion
bpy.context.view_layer.update()
target_point = root_target.matrix_world.translation.copy()
range_m = 50.0
cam_midpoint = target_point + Vector((0.0, -range_m, 0.0))
earth_collection.hide_render = False
scene.cycles.samples = min(RENDER_SAMPLES, 20)
scene.render.resolution_percentage = min(RENDER_PERCENTAGE, 12)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = EXPOSURE_EV
scene.view_settings.gamma = 1.0
glare_tree, glare_node = make_glare_compositor()
rows = []
effect_variants = (("baseline", False), ("fog_glow_020", True))

# Wide and narrow optics bracket the field-of-view behavior; the nominal
# comparison already covers all three optics in every scene mode.
for optic in ("wide", "tele1300"):
    camera = cameras[optic]["left"]
    right_camera = cameras[optic]["right"]
    camera.location = cam_midpoint + Vector((-STEREO_BASELINE_M / 2.0, 0.0, 0.0))
    right_camera.location = cam_midpoint + Vector((STEREO_BASELINE_M / 2.0, 0.0, 0.0))
    point_cameras_parallel(camera, right_camera, target_point)
    bpy.context.view_layer.update()
    camera_rotation = camera.matrix_world.to_quaternion()
    scene.camera = camera
    camera.data.dof.focus_distance = range_m
    lens_half_fov_deg = math.degrees(math.atan((SENSOR_WIDTH_MM / 2.0) / OPTICS[optic]["lens_mm"]))
    sun_radius_deg = SUN_ANGULAR_DIAMETER_DEG / 2.0
    # Start the Sun sweep with the actual Earth placement for this mode.
    set_earth_position(
        earth_root, target_point, cam_midpoint, camera_rotation,
        MODE_CONFIG["earth_off_axis_deg"],
    )
    bpy.context.view_layer.update()
    earth_surface_corners = [
        earth_surface.matrix_world @ Vector(corner)
        for corner in earth_surface.bound_box
    ]
    earth_extents = [
        max(point[axis] for point in earth_surface_corners)
        - min(point[axis] for point in earth_surface_corners)
        for axis in range(3)
    ]
    earth_world_radius = max(earth_extents) / 2.0
    earth_surface_center = Vector(tuple(
        (max(point[axis] for point in earth_surface_corners)
         + min(point[axis] for point in earth_surface_corners)) / 2.0
        for axis in range(3)
    ))
    earth_camera_distance = (earth_surface_center - cam_midpoint).length
    earth_apparent_radius_deg = math.degrees(
        math.asin(min(0.999999, earth_world_radius / earth_camera_distance))
    )

    # Keep production Sun illumination fixed at the mode's nominal aspect.
    set_sun_direction(
        sun_obj, sun_disc_obj, target_point, cam_midpoint, camera_rotation,
        MODE_CONFIG["sun_aspect_deg"],
    )
    nominal_sun_rotation = sun_obj.rotation_euler.copy()
    nominal_sun_location = sun_disc_obj.location.copy()

    # First sweep only the visible Sun disc; directional illumination remains
    # at the selected mode's nominal setting so source position is isolated.
    # The diagnostic disc sweep uses an on-axis source and moves it toward the
    # left edge, then just outside the field.
    sun_cases = (
        ("center", 180.0),
        ("near_left_edge", 180.0 + max(0.0, lens_half_fov_deg - sun_radius_deg * 0.4)),
        ("just_outside_left", 180.0 + lens_half_fov_deg + sun_radius_deg + 0.25),
    )
    for case, aspect in (() if EARTH_ONLY else sun_cases):
        set_sun_direction(sun_obj, sun_disc_obj, target_point, cam_midpoint, camera_rotation, aspect)
        sun_obj.rotation_euler = nominal_sun_rotation
        bpy.context.view_layer.update()
        sun_uv = world_to_camera_view(scene, camera, sun_disc_obj.location)
        for variant, use_glare in effect_variants:
            filename = f"mode{MODE}_{optic}_sun_{case}_{variant}.png"
            render_variant(OUT / filename, use_glare, glare_node)
            rows.append([
                MODE, MODE_CONFIG["name"], optic, "sun", case, aspect,
                f"{sun_uv.x:.6f}", f"{sun_uv.y:.6f}",
                f"{earth_center_uv(camera).x:.6f}", f"{earth_center_uv(camera).y:.6f}",
                variant, filename,
            ])
    # Restore both actual Sun illumination and its nominal visible disc.
    sun_obj.rotation_euler = nominal_sun_rotation
    sun_disc_obj.location = nominal_sun_location

    # Sweep Earth from centered behind the target, to a near-limb placement,
    # then just beyond the geometrical camera field. Its disk can remain
    # partly visible when its center is outside; contact sheets show the limb.
    earth_cases = (
        ("center", 0.0),
        # Put the Earth limb inside the frame, close to its edge. Moving its
        # center farther away than the angular radius put the disk entirely
        # outside in the narrow-lens renders, so the center is placed just
        # inside the apparent limb for this case.
        ("limb_near_edge", min(89.0, earth_apparent_radius_deg + lens_half_fov_deg * 0.75)),
        ("just_outside", min(89.0, earth_apparent_radius_deg + lens_half_fov_deg + 1.0)),
    )
    for case, off_axis in earth_cases:
        set_earth_position(
            earth_root, target_point, cam_midpoint, camera_rotation, off_axis,
        )
        bpy.context.view_layer.update()
        earth_uv = earth_center_uv(camera)
        sun_uv = world_to_camera_view(scene, camera, sun_disc_obj.location)
        for variant, use_glare in effect_variants:
            filename = f"mode{MODE}_{optic}_earth_{case}_{variant}.png"
            render_variant(OUT / filename, use_glare, glare_node)
            rows.append([
                MODE, MODE_CONFIG["name"], optic, "earth", case, off_axis,
                f"{sun_uv.x:.6f}", f"{sun_uv.y:.6f}",
                f"{earth_uv.x:.6f}", f"{earth_uv.y:.6f}",
                f"{earth_apparent_radius_deg:.6f}", variant, filename,
            ])

log_suffix = "earth_position_log" if EARTH_ONLY else "source_position_log"
with (OUT / f"mode{MODE}_{log_suffix}.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "mode", "mode_name", "optic", "source", "source_case", "setting_deg",
        "sun_u", "sun_v", "earth_center_u", "earth_center_v",
        "earth_apparent_radius_deg", "effect_variant", "image",
    ])
    writer.writerows(rows)

(OUT / "README.txt").write_text(
    f"Mode {MODE}: {MODE_CONFIG['name']}\n"
    "Six source positions per optic: Sun centered/near edge/just outside; Earth centered/near limb/just outside.\n"
    "Each position has a plain AgX baseline and a generic Fog Glow 0.20 diagnostic candidate.\n"
    "Sun-disc positions are swept independently while the mode's directional Sun illumination is held fixed.\n"
    "Earth off-axis settings use the transformed Earth mesh radius and camera distance to estimate the apparent limb; inspect the images and CSV projections to verify the rendered edge.\n"
    "Diagnostic only. No glare effect is enabled in production.\n",
    encoding="utf-8",
)

for name in ("_video_tmp", "images", "videos"):
    try:
        (Path(OUTPUT_DIR) / name).rmdir()
    except OSError:
        pass
print(f"Source-position diagnostics complete for mode {MODE}: {OUT}", flush=True)
