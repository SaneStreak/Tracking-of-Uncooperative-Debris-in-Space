import bpy
import mathutils
from bpy_extras.object_utils import world_to_camera_view
import csv
import math
import sys
import os
import random
import glob

# Ensure Blender's internal Python can access local packages
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(SCRIPT_DIR, "packages"))

import cv2
import numpy as np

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

for old_img in glob.glob(os.path.join(IMAGES_DIR, "*.png")):
    try:
        os.remove(old_img)
    except OSError:
        pass

TARGET_MODEL_NAME = "Satellite.obj"
MODEL_PATH = os.path.join(ASSETS_MODELS, TARGET_MODEL_NAME)

TOTAL_SAMPLES = 200
STEREO_BASELINE = 2.0  # 2.0m stereo baseline for depth triangulation[cite: 2]

# ==========================================
# 2. SCENE RESET & OPTIX GPU SETUP
# ==========================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'

try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
except Exception:
    pass

scene.cycles.samples = 32
scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.render.image_settings.compression = 15

# ==========================================
# 3. SPARSE STARFIELD SHADER
# ==========================================
world = bpy.data.worlds.new("SpaceWorld_Stars")
scene.world = world
world.use_nodes = True
w_nodes = world.node_tree.nodes
w_links = world.node_tree.links
w_nodes.clear()

w_out = w_nodes.new(type='ShaderNodeOutputWorld')
w_bg = w_nodes.new(type='ShaderNodeBackground')
w_voronoi = w_nodes.new(type='ShaderNodeTexVoronoi')
w_color_ramp = w_nodes.new(type='ShaderNodeValToRGB')

w_voronoi.feature = 'F1'
w_voronoi.inputs['Scale'].default_value = 180.0

w_color_ramp.color_ramp.elements[0].position = 0.996
w_color_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
w_color_ramp.color_ramp.elements[1].position = 0.9995
w_color_ramp.color_ramp.elements[1].color = (1.0, 1.1, 1.4, 1.0)

w_links.new(w_voronoi.outputs['Distance'], w_color_ramp.inputs['Fac'])
w_links.new(w_color_ramp.outputs['Color'], w_bg.inputs['Color'])
w_bg.inputs['Strength'].default_value = 1.0
w_links.new(w_bg.outputs['Background'], w_out.inputs['Surface'])

# ==========================================
# 4. TARGET IMPORT & RIGID PARENTING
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
# 5. LIGHTING & 2-LAYER REALISTIC LEO EARTH
# ==========================================
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 8.5
sun_obj = bpy.data.objects.new(name="SunLight", object_data=sun_data)
bpy.context.collection.objects.link(sun_obj)

earth_root = None
earth_surface_obj = None
earth_atmo_obj = None

if os.path.exists(EARTH_TEX_PATH):
    earth_root = bpy.data.objects.new("Earth_System_Root", None)
    # Position earth so horizon stretches across lower-to-mid FOV[cite: 2, 6]
    earth_root.location = (0, 1100.0, -2550.0)
    bpy.context.collection.objects.link(earth_root)

    # 1. Inner Surface Sphere (R = 2400m)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=2400.0, location=(0, 0, 0))
    earth_surface_obj = bpy.context.active_object
    earth_surface_obj.name = "Earth_Surface"
    earth_surface_obj.parent = earth_root
    for poly in earth_surface_obj.data.polygons:
        poly.use_smooth = True

    earth_mat = bpy.data.materials.new(name="Mat_Earth_Surface")
    earth_mat.use_nodes = True
    e_nodes = earth_mat.node_tree.nodes
    e_links = earth_mat.node_tree.links
    e_nodes.clear()

    node_out = e_nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = e_nodes.new(type='ShaderNodeBsdfPrincipled')
    node_tex = e_nodes.new(type='ShaderNodeTexImage')
    node_tex_coord = e_nodes.new(type='ShaderNodeTexCoord')

    node_tex.image = bpy.data.images.load(EARTH_TEX_PATH)
    e_links.new(node_tex_coord.outputs['UV'], node_tex.inputs['Vector'])
    e_links.new(node_tex.outputs['Color'], node_bsdf.inputs['Base Color'])
    node_bsdf.inputs['Roughness'].default_value = 0.9
    node_bsdf.inputs['Metallic'].default_value = 0.0
    e_links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    earth_surface_obj.data.materials.append(earth_mat)

    # 2. Outer Atmospheric Rayleigh Shell (R = 2420m)[cite: 2, 13]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=2420.0, location=(0, 0, 0))
    earth_atmo_obj = bpy.context.active_object
    earth_atmo_obj.name = "Earth_Atmosphere_Shell"
    earth_atmo_obj.parent = earth_root
    for poly in earth_atmo_obj.data.polygons:
        poly.use_smooth = True

    atmo_mat = bpy.data.materials.new(name="Mat_Earth_Atmosphere_Rayleigh")
    atmo_mat.use_nodes = True
    a_nodes = atmo_mat.node_tree.nodes
    a_links = atmo_mat.node_tree.links
    a_nodes.clear()

    a_out = a_nodes.new(type='ShaderNodeOutputMaterial')
    a_transparent = a_nodes.new(type='ShaderNodeBsdfTransparent')
    a_emission = a_nodes.new(type='ShaderNodeEmission')
    a_mix = a_nodes.new(type='ShaderNodeMixShader')
    a_fresnel = a_nodes.new(type='ShaderNodeLayerWeight')
    a_color_ramp = a_nodes.new(type='ShaderNodeValToRGB')

    # Rayleigh Scattering Cyan-Blue Hue[cite: 2, 13]
    a_emission.inputs['Color'].default_value = (0.22, 0.65, 1.0, 1.0)
    a_emission.inputs['Strength'].default_value = 4.0
    a_fresnel.inputs['Blend'].default_value = 0.08

    # Soft falloff at horizon edge[cite: 2]
    a_color_ramp.color_ramp.elements[0].position = 0.15
    a_color_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    a_color_ramp.color_ramp.elements[1].position = 0.95
    a_color_ramp.color_ramp.elements[1].color = (1, 1, 1, 1)

    a_links.new(a_fresnel.outputs['Facing'], a_color_ramp.inputs['Fac'])
    a_links.new(a_color_ramp.outputs['Color'], a_mix.inputs['Fac'])
    a_links.new(a_transparent.outputs['BSDF'], a_mix.inputs[1])
    a_links.new(a_emission.outputs['Emission'], a_mix.inputs[2])
    a_links.new(a_mix.outputs['Shader'], a_out.inputs['Surface'])
    earth_atmo_obj.data.materials.append(atmo_mat)

# ==========================================
# 6. STEREO CAMERAS
# ==========================================
cam_l_data = bpy.data.cameras.new("Cam_Left")
cam_l = bpy.data.objects.new("Cam_Left", cam_l_data)
cam_r_data = bpy.data.cameras.new("Cam_Right")
cam_r = bpy.data.objects.new("Cam_Right", cam_r_data)

cam_l_data.lens = 35
cam_r_data.lens = 35
cam_l_data.clip_end = 10000.0
cam_r_data.clip_end = 10000.0

bpy.context.collection.objects.link(cam_l)
bpy.context.collection.objects.link(cam_r)

# ==========================================
# 7. EXACT GEOMETRIC SOLAR FLARE HELPER
# ==========================================
def apply_sensor_solar_bloom(image: np.ndarray, sun_source_pos: mathutils.Vector, cam_obj, frame_id: int, occluded: bool = False) -> np.ndarray:
    if occluded:
        return image

    h, w, _ = image.shape
    co_2d = world_to_camera_view(bpy.context.scene, cam_obj, sun_source_pos)

    if co_2d.z <= 0.0:
        return image

    sx = co_2d.x * w
    sy = (1.0 - co_2d.y) * h

    margin_w = w * 0.4
    margin_h = h * 0.4
    if not (-margin_w <= sx <= w + margin_w and -margin_h <= sy <= h + margin_h):
        return image

    rng = random.Random(frame_id)
    img_f = image.astype(np.float32)

    ndc_dist = math.sqrt((co_2d.x - 0.5) ** 2 + (co_2d.y - 0.5) ** 2)
    intensity = min(1.0, max(0.2, 1.25 - ndc_dist * 0.7))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
    theta = np.arctan2(yy - sy, xx - sx)

    core_sigma = w * 0.035
    mid_sigma = w * 0.12
    outer_sigma = w * 0.32
    core = np.exp(-(dist ** 2) / (2 * core_sigma ** 2))
    mid = np.exp(-(dist ** 2) / (2 * mid_sigma ** 2))
    outer = np.exp(-(dist ** 2) / (2 * outer_sigma ** 2))

    flare_layer = (
        core[..., None] * np.array([255, 255, 255], dtype=np.float32) * 1.0
        + mid[..., None] * np.array([255, 235, 210], dtype=np.float32) * 0.55
        + outer[..., None] * np.array([240, 180, 140], dtype=np.float32) * 0.25
    )

    n_rays = rng.choice([6, 8, 8, 10, 12])
    phase = rng.uniform(0, 2 * math.pi)
    base_length = w * 0.95
    center_fade = 1.0 - np.exp(-(dist ** 2) / (2 * (core_sigma * 1.6) ** 2))

    rays_total = np.zeros((h, w), dtype=np.float32)
    for k in range(n_rays):
        ray_angle = phase + k * (2 * math.pi / n_rays) + rng.uniform(-0.04, 0.04)
        length_k = base_length * rng.uniform(0.4, 1.6)
        inten_k = rng.uniform(0.4, 1.2)
        sharpness_k = 18.0 + 16.0 * inten_k

        dtheta = np.angle(np.exp(1j * (theta - ray_angle)))
        angular = np.exp(-(dtheta ** 2) * sharpness_k)
        radial = np.exp(-dist / length_k)
        rays_total += inten_k * angular * radial

    rays_total *= center_fade
    flare_layer += rays_total[..., None] * np.array([255, 245, 235], dtype=np.float32) * 0.85
    img_f += flare_layer * (0.85 * intensity)

    cx, cy = w / 2.0, h / 2.0
    dx, dy = cx - sx, cy - sy
    ghost_palette = [
        (180, 255, 180), (255, 180, 255), (255, 220, 140),
        (255, 200, 120), (220, 255, 255), (200, 160, 255),
    ]
    for _ in range(rng.randint(3, 6)):
        t = rng.uniform(0.25, 1.8)
        gx, gy = cx + dx * t, cy + dy * t
        r_px = rng.uniform(0.015, 0.045) * w
        gdist = np.sqrt((xx - gx) ** 2 + (yy - gy) ** 2)
        if rng.random() < 0.35:
            blob = np.exp(-((gdist - r_px) ** 2) / (2 * (r_px * 0.18) ** 2))
        else:
            blob = np.exp(-(gdist ** 2) / (2 * r_px ** 2))
        color = np.array(rng.choice(ghost_palette), dtype=np.float32)
        img_f += blob[..., None] * color * rng.uniform(0.08, 0.3)

    return np.clip(img_f, 0, 255).astype(np.uint8)

# ==========================================
# 8. GENERATION & METADATA LOGGING LOOP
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
        # 1. 3D Tumbling Rotation[cite: 2]
        root_target.rotation_euler = (
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360)),
            math.radians(random.uniform(0, 360))
        )

        dist = random.uniform(6.0, 16.0)
        pan_x = random.uniform(-0.3, 0.3)
        pan_y = random.uniform(-0.3, 0.3)

        cam_l.location = mathutils.Vector((pan_x - (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_r.location = mathutils.Vector((pan_x + (STEREO_BASELINE / 2.0), -dist, pan_y))
        cam_l.rotation_euler = (math.radians(90), 0, 0)
        cam_r.rotation_euler = (math.radians(90), 0, 0)

        # 2. Monte Carlo 4-pi Celestial Sun Position[cite: 2]
        phi = math.radians(random.uniform(0, 360))
        theta = math.radians(random.uniform(15, 165))

        sun_source_pos = mathutils.Vector((
            math.sin(theta) * math.cos(phi) * 4000.0,
            math.sin(theta) * math.sin(phi) * 4000.0,
            math.cos(theta) * 4000.0
        ))

        light_ray_dir = -sun_source_pos.normalized()
        rot_quat = light_ray_dir.to_track_quat('-Z', 'Y')
        sun_obj.rotation_euler = rot_quat.to_euler()

        # 3. Earth Rotation & Visibility (50/50 Nadir vs Deep Space)[cite: 2, 4]
        has_earth = (frame_id % 2 == 0) and (earth_root is not None)
        if earth_root:
            earth_surface_obj.hide_render = not has_earth
            earth_atmo_obj.hide_render = not has_earth
            if has_earth:
                earth_root.rotation_euler = (
                    math.radians(random.uniform(-20, 20)),
                    math.radians(random.uniform(0, 360)),
                    math.radians(random.uniform(-15, 15))
                )

        bpy.context.view_layer.update()
        bg_tag = "earth_nadir" if has_earth else "deep_space"

        for cam_id, cam_obj in [("left", cam_l), ("right", cam_r)]:
            scene.camera = cam_obj
            img_filename = f"frame_{frame_id:04d}_{cam_id}.png"
            img_full_path = os.path.join(IMAGES_DIR, img_filename)
            scene.render.filepath = img_full_path

            bpy.ops.render.render(write_still=True)

            # Raycast occlusion check (only target body blocks the sun)[cite: 2]
            depsgraph = bpy.context.evaluated_depsgraph_get()
            ray_origin = cam_obj.matrix_world.translation
            ray_dir = (sun_source_pos - ray_origin).normalized()
            hit, loc, normal, face_idx, hit_obj, matrix = scene.ray_cast(
                depsgraph, ray_origin, ray_dir
            )
            
            sun_occluded = False
            if hit and (loc - ray_origin).length < (dist * 1.5):
                sun_occluded = True

            raw_bgr = cv2.imread(img_full_path)
            if raw_bgr is not None:
                final_bgr = apply_sensor_solar_bloom(
                    raw_bgr, sun_source_pos, cam_obj, frame_id, occluded=sun_occluded
                )
                cv2.imwrite(img_full_path, final_bgr)

            mat_rel = cam_obj.matrix_world.inverted() @ root_target.matrix_world
            t = mat_rel.to_translation()
            q = mat_rel.to_quaternion()

            writer.writerow([
                frame_id, cam_id, TARGET_MODEL_NAME, bg_tag,
                t.x, t.y, t.z,
                q.w, q.x, q.y, q.z,
                sun_source_pos.x, sun_source_pos.y, sun_source_pos.z
            ])

print(f"Generated {TOTAL_SAMPLES} pairs with realistic LEO horizon & atmosphere to {OUTPUT_DIR}")