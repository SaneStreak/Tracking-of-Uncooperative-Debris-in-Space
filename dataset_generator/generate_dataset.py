import bpy
import mathutils
import csv
import math
import os
import random
import glob

# ==========================================
# 1. PATH RESOLUTION & SETUP
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))
ASSETS_MODELS = os.path.join(PROJECT_ROOT, "assets", "models")
TEXTURES_DIR = os.path.join(ASSETS_MODELS, "Textures")
EARTH_TEX_PATH = os.path.join(PROJECT_ROOT, "assets", "textures", "earth_albedo.jpg")

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "data", "orbital_synthetic_v1")
IMAGES_DIR = os.path.join(OUTPUT_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)
CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

TARGET_MODEL_NAME = "Satellite.obj"
MODEL_PATH = os.path.join(ASSETS_MODELS, TARGET_MODEL_NAME)

TOTAL_SAMPLES = 10
STEREO_BASELINE = 2.0  # 2.0m stereo baseline

# ==========================================
# 2. SCENE RESET & CYCLES CONFIGURATION
# ==========================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 32
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024

if scene.world is None:
    scene.world = bpy.data.worlds.new("SpaceWorld")

scene.world.use_nodes = True
bg_node = scene.world.node_tree.nodes.get("Background")
if bg_node:
    bg_node.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    bg_node.inputs['Strength'].default_value = 0.0

# ==========================================
# 3. IMPORT TARGET & TEXTURE SLOTS
# ==========================================
if TARGET_MODEL_NAME.endswith(".obj"):
    bpy.ops.wm.obj_import(filepath=MODEL_PATH)
elif TARGET_MODEL_NAME.endswith(".stl"):
    bpy.ops.wm.stl_import(filepath=MODEL_PATH)

target_objects = [obj for obj in bpy.context.selected_objects if obj.type == 'MESH']
if not target_objects:
    raise RuntimeError(f"Failed to import mesh from {MODEL_PATH}")

root_target = bpy.data.objects.new("Target_Root", None)
root_target.location = (0, 0, 0)
bpy.context.collection.objects.link(root_target)

for obj in target_objects:
    obj.parent = root_target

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

        if any(n.type == 'TEX_IMAGE' and n.image is not None for n in nodes):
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
# 4. EARTH BACKGROUND & ATMOSPHERE HALO
# ==========================================
earth_obj = None
if os.path.exists(EARTH_TEX_PATH):
    # 1. Create Smooth High-Resolution Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=128, 
        ring_count=64, 
        radius=800.0, 
        location=(0, 1500.0, -400.0)
    )
    earth_obj = bpy.context.active_object
    earth_obj.name = "Earth_Sphere"

    for poly in earth_obj.data.polygons:
        poly.use_smooth = True

    # 2. Build Corrected Earth Shader Network
    earth_mat = bpy.data.materials.new(name="Mat_Earth_Atmosphere")
    earth_mat.use_nodes = True
    e_nodes = earth_mat.node_tree.nodes
    e_links = earth_mat.node_tree.links
    e_nodes.clear()

    # Create Nodes
    node_out = e_nodes.new(type='ShaderNodeOutputMaterial')
    node_mix = e_nodes.new(type='ShaderNodeMixShader')
    node_bsdf = e_nodes.new(type='ShaderNodeBsdfPrincipled')
    node_emit = e_nodes.new(type='ShaderNodeEmission')
    node_fresnel = e_nodes.new(type='ShaderNodeLayerWeight')
    node_tex = e_nodes.new(type='ShaderNodeTexImage')
    node_tex_coord = e_nodes.new(type='ShaderNodeTexCoord')

    # Load 4K Albedo Map & link UVs
    node_tex.image = bpy.data.images.load(EARTH_TEX_PATH)
    e_links.new(node_tex_coord.outputs['UV'], node_tex.inputs['Vector'])
    e_links.new(node_tex.outputs['Color'], node_bsdf.inputs['Base Color'])
    
    node_bsdf.inputs['Roughness'].default_value = 0.8
    node_bsdf.inputs['Metallic'].default_value = 0.0

    # Atmospheric Rim Glow (Emissive Cyan)
    node_emit.inputs['Color'].default_value = (0.2, 0.6, 1.0, 1.0)
    node_emit.inputs['Strength'].default_value = 3.0

    # Layer Weight Fresnel (0 at center, 1 at grazing horizon)
    node_fresnel.inputs['Blend'].default_value = 0.15

    # Correct Slot Assignment:
    # Slot 1 (Fac = 0, Center)  -> Principled BSDF (Earth Continents/Clouds)
    # Slot 2 (Fac = 1, Rim/Edge)-> Emission (Atmosphere Halo)
    e_links.new(node_fresnel.outputs['Fresnel'], node_mix.inputs['Fac'])
    e_links.new(node_bsdf.outputs['BSDF'], node_mix.inputs[1])       # Center surface
    e_links.new(node_emit.outputs['Emission'], node_mix.inputs[2])   # Horizon rim glow
    e_links.new(node_mix.outputs['Shader'], node_out.inputs['Surface'])

    earth_obj.data.materials.append(earth_mat)

# ==========================================
# 5. LIGHTING SETUP
# ==========================================
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 6.0
sun_obj = bpy.data.objects.new(name="SunLight", object_data=sun_data)
bpy.context.collection.objects.link(sun_obj)

albedo_data = bpy.data.lights.new(name="EarthAlbedo", type='SUN')
albedo_data.energy = 0.5
albedo_data.color = (0.55, 0.75, 1.0)
albedo_obj = bpy.data.objects.new(name="EarthAlbedo", object_data=albedo_data)
bpy.context.collection.objects.link(albedo_obj)

# ==========================================
# 6. STEREO CAMERAS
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
# 7. GENERATION & METADATA LOGGING LOOP
# ==========================================
with open(CSV_PATH, mode='w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow([
        "frame_id", "cam_id", "target_model", "background_type",
        "tx", "ty", "tz",
        "qw", "qx", "qy", "qz",
        "sun_x", "sun_y", "sun_z"
    ])

    for frame_id in range(TOTAL_SAMPLES):
        # 1. Random 3D satellite tumble
        root_target.rotation_euler = (
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360))
        )

        # 2. Random Sun vector
        phi = math.radians(random.uniform(0, 360))
        theta = math.radians(random.uniform(20, 160))
        sun_dir = (
            math.sin(theta) * math.cos(phi),
            math.sin(theta) * math.sin(phi),
            math.cos(theta)
        )
        sun_obj.rotation_euler = (theta, 0, phi)
        albedo_obj.rotation_euler = (theta + math.pi, 0, phi)

        # 3. Dynamic distance & pan
        dist = random.uniform(6.0, 16.0)
        pan_x = random.uniform(-0.3, 0.3)
        pan_y = random.uniform(-0.3, 0.3)

        cam_l.location = mathutils.Vector((pan_x - (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_r.location = mathutils.Vector((pan_x + (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_l.rotation_euler = (math.radians(90), 0, 0)
        cam_r.rotation_euler = (math.radians(90), 0, 0)

        # 4. Background variation: 50% Earth Nadir, 50% Deep Space
        has_earth = (frame_id % 2 == 0) and (earth_obj is not None)
        if earth_obj:
            earth_obj.hide_render = not has_earth
            if has_earth:
                # Randomize Earth's rotation to expose varied terrain/oceans
                earth_obj.rotation_euler = (
                    math.radians(random.uniform(0, 360)),
                    math.radians(random.uniform(0, 360)),
                    math.radians(random.uniform(0, 360))
                )

        bpy.context.view_layer.update()

        bg_tag = "earth_nadir" if has_earth else "deep_space"

        # 5. Render Stereo Pair
        for cam_id, cam_obj in [("left", cam_l), ("right", cam_r)]:
            scene.camera = cam_obj
            img_filename = f"frame_{frame_id:04d}_{cam_id}.png"
            scene.render.filepath = os.path.join(IMAGES_DIR, img_filename)
            bpy.ops.render.render(write_still=True)

            mat_rel = cam_obj.matrix_world.inverted() @ root_target.matrix_world
            t = mat_rel.to_translation()
            q = mat_rel.to_quaternion()

            writer.writerow([
                frame_id, cam_id, TARGET_MODEL_NAME, bg_tag,
                t.x, t.y, t.z,
                q.w, q.x, q.y, q.z,
                sun_dir[0], sun_dir[1], sun_dir[2]
            ])

print(f"Generated {TOTAL_SAMPLES} pairs (Earth + Space) to {OUTPUT_DIR}")