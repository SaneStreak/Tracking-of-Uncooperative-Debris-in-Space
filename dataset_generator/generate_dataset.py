import bpy
import csv
import glob
import math
import os
import random

from mathutils import Vector, Quaternion
from bpy_extras.object_utils import world_to_camera_view


# ============================================================
# 1. PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

ASSETS_MODELS = os.path.join(PROJECT_ROOT, "assets", "models")
HDRI_PATH = os.path.join(PROJECT_ROOT, "assets", "textures", "HDR_galactic_plane_2.hdr")
EARTH_BLEND_PATH = r"C:\Users\sanch\Documents\earth.blend"

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "data", "orbital_synthetic_v2")
IMAGES_DIR = os.path.join(OUTPUT_DIR, "images")
CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

os.makedirs(IMAGES_DIR, exist_ok=True)


# ============================================================
# 2. RUN MODE
# ============================================================

RUN_MODE = "TEST"

RENDER_PERCENTAGE = 25 if RUN_MODE == "TEST" else 100
TUMBLE_SAMPLES_PER_RANGE = 25

SOLAR_ASPECTS_DEG = [0.0] if RUN_MODE == "TEST" else [0.0, 90.0, 180.0]
DISTANCES_M = [2000.0, 1000.0, 500.0, 200.0, 50.0, 5.0]


# ============================================================
# 3. TARGET
# ============================================================

TARGET_SOURCE = "PROCEDURAL"

TARGET_NAME = "CubeSat_15cm"
TARGET_DIMS_M = Vector((0.15, 0.15, 0.15))

TARGET_BLEND_PATH = os.path.join(ASSETS_MODELS, "CubeSat.blend")


# ============================================================
# 4. SENSOR / OPTICS
# ============================================================

SENSOR_WIDTH_MM = 12.8
SENSOR_HEIGHT_MM = 10.2

IMAGE_WIDTH_PX = 2560
IMAGE_HEIGHT_PX = 2048

OPTICS = {
    "wide": {"lens_mm": 35.0, "fstop": 5.6},
    "tele": {"lens_mm": 1300.0, "fstop": 8.0},
}

STEREO_BASELINE_M = 0.10


# ============================================================
# 5. DYNAMICS
# ============================================================

RANDOM_SEED = 42
TUMBLE_DT_S = 0.2
TUMBLE_RATE_MIN_DEG_S = 5.0
TUMBLE_RATE_MAX_DEG_S = 15.0


# ============================================================
# 6. EARTH
# ============================================================

EARTH_RADIUS_M = 6_371_000.0
TARGET_ALTITUDE_M = 550_000.0
EARTH_CENTER_DISTANCE_M = EARTH_RADIUS_M + TARGET_ALTITUDE_M

EARTH_OFF_AXIS_DEG = 68.0


# ============================================================
# 7. SOLAR PARAMETERS
# ============================================================

SUN_IRRADIANCE_W_M2 = 1361.0
SUN_ANGULAR_DIAMETER_DEG = 0.53
SUN_TEMPERATURE_K = 5778.0

SUN_DISC_DISTANCE_M = 20_000.0
SUN_DISC_STRENGTH = 120.0
SUN_DISC_COLOR = (1.0, 0.95, 0.85, 1.0)


# ============================================================
# 8. RENDER PARAMETERS
# ============================================================

EXPOSURE_EV = -4.0
RENDER_SAMPLES = 64


# ============================================================
# 9. RANDOM STATE
# ============================================================

rng = random.Random(RANDOM_SEED)


# ============================================================
# 10. HELPERS
# ============================================================

def random_unit_vector():
    v = Vector((rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0)))
    return v.normalized() if v.length >= 1e-8 else Vector((1.0, 0.0, 0.0))


def make_pbr_material(name, base_color, metallic=0.0, roughness=0.5, ior=1.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)

    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if bsdf.inputs.get("IOR"):
            bsdf.inputs["IOR"].default_value = ior

    return mat


def create_box(name, dimensions, location, material, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = tuple(dimensions)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)

    if parent:
        obj.parent = parent

    return obj


def create_procedural_target():
    root = bpy.data.objects.new("Target_Root", None)
    scene.collection.objects.link(root)
    root.rotation_mode = "QUATERNION"

    aluminum = make_pbr_material("Mat_Matte_Aluminum", (0.38, 0.40, 0.42), 0.75, 0.38)
    mli = make_pbr_material("Mat_Gold_MLI", (0.83, 0.50, 0.08), 0.70, 0.25)
    solar = make_pbr_material("Mat_Solar_Panel", (0.025, 0.045, 0.09), 0.75, 0.18)

    d = TARGET_DIMS_M.x

    create_box("CubeSat_Body", (d, d, d), (0.0, 0.0, 0.0), aluminum, root)

    panel_t = 0.001
    panel_d = d - 0.010
    panel_z = (d / 2.0) - (panel_t / 2.0)

    create_box("SolarPanel_Top", (panel_d, panel_d, panel_t), (0.0, 0.0, panel_z), solar, root)
    create_box("SolarPanel_Bottom", (panel_d, panel_d, panel_t), (0.0, 0.0, -panel_z), solar, root)

    strip_t = 0.001
    strip_d = d - 0.020
    strip_pos = (d / 2.0) - (strip_t / 2.0)

    create_box("MLI_X1", (strip_t, strip_d, strip_d), (strip_pos, 0.0, 0.0), mli, root)
    create_box("MLI_X2", (strip_t, strip_d, strip_d), (-strip_pos, 0.0, 0.0), mli, root)
    create_box("MLI_Y1", (strip_d, strip_t, strip_d), (0.0, strip_pos, 0.0), mli, root)
    create_box("MLI_Y2", (strip_d, strip_t, strip_d), (0.0, -strip_pos, 0.0), mli, root)

    return root, [obj for obj in root.children if obj.type == "MESH"]


def load_blend_target():
    if not os.path.exists(TARGET_BLEND_PATH):
        raise RuntimeError(f"Target blend not found:\n{TARGET_BLEND_PATH}")

    target_collection = bpy.data.collections.new("Target_Model")
    scene.collection.children.link(target_collection)

    with bpy.data.libraries.load(TARGET_BLEND_PATH, link=False, recursive=True) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
        data_to.actions = list(data_from.actions)

    loaded = [obj for obj in data_to.objects if obj is not None]

    if not loaded:
        raise RuntimeError("No objects loaded from target blend.")

    for obj in loaded:
        if target_collection not in obj.users_collection:
            target_collection.objects.link(obj)

    mesh_objects = [obj for obj in loaded if obj.type == "MESH"]

    root = bpy.data.objects.new("Target_Root", None)
    target_collection.objects.link(root)
    root.rotation_mode = "QUATERNION"

    loaded_set = set(loaded)
    top_level = [obj for obj in loaded if obj.parent is None or obj.parent not in loaded_set]

    for obj in top_level:
        world_matrix = obj.matrix_world.copy()
        obj.parent = root
        obj.matrix_world = world_matrix

    return root, mesh_objects


def get_target_bounds(mesh_objects):
    corners = []

    for obj in mesh_objects:
        for corner in obj.bound_box:
            corners.append(obj.matrix_world @ Vector(corner))

    if not corners:
        raise RuntimeError("Target has no geometry.")

    return corners


def get_bbox_from_corners(corners):
    min_x = min(p.x for p in corners)
    max_x = max(p.x for p in corners)
    min_y = min(p.y for p in corners)
    max_y = max(p.y for p in corners)
    min_z = min(p.z for p in corners)
    max_z = max(p.z for p in corners)

    center = Vector(((min_x + max_x) / 2.0, (min_y + max_y) / 2.0, (min_z + max_z) / 2.0))
    radius = max((p - center).length for p in corners)

    return center, radius


def project_target_bbox(scene, camera, mesh_objects):
    points = []

    for obj in mesh_objects:
        for corner in obj.bound_box:
            world_point = obj.matrix_world @ Vector(corner)
            co = world_to_camera_view(scene, camera, world_point)
            points.append((co.x, co.y, co.z))

    front_points = [p for p in points if p[2] > 0.0]

    if not front_points:
        return {"visible": False, "xmin": None, "ymin": None, "xmax": None, "ymax": None,
                "width": 0.0, "height": 0.0, "area": 0.0, "center_x": None, "center_y": None}

    xmin = min(p[0] for p in front_points)
    xmax = max(p[0] for p in front_points)
    ymin = min(p[1] for p in front_points)
    ymax = max(p[1] for p in front_points)

    clip_xmin = max(0.0, min(1.0, xmin))
    clip_xmax = max(0.0, min(1.0, xmax))
    clip_ymin = max(0.0, min(1.0, ymin))
    clip_ymax = max(0.0, min(1.0, ymax))

    visible = clip_xmax > clip_xmin and clip_ymax > clip_ymin

    if not visible:
        return {"visible": False, "xmin": None, "ymin": None, "xmax": None, "ymax": None,
                "width": 0.0, "height": 0.0, "area": 0.0, "center_x": None, "center_y": None}

    px_xmin = clip_xmin * IMAGE_WIDTH_PX
    px_xmax = clip_xmax * IMAGE_WIDTH_PX
    px_ymin = (1.0 - clip_ymax) * IMAGE_HEIGHT_PX
    px_ymax = (1.0 - clip_ymin) * IMAGE_HEIGHT_PX

    width = px_xmax - px_xmin
    height = px_ymax - px_ymin

    return {
        "visible": True,
        "xmin": px_xmin,
        "ymin": px_ymin,
        "xmax": px_xmax,
        "ymax": px_ymax,
        "width": width,
        "height": height,
        "area": width * height,
        "center_x": (px_xmin + px_xmax) / 2.0,
        "center_y": (px_ymin + px_ymax) / 2.0,
    }


def point_cameras_parallel(cam_l, cam_r, target_point):
    midpoint = (cam_l.location + cam_r.location) / 2.0
    view_dir = (target_point - midpoint).normalized()
    rotation = view_dir.to_track_quat("-Z", "Y")
    cam_l.rotation_euler = rotation.to_euler()
    cam_r.rotation_euler = rotation.to_euler()


def set_earth_position(earth_root, target_point, cam_midpoint, camera_rotation):
    view_dir = (target_point - cam_midpoint).normalized()
    right = camera_rotation @ Vector((1.0, 0.0, 0.0))

    theta = math.radians(EARTH_OFF_AXIS_DEG)
    earth_dir = (math.cos(theta) * view_dir + math.sin(theta) * right).normalized()

    earth_root.location = target_point + EARTH_CENTER_DISTANCE_M * earth_dir


def set_sun_direction(sun_obj, sun_disc_obj, target_point, cam_midpoint, camera_rotation, aspect_deg):
    view_dir = (target_point - cam_midpoint).normalized()
    right = camera_rotation @ Vector((1.0, 0.0, 0.0))

    front = -view_dir
    angle = math.radians(aspect_deg)

    sun_dir = (math.cos(angle) * front + math.sin(angle) * right).normalized()

    sun_obj.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
    sun_disc_obj.location = target_point + sun_dir * SUN_DISC_DISTANCE_M

    return sun_dir


def create_world():
    if not os.path.exists(HDRI_PATH):
        raise RuntimeError(f"HDRI not found:\n{HDRI_PATH}")

    world = bpy.data.worlds.new("SpaceWorld_HDRI")
    scene.world = world

    world.use_nodes = True

    nodes = world.node_tree.nodes
    links = world.node_tree.links

    nodes.clear()

    out = nodes.new(type="ShaderNodeOutputWorld")

    camera_bg = nodes.new(type="ShaderNodeBackground")
    camera_bg.name = "Visible Space Background"
    camera_bg.inputs["Strength"].default_value = 8.0

    dark_bg = nodes.new(type="ShaderNodeBackground")
    dark_bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    dark_bg.inputs["Strength"].default_value = 0.0

    env = nodes.new(type="ShaderNodeTexEnvironment")
    env.name = "Galactic HDRI"
    env.image = bpy.data.images.load(HDRI_PATH)
    env.image.colorspace_settings.name = "Linear Rec.709"

    light_path = nodes.new(type="ShaderNodeLightPath")
    mix = nodes.new(type="ShaderNodeMixShader")

    # Leave Environment Texture Vector input UNCONNECTED.
    # This keeps the HDRI fixed in the world/inertial frame.
    links.new(env.outputs["Color"], camera_bg.inputs["Color"])

    links.new(
        light_path.outputs["Is Camera Ray"],
        mix.inputs["Fac"]
    )

    links.new(
        dark_bg.outputs["Background"],
        mix.inputs[1]
    )

    links.new(
        camera_bg.outputs["Background"],
        mix.inputs[2]
    )

    links.new(
        mix.outputs["Shader"],
        out.inputs["Surface"]
    )


def create_sun():
    data = bpy.data.lights.new("SunLight", type="SUN")
    data.energy = SUN_IRRADIANCE_W_M2
    data.normalize = True
    data.angle = math.radians(SUN_ANGULAR_DIAMETER_DEG)
    data.use_shadow = True

    try:
        data.use_temperature = True
        data.temperature = SUN_TEMPERATURE_K
    except Exception:
        pass

    obj = bpy.data.objects.new("SunLight", data)
    scene.collection.objects.link(obj)

    return obj


def create_sun_disc():
    radius = SUN_DISC_DISTANCE_M * math.tan(math.radians(SUN_ANGULAR_DIAMETER_DEG / 2.0))

    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius)

    obj = bpy.context.object
    obj.name = "Sun_Disc"

    mat = bpy.data.materials.new("Mat_SunDisc")
    mat.use_nodes = True

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new(type="ShaderNodeOutputMaterial")
    emit = nodes.new(type="ShaderNodeEmission")

    emit.inputs["Color"].default_value = SUN_DISC_COLOR
    emit.inputs["Strength"].default_value = SUN_DISC_STRENGTH

    links.new(emit.outputs["Emission"], out.inputs["Surface"])

    obj.data.materials.append(mat)

    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_volume_scatter = False
    obj.visible_shadow = False

    return obj


def create_camera(name, lens_mm, fstop):
    data = bpy.data.cameras.new(name)

    data.lens = lens_mm
    data.sensor_width = SENSOR_WIDTH_MM
    data.sensor_height = SENSOR_HEIGHT_MM
    data.sensor_fit = "AUTO"

    data.clip_start = 0.001
    data.clip_end = 20_000_000.0

    data.dof.use_dof = True
    data.dof.aperture_fstop = fstop

    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)

    return obj


def configure_render():
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = RENDER_SAMPLES

    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass

    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()

        for device in prefs.devices:
            device.use = True

    except Exception as exc:
        print(f"WARNING: OptiX setup failed: {exc}")

    scene.render.resolution_x = IMAGE_WIDTH_PX
    scene.render.resolution_y = IMAGE_HEIGHT_PX
    scene.render.resolution_percentage = RENDER_PERCENTAGE

    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.compression = 15

    scene.render.use_compositing = False
    scene.view_settings.exposure = EXPOSURE_EV
    scene.view_settings.gamma = 1.0

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "None"
    except Exception:
        pass


# ============================================================
# 11. RESET
# ============================================================

for old_img in glob.glob(os.path.join(IMAGES_DIR, "*.png")):
    try:
        os.remove(old_img)
    except OSError:
        pass

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

configure_render()
create_world()

sun_obj = create_sun()
sun_disc_obj = create_sun_disc()


# ============================================================
# 12. TARGET
# ============================================================

if TARGET_SOURCE == "PROCEDURAL":
    root_target, target_objects = create_procedural_target()
else:
    root_target, target_objects = load_blend_target()

root_target.location = Vector((0.0, 0.0, 0.0))
root_target.rotation_mode = "QUATERNION"

bpy.context.view_layer.update()

target_corners = get_target_bounds(target_objects)
_, target_bounding_radius = get_bbox_from_corners(target_corners)

print()
print("=" * 60)
print("TARGET")
print("=" * 60)
print(f"Source: {TARGET_SOURCE}")
print(f"Name: {TARGET_NAME}")
print(f"Bounding radius: {target_bounding_radius:.6f} m")


# ============================================================
# 13. EARTH
# ============================================================

if not os.path.exists(EARTH_BLEND_PATH):
    raise RuntimeError(f"Earth blend not found:\n{EARTH_BLEND_PATH}")

with bpy.data.libraries.load(EARTH_BLEND_PATH, link=False, relative=True) as (data_from, data_to):
    if "Earth.001" in data_from.collections:
        data_to.collections = ["Earth.001"]
    elif "Earth" in data_from.collections:
        data_to.collections = ["Earth"]
    else:
        raise RuntimeError(f"No Earth collection found. Available: {list(data_from.collections)}")

earth_collection = data_to.collections[0]

if earth_collection is None:
    raise RuntimeError("Earth collection failed to load.")

scene.collection.children.link(earth_collection)

earth_root = next(
    (obj for obj in earth_collection.all_objects if obj is not None and obj.type == "EMPTY" and obj.name == "Earth.001"),
    None
)

if earth_root is None:
    earth_root = next(
        (obj for obj in earth_collection.all_objects if obj is not None and obj.type == "EMPTY" and obj.parent is None),
        None
    )

if earth_root is None:
    raise RuntimeError("Could not find Earth root Empty.")

earth_surface = next(
    (obj for obj in earth_collection.all_objects if obj is not None and obj.name == "Surface.001"),
    None
)

earth_clouds = next(
    (obj for obj in earth_collection.all_objects if obj is not None and obj.name == "Clouds.001"),
    None
)

earth_atmosphere = next(
    (obj for obj in earth_collection.all_objects if obj is not None and obj.name == "Atmosphere.001"),
    None
)

if not earth_surface or not earth_clouds or not earth_atmosphere:
    raise RuntimeError("Could not find Surface.001, Clouds.001 or Atmosphere.001.")

earth_collection.hide_render = False
earth_collection.hide_viewport = False

for obj in earth_collection.all_objects:
    if obj is not None:
        obj.hide_render = False
        obj.hide_viewport = False

        if obj.type == "LIGHT":
            obj.hide_render = True
            obj.hide_viewport = True

print()
print("=" * 60)
print("EARTH")
print("=" * 60)
print(f"Collection: {earth_collection.name}")
print(f"Root: {earth_root.name}")
print(f"Root scale: {tuple(earth_root.scale)}")
print(f"Surface dimensions: {tuple(earth_surface.dimensions)}")
print(f"Cloud dimensions: {tuple(earth_clouds.dimensions)}")
print(f"Atmosphere dimensions: {tuple(earth_atmosphere.dimensions)}")


# ============================================================
# 14. CAMERAS
# ============================================================

cameras = {}

for optical_name, optical in OPTICS.items():
    cameras[optical_name] = {
        "left": create_camera(f"{optical_name}_Left", optical["lens_mm"], optical["fstop"]),
        "right": create_camera(f"{optical_name}_Right", optical["lens_mm"], optical["fstop"]),
    }


# ============================================================
# 15. TUMBLING STATE
# ============================================================

omega_axis = random_unit_vector()
omega_mag_deg_s = rng.uniform(TUMBLE_RATE_MIN_DEG_S, TUMBLE_RATE_MAX_DEG_S)
omega_mag_rad_s = math.radians(omega_mag_deg_s)
omega_body = omega_axis * omega_mag_rad_s
omega_body_deg_s = tuple(math.degrees(v) for v in omega_body)

initial_axis = random_unit_vector()
initial_angle = rng.uniform(0.0, 2.0 * math.pi)
initial_quaternion = Quaternion(initial_axis, initial_angle)

print()
print("=" * 60)
print("TUMBLING")
print("=" * 60)
print(f"Omega magnitude: {omega_mag_deg_s:.4f} deg/s")
print(f"Omega body: {tuple(omega_body_deg_s)} deg/s")


# ============================================================
# 16. EARTH GEOMETRY
# ============================================================

earth_angular_radius_deg = math.degrees(math.asin(EARTH_RADIUS_M / EARTH_CENTER_DISTANCE_M))

print()
print("=" * 60)
print("EARTH GEOMETRY")
print("=" * 60)
print(f"Earth-center distance: {EARTH_CENTER_DISTANCE_M:.1f} m")
print(f"Earth angular radius: {earth_angular_radius_deg:.4f} deg")
print(f"Earth center off-axis: {EARTH_OFF_AXIS_DEG:.2f} deg")
print(f"Nearest Earth limb angle from optical axis: {EARTH_OFF_AXIS_DEG - earth_angular_radius_deg:.4f} deg")


# ============================================================
# 17. CSV
# ============================================================

with open(CSV_PATH, "w", newline="") as f:
    writer = csv.writer(f)

    writer.writerow([
        "frame_id",
        "range_m",
        "optical_system",
        "camera_id",
        "environment",
        "solar_aspect_deg",
        "tumble_time_s",
        "target_model",
        "omega_x_deg_s",
        "omega_y_deg_s",
        "omega_z_deg_s",
        "tx",
        "ty",
        "tz",
        "qw",
        "qx",
        "qy",
        "qz",
        "bbox_xmin_px",
        "bbox_ymin_px",
        "bbox_xmax_px",
        "bbox_ymax_px",
        "bbox_width_px",
        "bbox_height_px",
        "bbox_area_px",
        "centroid_x_px",
        "centroid_y_px",
        "target_visible",
        "camera_lens_mm",
        "camera_fstop",
        "sensor_width_mm",
        "sensor_height_mm",
        "image_width_px",
        "image_height_px",
    ])


    # ========================================================
    # 18. DATASET LOOP
    # ========================================================

    frame_id = 0
    sample_counter = 0

    for range_index, range_m in enumerate(DISTANCES_M):

        for tumble_sample in range(TUMBLE_SAMPLES_PER_RANGE):

            tumble_time = sample_counter * TUMBLE_DT_S
            sample_counter += 1

            delta_q = Quaternion(omega_axis, omega_mag_rad_s * tumble_time)
            root_target.rotation_quaternion = initial_quaternion @ delta_q

            bpy.context.view_layer.update()

            target_point = root_target.matrix_world.translation

            for optical_name, optical in OPTICS.items():

                cam_l = cameras[optical_name]["left"]
                cam_r = cameras[optical_name]["right"]

                cam_midpoint = target_point + Vector((0.0, -range_m, 0.0))

                cam_l.location = cam_midpoint + Vector((-STEREO_BASELINE_M / 2.0, 0.0, 0.0))
                cam_r.location = cam_midpoint + Vector((STEREO_BASELINE_M / 2.0, 0.0, 0.0))

                point_cameras_parallel(cam_l, cam_r, target_point)

                camera_rotation = cam_l.matrix_world.to_quaternion()

                for environment in ("deep_space", "earth"):

                    earth_collection.hide_render = environment != "earth"

                    if environment == "earth":
                        set_earth_position(earth_root, target_point, cam_midpoint, camera_rotation)

                    for solar_aspect in SOLAR_ASPECTS_DEG:

                        sun_dir = set_sun_direction(
                            sun_obj,
                            sun_disc_obj,
                            target_point,
                            cam_midpoint,
                            camera_rotation,
                            solar_aspect
                        )

                        bpy.context.view_layer.update()

                        for camera_id, cam_obj in (("left", cam_l), ("right", cam_r)):

                            scene.camera = cam_obj
                            cam_obj.data.dof.focus_distance = range_m

                            bbox = project_target_bbox(scene, cam_obj, target_objects)

                            filename = f"r{int(range_m):04d}_{optical_name}_{environment}_sun{int(solar_aspect):03d}_{camera_id}.png"
                            image_path = os.path.join(IMAGES_DIR, filename)

                            scene.render.filepath = image_path

                            bpy.ops.render.render(write_still=True)

                            relative_matrix = cam_obj.matrix_world.inverted() @ root_target.matrix_world
                            translation = relative_matrix.to_translation()
                            quaternion = relative_matrix.to_quaternion()

                            writer.writerow([
                                frame_id,
                                range_m,
                                optical_name,
                                camera_id,
                                environment,
                                solar_aspect,
                                tumble_time,
                                TARGET_NAME,
                                omega_body_deg_s[0],
                                omega_body_deg_s[1],
                                omega_body_deg_s[2],
                                translation.x,
                                translation.y,
                                translation.z,
                                quaternion.w,
                                quaternion.x,
                                quaternion.y,
                                quaternion.z,
                                bbox["xmin"],
                                bbox["ymin"],
                                bbox["xmax"],
                                bbox["ymax"],
                                bbox["width"],
                                bbox["height"],
                                bbox["area"],
                                bbox["center_x"],
                                bbox["center_y"],
                                bbox["visible"],
                                optical["lens_mm"],
                                optical["fstop"],
                                SENSOR_WIDTH_MM,
                                SENSOR_HEIGHT_MM,
                                IMAGE_WIDTH_PX,
                                IMAGE_HEIGHT_PX,
                            ])

                            print(
                                f"[{frame_id:04d}] "
                                f"{range_m:7.1f} m | "
                                f"{optical_name:4s} | "
                                f"{environment:10s} | "
                                f"sun={solar_aspect:5.1f}° | "
                                f"{camera_id:5s} | "
                                f"bbox={bbox['width']:.2f}x{bbox['height']:.2f}px"
                            )

                            frame_id += 1


# ============================================================
# 19. COMPLETE
# ============================================================

print()
print("=" * 60)
print("DATASET GENERATION COMPLETE")
print("=" * 60)
print(f"Run mode: {RUN_MODE}")
print(f"Target: {TARGET_NAME}")
print(f"Ranges: {DISTANCES_M}")
print(f"Optics: {list(OPTICS.keys())}")
print(f"Environments: {['deep_space', 'earth']}")
print(f"Solar aspects: {SOLAR_ASPECTS_DEG}")
print(f"Native sensor: {IMAGE_WIDTH_PX} x {IMAGE_HEIGHT_PX}")
print(f"Filmback: {SENSOR_WIDTH_MM} x {SENSOR_HEIGHT_MM} mm")
print(f"Render percentage: {RENDER_PERCENTAGE}%")
print(f"Samples: {RENDER_SAMPLES}")
print(f"Output: {OUTPUT_DIR}")