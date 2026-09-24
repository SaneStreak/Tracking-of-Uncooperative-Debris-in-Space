import bpy
import math
import mathutils
import os
import numpy as np


# ============================================================
# 1. PATHS
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_ROOT = os.path.abspath(
    os.path.join(BASE_DIR, "..")
)

ASSETS_MODELS = os.path.join(
    PROJECT_ROOT,
    "assets",
    "models"
)

STARLINK_BLEND = os.path.join(
    ASSETS_MODELS,
    "SpaceXStarlinkSatelliteHighRes(Packed).blend"
)

OUTPUT_DIR = os.path.join(
    PROJECT_ROOT,
    "data",
    "lighting_diagnostic_v4"
)

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# 2. PARAMETERS
# ============================================================

# ----------------------------
# Cycles
# ----------------------------

CYCLES_SAMPLES = 128


# ----------------------------
# Render resolution
# ----------------------------

RES_X = 1024
RES_Y = 1024


# ----------------------------
# Sun
# ----------------------------

SUN_STRENGTH = 1361.0

SUN_ANGLE_DEG = 0.53

SUN_TEMPERATURE_K = 5778.0


# ----------------------------
# Camera
# ----------------------------

CAMERA_DISTANCE = 10.0

CAMERA_LENS = 35.0

CAMERA_SENSOR_WIDTH = 36.0


# ----------------------------
# Exposure
# ----------------------------

EXPOSURE = 0.0


# ============================================================
# 3. VALIDATION
# ============================================================

if not os.path.exists(STARLINK_BLEND):

    raise RuntimeError(
        f"Starlink .blend not found:\n"
        f"{STARLINK_BLEND}"
    )


# ============================================================
# 4. RESET SCENE
# ============================================================

bpy.ops.wm.read_factory_settings(
    use_empty=True
)

scene = bpy.context.scene


# ============================================================
# 5. RENDER SETUP
# ============================================================

scene.render.engine = 'CYCLES'

scene.cycles.device = 'GPU'

scene.cycles.samples = CYCLES_SAMPLES


scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.resolution_percentage = 100


# No compositor.
scene.render.use_compositing = False


# ============================================================
# 6. GPU / OPTIX
# ============================================================

try:

    prefs = (
        bpy.context.preferences
        .addons['cycles']
        .preferences
    )

    prefs.compute_device_type = 'OPTIX'

    prefs.get_devices()

    for device in prefs.devices:

        device.use = True

except Exception as exc:

    print(
        f"WARNING: OptiX setup failed: {exc}"
    )


# ============================================================
# 7. COLOR MANAGEMENT
# ============================================================

try:

    scene.view_settings.view_transform = 'AgX'

except Exception:

    pass


try:

    scene.view_settings.look = 'None'

except Exception:

    pass


scene.view_settings.exposure = EXPOSURE

scene.view_settings.gamma = 1.0


# ============================================================
# 8. BLACK WORLD
# ============================================================
#
# No HDRI.
# No Earth.
# No ambient/fill illumination.
#
# The only illumination source is the Sun.
# ============================================================

world = bpy.data.worlds.new(
    "DiagnosticWorld"
)

scene.world = world


world.use_nodes = True


world_nodes = world.node_tree.nodes

world_links = world.node_tree.links


world_nodes.clear()


world_output = world_nodes.new(
    type='ShaderNodeOutputWorld'
)


world_background = world_nodes.new(
    type='ShaderNodeBackground'
)


world_background.inputs[
    'Color'
].default_value = (
    0.0,
    0.0,
    0.0,
    1.0
)


world_background.inputs[
    'Strength'
].default_value = 0.0


world_links.new(
    world_background.outputs['Background'],
    world_output.inputs['Surface']
)


# ============================================================
# 9. LOAD STARLINK
# ============================================================

print()
print("=" * 60)
print("LOADING STARLINK")
print("=" * 60)

print(
    STARLINK_BLEND
)


target_collection = bpy.data.collections.new(
    "Starlink_Target"
)

scene.collection.children.link(
    target_collection
)


# ------------------------------------------
# Append objects and actions
# ------------------------------------------

with bpy.data.libraries.load(
    STARLINK_BLEND,
    link=False,
    recursive=True
) as (
    data_from,
    data_to
):

    data_to.objects = list(
        data_from.objects
    )

    data_to.actions = list(
        data_from.actions
    )


loaded_objects = [
    obj
    for obj in data_to.objects
    if obj is not None
]


if not loaded_objects:

    raise RuntimeError(
        "No objects were loaded from Starlink .blend."
    )


# ------------------------------------------
# Link imported objects
# ------------------------------------------

for obj in loaded_objects:

    if target_collection not in obj.users_collection:

        target_collection.objects.link(
            obj
        )


mesh_objects = [
    obj
    for obj in loaded_objects
    if obj.type == 'MESH'
]


armature_objects = [
    obj
    for obj in loaded_objects
    if obj.type == 'ARMATURE'
]


print(
    f"Loaded objects : {len(loaded_objects)}"
)

print(
    f"Mesh objects   : {len(mesh_objects)}"
)

print(
    f"Armatures      : {len(armature_objects)}"
)


# ============================================================
# 10. DISABLE ASSET CAMERAS AND LIGHTS
# ============================================================

for obj in loaded_objects:

    if obj.type == 'CAMERA':

        obj.hide_render = True

    elif obj.type == 'LIGHT':

        obj.hide_render = True


# ============================================================
# 11. DEPLOY SOLAR PANELS
# ============================================================

solar_armature = None


# ------------------------------------------
# Preferred armature name
# ------------------------------------------

for obj in armature_objects:

    if obj.name == "Solar Panel Armature":

        solar_armature = obj

        break


# ------------------------------------------
# Fallback
# ------------------------------------------

if solar_armature is None:

    if armature_objects:

        solar_armature = armature_objects[0]


if solar_armature is None:

    print(
        "WARNING: No solar-panel armature found."
    )

else:

    print()
    print(
        f"Solar armature: {solar_armature.name}"
    )


    unfold_action = None


    # --------------------------------------
    # Check currently assigned action
    # --------------------------------------

    if (
        solar_armature.animation_data is not None
        and
        solar_armature.animation_data.action is not None
    ):

        current_action = (
            solar_armature.animation_data.action
        )


        if current_action.name.lower().startswith(
            "unfold"
        ):

            unfold_action = current_action


    # --------------------------------------
    # Exact "Unfold"
    # --------------------------------------

    if unfold_action is None:

        for action in bpy.data.actions:

            if action.name == "Unfold":

                unfold_action = action

                break


    # --------------------------------------
    # Unfold variants
    # --------------------------------------

    if unfold_action is None:

        for action in bpy.data.actions:

            if action.name.lower().startswith(
                "unfold"
            ):

                unfold_action = action

                break


    # --------------------------------------
    # Apply action
    # --------------------------------------

    if unfold_action is None:

        print(
            "WARNING: Unfold action not found."
        )

    else:

        print(
            f"Using action: {unfold_action.name}"
        )


        if (
            solar_armature.animation_data
            is None
        ):

            solar_armature.animation_data_create()


        solar_armature.animation_data.action = (
            unfold_action
        )


        action_start, action_end = (
            unfold_action.frame_range
        )


        print(
            f"Unfold range: "
            f"{action_start} -> {action_end}"
        )


        # Evaluate final deployed pose.
        scene.frame_set(
            int(math.ceil(action_end))
        )


        bpy.context.view_layer.update()


        print(
            "Solar panels deployed."
        )


# ============================================================
# 12. TARGET ROOT
# ============================================================

root_target = bpy.data.objects.new(
    "Target_Root",
    None
)

target_collection.objects.link(
    root_target
)


# ------------------------------------------
# Find top-level imported objects
# ------------------------------------------

loaded_set = set(
    loaded_objects
)


top_level_objects = []


for obj in loaded_objects:

    if (
        obj.parent is None
        or obj.parent not in loaded_set
    ):

        top_level_objects.append(
            obj
        )


# ------------------------------------------
# Parent imported hierarchy
# ------------------------------------------

for obj in top_level_objects:

    world_matrix = obj.matrix_world.copy()

    obj.parent = root_target

    obj.matrix_world = world_matrix


bpy.context.view_layer.update()


# ============================================================
# 13. MODEL DIMENSIONS
# ============================================================

corners = []


for obj in mesh_objects:

    for corner in obj.bound_box:

        corners.append(
            obj.matrix_world
            @ mathutils.Vector(corner)
        )


if not corners:

    raise RuntimeError(
        "Could not calculate model bounds."
    )


min_x = min(
    p.x for p in corners
)

max_x = max(
    p.x for p in corners
)


min_y = min(
    p.y for p in corners
)

max_y = max(
    p.y for p in corners
)


min_z = min(
    p.z for p in corners
)

max_z = max(
    p.z for p in corners
)


dimensions = (
    max_x - min_x,
    max_y - min_y,
    max_z - min_z
)


print()
print(
    "MODEL DIMENSIONS"
)

print(
    f"  X = {dimensions[0]:.6f}"
)

print(
    f"  Y = {dimensions[1]:.6f}"
)

print(
    f"  Z = {dimensions[2]:.6f}"
)


# ============================================================
# 14. OBJECT -> MATERIAL REPORT
# ============================================================

OBJECT_REPORT_PATH = os.path.join(
    OUTPUT_DIR,
    "object_material_report.txt"
)


def socket_value(
    node,
    socket_name
):

    socket = node.inputs.get(
        socket_name
    )


    if socket is None:

        return "N/A"


    try:

        value = socket.default_value


        if hasattr(
            value,
            "__len__"
        ):

            return tuple(value)


        return value


    except Exception:

        return "N/A"


def write_node_report(
    report,
    node
):

    report.write(
        f"      Node: {node.name}\n"
    )

    report.write(
        f"      Type: {node.type}\n"
    )


    if node.type == 'BSDF_PRINCIPLED':

        report.write(
            f"        Base Color: "
            f"{socket_value(node, 'Base Color')}\n"
        )

        report.write(
            f"        Metallic: "
            f"{socket_value(node, 'Metallic')}\n"
        )

        report.write(
            f"        Roughness: "
            f"{socket_value(node, 'Roughness')}\n"
        )

        report.write(
            f"        IOR: "
            f"{socket_value(node, 'IOR')}\n"
        )

        report.write(
            f"        Specular IOR Level: "
            f"{socket_value(node, 'Specular IOR Level')}\n"
        )

        report.write(
            f"        Emission Color: "
            f"{socket_value(node, 'Emission Color')}\n"
        )

        report.write(
            f"        Emission Strength: "
            f"{socket_value(node, 'Emission Strength')}\n"
        )


    elif node.type == 'EMISSION':

        report.write(
            f"        Color: "
            f"{socket_value(node, 'Color')}\n"
        )

        report.write(
            f"        Strength: "
            f"{socket_value(node, 'Strength')}\n"
        )


    # --------------------------------------
    # Image textures connected to this node
    # --------------------------------------

    for socket in node.inputs:

        if not socket.links:

            continue


        for link in socket.links:

            from_node = link.from_node


            if from_node.type != 'TEX_IMAGE':

                continue


            if from_node.image is None:

                continue


            image = from_node.image


            report.write(
                f"        Texture -> "
                f"{socket.name}\n"
            )

            report.write(
                f"          Image: "
                f"{image.name}\n"
            )

            report.write(
                f"          Size: "
                f"{image.size[0]} x "
                f"{image.size[1]}\n"
            )

            report.write(
                f"          Packed: "
                f"{image.packed_file is not None}\n"
            )


with open(
    OBJECT_REPORT_PATH,
    "w",
    encoding="utf-8"
) as report:

    report.write(
        "STARLINK OBJECT -> MATERIAL REPORT\n"
    )

    report.write(
        "===================================\n\n"
    )


    # --------------------------------------
    # Object/material mapping
    # --------------------------------------

    for obj in sorted(
        mesh_objects,
        key=lambda item: item.name
    ):

        report.write(
            f"OBJECT: {obj.name}\n"
        )

        report.write(
            f"  Parent: "
            f"{obj.parent.name if obj.parent else 'None'}\n"
        )

        report.write(
            f"  Material slots: "
            f"{len(obj.material_slots)}\n"
        )


        for index, slot in enumerate(
            obj.material_slots
        ):

            material = slot.material


            report.write(
                f"\n  SLOT {index}\n"
            )


            if material is None:

                report.write(
                    "    Material: None\n"
                )

                continue


            report.write(
                f"    Material: "
                f"{material.name}\n"
            )


            report.write(
                f"    Use nodes: "
                f"{material.use_nodes}\n"
            )


            if not material.use_nodes:

                continue


            for node in material.node_tree.nodes:

                write_node_report(
                    report,
                    node
                )


        report.write(
            "\n"
        )


    # --------------------------------------
    # Explicit Engine Emission check
    # --------------------------------------

    report.write(
        "\n"
    )

    report.write(
        "=" * 70
        + "\n"
    )

    report.write(
        "ENGINE EMISSION USAGE\n"
    )

    report.write(
        "=" * 70
        + "\n\n"
    )


    engine_material = bpy.data.materials.get(
        "Engine Emission"
    )


    if engine_material is None:

        report.write(
            "Material does not exist.\n"
        )

    else:

        engine_users = []


        for obj in mesh_objects:

            for slot in obj.material_slots:

                if slot.material == engine_material:

                    engine_users.append(
                        obj.name
                    )


        if engine_users:

            report.write(
                "Objects using Engine Emission:\n"
            )


            for obj_name in engine_users:

                report.write(
                    f"  {obj_name}\n"
                )

        else:

            report.write(
                "NO mesh objects use Engine Emission.\n"
            )


print()
print(
    f"Object/material report written to:\n"
    f"{OBJECT_REPORT_PATH}"
)


# ============================================================
# 15. CAMERA
# ============================================================

camera_data = bpy.data.cameras.new(
    "DiagnosticCamera"
)

camera = bpy.data.objects.new(
    "DiagnosticCamera",
    camera_data
)


scene.collection.objects.link(
    camera
)


camera_data.lens = CAMERA_LENS

camera_data.sensor_width = (
    CAMERA_SENSOR_WIDTH
)


camera.location = (
    0.0,
    -CAMERA_DISTANCE,
    0.0
)


camera.rotation_euler = (
    math.radians(90.0),
    0.0,
    0.0
)


scene.camera = camera


# ============================================================
# 16. SUN
# ============================================================

sun_data = bpy.data.lights.new(
    "DiagnosticSun",
    type='SUN'
)


sun_data.energy = SUN_STRENGTH

sun_data.normalize = True

sun_data.angle = math.radians(
    SUN_ANGLE_DEG
)

sun_data.use_shadow = True


try:

    sun_data.use_temperature = True

    sun_data.temperature = (
        SUN_TEMPERATURE_K
    )

except Exception:

    pass


sun_obj = bpy.data.objects.new(
    "DiagnosticSun",
    sun_data
)

scene.collection.objects.link(
    sun_obj
)


# ============================================================
# 17. FIXED SATELLITE POSE
# ============================================================

root_target.rotation_euler = (
    math.radians(25.0),
    math.radians(35.0),
    math.radians(15.0)
)


bpy.context.view_layer.update()


# ============================================================
# 18. RENDER + ANALYZE
# ============================================================

def render_and_analyze(
    test_name,
    sun_direction
):

    print()
    print("=" * 60)
    print(test_name)
    print("=" * 60)


    # ----------------------------------------
    # Normalize direction
    # ----------------------------------------

    sun_direction = mathutils.Vector(
        sun_direction
    )

    sun_direction.normalize()


    # ----------------------------------------
    # Sun direction
    # ----------------------------------------
    #
    # sun_direction:
    #     target -> Sun
    #
    # light travels in opposite direction.

    light_direction = (
        -sun_direction
    )


    sun_obj.rotation_euler = (
        light_direction
        .to_track_quat(
            '-Z',
            'Y'
        )
        .to_euler()
    )


    print(
        f"Target -> Sun: "
        f"{tuple(sun_direction)}"
    )

    print(
        f"Sun -> Target: "
        f"{tuple(light_direction)}"
    )


    # ----------------------------------------
    # Update scene
    # ----------------------------------------

    bpy.context.view_layer.update()


    # ========================================================
    # SAVE RAW 32-BIT OPENEXR
    # ========================================================

    exr_path = os.path.join(
        OUTPUT_DIR,
        f"{test_name}.exr"
    )


    scene.render.image_settings.file_format = (
        'OPEN_EXR'
    )

    scene.render.image_settings.color_mode = (
        'RGBA'
    )

    scene.render.image_settings.color_depth = (
        '32'
    )

    scene.render.image_settings.exr_codec = (
        'ZIP'
    )


    scene.render.filepath = exr_path


    print(
        "Rendering..."
    )


    bpy.ops.render.render(
        write_still=True
    )


    print(
        f"EXR saved:\n{exr_path}"
    )


    # ========================================================
    # READ THE SAVED EXR BACK FROM DISK
    # ========================================================
    #
    # Do NOT use:
    #
    #     bpy.data.images["Render Result"].pixels
    #
    # here.
    #
    # Instead, load the actual EXR file that was just written.
    # This gives us the floating-point image stored on disk.
    # ========================================================

    try:

        exr_image = bpy.data.images.load(
            exr_path,
            check_existing=False
        )

    except Exception as exc:

        raise RuntimeError(
            f"Could not reload EXR:\n"
            f"{exr_path}\n"
            f"Error: {exc}"
        )


    width = int(
        exr_image.size[0]
    )

    height = int(
        exr_image.size[1]
    )


    if width <= 0 or height <= 0:

        bpy.data.images.remove(
            exr_image
        )

        raise RuntimeError(
            f"{test_name}: EXR has invalid "
            f"dimensions: {width} x {height}"
        )


    print(
        f"EXR dimensions: "
        f"{width} x {height}"
    )


    # ========================================================
    # READ FLOATING-POINT PIXELS
    # ========================================================

    pixel_count = (
        width * height
    )


    raw_buffer = np.empty(
        pixel_count * 4,
        dtype=np.float32
    )


    try:

        exr_image.pixels.foreach_get(
            raw_buffer
        )

    except Exception as exc:

        bpy.data.images.remove(
            exr_image
        )

        raise RuntimeError(
            f"Could not read EXR pixels: {exc}"
        )


    pixels = raw_buffer.reshape(
        height,
        width,
        4
    )


    rgb = pixels[:, :, :3]


    # ========================================================
    # FINITE VALUE CHECK
    # ========================================================

    finite_rgb_mask = np.isfinite(
        rgb
    )


    finite_rgb = rgb[
        finite_rgb_mask
    ]


    total_rgb_values = rgb.size

    finite_rgb_values = finite_rgb.size

    nonfinite_rgb_values = (
        total_rgb_values
        - finite_rgb_values
    )


    print()
    print(
        "FLOATING-POINT BUFFER"
    )

    print(
        f"Total RGB values: "
        f"{total_rgb_values}"
    )

    print(
        f"Finite RGB values: "
        f"{finite_rgb_values}"
    )

    print(
        f"Non-finite RGB values: "
        f"{nonfinite_rgb_values}"
    )


    # ========================================================
    # HANDLE NON-FINITE VALUES
    # ========================================================

    if finite_rgb_values == 0:

        bpy.data.images.remove(
            exr_image
        )

        raise RuntimeError(
            f"{test_name}: the saved EXR itself "
            f"contains no finite RGB values."
        )


    # ========================================================
    # BASIC RGB STATISTICS
    # ========================================================

    rgb_min = float(
        np.min(finite_rgb)
    )

    rgb_max = float(
        np.max(finite_rgb)
    )

    rgb_mean = float(
        np.mean(finite_rgb)
    )


    # ========================================================
    # LUMINANCE
    # ========================================================

    # Standard display-oriented luminance weighting.
    #
    # This is a useful diagnostic statistic,
    # not a calibrated physical radiometric quantity.

    luminance = (
        0.2126 * rgb[:, :, 0]
        +
        0.7152 * rgb[:, :, 1]
        +
        0.0722 * rgb[:, :, 2]
    )


    finite_luminance = luminance[
        np.isfinite(luminance)
    ]


    positive_luminance = (
        finite_luminance[
            finite_luminance > 1e-12
        ]
    )


    # ========================================================
    # LUMINANCE STATISTICS
    # ========================================================

    if positive_luminance.size > 0:

        lum_min = float(
            np.min(
                positive_luminance
            )
        )

        lum_max = float(
            np.max(
                positive_luminance
            )
        )

        lum_mean = float(
            np.mean(
                positive_luminance
            )
        )

    else:

        lum_min = 0.0
        lum_max = 0.0
        lum_mean = 0.0


    # ========================================================
    # PERCENTILES
    # ========================================================

    requested_percentiles = [
        50,
        90,
        95,
        99,
        99.9,
        99.99
    ]


    percentiles = {}


    if positive_luminance.size > 0:

        for p in requested_percentiles:

            percentiles[p] = float(
                np.percentile(
                    positive_luminance,
                    p
                )
            )

    else:

        for p in requested_percentiles:

            percentiles[p] = 0.0


    # ========================================================
    # THRESHOLD FRACTIONS
    # ========================================================

    thresholds = [
        0.01,
        0.1,
        1.0,
        10.0,
        100.0,
        1000.0,
        10000.0
    ]


    threshold_fraction = {}


    if positive_luminance.size > 0:

        positive_count = (
            positive_luminance.size
        )


        for threshold in thresholds:

            count = np.count_nonzero(
                positive_luminance
                > threshold
            )


            threshold_fraction[
                threshold
            ] = (
                count
                / positive_count
            )

    else:

        for threshold in thresholds:

            threshold_fraction[
                threshold
            ] = 0.0


    # ========================================================
    # PER-CHANNEL STATISTICS
    # ========================================================

    channel_stats = {}


    for index, channel_name in enumerate(
        ["R", "G", "B"]
    ):

        values = rgb[:, :, index]


        values = values[
            np.isfinite(values)
        ]


        channel_stats[
            channel_name
        ] = {

            "min": float(
                np.min(values)
            ),

            "max": float(
                np.max(values)
            ),

            "mean": float(
                np.mean(values)
            )
        }


    # ========================================================
    # PRINT RESULTS
    # ========================================================

    print()
    print("=" * 60)
    print("SCENE-LINEAR EXR STATISTICS")
    print("=" * 60)


    print()
    print("RGB:")

    print(
        f"  Minimum : "
        f"{rgb_min:.10g}"
    )

    print(
        f"  Maximum : "
        f"{rgb_max:.10g}"
    )

    print(
        f"  Mean    : "
        f"{rgb_mean:.10g}"
    )


    print()
    print("Luminance:")

    print(
        f"  Minimum : "
        f"{lum_min:.10g}"
    )

    print(
        f"  Maximum : "
        f"{lum_max:.10g}"
    )

    print(
        f"  Mean    : "
        f"{lum_mean:.10g}"
    )


    print()
    print("Luminance percentiles:")


    for p in requested_percentiles:

        print(
            f"  P{p:<5}: "
            f"{percentiles[p]:.10g}"
        )


    print()
    print(
        "Fraction of positive pixels "
        "above luminance threshold:"
    )


    for threshold in thresholds:

        print(
            f"  > {threshold:<8g}: "
            f"{threshold_fraction[threshold] * 100:.8f}%"
        )


    print()
    print("Per-channel:")


    for channel_name in [
        "R",
        "G",
        "B"
    ]:

        values = channel_stats[
            channel_name
        ]


        print(
            f"  {channel_name}: "
            f"min={values['min']:.6g}, "
            f"max={values['max']:.6g}, "
            f"mean={values['mean']:.6g}"
        )


    # ========================================================
    # WRITE STATISTICS REPORT
    # ========================================================

    stats_path = os.path.join(
        OUTPUT_DIR,
        f"{test_name}_statistics.txt"
    )


    with open(
        stats_path,
        "w",
        encoding="utf-8"
    ) as report:

        report.write(
            "STARLINK LIGHTING DIAGNOSTIC\n"
        )

        report.write(
            "=============================\n\n"
        )


        report.write(
            f"Test: {test_name}\n"
        )

        report.write(
            f"Resolution: "
            f"{width} x {height}\n"
        )

        report.write(
            f"Cycles samples: "
            f"{CYCLES_SAMPLES}\n"
        )

        report.write(
            f"Sun strength: "
            f"{SUN_STRENGTH} W/m^2\n"
        )

        report.write(
            f"Sun angle: "
            f"{SUN_ANGLE_DEG} deg\n"
        )

        report.write(
            f"Exposure: "
            f"{EXPOSURE}\n"
        )


        report.write(
            "\nTarget -> Sun:\n"
        )

        report.write(
            f"  {tuple(sun_direction)}\n"
        )


        report.write(
            "\nFloating-point buffer:\n"
        )

        report.write(
            f"  Total RGB values: "
            f"{total_rgb_values}\n"
        )

        report.write(
            f"  Finite RGB values: "
            f"{finite_rgb_values}\n"
        )

        report.write(
            f"  Non-finite RGB values: "
            f"{nonfinite_rgb_values}\n"
        )


        report.write(
            "\nRGB statistics:\n"
        )

        report.write(
            f"  Minimum: "
            f"{rgb_min:.10g}\n"
        )

        report.write(
            f"  Maximum: "
            f"{rgb_max:.10g}\n"
        )

        report.write(
            f"  Mean: "
            f"{rgb_mean:.10g}\n"
        )


        report.write(
            "\nLuminance statistics:\n"
        )

        report.write(
            f"  Minimum: "
            f"{lum_min:.10g}\n"
        )

        report.write(
            f"  Maximum: "
            f"{lum_max:.10g}\n"
        )

        report.write(
            f"  Mean: "
            f"{lum_mean:.10g}\n"
        )


        report.write(
            "\nPercentiles:\n"
        )


        for p in requested_percentiles:

            report.write(
                f"  P{p}: "
                f"{percentiles[p]:.10g}\n"
            )


        report.write(
            "\nThreshold fractions:\n"
        )


        for threshold in thresholds:

            report.write(
                f"  > {threshold:g}: "
                f"{threshold_fraction[threshold] * 100:.10f}%\n"
            )


        report.write(
            "\nPer-channel:\n"
        )


        for channel_name in [
            "R",
            "G",
            "B"
        ]:

            values = channel_stats[
                channel_name
            ]


            report.write(
                f"  {channel_name}: "
                f"min={values['min']:.10g}, "
                f"max={values['max']:.10g}, "
                f"mean={values['mean']:.10g}\n"
            )


    print()
    print(
        f"Statistics saved to:\n"
        f"{stats_path}"
    )


    # ========================================================
    # SAVE DISPLAY PREVIEW
    # ========================================================

    png_path = os.path.join(
        OUTPUT_DIR,
        f"{test_name}.png"
    )


    scene.render.image_settings.file_format = (
        'PNG'
    )

    scene.render.image_settings.color_mode = (
        'RGBA'
    )

    scene.render.image_settings.color_depth = (
        '16'
    )

    scene.render.image_settings.compression = 15


    exr_image.save_render(
        png_path,
        scene=scene
    )


    print(
        f"PNG saved to:\n{png_path}"
    )


    # ========================================================
    # REMOVE TEMPORARY EXR IMAGE DATAPOINT
    # ========================================================

    bpy.data.images.remove(
        exr_image
    )

# ============================================================
# 19. TEST 1
# SUN FROM CAMERA SIDE
# ============================================================

render_and_analyze(
    "01_sun_from_camera",
    (
        0.0,
        -1.0,
        0.0
    )
)


# ============================================================
# 20. TEST 2
# SUN FROM BEHIND
# ============================================================

render_and_analyze(
    "02_sun_from_behind",
    (
        0.0,
        1.0,
        0.0
    )
)


# ============================================================
# 21. TEST 3
# SUN FROM SIDE
# ============================================================

render_and_analyze(
    "03_sun_from_side",
    (
        1.0,
        0.0,
        0.0
    )
)


# ============================================================
# 22. DONE
# ============================================================

print()
print("=" * 60)
print("LIGHTING DIAGNOSTIC V4 COMPLETE")
print("=" * 60)

print(
    f"Output directory:\n{OUTPUT_DIR}"
)

print()
print(
    "Generated files:"
)

print(
    "  01_sun_from_camera.exr"
)

print(
    "  01_sun_from_camera.png"
)

print(
    "  01_sun_from_camera_statistics.txt"
)

print(
    "  02_sun_from_behind.exr"
)

print(
    "  02_sun_from_behind.png"
)

print(
    "  02_sun_from_behind_statistics.txt"
)

print(
    "  03_sun_from_side.exr"
)

print(
    "  03_sun_frender_androm_side.png"
)

print(
    "  03_sun_from_side_statistics.txt"
)

print(
    "  object_material_report.txt"
)