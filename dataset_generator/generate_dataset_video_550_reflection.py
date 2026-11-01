import bpy

import csv

import glob

import math

import os

import random
import shutil
import tempfile

import numpy as np

from mathutils import Vector, Quaternion

from bpy_extras.object_utils import world_to_camera_view



# ============================================================

# 1. PATHS

# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

ASSETS_MODELS = os.path.join(PROJECT_ROOT, "assets", "models")

HDRI_PATH = os.path.join(PROJECT_ROOT, "assets", "textures", "HDR_galactic_plane_2.hdr")

# Starfield shell: fixed in world space, but randomly yawed for each run.
STARFIELD_RADIUS_M = 10_000_000.0  # Must be inside camera clip_end (20,000,000 m)
RANDOMIZE_STARFIELD_EACH_RUN = False

EARTH_BLEND_PATH = r"C:\Users\sanch\Documents\earth.blend"

OUTPUT_DIR = os.environ.get(
    "SPACE_OPTICAL_DIAG_OUT",
    os.path.join(PROJECT_ROOT, "data", "_optical_realism_diagnostic"),
)

IMAGES_DIR = os.path.join(OUTPUT_DIR, "images")  # temporary render frames only

VIDEOS_DIR = os.path.join(OUTPUT_DIR, "videos")

VIDEO_TMP_DIR = os.path.join(OUTPUT_DIR, "_video_tmp")

CSV_PATH = os.path.join(OUTPUT_DIR, "dataset_labels.csv")

os.makedirs(IMAGES_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)
os.makedirs(VIDEO_TMP_DIR, exist_ok=True)

# ============================================================

# 2. RUN MODE

# ============================================================

RUN_MODE = "TEST"

# Current pass: Earth-horizon case only. Deep-space rendering is disabled.

RENDER_PERCENTAGE = 25 if RUN_MODE == "TEST" else 100

VIDEO_DURATION_S = 3.0

VIDEO_FPS = 10

VIDEO_FRAME_COUNT = 1

TUMBLE_SAMPLES_PER_RANGE = VIDEO_FRAME_COUNT

TUMBLE_DT_S = 1.0 / VIDEO_FPS

# Checkpoints are generated in close-to-far order so the first outputs are
# the close-range cases. This changes ONLY generation order.
# Each individual video still follows the original approach trajectory:
# the probe moves toward the target during the clip.
# 5 m/s at long range, slowing to 1 m/s near 5 m.
APPROACH_SPEED_FAR_M_S = 5.0
APPROACH_SPEED_SLOWDOWN_RANGE_M = 50.0
APPROACH_SPEED_NEAR_M_S = 1.0

SOLAR_ASPECTS_DEG = [0.0] if RUN_MODE == "TEST" else [0.0, 90.0, 180.0]

# Generation order only; this does NOT change the direction of motion
# within each video.
DISTANCES_M = [50.0]

# Every selected checkpoint gets a video from each optic, including wide.
WIDE_VIDEO_MAX_RANGE_M = max(DISTANCES_M)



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

RENDER_WIDTH_PX = int(IMAGE_WIDTH_PX * RENDER_PERCENTAGE / 100.0)

RENDER_HEIGHT_PX = int(IMAGE_HEIGHT_PX * RENDER_PERCENTAGE / 100.0)

OPTICS = {

    "wide": {"lens_mm": 35.0, "fstop": 5.6},

    # Publicly documented space-grade narrow optic reference configuration.
    "tele550": {"lens_mm": 550.0, "fstop": 6.0},

    # Extreme experimental configuration retained from the previous pass.
    "tele1300": {"lens_mm": 1300.0, "fstop": 8.0},

}

OPTICS = {"tele550": OPTICS["tele550"]}

STEREO_BASELINE_M = 0.10

# Feasibility pass: render only the left camera.
# The right camera remains defined so stereo can be re-enabled later.
ENABLED_CAMERA_SIDES = ("left",)

# Keep the target centered on the optical axis for the current feasibility pass.
# Set these nonzero later when intentional off-axis pointing is required.
# Horizontal = right, Vertical = up, relative to the camera image.
CAMERA_AIM_OFFSET_H_DEG = 0.0
CAMERA_AIM_OFFSET_V_DEG = 0.0



# ============================================================

# 5. DYNAMICS

# ============================================================

RANDOM_SEED = 42

TUMBLE_RATE_MIN_DEG_S = 5.0

TUMBLE_RATE_MAX_DEG_S = 15.0

# Future extensions (not enabled in this pass):
# - randomize probe/target orbital geometry around Earth
# - physical exposure / shutter / gain model (current noise model is simplified)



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

# More samples reduce Cycles sampling flicker in glossy/specular regions.
# Sensor noise is added separately after rendering; it is not Cycles noise.
RENDER_SAMPLES = 192

# ------------------------------------------------------------
# Approximate spacecraft CMOS sensor model
# ------------------------------------------------------------
# These are simulation parameters, not claimed universal specifications.
# They are based on the order of magnitude of published space-imaging
# detector examples and are intentionally kept modest for the feasibility pass.
SENSOR_NOISE_ENABLED = (RUN_MODE != "TEST")
SENSOR_FULL_WELL_E = 13_500.0
SENSOR_READ_NOISE_E_RMS = 5.0
SENSOR_DARK_CURRENT_E_PER_S = 0.5
SENSOR_EXPOSURE_TIME_S = 1.0 / VIDEO_FPS
SENSOR_BIT_DEPTH = 12
SENSOR_NOISE_SEED_OFFSET = 10_000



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

    # Slightly higher roughness broadens specular highlights so that the
    # spacecraft appearance changes smoothly during the tumble instead of
    # producing near-binary, razor-thin reflections from frame to frame.
    aluminum = make_pbr_material("Mat_Aluminum", (0.60, 0.62, 0.65), 1.0, 0.25)

    mli = make_pbr_material("Mat_Gold_MLI", (0.83, 0.50, 0.08), 0.90, 0.32)

    solar = make_pbr_material("Mat_Solar_Panel", (0.025, 0.045, 0.09), 0.80, 0.22)

    d = TARGET_DIMS_M.x

    create_box("CubeSat_Body", (d, d, d), (0.0, 0.0, 0.0), aluminum, root)

    panel_t = 0.001

    panel_d = d - 0.010

    # Keep the panel's inner face just outside the body face. The previous
    # placement made the panel's outer face coplanar with the body face.
    surface_clearance = 0.0001

    panel_z = (d / 2.0) + (panel_t / 2.0) + surface_clearance

    create_box("SolarPanel_Top", (panel_d, panel_d, panel_t), (0.0, 0.0, panel_z), solar, root)

    create_box("SolarPanel_Bottom", (panel_d, panel_d, panel_t), (0.0, 0.0, -panel_z), solar, root)

    strip_t = 0.001

    strip_d = d - 0.020

    strip_pos = (d / 2.0) + (strip_t / 2.0) + surface_clearance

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



def apply_sensor_noise_to_png(path, seed):
    """Apply a modest approximate CMOS shot/read-noise model to a rendered PNG.

    The Blender render is used as the scene radiance estimate. The image is
    loaded with Raw colorspace so that the stored RGB samples can be adjusted
    directly. The model then adds signal-dependent Poisson shot noise, Gaussian
    read noise, and quantization. At test render percentages below 100%, one
    output pixel represents multiple native sensor pixels, so the effective
    full well and read-noise terms are scaled accordingly.
    """
    if not SENSOR_NOISE_ENABLED:
        return

    image = None
    try:
        image = bpy.data.images.load(path, check_existing=False)
        try:
            image.colorspace_settings.name = "Raw"
        except Exception:
            pass

        width, height = image.size
        pixel_count = width * height
        flat = np.empty(pixel_count * 4, dtype=np.float32)
        image.pixels.foreach_get(flat)
        rgba = flat.reshape((height, width, 4))

        rgb = np.clip(rgba[..., :3], 0.0, 1.0).astype(np.float64)

        # Approximate the effect of rendering below native resolution as
        # averaging/binning multiple native sensor pixels into one output pixel.
        scale = max(1.0, (100.0 / max(RENDER_PERCENTAGE, 1)) ** 2)
        effective_full_well = SENSOR_FULL_WELL_E * scale
        effective_read_noise = SENSOR_READ_NOISE_E_RMS * math.sqrt(scale)
        effective_dark_e = SENSOR_DARK_CURRENT_E_PER_S * SENSOR_EXPOSURE_TIME_S * scale

        # Map normalized rendered intensity to accumulated photoelectrons.
        signal_e = rgb * effective_full_well
        signal_e = np.clip(signal_e, 0.0, effective_full_well)

        rng_np = np.random.default_rng(seed)
        shot_e = rng_np.poisson(signal_e)
        read_e = rng_np.normal(0.0, effective_read_noise, size=rgb.shape)
        dark_e = rng_np.poisson(effective_dark_e, size=rgb.shape)

        noisy_e = np.maximum(0.0, shot_e + dark_e + read_e)
        noisy_rgb = noisy_e / effective_full_well

        # Quantize to the nominal sensor ADC depth.
        levels = float((1 << SENSOR_BIT_DEPTH) - 1)
        noisy_rgb = np.round(np.clip(noisy_rgb, 0.0, 1.0) * levels) / levels

        rgba[..., :3] = noisy_rgb.astype(np.float32)
        rgba[..., 3] = 1.0
        image.pixels.foreach_set(rgba.reshape(-1))

        image.filepath_raw = path
        image.file_format = "PNG"
        image.save()

    finally:
        if image is not None:
            try:
                bpy.data.images.remove(image)
            except Exception:
                pass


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



def project_target_bbox(scene, camera, mesh_objects, output_width=IMAGE_WIDTH_PX, output_height=IMAGE_HEIGHT_PX):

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

    px_xmin = clip_xmin * output_width

    px_xmax = clip_xmax * output_width

    px_ymin = (1.0 - clip_ymax) * output_height

    px_ymax = (1.0 - clip_ymin) * output_height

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

    target_dir = (target_point - midpoint).normalized()

    # Build a camera basis from the target direction.
    rotation = target_dir.to_track_quat("-Z", "Y")

    right = rotation @ Vector((1.0, 0.0, 0.0))
    up = rotation @ Vector((0.0, 1.0, 0.0))

    # Move the aim point on the image plane by a fixed angular amount.
    # This keeps the target slightly off-center while both stereo cameras
    # remain parallel and preserve the same optical model.
    distance = (target_point - midpoint).length

    h = math.tan(math.radians(CAMERA_AIM_OFFSET_H_DEG))
    v = math.tan(math.radians(CAMERA_AIM_OFFSET_V_DEG))

    aim_point = (
        target_point
        + right * (distance * h)
        + up * (distance * v)
    )

    view_dir = (aim_point - midpoint).normalized()

    final_rotation = view_dir.to_track_quat("-Z", "Y")

    cam_l.rotation_euler = final_rotation.to_euler()
    cam_r.rotation_euler = final_rotation.to_euler()



def get_approach_speed(range_m):
    """Closing speed in m/s as a function of current probe-target range."""
    if range_m >= APPROACH_SPEED_SLOWDOWN_RANGE_M:
        return APPROACH_SPEED_FAR_M_S

    start_range = DISTANCES_M[0]
    span = max(1e-6, APPROACH_SPEED_SLOWDOWN_RANGE_M - start_range)
    t = (range_m - start_range) / span
    t = max(0.0, min(1.0, t))
    return (
        APPROACH_SPEED_NEAR_M_S
        + t * (APPROACH_SPEED_FAR_M_S - APPROACH_SPEED_NEAR_M_S)
    )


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
        raise RuntimeError(f"HDRI not found:\\n{HDRI_PATH}")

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

    reflection_bg = nodes.new(type="ShaderNodeBackground")
    reflection_bg.name = "Glossy Space Environment"
    reflection_bg.inputs["Strength"].default_value = 1.0

    dark_bg = nodes.new(type="ShaderNodeBackground")
    dark_bg.name = "Non Camera Background"
    dark_bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    dark_bg.inputs["Strength"].default_value = 0.0

    env = nodes.new(type="ShaderNodeTexEnvironment")
    env.name = "Galactic HDRI"
    env.image = bpy.data.images.load(HDRI_PATH)
    env.image.colorspace_settings.name = "Linear Rec.709"

    # Standard World HDRI mapping. Generated coordinates in a World shader
    # represent the environment direction; Mapping lets us rotate the HDRI
    # without attaching it to the camera.
    texcoord = nodes.new(type="ShaderNodeTexCoord")
    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.name = "Random Starfield Rotation"

    if RANDOMIZE_STARFIELD_EACH_RUN:
        starfield_yaw_deg = random.SystemRandom().uniform(0.0, 360.0)
    else:
        starfield_yaw_deg = rng.uniform(0.0, 360.0)

    mapping.inputs["Rotation"].default_value[2] = math.radians(starfield_yaw_deg)

    light_path = nodes.new(type="ShaderNodeLightPath")
    glossy_mix = nodes.new(type="ShaderNodeMixShader")
    glossy_mix.name = "Glossy Environment Routing"
    camera_mix = nodes.new(type="ShaderNodeMixShader")
    camera_mix.name = "Camera and Glossy World Routing"

    links.new(texcoord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    links.new(env.outputs["Color"], camera_bg.inputs["Color"])
    links.new(env.outputs["Color"], reflection_bg.inputs["Color"])

    # Keep camera-visible HDRI exposure unchanged. Glossy rays see a separate
    # lower-strength HDRI, while diffuse and other rays retain the dark world.
    links.new(light_path.outputs["Is Glossy Ray"], glossy_mix.inputs["Fac"])
    links.new(dark_bg.outputs["Background"], glossy_mix.inputs[1])
    links.new(reflection_bg.outputs["Background"], glossy_mix.inputs[2])

    links.new(light_path.outputs["Is Camera Ray"], camera_mix.inputs["Fac"])
    links.new(glossy_mix.outputs["Shader"], camera_mix.inputs[1])
    links.new(camera_bg.outputs["Background"], camera_mix.inputs[2])
    links.new(camera_mix.outputs["Shader"], out.inputs["Surface"])

    return starfield_yaw_deg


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



def add_video_label(video_scene, strips, text, x, y, channel, width, height):
    """Add a readable metadata label to the encoded video."""
    label = strips.new_effect(
        f"LABEL_{channel}_{x}_{y}",
        type="TEXT",
        channel=channel,
        frame_start=1,
        length=VIDEO_FRAME_COUNT,
    )

    label.text = text
    label.font_size = max(11, int(height * 0.030))
    label.color = (1.0, 1.0, 1.0, 1.0)
    label.location = (x, y)

    # Blender 5.2 TextStrip does not expose align_x/align_y as strip
    # properties. Location uses the strip's default text anchor/alignment.
    if hasattr(label, "anchor_x"):
        label.anchor_x = "LEFT"
    if hasattr(label, "anchor_y"):
        label.anchor_y = "TOP"

    if hasattr(label, "use_box"):
        label.use_box = True
    if hasattr(label, "box_color"):
        label.box_color = (0.0, 0.0, 0.0, 0.30)
    if hasattr(label, "box_margin"):
        label.box_margin = 0.02

    return label


def encode_camera_video(
    frame_dir,
    video_path,
    width,
    height,
    start_range_m,
    optical_name,
    environment,
    solar_aspect,
    camera_label="LEFT CAMERA",
):
    """Encode one rendered camera feed into an MP4 with metadata labels."""

    frame_files = [
        os.path.join(frame_dir, f"frame_{i:04d}.png")
        for i in range(VIDEO_FRAME_COUNT)
    ]

    for path in frame_files:
        if not os.path.exists(path):
            raise RuntimeError(f"Missing rendered video frame: {path}")

    os.makedirs(os.path.dirname(video_path), exist_ok=True)

    video_scene = bpy.data.scenes.new(
        f"VideoEncode_{os.path.splitext(os.path.basename(video_path))[0]}"
    )

    try:
        video_scene.render.resolution_x = width
        video_scene.render.resolution_y = height
        video_scene.render.resolution_percentage = 100
        video_scene.render.fps = VIDEO_FPS
        video_scene.frame_start = 1
        video_scene.frame_end = VIDEO_FRAME_COUNT

        video_scene.render.image_settings.media_type = "VIDEO"
        video_scene.render.image_settings.color_mode = "RGB"
        video_scene.render.ffmpeg.format = "MPEG4"
        video_scene.render.ffmpeg.codec = "H264"
        video_scene.render.ffmpeg.use_max_b_frames = True
        video_scene.render.filepath = video_path

        seq = video_scene.sequence_editor_create()
        strips = seq.strips

        image = strips.new_image(
            "CAMERA",
            frame_files[0],
            channel=1,
            frame_start=1,
            fit_method="ORIGINAL",
        )
        image.directory = os.path.dirname(frame_files[0]) + os.sep

        for path in frame_files[1:]:
            image.elements.append(os.path.basename(path))

        image.frame_final_duration = VIDEO_FRAME_COUNT
        image.transform.scale_x = 1.0
        image.transform.scale_y = 1.0
        image.transform.offset_x = 0.0
        image.transform.offset_y = 0.0
        image.blend_type = "REPLACE"

        if hasattr(image, "alpha_mode"):
            image.alpha_mode = "STRAIGHT"

        optical_labels = {
            "wide": "WIDE 35 mm f/5.6",
            "tele550": "NARROW 550 mm f/6.0",
            "tele1300": "EXPERIMENTAL 1300 mm f/8.0",
        }
        if optical_name in optical_labels:
            optical_label = optical_labels[optical_name]
        else:
            lens_mm = OPTICS[optical_name]["lens_mm"]
            fstop = OPTICS[optical_name]["fstop"]
            optical_label = f"{optical_name} {lens_mm:.0f} mm f/{fstop:.1f}"

        label_text = (
            f"START RANGE: {start_range_m:.0f} m\\n"
            f"OPTICS: {optical_label}\\n"
            f"ENVIRONMENT: {environment.upper()}\\n"
            f"SOLAR ASPECT: {solar_aspect:.0f} deg\\n"
            f"{camera_label}"
        )

        add_video_label(
            video_scene,
            strips,
            label_text,
            0.02,
            0.96,
            2,
            width,
            height,
        )

        bpy.ops.render.render(
            animation=True,
            scene=video_scene.name,
        )

        if not os.path.exists(video_path):
            raise RuntimeError(f"Blender did not create video: {video_path}")

    finally:
        bpy.data.scenes.remove(video_scene)


def configure_render():

    scene.render.engine = "CYCLES"

    scene.cycles.device = "GPU"

    scene.cycles.samples = RENDER_SAMPLES

    # Lock the Cycles sampling pattern across animation frames to suppress
    # temporal shimmer from a different random path pattern each frame.
    try:
        if hasattr(scene.cycles, "use_animated_seed"):
            scene.cycles.use_animated_seed = False
        if hasattr(scene.cycles, "seed"):
            scene.cycles.seed = RANDOM_SEED
    except Exception as exc:
        print(f"WARNING: Could not lock Cycles seed: {exc}")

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


# Clear videos from previous runs so stale clips cannot be mistaken
# for output from the current generation.
for old_video in glob.glob(os.path.join(VIDEOS_DIR, "*.mp4")):

    try:

        os.remove(old_video)

    except OSError:

        pass


if os.path.exists(VIDEO_TMP_DIR):

    shutil.rmtree(VIDEO_TMP_DIR, ignore_errors=True)

os.makedirs(VIDEO_TMP_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene

configure_render()

starfield_yaw_deg = create_world()
print(f"Starfield yaw: {starfield_yaw_deg:.2f} deg")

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

        "video_file",

        "video_frame_index",

        "start_range_m",

        "range_m",

        "approach_speed_m_s",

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

        "render_width_px",

        "render_height_px",

    ])



    # ========================================================

    # 18. DATASET LOOP

    # ========================================================

    frame_id = 0

    # Each checkpoint/optics/environment/solar-aspect combination
    # becomes one synchronized stereo video. The probe starts at the
    # checkpoint range and closes toward the target during the clip.
    for range_index, start_range_m in enumerate(DISTANCES_M):

        for optical_name, optical in OPTICS.items():

            cam_l = cameras[optical_name]["left"]
            cam_r = cameras[optical_name]["right"]

            # Keep a context still fallback for any future wide checkpoint
            # placed beyond the configured wide-video limit.
            if optical_name == "wide" and start_range_m > WIDE_VIDEO_MAX_RANGE_M:

                current_range_m = float(start_range_m)
                tumble_time = 0.0

                delta_q = Quaternion(
                    omega_axis,
                    omega_mag_rad_s * tumble_time
                )
                root_target.rotation_quaternion = (
                    initial_quaternion @ delta_q
                )

                bpy.context.view_layer.update()

                target_point = root_target.matrix_world.translation
                cam_midpoint = target_point + Vector(
                    (0.0, -current_range_m, 0.0)
                )

                cam_l.location = (
                    cam_midpoint
                    + Vector((-STEREO_BASELINE_M / 2.0, 0.0, 0.0))
                )
                cam_r.location = (
                    cam_midpoint
                    + Vector((STEREO_BASELINE_M / 2.0, 0.0, 0.0))
                )

                point_cameras_parallel(
                    cam_l,
                    cam_r,
                    target_point
                )

                camera_rotation = cam_l.matrix_world.to_quaternion()

                for environment in ("earth",):

                    earth_collection.hide_render = False
                    set_earth_position(
                        earth_root,
                        target_point,
                        cam_midpoint,
                        camera_rotation
                    )

                    for solar_aspect in SOLAR_ASPECTS_DEG:

                        set_sun_direction(
                            sun_obj,
                            sun_disc_obj,
                            target_point,
                            cam_midpoint,
                            camera_rotation,
                            solar_aspect
                        )

                        bpy.context.view_layer.update()

                        scene.camera = cam_l
                        cam_l.data.dof.focus_distance = current_range_m

                        bbox = project_target_bbox(
                            scene,
                            cam_l,
                            target_objects,
                            RENDER_WIDTH_PX,
                            RENDER_HEIGHT_PX
                        )

                        still_name = (
                            f"r{int(start_range_m):04d}_"
                            f"wide_{environment}_"
                            f"sun{int(solar_aspect):03d}_context_left.png"
                        )
                        still_path = os.path.join(
                            IMAGES_DIR,
                            still_name
                        )

                        scene.render.filepath = still_path
                        bpy.ops.render.render(write_still=True)
                        apply_sensor_noise_to_png(
                            still_path,
                            RANDOM_SEED + SENSOR_NOISE_SEED_OFFSET + frame_id
                        )

                        relative_matrix = (
                            cam_l.matrix_world.inverted()
                            @ root_target.matrix_world
                        )
                        translation = relative_matrix.to_translation()
                        quaternion = relative_matrix.to_quaternion()

                        writer.writerow([
                            frame_id,
                            os.path.relpath(still_path, OUTPUT_DIR),
                            0,
                            start_range_m,
                            current_range_m,
                            get_approach_speed(current_range_m),
                            optical_name,
                            "left",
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
                            RENDER_WIDTH_PX,
                            RENDER_HEIGHT_PX,
                        ])

                        print(
                            f"[{frame_id:04d}] "
                            f"start={start_range_m:7.1f} m | "
                            f"WIDE CONTEXT STILL | "
                            f"{environment:10s} | "
                            f"{still_name}"
                        )
                        frame_id += 1

                continue

            # Deep-space-only rendering is intentionally disabled for this pass.
            # The current experiment is the simplest high-illumination
            # Earth-horizon case.
            for environment in ("earth",):

                earth_collection.hide_render = environment != "earth"

                for solar_aspect in SOLAR_ASPECTS_DEG:

                    video_filename = (
                        f"r{int(start_range_m):04d}_"
                        f"{optical_name}_"
                        f"{environment}_"
                        f"sun{int(solar_aspect):03d}.mp4"
                    )

                    video_path = os.path.join(
                        VIDEOS_DIR,
                        video_filename
                    )

                    video_file_rel = os.path.relpath(
                        video_path,
                        OUTPUT_DIR
                    )

                    temp_root = tempfile.mkdtemp(
                        prefix=(
                            f"r{int(start_range_m):04d}_"
                            f"{optical_name}_"
                            f"{environment}_"
                            f"sun{int(solar_aspect):03d}_"
                        ),
                        dir=VIDEO_TMP_DIR
                    )

                    left_dir = os.path.join(temp_root, "left")
                    # Right camera is disabled for this feasibility pass.
                    os.makedirs(left_dir, exist_ok=True)

                    rendered_ok = False
                    current_range_m = float(start_range_m)

                    try:

                        for tumble_sample in range(TUMBLE_SAMPLES_PER_RANGE):

                            tumble_time = tumble_sample * TUMBLE_DT_S

                            # Rigid-body tumble.
                            delta_q = Quaternion(
                                omega_axis,
                                omega_mag_rad_s * tumble_time
                            )

                            root_target.rotation_quaternion = (
                                initial_quaternion @ delta_q
                            )

                            bpy.context.view_layer.update()

                            target_point = (
                                root_target.matrix_world.translation
                            )

                            approach_speed_m_s = get_approach_speed(
                                current_range_m
                            )

                            # Probe translates toward the fixed target.
                            cam_midpoint = target_point + Vector(
                                (0.0, -current_range_m, 0.0)
                            )

                            cam_l.location = (
                                cam_midpoint
                                + Vector(
                                    (-STEREO_BASELINE_M / 2.0, 0.0, 0.0)
                                )
                            )

                            cam_r.location = (
                                cam_midpoint
                                + Vector(
                                    (STEREO_BASELINE_M / 2.0, 0.0, 0.0)
                                )
                            )

                            point_cameras_parallel(
                                cam_l,
                                cam_r,
                                target_point
                            )

                            camera_rotation = (
                                cam_l.matrix_world.to_quaternion()
                            )

                            if environment == "earth":
                                set_earth_position(
                                    earth_root,
                                    target_point,
                                    cam_midpoint,
                                    camera_rotation
                                )

                            set_sun_direction(
                                sun_obj,
                                sun_disc_obj,
                                target_point,
                                cam_midpoint,
                                camera_rotation,
                                solar_aspect
                            )

                            bpy.context.view_layer.update()

                            # Render only the enabled camera for this feasibility pass.
                            if "left" in ENABLED_CAMERA_SIDES:

                                scene.camera = cam_l
                                cam_l.data.dof.focus_distance = current_range_m

                                bbox_left = project_target_bbox(
                                    scene,
                                    cam_l,
                                    target_objects,
                                    RENDER_WIDTH_PX,
                                    RENDER_HEIGHT_PX
                                )

                                left_path = os.path.join(
                                    left_dir,
                                    f"frame_{tumble_sample:04d}.png"
                                )

                                scene.render.filepath = left_path
                                bpy.ops.render.render(write_still=True)
                                apply_sensor_noise_to_png(
                                    left_path,
                                    RANDOM_SEED + SENSOR_NOISE_SEED_OFFSET + frame_id
                                )

                                relative_matrix = (
                                    cam_l.matrix_world.inverted()
                                    @ root_target.matrix_world
                                )
                                translation = relative_matrix.to_translation()
                                quaternion = relative_matrix.to_quaternion()

                                writer.writerow([
                                    frame_id,
                                    video_file_rel,
                                    tumble_sample,
                                    start_range_m,
                                    current_range_m,
                                    approach_speed_m_s,
                                    optical_name,
                                    "left",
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
                                    bbox_left["xmin"],
                                    bbox_left["ymin"],
                                    bbox_left["xmax"],
                                    bbox_left["ymax"],
                                    bbox_left["width"],
                                    bbox_left["height"],
                                    bbox_left["area"],
                                    bbox_left["center_x"],
                                    bbox_left["center_y"],
                                    bbox_left["visible"],
                                    optical["lens_mm"],
                                    optical["fstop"],
                                    SENSOR_WIDTH_MM,
                                    SENSOR_HEIGHT_MM,
                                    IMAGE_WIDTH_PX,
                                    IMAGE_HEIGHT_PX,
                                    RENDER_WIDTH_PX,
                                    RENDER_HEIGHT_PX,
                                ])

                                print(
                                    f"[{frame_id:04d}] "
                                    f"start={start_range_m:7.1f} m | "
                                    f"range={current_range_m:7.2f} m | "
                                    f"v={approach_speed_m_s:4.2f} m/s | "
                                    f"{optical_name:4s} | "
                                    f"{environment:10s} | "
                                    f"frame={tumble_sample:02d} | "
                                    f"left | "
                                    f"bbox={bbox_left['width']:.2f}x"
                                    f"{bbox_left['height']:.2f}px"
                                )

                                frame_id += 1

                            # Move the probe toward the target for the next time step.
                            current_range_m = max(
                                0.5,
                                current_range_m
                                - approach_speed_m_s * TUMBLE_DT_S
                            )

                        print("Optical diagnostic: preserving PNG frames only")
                        rendered_ok = True

                    finally:

                        if rendered_ok:
                            print(f"Diagnostic PNGs preserved at {temp_root}")
                        else:
                            print(
                                f"WARNING: Temporary frames kept at "
                                f"{temp_root}"
                            )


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

print(f"Optics: {list(OPTICS.keys())} | enabled cameras: {ENABLED_CAMERA_SIDES}")

print("Environments: ['earth'] (deep_space disabled for this run)")

print(f"Solar aspects: {SOLAR_ASPECTS_DEG}")

print(f"Native sensor: {IMAGE_WIDTH_PX} x {IMAGE_HEIGHT_PX}")

print(f"Filmback: {SENSOR_WIDTH_MM} x {SENSOR_HEIGHT_MM} mm")

print(f"Render percentage: {RENDER_PERCENTAGE}%")

print(f"Video duration: {VIDEO_DURATION_S:.1f} s")

print(f"Video FPS: {VIDEO_FPS}")

print(f"Video frames per clip: {VIDEO_FRAME_COUNT}")
print(f"Sensor noise: {SENSOR_NOISE_ENABLED} | full well: {SENSOR_FULL_WELL_E:.0f} e- | read noise: {SENSOR_READ_NOISE_E_RMS:.1f} e- RMS")

print(f"Approach speed: {APPROACH_SPEED_FAR_M_S:.1f} m/s at and above {APPROACH_SPEED_SLOWDOWN_RANGE_M:.1f} m")

print(f"Near approach speed: {APPROACH_SPEED_NEAR_M_S:.1f} m/s at {DISTANCES_M[0]:.1f} m")

print(f"Samples: {RENDER_SAMPLES}")

print(f"Output: {OUTPUT_DIR}")
