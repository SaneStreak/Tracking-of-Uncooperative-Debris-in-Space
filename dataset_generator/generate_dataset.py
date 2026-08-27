import bpy
import mathutils
import csv
import math
import os
import random

# Base paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "..", "assets", "models")
OUTPUT_DIR = os.path.join(BASE_DIR, "..", "data", "orbital_synthetic_v1")
os.makedirs(os.path.join(OUTPUT_DIR, "images"), exist_ok=True)
CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

# Model configuration: choose 'satellite.obj' or '216_Kleopatra.obj'
MODEL_FILE = "satellite.obj" 
MODEL_PATH = os.path.join(ASSETS_DIR, MODEL_FILE)

# 1. Reset Scene & Configure Cycles
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 32
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024

# 2. Import 3D Object
if MODEL_FILE.endswith('.obj'):
    bpy.ops.wm.obj_import(filepath=MODEL_PATH)
target = bpy.context.selected_objects[0]
target.location = (0, 0, 0)

# 3. Create Sun Light
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 7.0
sun_obj = bpy.data.objects.new(name="SunLight", object_data=sun_data)
bpy.context.collection.objects.link(sun_obj)

# 4. Create Wide-Baseline Stereo Rig (b = 2.0m)
BASELINE = 2.0
cam_l_data = bpy.data.cameras.new("Cam_Left")
cam_l = bpy.data.objects.new("Cam_Left", cam_l_data)
cam_r_data = bpy.data.cameras.new("Cam_Right")
cam_r = bpy.data.objects.new("Cam_Right", cam_r_data)

bpy.context.collection.objects.link(cam_l)
bpy.context.collection.objects.link(cam_r)

# 5. Render Loop (10 test frames first)
SAMPLES = 10

with open(CSV_PATH, mode='w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow([
        "frame_id", "cam_id", "target_model",
        "tx", "ty", "tz", 
        "qw", "qx", "qy", "qz",
        "sun_x", "sun_y", "sun_z"
    ])

    for frame_id in range(SAMPLES):
        # Random tumbling orientation
        target.rotation_euler = (
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360))
        )

        # Random Sun angle
        phi = math.radians(random.uniform(0, 360))
        theta = math.radians(random.uniform(15, 165))
        sun_dir = (math.sin(theta)*math.cos(phi), math.sin(theta)*math.sin(phi), math.cos(theta))
        sun_obj.rotation_euler = (theta, 0, phi)

        # Distance standoff (15m to 25m)
        dist = random.uniform(15.0, 25.0)
        cam_l.location = mathutils.Vector((-BASELINE / 2.0, -dist, 0.0))
        cam_r.location = mathutils.Vector(( BASELINE / 2.0, -dist, 0.0))
        cam_l.rotation_euler = (math.radians(90), 0, 0)
        cam_r.rotation_euler = (math.radians(90), 0, 0)

        bpy.context.view_layer.update()

        for cam_id, cam_obj in [("left", cam_l), ("right", cam_r)]:
            scene.camera = cam_obj
            img_name = f"frame_{frame_id:04d}_{cam_id}.png"
            scene.render.filepath = os.path.join(OUTPUT_DIR, "images", img_name)
            bpy.ops.render.render(write_still=True)

            # Ground truth relative transform (Cam -> Target)
            mat_rel = cam_obj.matrix_world.inverted() @ target.matrix_world
            t = mat_rel.to_translation()
            q = mat_rel.to_quaternion()

            writer.writerow([
                frame_id, cam_id, MODEL_FILE,
                t.x, t.y, t.z,
                q.w, q.x, q.y, q.z,
                sun_dir[0], sun_dir[1], sun_dir[2]
            ])

print(f"Generated {SAMPLES} test samples to {OUTPUT_DIR}")