"""Render a fixed production scene through legacy AgX and sensor-response paths."""

import os
import re
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_DIR = Path(__file__).resolve().parent
GENERATOR_PATH = SCRIPT_DIR / "generate_dataset_video.py"
PROJECT_ROOT = SCRIPT_DIR.parent
OUTPUT_BASE = PROJECT_ROOT / "data" / "sensor_response_comparison"
OUTPUT_BASE.mkdir(parents=True, exist_ok=True)
run_number = 1
while (OUTPUT_BASE / f"run_{run_number:02d}").exists():
    run_number += 1
OUT = OUTPUT_BASE / f"run_{run_number:02d}"
OUT.mkdir()

os.environ["SPACE_DATASET_SCENE_MODE"] = "3"
os.environ.pop("SPACE_DATASET_BATCH_RUN", None)
source = GENERATOR_PATH.read_text(encoding="utf-8")
setup_source = source.split("# 17. CSV", 1)[0]
output_block = re.compile(
    r"if IS_BATCH_MODE_RUN:\n    OUTPUT_DIR = os\.path\.join\([\s\S]*?\nelse:\n    OUTPUT_DIR = os\.path\.join\(PROJECT_ROOT, \"data\", MODE_OUTPUT_FOLDERS\[SCENE_MODE\]\)"
)
setup_source, count = output_block.subn(
    "OUTPUT_DIR = r\"" + str(OUT).replace("\\", "\\\\") + "\"",
    setup_source,
    count=1,
)
if count != 1:
    raise RuntimeError("Could not redirect generator setup to the diagnostic output folder")
exec(compile(setup_source, str(GENERATOR_PATH), "exec"), globals(), globals())

# Fixed backlit setup matching the prior glare comparison.
target_point = root_target.matrix_world.translation.copy()
root_target.rotation_quaternion = initial_quaternion
bpy.context.view_layer.update()
target_point = root_target.matrix_world.translation.copy()
range_m = 50.0
cam_midpoint = target_point + Vector((0.0, -range_m, 0.0))
camera = cameras["tele1300"]["left"]
camera.location = cam_midpoint + Vector((-STEREO_BASELINE_M / 2.0, 0.0, 0.0))
point_cameras_parallel(camera, cameras["tele1300"]["right"], target_point)
bpy.context.view_layer.update()
camera_rotation = camera.matrix_world.to_quaternion()
scene.camera = camera
camera.data.dof.focus_distance = range_m
set_earth_position(earth_root, target_point, cam_midpoint, camera_rotation, MODE_CONFIG["earth_off_axis_deg"])
set_sun_direction(sun_obj, sun_disc_obj, target_point, cam_midpoint, camera_rotation, 180.0)
bpy.context.view_layer.update()
scene.cycles.samples = min(RENDER_SAMPLES, 96)

# Baseline: current display-referred AgX output with no sensor conversion.
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = EXPOSURE_EV
baseline = OUT / "baseline_agx.png"
scene.render.filepath = str(baseline)
bpy.ops.render.render(write_still=True)

# New path: scene-linear EXR -> exposure/full-well/ADC -> display PNG.
response = OUT / "sensor_response.png"
render_sensor_frame(str(response), RANDOM_SEED + SENSOR_NOISE_SEED_OFFSET)

# Exercise the shot/read-noise branch independently; the production TEST mode
# normally disables stochastic noise to keep short diagnostic renders stable.
SENSOR_NOISE_ENABLED = True
noisy_response = OUT / "sensor_response_with_noise.png"
render_sensor_frame(str(noisy_response), RANDOM_SEED + SENSOR_NOISE_SEED_OFFSET + 1)

(OUT / "README.txt").write_text(
    "Fixed-scene comparison of the previous AgX display path and the new sensor-response path.\n"
    "Scene: mode 3, 50 m, 1300 mm, Sun behind target, fixed target pose.\n"
    "sensor_response.png is generated from scene-linear EXR data, followed by exposure, full-well clipping, ADC quantization, and sRGB display encoding.\n"
    "TEST mode disables random shot/read noise so differences are deterministic.\n"
    "This validates the processing order and output generation; exposure-to-electron gain still needs calibration against the real sensor.\n",
    encoding="utf-8",
)
print(f"Sensor response comparison complete: {OUT}", flush=True)
