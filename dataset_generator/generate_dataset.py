import bpy
import mathutils
import csv
import math
import os
import random
import glob


# ============================================================
# 1. PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

ASSETS_MODELS = os.path.join(PROJECT_ROOT, "assets", "models")
HDRI_PATH = os.path.join(PROJECT_ROOT, "assets", "textures", "HDR_galactic_plane_2.hdr")

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "data", "orbital_synthetic_v1")
IMAGES_DIR = os.path.join(OUTPUT_DIR, "images")
CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

os.makedirs(IMAGES_DIR, exist_ok=True)

EARTH_BLEND_PATH = r"C:\Users\sanch\Documents\earth.blend"


# ============================================================
# 2. TARGET MODEL
# ============================================================

TARGET_MODEL_NAME = "SpaceXStarlinkSatelliteHighRes(Packed).blend"
MODEL_PATH = os.path.join(ASSETS_MODELS, TARGET_MODEL_NAME)

if not os.path.exists(MODEL_PATH):
    raise RuntimeError(f"Target model not found:\n{MODEL_PATH}")


# ============================================================
# 3. DATASET PARAMETERS
# ============================================================

TOTAL_SAMPLES = 20
STEREO_BASELINE = 2.0
RANDOM_SEED = 42
random.seed(RANDOM_SEED)


# ============================================================
# 4. SOLAR PARAMETERS
# ============================================================

SUN_ANGULAR_DIAMETER_DEG = 0.53
SUN_STRENGTH = 1361.0
SUN_TEMPERATURE_K = 5778.0

SUN_DISC_DISTANCE = 20000.0
SUN_DISC_EMISSION_STRENGTH = 120.0
SUN_DISC_COLOR = (1.0, 0.95, 0.85, 1.0)


# ============================================================
# 5. DISPLAY EXPOSURE
# ============================================================

PREVIEW_EXPOSURE = -4.0


# ============================================================
# 6. CAMERA PARAMETERS
# ============================================================

CAMERA_LENS_MM = 35.0
CAMERA_SENSOR_WIDTH_MM = 36.0

TARGET_APPARENT_DIAMETER_MIN_DEG = 20.0
TARGET_APPARENT_DIAMETER_MAX_DEG = 35.0

CAMERA_PAN_X = 0.3
CAMERA_PAN_Z = 0.3


# ============================================================
# 7. EARTH PARAMETERS
# ============================================================

EARTH_RADIUS = 6_371_000.0
TARGET_ALTITUDE = 550_000.0
EARTH_CENTER_DISTANCE = EARTH_RADIUS + TARGET_ALTITUDE


# ============================================================
# 8. CLEAR OLD OUTPUT
# ============================================================

for old_img in glob.glob(os.path.join(IMAGES_DIR, "*.png")):
    try:
        os.remove(old_img)
    except OSError:
        pass


# ============================================================
# 9. RESET BLENDER
# ============================================================

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ============================================================
# 10. RENDER ENGINE
# ============================================================

scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = 128

try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
except Exception as exc:
    print(f"WARNING: OptiX setup failed: {exc}")


# ============================================================
# 11. RENDER RESOLUTION
# ============================================================

scene.render.resolution_x = 1024
scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100


# ============================================================
# 12. IMAGE OUTPUT
# ============================================================

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.render.image_settings.compression = 15


# ============================================================
# 13. COMPOSITOR
# ============================================================

scene.render.use_compositing = False


# ============================================================
# 14. COLOR MANAGEMENT
# ============================================================

try:
    scene.view_settings.view_transform = "AgX"
except Exception:
    pass

try:
    scene.view_settings.look = "None"
except Exception:
    pass

scene.view_settings.exposure = PREVIEW_EXPOSURE
scene.view_settings.gamma = 1.0


# ============================================================
# 15. WORLD / SPACE BACKGROUND
# ============================================================

if not os.path.exists(HDRI_PATH):
    raise RuntimeError(f"HDRI not found:\n{HDRI_PATH}")

world = bpy.data.worlds.new("SpaceWorld_HDRI")
scene.world = world
world.use_nodes = True

w_nodes = world.node_tree.nodes
w_links = world.node_tree.links
w_nodes.clear()

w_out = w_nodes.new(type="ShaderNodeOutputWorld")
w_camera_bg = w_nodes.new(type="ShaderNodeBackground")
w_camera_bg.name = "Visible Space Background"
w_camera_bg.inputs["Strength"].default_value = 16.0

w_dark_bg = w_nodes.new(type="ShaderNodeBackground")
w_dark_bg.name = "Non Camera Background"
w_dark_bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
w_dark_bg.inputs["Strength"].default_value = 0.0

w_env_tex = w_nodes.new(type="ShaderNodeTexEnvironment")
w_env_tex.name = "Galactic HDRI"
w_env_tex.image = bpy.data.images.load(HDRI_PATH)
w_env_tex.image.colorspace_settings.name = "Linear Rec.709"

w_mapping = w_nodes.new(type="ShaderNodeMapping")
w_tex_coord = w_nodes.new(type="ShaderNodeTexCoord")
w_light_path = w_nodes.new(type="ShaderNodeLightPath")

w_mix = w_nodes.new(type="ShaderNodeMixShader")
w_mix.name = "Background Lighting Split"

w_links.new(w_tex_coord.outputs["Generated"], w_mapping.inputs["Vector"])
w_links.new(w_mapping.outputs["Vector"], w_env_tex.inputs["Vector"])
w_links.new(w_env_tex.outputs["Color"], w_camera_bg.inputs["Color"])
w_links.new(w_light_path.outputs["Is Camera Ray"], w_mix.inputs["Fac"])
w_links.new(w_dark_bg.outputs["Background"], w_mix.inputs[1])
w_links.new(w_camera_bg.outputs["Background"], w_mix.inputs[2])
w_links.new(w_mix.outputs["Shader"], w_out.inputs["Surface"])


# ============================================================
# 16. LOAD TARGET MODEL
# ============================================================

print()
print("=" * 60)
print("LOADING TARGET MODEL")
print("=" * 60)
print(MODEL_PATH)

target_collection = bpy.data.collections.new("Target_Model")
scene.collection.children.link(target_collection)

with bpy.data.libraries.load(MODEL_PATH, link=False, recursive=True) as (data_from, data_to):
    data_to.objects = list(data_from.objects)
    data_to.actions = list(data_from.actions)

loaded_objects = [obj for obj in data_to.objects if obj is not None]

if not loaded_objects:
    raise RuntimeError("No objects were loaded from the target .blend file.")

for obj in loaded_objects:
    if target_collection not in obj.users_collection:
        target_collection.objects.link(obj)

target_objects = [obj for obj in loaded_objects if obj.type == "MESH"]
armature_objects = [obj for obj in loaded_objects if obj.type == "ARMATURE"]

print(f"Loaded objects: {len(loaded_objects)}")
print(f"Mesh objects: {len(target_objects)}")
print(f"Armatures: {len(armature_objects)}")


# ============================================================
# 17. DISABLE ASSET CAMERAS AND LIGHTS
# ============================================================

for obj in loaded_objects:
    if obj.type in {"CAMERA", "LIGHT"}:
        obj.hide_render = True


# ============================================================
# 18. DISABLE ENGINE EMISSION
# ============================================================

engine_emission_material = bpy.data.materials.get("Engine Emission")

if engine_emission_material and engine_emission_material.node_tree:
    engine_emission_disabled = False

    for node in engine_emission_material.node_tree.nodes:
        if node.type != "EMISSION":
            continue

        strength_socket = node.inputs.get("Strength")

        if strength_socket is None:
            continue

        previous_strength = strength_socket.default_value
        engine_emission_material["OriginalEmissionStrength"] = previous_strength
        strength_socket.default_value = 0.0
        engine_emission_disabled = True

    if engine_emission_disabled:
        print("Disabled Starlink Engine Emission for passive dataset generation.")
else:
    print("No Engine Emission material found.")


# ============================================================
# 19. DEPLOY SOLAR PANELS
# ============================================================

solar_armature = None

for obj in armature_objects:
    if obj.name == "Solar Panel Armature":
        solar_armature = obj
        break

if solar_armature is None and armature_objects:
    solar_armature = armature_objects[0]

if solar_armature is None:
    raise RuntimeError("No solar-panel armature was found.")

print(f"Solar-panel armature: {solar_armature.name}")

unfold_action = None

if solar_armature.animation_data and solar_armature.animation_data.action:
    action = solar_armature.animation_data.action
    if action.name.lower().startswith("unfold"):
        unfold_action = action

if unfold_action is None:
    for action in bpy.data.actions:
        if action.name == "Unfold":
            unfold_action = action
            break

if unfold_action is None:
    for action in bpy.data.actions:
        if action.name.lower().startswith("unfold"):
            unfold_action = action
            break

if unfold_action is None:
    raise RuntimeError("Could not find an Unfold action in the target blend.")

print(f"Using action: {unfold_action.name}")

if solar_armature.animation_data is None:
    solar_armature.animation_data_create()

solar_armature.animation_data.action = unfold_action

action_start, action_end = unfold_action.frame_range
print(f"Unfold range: {action_start} -> {action_end}")

scene.frame_set(math.ceil(action_end))
bpy.context.view_layer.update()

print("Solar panels deployed.")


# ============================================================
# 20. CALCULATE TARGET BOUNDS
# ============================================================

bpy.context.view_layer.update()

all_world_corners = []

for obj in target_objects:
    for corner in obj.bound_box:
        all_world_corners.append(obj.matrix_world @ mathutils.Vector(corner))

if not all_world_corners:
    raise RuntimeError("Could not calculate target bounds.")

min_x = min(p.x for p in all_world_corners)
max_x = max(p.x for p in all_world_corners)
min_y = min(p.y for p in all_world_corners)
max_y = max(p.y for p in all_world_corners)
min_z = min(p.z for p in all_world_corners)
max_z = max(p.z for p in all_world_corners)

model_center_world = mathutils.Vector(((min_x + max_x) / 2.0, (min_y + max_y) / 2.0, (min_z + max_z) / 2.0))

bounding_radius = max((p - model_center_world).length for p in all_world_corners)
bounding_diameter = 2.0 * bounding_radius

print()
print("=" * 60)
print("DEPLOYED TARGET DIMENSIONS")
print("=" * 60)
print(f"X = {max_x - min_x:.6f}")
print(f"Y = {max_y - min_y:.6f}")
print(f"Z = {max_z - min_z:.6f}")
print(f"Bounding sphere radius = {bounding_radius:.6f}")
print(f"Bounding sphere diameter = {bounding_diameter:.6f}")


# ============================================================
# 21. TARGET ROOT
# ============================================================

root_target = bpy.data.objects.new("Target_Root", None)
target_collection.objects.link(root_target)
root_target.location = model_center_world

loaded_set = set(loaded_objects)
top_level_objects = [obj for obj in loaded_objects if obj.parent is None or obj.parent not in loaded_set]

for obj in top_level_objects:
    world_matrix = obj.matrix_world.copy()
    obj.parent = root_target
    obj.matrix_world = world_matrix

bpy.context.view_layer.update()


# ============================================================
# 22. CAMERAS
# ============================================================

cam_l_data = bpy.data.cameras.new("Cam_Left")
cam_r_data = bpy.data.cameras.new("Cam_Right")

cam_l = bpy.data.objects.new("Cam_Left", cam_l_data)
cam_r = bpy.data.objects.new("Cam_Right", cam_r_data)

for cam_data in (cam_l_data, cam_r_data):
    cam_data.lens = CAMERA_LENS_MM
    cam_data.sensor_width = CAMERA_SENSOR_WIDTH_MM
    cam_data.clip_start = 0.01
    cam_data.clip_end = 20_000_000.0

scene.collection.objects.link(cam_l)
scene.collection.objects.link(cam_r)


# ============================================================
# 23. SOLAR LIGHT
# ============================================================

sun_data = bpy.data.lights.new("SunLight", type="SUN")
sun_data.energy = SUN_STRENGTH
sun_data.normalize = True
sun_data.angle = math.radians(SUN_ANGULAR_DIAMETER_DEG)
sun_data.use_shadow = True

try:
    sun_data.use_temperature = True
    sun_data.temperature = SUN_TEMPERATURE_K
except Exception:
    pass

sun_obj = bpy.data.objects.new("SunLight", sun_data)
scene.collection.objects.link(sun_obj)


# ============================================================
# 24. EARTH ENVIRONMENT
# ============================================================

print()
print("=" * 60)
print("LOADING EARTH ENVIRONMENT")
print("=" * 60)

if not os.path.exists(EARTH_BLEND_PATH):
    raise RuntimeError(f"Earth blend file not found:\n{EARTH_BLEND_PATH}")

with bpy.data.libraries.load(EARTH_BLEND_PATH, link=False, relative=True) as (data_from, data_to):
    if "Earth.001" in data_from.collections:
        data_to.collections = ["Earth.001"]
    elif "Earth" in data_from.collections:
        data_to.collections = ["Earth"]
    else:
        raise RuntimeError(f"Could not find Earth collection in {EARTH_BLEND_PATH}. Available: {list(data_from.collections)}")

earth_collection = data_to.collections[0]

if earth_collection is None:
    raise RuntimeError("Earth collection failed to load.")

scene.collection.children.link(earth_collection)

print(f"Loaded Earth collection: {earth_collection.name}")


# ------------------------------------------------------------
# Find the existing root inside the prepared Earth asset.
# The .blend already contains the ~49,968.629 scale.
# ------------------------------------------------------------

earth_root = bpy.data.objects.get("Earth.001")

if earth_root is None or earth_root.type != "EMPTY":
    earth_root = next((obj for obj in earth_collection.all_objects if obj is not None and obj.type == "EMPTY" and obj.parent is None), None)

if earth_root is None:
    raise RuntimeError("Could not find the Earth root Empty.")


# ------------------------------------------------------------
# Find Earth geometry.
# ------------------------------------------------------------

earth_surface = bpy.data.objects.get("Surface.001")
earth_clouds = bpy.data.objects.get("Clouds.001")
earth_atmosphere = bpy.data.objects.get("Atmosphere.001")

if earth_surface is None:
    raise RuntimeError("Could not find Surface.001.")

if earth_clouds is None:
    raise RuntimeError("Could not find Clouds.001.")

if earth_atmosphere is None:
    raise RuntimeError("Could not find Atmosphere.001.")


# ------------------------------------------------------------
# Disable the demo Sun inside the Earth asset.
# ------------------------------------------------------------

for obj in earth_collection.all_objects:
    if obj is not None and obj.type == "LIGHT":
        obj.hide_render = True
        obj.hide_viewport = True


# ------------------------------------------------------------
# Make sure the imported Earth collection is renderable.
# ------------------------------------------------------------

earth_collection.hide_render = False
earth_collection.hide_viewport = False


# ------------------------------------------------------------
# Position Earth relative to the target.
#
# Target is near the origin.
# Camera is placed on -Y and looks toward +Y.
#
# Earth centre:
#     Earth radius + target altitude
#     = 6,371 km + 550 km
#     = 6,921 km
#
# The Earth asset is already correctly scaled in earth.blend.
# ------------------------------------------------------------

target_point = root_target.matrix_world.translation
earth_root.location = target_point + mathutils.Vector((0.0, EARTH_CENTER_DISTANCE, 0.0))

bpy.context.view_layer.update()


# ============================================================
# EARTH CHECK
# ============================================================

print()
print("Earth root:", earth_root.name)
print("Earth root type:", earth_root.type)
print("Earth root scale:", tuple(earth_root.scale))
print("Earth root world location:", tuple(earth_root.matrix_world.translation))
print("Earth surface world location:", tuple(earth_surface.matrix_world.translation))
print("Earth surface dimensions:", tuple(earth_surface.dimensions))
print("Earth cloud dimensions:", tuple(earth_clouds.dimensions))
print("Earth atmosphere dimensions:", tuple(earth_atmosphere.dimensions))

# ============================================================
# 25. VISIBLE SUN DISC
# ============================================================

sun_disc_radius = SUN_DISC_DISTANCE * math.tan(math.radians(SUN_ANGULAR_DIAMETER_DEG / 2.0))

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=sun_disc_radius)
sun_disc_obj = bpy.context.active_object
sun_disc_obj.name = "Sun_Disc"

sun_disc_mat = bpy.data.materials.new("Mat_SunDisc")
sun_disc_mat.use_nodes = True

sd_nodes = sun_disc_mat.node_tree.nodes
sd_links = sun_disc_mat.node_tree.links
sd_nodes.clear()

sd_out = sd_nodes.new(type="ShaderNodeOutputMaterial")
sd_emit = sd_nodes.new(type="ShaderNodeEmission")
sd_emit.inputs["Color"].default_value = SUN_DISC_COLOR
sd_emit.inputs["Strength"].default_value = SUN_DISC_EMISSION_STRENGTH

sd_links.new(sd_emit.outputs["Emission"], sd_out.inputs["Surface"])
sun_disc_obj.data.materials.append(sun_disc_mat)

sun_disc_obj.visible_diffuse = False
sun_disc_obj.visible_glossy = False
sun_disc_obj.visible_transmission = False
sun_disc_obj.visible_volume_scatter = False
sun_disc_obj.visible_shadow = False


# ============================================================
# 26. CAMERA DISTANCE
# ============================================================

def distance_for_apparent_diameter(diameter_deg):
    return bounding_radius / math.tan(math.radians(diameter_deg / 2.0))

camera_distance_min = distance_for_apparent_diameter(TARGET_APPARENT_DIAMETER_MAX_DEG)
camera_distance_max = distance_for_apparent_diameter(TARGET_APPARENT_DIAMETER_MIN_DEG)

print()
print("CAMERA DISTANCE RANGE")
print(f"Minimum distance = {camera_distance_min:.4f}")
print(f"Maximum distance = {camera_distance_max:.4f}")


# ============================================================
# 27. CAMERA LOOK-AT
# ============================================================

def point_camera_parallel(cam_l, cam_r, target_point):
    midpoint = (cam_l.location + cam_r.location) / 2.0
    view_direction = target_point - midpoint

    if view_direction.length < 1e-8:
        raise RuntimeError("Camera is too close to target.")

    rotation = view_direction.normalized().to_track_quat("-Z", "Y").to_euler()
    cam_l.rotation_euler = rotation
    cam_r.rotation_euler = rotation


# ============================================================
# 28. GENERATION
# ============================================================

with open(CSV_PATH, "w", newline="") as f:
    writer = csv.writer(f)

    writer.writerow([
        "frame_id", "cam_id", "target_model", "background_type",
        "tx", "ty", "tz", "qw", "qx", "qy", "qz",
        "sun_x", "sun_y", "sun_z"
    ])

    for frame_id in range(TOTAL_SAMPLES):

        # ----------------------------------------------------
        # Keep panels deployed.
        # ----------------------------------------------------

        if solar_armature and solar_armature.animation_data and solar_armature.animation_data.action:
            _, action_end = solar_armature.animation_data.action.frame_range
            scene.frame_set(math.ceil(action_end))


        # ----------------------------------------------------
        # Random target attitude.
        # ----------------------------------------------------

        root_target.rotation_euler = (
            math.radians(random.uniform(0.0, 360.0)),
            math.radians(random.uniform(0.0, 360.0)),
            math.radians(random.uniform(0.0, 360.0))
        )

        target_point = root_target.matrix_world.translation


        # ----------------------------------------------------
        # Camera distance and small offsets.
        # ----------------------------------------------------

        dist = random.uniform(camera_distance_min, camera_distance_max)
        pan_x = random.uniform(-CAMERA_PAN_X, CAMERA_PAN_X)
        pan_z = random.uniform(-CAMERA_PAN_Z, CAMERA_PAN_Z)

        cam_midpoint = target_point + mathutils.Vector((pan_x, -dist, pan_z))

        cam_l.location = cam_midpoint + mathutils.Vector((-STEREO_BASELINE / 2.0, 0.0, 0.0))
        cam_r.location = cam_midpoint + mathutils.Vector((STEREO_BASELINE / 2.0, 0.0, 0.0))

        point_camera_parallel(cam_l, cam_r, target_point)


        # ----------------------------------------------------
        # Random Sun direction.
        # ----------------------------------------------------

        if frame_id % 3 == 0:
            camera_direction = (cam_midpoint - target_point).normalized()

            random_axis = mathutils.Vector((
                random.uniform(-1.0, 1.0),
                random.uniform(-1.0, 1.0),
                random.uniform(-1.0, 1.0)
            ))

            random_axis -= camera_direction * random_axis.dot(camera_direction)

            if random_axis.length < 1e-8:
                random_axis = mathutils.Vector((1.0, 0.0, 0.0))
                random_axis -= camera_direction * random_axis.dot(camera_direction)

            random_axis.normalize()

            perturb_angle = math.radians(random.uniform(-15.0, 15.0))
            rotation_matrix = mathutils.Matrix.Rotation(perturb_angle, 4, random_axis)
            sun_dir_vec = rotation_matrix @ camera_direction

        else:
            u = random.uniform(-1.0, 1.0)
            phi = random.uniform(0.0, 2.0 * math.pi)
            xy = math.sqrt(max(0.0, 1.0 - u * u))
            sun_dir_vec = mathutils.Vector((xy * math.cos(phi), xy * math.sin(phi), u))

        sun_dir_vec.normalize()
        sun_dir = tuple(sun_dir_vec)


        # ----------------------------------------------------
        # Orient Sun light.
        # ----------------------------------------------------

        sun_obj.rotation_euler = (-sun_dir_vec).to_track_quat("-Z", "Y").to_euler()


        # ----------------------------------------------------
        # Visible Sun disc.
        # ----------------------------------------------------

        sun_disc_obj.location = target_point + sun_dir_vec * SUN_DISC_DISTANCE


        # ----------------------------------------------------
        # Earth remains present in every frame.
        # ----------------------------------------------------

        bg_tag = "earth"

        bpy.context.view_layer.update()


        # ====================================================
        # RENDER STEREO PAIR
        # ====================================================

        for cam_id, cam_obj in (("left", cam_l), ("right", cam_r)):

            scene.camera = cam_obj

            image_filename = f"frame_{frame_id:04d}_{cam_id}.png"
            image_path = os.path.join(IMAGES_DIR, image_filename)
            scene.render.filepath = image_path

            bpy.ops.render.render(write_still=True)


            # ------------------------------------------------
            # Target pose relative to camera.
            # ------------------------------------------------

            relative_matrix = cam_obj.matrix_world.inverted() @ root_target.matrix_world
            translation = relative_matrix.to_translation()
            quaternion = relative_matrix.to_quaternion()


            # ------------------------------------------------
            # Write metadata.
            # ------------------------------------------------

            writer.writerow([
                frame_id,
                cam_id,
                TARGET_MODEL_NAME,
                bg_tag,
                translation.x,
                translation.y,
                translation.z,
                quaternion.w,
                quaternion.x,
                quaternion.y,
                quaternion.z,
                sun_dir[0],
                sun_dir[1],
                sun_dir[2]
            ])


# ============================================================
# 29. COMPLETE
# ============================================================

print()
print("=" * 60)
print("DATASET GENERATION COMPLETE")
print("=" * 60)
print(f"Target model: {TARGET_MODEL_NAME}")
print("Solar panels: deployed")
print("Engine emission: disabled")
print("Renderer: Cycles path tracing")
print("Compositor: disabled")
print("HDRI: camera background only")
print("Earth: imported earth.blend")
print(f"Earth radius: {EARTH_RADIUS} m")
print(f"Sun: {SUN_STRENGTH} W/m^2")
print(f"Temporary display exposure: {PREVIEW_EXPOSURE}")
print(f"Camera apparent target diameter: {TARGET_APPARENT_DIAMETER_MIN_DEG} - {TARGET_APPARENT_DIAMETER_MAX_DEG} degrees")
print(f"Output directory: {OUTPUT_DIR}")