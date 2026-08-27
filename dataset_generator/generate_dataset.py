import bpy
import mathutils
import csv
import math
import os
import random
import glob

# ==========================================
# 1. DIRECTORY CONFIGURATION
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_MODELS = os.path.join(PROJECT_ROOT, "assets", "models")
TEXTURES_DIR = os.path.join(ASSETS_MODELS, "Textures")

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "data", "orbital_synthetic_v1")
IMAGES_DIR = os.path.join(OUTPUT_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)
CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

TARGET_MODEL_NAME = "Satellite.obj"
MODEL_PATH = os.path.join(ASSETS_MODELS, TARGET_MODEL_NAME)

TOTAL_SAMPLES = 20  # Set to 1000+ for the full dataset
STEREO_BASELINE = 2.0  # 2.0 meter baseline between binocular cameras

# ==========================================
# 2. SCENE INITIALIZATION & CYCLES SETUP
# ==========================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 32
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024

# Create deep space empty world
if scene.world is None:
    scene.world = bpy.data.worlds.new("SpaceWorld")

scene.world.use_nodes = True
bg_node = scene.world.node_tree.nodes.get("Background")
if bg_node:
    bg_node.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    bg_node.inputs['Strength'].default_value = 0.0

# ==========================================
# 3. IMPORT TARGET, RIGID PARENTING & TEXTURES
# ==========================================
if TARGET_MODEL_NAME.endswith(".obj"):
    bpy.ops.wm.obj_import(filepath=MODEL_PATH)
elif TARGET_MODEL_NAME.endswith(".stl"):
    bpy.ops.wm.stl_import(filepath=MODEL_PATH)

target_objects = [obj for obj in bpy.context.selected_objects if obj.type == 'MESH']
if not target_objects:
    raise RuntimeError(f"Failed to import mesh from {MODEL_PATH}")

# 1. Create a master Root Empty to govern whole-body rigid rotation
root_target = bpy.data.objects.new("Target_Root", None)
root_target.location = (0, 0, 0)
bpy.context.collection.objects.link(root_target)

# 2. Parent every imported sub-mesh to the root
for obj in target_objects:
    obj.parent = root_target

# 3. Multi-texture slot matcher
all_textures = glob.glob(os.path.join(TEXTURES_DIR, "*.*"))
texture_map = {
    os.path.splitext(os.path.basename(p))[0].lower(): p
    for p in all_textures if p.lower().endswith(('.png', '.jpg', '.jpeg', '.tga'))
}

for obj in target_objects:
    for mat_slot in obj.material_slots:
        mat = mat_slot.material
        if not mat or not mat.use_nodes:
            continue
        
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        if not bsdf:
            continue

        has_tex = any(n.type == 'TEX_IMAGE' and n.image is not None for n in nodes)
        if has_tex:
            continue

        mat_name_clean = mat.name.lower().replace("mat_", "").replace("material_", "")
        matched_file = None

        if mat_name_clean in texture_map:
            matched_file = texture_map[mat_name_clean]
        else:
            for tex_key, tex_path in texture_map.items():
                if tex_key in mat_name_clean or mat_name_clean in tex_key:
                    matched_file = tex_path
                    break

        if matched_file:
            tex_node = nodes.new(type='ShaderNodeTexImage')
            tex_node.image = bpy.data.images.load(matched_file)
            links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])

# ==========================================
# 4. LIGHTING SETUP
# ==========================================
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 6.0
sun_obj = bpy.data.objects.new(name="SunLight", object_data=sun_data)
bpy.context.collection.objects.link(sun_obj)

albedo_data = bpy.data.lights.new(name="EarthAlbedo", type='SUN')
albedo_data.energy = 0.4
albedo_data.color = (0.5, 0.7, 1.0)
albedo_obj = bpy.data.objects.new(name="EarthAlbedo", object_data=albedo_data)
bpy.context.collection.objects.link(albedo_obj)

# ==========================================
# 5. STEREO CAMERA RIG
# ==========================================
cam_l_data = bpy.data.cameras.new("Cam_Left")
cam_l = bpy.data.objects.new("Cam_Left", cam_l_data)
cam_r_data = bpy.data.cameras.new("Cam_Right")
cam_r = bpy.data.objects.new("Cam_Right", cam_r_data)

cam_l_data.lens = 35
cam_r_data.lens = 35

bpy.context.collection.objects.link(cam_l)
bpy.context.collection.objects.link(cam_r)

# ==========================================
# 6. GENERATION & METADATA LOGGING LOOP
# ==========================================
with open(CSV_PATH, mode='w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow([
        "frame_id", "cam_id", "target_model",
        "tx", "ty", "tz",
        "qw", "qx", "qy", "qz",
        "sun_x", "sun_y", "sun_z"
    ])

    for frame_id in range(TOTAL_SAMPLES):
        # Full 3D sphere random tumble applied to the ROOT object
        rot_x = math.radians(random.uniform(0, 360))
        rot_y = math.radians(random.uniform(0, 360))
        rot_z = math.radians(random.uniform(0, 360))
        root_target.rotation_euler = (rot_x, rot_y, rot_z)

        # Solar direction vector
        phi = math.radians(random.uniform(0, 360))
        theta = math.radians(random.uniform(20, 160))
        sun_dir = (
            math.sin(theta) * math.cos(phi),
            math.sin(theta) * math.sin(phi),
            math.cos(theta)
        )
        sun_obj.rotation_euler = (theta, 0, phi)
        albedo_obj.rotation_euler = (theta + math.pi, 0, phi)

        # Dynamic distance (6m to 16m) and panning offset
        dist = random.uniform(6.0, 16.0)
        pan_x = random.uniform(-0.3, 0.3)
        pan_y = random.uniform(-0.3, 0.3)

        cam_l.location = mathutils.Vector((pan_x - (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_r.location = mathutils.Vector((pan_x + (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_l.rotation_euler = (math.radians(90), 0, 0)
        cam_r.rotation_euler = (math.radians(90), 0, 0)

        # Flush transforms across the scene hierarchy
        bpy.context.view_layer.update()

        # Render Left & Right Views
        for cam_id, cam_obj in [("left", cam_l), ("right", cam_r)]:
            scene.camera = cam_obj
            img_filename = f"frame_{frame_id:04d}_{cam_id}.png"
            scene.render.filepath = os.path.join(IMAGES_DIR, img_filename)
            bpy.ops.render.render(write_still=True)

            # Extract relative transform: Camera -> Target Root
            mat_rel = cam_obj.matrix_world.inverted() @ root_target.matrix_world
            t = mat_rel.to_translation()
            q = mat_rel.to_quaternion()

            writer.writerow([
                frame_id, cam_id, TARGET_MODEL_NAME,
                t.x, t.y, t.z,
                q.w, q.x, q.y, q.z,
                sun_dir[0], sun_dir[1], sun_dir[2]
            ])

print(f"Generated {TOTAL_SAMPLES} tumbling stereo pairs to {OUTPUT_DIR}")