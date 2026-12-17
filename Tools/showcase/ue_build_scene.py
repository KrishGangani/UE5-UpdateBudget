"""Build the Showcase map /Game/Showcase/Maps/Showcase: "Lantern Cove", a sheltered bay at blue hour with 4,000 floating
lanterns. Each lantern is a benchmark agent (AUBDemoAgent + its brain), placed by AUBShowcaseSpawner and updated by the
UpdateBudget system exactly as in the benchmark. Media only: the benchmark maps are never opened or changed here.

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_import_assets.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_scene.py
The map and every material are rebuilt from scratch on each run, so the scene is reproducible from this file alone.

Units are centimetres. Layout: the shore runs along Y at X = 0; the sea is +X. The lanterns fill an ellipse from about
20 m to 700 m out. A pier at Y = -180 m, a cliff to the south, buoys at the edge of the field.
"""
import math

import unreal

ART = "/Game/Showcase/Art"
MAT = "/Game/Showcase/Materials"
MAP = "/Game/Showcase/Maps/Showcase"
MEL = unreal.MaterialEditingLibrary
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# --- The agents (AUBShowcaseSpawner properties) -------------------------------------------------------------------------------
SPAWNER = dict(location=(36000.0, 0.0, -2.0), radii=(34000.0, 30000.0), count=4000, clearance=60.0, scale=1.0, seed=1)


def log(msg):
    unreal.log("SHOWCASE_SCENE " + msg)


def mesh(asset_id):
    return unreal.load_asset(f"{ART}/{asset_id}/{asset_id}_2k/StaticMeshes/{asset_id}_2k")


def tex(path):
    return unreal.load_asset(f"{ART}/{path}")


# --- Materials ------------------------------------------------------------------------------------------------------------------
def new_material(name):
    path = f"{MAT}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def scalar(mat, name, value, x, y):
    return expr(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(mat, name, rgb, x, y):
    return expr(mat, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name,
                default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))


def custom_input(name):
    """A Custom node input (the struct has no keyword constructor in Python, so its field is set by name)."""
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def link(a, b, b_input, a_output=""):
    if not MEL.connect_material_expressions(a, a_output, b, b_input):
        raise RuntimeError(f"connect failed: {a.get_name()}.{a_output} -> {b.get_name()}.{b_input}")


def to_prop(a, prop, a_output=""):
    if not MEL.connect_material_property(a, a_output, prop):
        raise RuntimeError(f"property connect failed: {a.get_name()} -> {prop}")


def world_uv(mat, tile_cm, x, y, speed=None):
    """World XY / tile size, optionally panned: UVs that don't depend on a mesh's own UVs (large planes, no stretching)."""
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, x, y)
    xy = expr(mat, unreal.MaterialExpressionComponentMask, x + 150, y, r=True, g=True, b=False, a=False)
    link(wp, xy, "")
    div = expr(mat, unreal.MaterialExpressionDivide, x + 300, y, const_b=tile_cm)
    link(xy, div, "A")
    if speed is None:
        return div
    pan = expr(mat, unreal.MaterialExpressionPanner, x + 450, y, speed_x=speed[0], speed_y=speed[1])
    link(div, pan, "Coordinate")
    return pan


def texture_sample(mat, texture, uv, x, y, normal=False):
    t = expr(mat, unreal.MaterialExpressionTextureSample, x, y, texture=texture)
    if normal:
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    elif not texture.get_editor_property("srgb"):
        t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(uv, t, "UVs")
    return t


def finish(mat):
    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    assets.save_loaded_asset(mat)
    return mat


def make_sky():
    """Unlit sky dome: the HDRI cube map seen along the view direction, rotated by Yaw so the dusk glow sits behind the bay."""
    m = new_material("M_SC_Sky")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("is_sky", True)
    cam = expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 0)
    yaw = scalar(m, "YawDegrees", 0.0, -900, 150)
    rot = expr(m, unreal.MaterialExpressionCustom, -600, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
               code="float s = sin(radians(Yaw)); float c = cos(radians(Yaw)); float3 d = -Dir;\n"
                    "return float3(c * d.x - s * d.y, s * d.x + c * d.y, d.z);",
               inputs=[custom_input("Dir"), custom_input("Yaw")])
    link(cam, rot, "Dir")
    link(yaw, rot, "Yaw")
    cube = expr(m, unreal.MaterialExpressionTextureSampleParameterCube, -300, 0, parameter_name="Sky",
                texture=tex("kiara_9_dusk/kiara_9_dusk_8k"))
    link(rot, cube, "UVs")
    gain = scalar(m, "Intensity", 1.0, -300, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, 0, 0)
    link(cube, mul, "A", "RGB")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return finish(m)


def make_water():
    """Calm opaque water: near-black base, water's 2% reflectance, two panned ripple normals that flatten with distance."""
    m = new_material("M_SC_Water")
    n_tex = tex("generated/T_WaterRipples_N")
    a = texture_sample(m, n_tex, world_uv(m, 2400.0, -1500, -300, (0.004, 0.0015)), -800, -300, normal=True)
    b = texture_sample(m, n_tex, world_uv(m, 7200.0, -1500, 100, (-0.0015, 0.002)), -800, 100, normal=True)
    depth = expr(m, unreal.MaterialExpressionPixelDepth, -800, 400)
    strength = scalar(m, "RippleStrength", 0.08, -800, 500)
    blend = expr(m, unreal.MaterialExpressionCustom, -450, 0, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                 code="float s = S * lerp(1.0, 0.25, saturate(D / 40000.0));\n"
                      "float3 n = float3(A.xy + B.xy, A.z * B.z); n.xy *= s; return normalize(n);",
                 inputs=[custom_input("A"), custom_input("B"),
                         custom_input("D"), custom_input("S")])
    link(a, blend, "A", "RGB")
    link(b, blend, "B", "RGB")
    link(depth, blend, "D")
    link(strength, blend, "S")
    to_prop(blend, unreal.MaterialProperty.MP_NORMAL)
    to_prop(vector(m, "Color", (0.006, 0.011, 0.016), -450, -400), unreal.MaterialProperty.MP_BASE_COLOR)
    to_prop(scalar(m, "Specular", 0.25, -450, -250), unreal.MaterialProperty.MP_SPECULAR)
    to_prop(scalar(m, "Roughness", 0.05, -450, -150), unreal.MaterialProperty.MP_ROUGHNESS)
    return finish(m)


def make_glow(name, color, strength, base=(0.9, 0.7, 0.45)):
    """Opaque glowing glass: opaque, so the glow shows up in the water's reflections and in Lumen's screen traces."""
    m = new_material(name)
    to_prop(vector(m, "Base", base, -500, -200), unreal.MaterialProperty.MP_BASE_COLOR)
    to_prop(scalar(m, "Roughness", 0.35, -500, -50), unreal.MaterialProperty.MP_ROUGHNESS)
    glow = vector(m, "GlowColor", color, -700, 100)
    gain = scalar(m, "GlowStrength", strength, -700, 250)
    mul = expr(m, unreal.MaterialExpressionMultiply, -400, 150)
    link(glow, mul, "A")
    link(gain, mul, "B")
    to_prop(mul, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE, True)   # spawned at run time on a Nanite mesh
    return finish(m)


# --- Actors -------------------------------------------------------------------------------------------------------------------
def spawn(cls, loc, rot=(0.0, 0.0, 0.0), label=None, folder=None):
    a = actors.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    if label:
        a.set_actor_label(label)
    if folder:
        a.set_folder_path(folder)
    return a


def place(static_mesh, loc, yaw=0.0, scale=1.0, label=None, folder="Dressing", materials=None, shadows=True, pitch=0.0, roll=0.0):
    a = spawn(unreal.StaticMeshActor, loc, (roll, pitch, yaw), label, folder)
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.STATIC)
    c.set_static_mesh(static_mesh)
    c.set_world_scale3d(unreal.Vector(scale, scale, scale) if not isinstance(scale, tuple) else unreal.Vector(*scale))
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("cast_shadow", shadows)
    for i, mat in (materials or {}).items():
        c.set_material(i, mat)
    return a


def build_map(mats):
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if assets.does_asset_exist(MAP):
        assets.delete_asset(MAP)
    if not les.new_level(MAP):
        raise RuntimeError("new_level failed")

    # Sky, light and atmosphere --------------------------------------------------------------------------------------------
    sky = place(unreal.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), scale=200000.0, label="SkyDome", folder="Lighting",
                materials={0: mats["sky"]}, shadows=False)
    sky.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)

    skylight = spawn(unreal.SkyLight, (0, 0, 2000), label="SkyLight", folder="Lighting")
    slc = skylight.light_component
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    # Real-time capture of the sky dome (an is_sky material), so ambient light and the reflections that miss the screen see
    # exactly the sky the camera sees; a separately rotated specified cubemap left a glow in the water with no sky behind it.
    slc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    slc.set_editor_property("real_time_capture", True)
    slc.set_editor_property("intensity", 1.0)

    moon = spawn(unreal.DirectionalLight, (0, 0, 3000), (0.0, -38.0, 140.0), label="MoonLight", folder="Lighting")
    mlc = moon.light_component
    mlc.set_mobility(unreal.ComponentMobility.MOVABLE)
    mlc.set_editor_property("intensity", 0.35)
    mlc.set_editor_property("light_color", unreal.Color(r=180, g=200, b=255, a=255))

    fog = spawn(unreal.ExponentialHeightFog, (0, 0, 0), label="HeightFog", folder="Lighting")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.006)
    fc.set_editor_property("fog_height_falloff", 0.08)
    fc.set_editor_property("start_distance", 2000.0)
    # The fog takes its colour from the same HDRI as the sky, so the horizon haze matches the sky behind it.
    fc.set_editor_property("inscattering_color_cubemap", tex("kiara_9_dusk/kiara_9_dusk_8k"))
    fc.set_editor_property("inscattering_color_cubemap_angle", SKY_YAW)
    fc.set_editor_property("inscattering_texture_tint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.6)
    fc.set_editor_property("volumetric_fog_extinction_scale", 0.6)

    ppv = spawn(unreal.PostProcessVolume, (0, 0, 0), label="PostProcess", folder="Lighting")
    ppv.set_editor_property("unbound", True)
    s = ppv.settings
    for prop, value in POST.items():
        s.set_editor_property("override_" + prop, True)
        s.set_editor_property(prop, value)
    ppv.set_editor_property("settings", s)

    # Water -------------------------------------------------------------------------------------------------------
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    place(plane, (0, 0, 0), scale=(60000.0, 60000.0, 1.0), label="Water", folder="Terrain", materials={0: mats["water"]}, shadows=False)

    # Shore, cliffs, rocks (Poly Haven scans) ------------------------------------------------------------------------------
    for asset_id, loc, yaw, scale in SHORE:
        place(mesh(asset_id), loc, yaw, scale, folder="Coast")

    # Pier and props -------------------------------------------------------------------------------------------------------
    for asset_id, loc, yaw, scale in PROPS:
        place(mesh(asset_id), loc, yaw, scale, folder="Pier")
    buoy = mesh("ocean_buoy")
    for loc, yaw in BUOYS:
        place(buoy, loc, yaw, 1.0, folder="Buoys")

    # The agents -----------------------------------------------------------------------------------------------------------
    sp = spawn(unreal.UBShowcaseSpawner, SPAWNER["location"], label="LanternSpawner", folder="Agents")
    sp.set_editor_property("num_agents", SPAWNER["count"])
    sp.set_editor_property("area_radii", unreal.Vector2D(*SPAWNER["radii"]))
    sp.set_editor_property("clearance", SPAWNER["clearance"])
    sp.set_editor_property("seed", SPAWNER["seed"])
    sp.set_editor_property("agent_mesh", mesh("wooden_lantern_01"))
    sp.set_editor_property("agent_materials", [None, mats["lantern_glass"]])
    sp.set_editor_property("agent_scale", SPAWNER["scale"])

    # The default pawn spawns at the PlayerStart; keep it (and its shadow-casting sphere) far below the water, out of every shot.
    spawn(unreal.PlayerStart, (-150000, 0, -20000), label="PlayerStart_OutOfView", folder="Gameplay")

    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    log(f"map saved: {MAP}")


# --- Scene data (tuned by looking at preview renders) -----------------------------------------------------------------------
# Yaw of the HDRI on the sky dome and in the fog's inscattering cube map. The value was chosen by eye from panorama renders
# (Explanation/09, "Showcase media"); the sky light captures the dome itself, so ambient light and reflections always match it.
SKY_YAW = -179.0
POST = {
    "dynamic_global_illumination_method": unreal.DynamicGlobalIlluminationMethod.LUMEN,
    "reflection_method": unreal.ReflectionMethod.LUMEN,
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": -2.5,
    "bloom_intensity": 0.9,
    "bloom_threshold": -1.0,
    "vignette_intensity": 0.35,
    "film_grain_intensity": 0.08,
    "scene_fringe_intensity": 0.15,
    "lumen_final_gather_quality": 2.0,
    "lumen_reflection_quality": 2.0,
}
SHORE = [
    # asset id, location (cm), yaw, scale
    ("coast_line_01", (-1500, -6000, 0), 0.0, 1.0),
    ("coast_line_02", (-1500, -1000, 0), 0.0, 1.0),
    ("coast_rocks_01", (-1500, 4500, 0), 0.0, 1.0),
    ("coast_rocks_02", (-1500, 10000, 0), 0.0, 1.0),
    ("coast_line_01", (-1500, 15500, 0), 180.0, 1.0),
    ("coast_line_02", (-1500, -11500, 0), 180.0, 1.0),
    ("coastal_cliff_01", (11000, -34500, 0), 90.0, 2.5),
    ("coast_land_rocks_04", (-500, -17500, 0), 30.0, 1.5),
    ("sand_rocks_small_01", (300, -15500, 0), 0.0, 1.0),
]
PROPS = [
    ("modular_wooden_pier", (-500, -18000, 0), 90.0, 1.0),
    ("modular_wooden_pier", (1400, -18000, 0), 90.0, 1.0),
    ("modular_wooden_pier", (3300, -18000, 0), 90.0, 1.0),
]
BUOYS = [((6000, -9000, 0), 20.0), ((9000, 12000, 0), 160.0), ((24000, -19000, 0), 75.0)]


def enable_nanite_on_imported_materials():
    """Interchange's glTF material instances don't carry the Nanite usage flag; without it a cooked or -game run draws the
    default material on every Nanite mesh ("missing usage flag Nanite"). An instance-level usage override fixes that."""
    for path in assets.list_assets(ART, recursive=True, include_folder=False):
        mi = unreal.load_asset(path)
        if isinstance(mi, unreal.MaterialInstanceConstant) and not MEL.has_material_usage(mi, unreal.MaterialUsage.MATUSAGE_NANITE):
            MEL.set_material_usage_override(mi, unreal.MaterialUsage.MATUSAGE_NANITE, True, True)
            assets.save_loaded_asset(mi)
            log("nanite usage: " + path)


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    enable_nanite_on_imported_materials()
    mats = {
        "sky": make_sky(),
        "water": make_water(),
        "lantern_glass": make_glow("M_SC_LanternGlass", (1.0, 0.42, 0.12), 120.0),
    }
    build_map(mats)


main()
