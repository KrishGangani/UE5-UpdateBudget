"""Import the Showcase art (UpdateBudget/ArtSource, fetched by Tools/fetch_assets.py) into /Game/Showcase/Art.

Runs inside the editor (UE 5.8.4 Python), through the queue:
    UnrealEditor-Cmd.exe UpdateBudget.uproject -run=pythonscript -script="<this file>" -unattended -nosplash -nullrhi

- glTF models go through Interchange with a copy of Epic's default glTF pipeline stack (BaseEngine.ini, ContentImportSettings),
  changed in three ways: the parts of a model are combined into one static mesh (an agent needs one mesh), Nanite is on,
  and no collision is generated (nothing in the Showcase collides).
- The HDRI imports as a long-lat cube map (the texture pipeline's default), used by the sky and the sky light.
- ambientCG maps and our generated water normal map import as plain textures; the script then sets normal maps to
  normal-map compression and the data maps (roughness, AO) to linear.
Writes Saved/showcase_import_report.json: every static mesh with its bounds and material slots (the scene script uses it).
"""
import glob
import json
import os

import unreal

PROJECT = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
ART = os.path.join(PROJECT, "ArtSource")
DEST = "/Game/Showcase/Art"
PIPE_COPY = "/Game/Showcase/Import/PL_ShowcaseGLTFAssets"
GLTF_PIPE = "/Interchange/Pipelines/DefaultGLTFPipeline.DefaultGLTFPipeline"

assets = unreal.EditorAssetLibrary
manager = unreal.InterchangeManager.get_interchange_manager_scripted()


def log(msg):
    unreal.log("SHOWCASE_IMPORT " + msg)


def pipeline_copy() -> str:
    if not assets.does_asset_exist(PIPE_COPY):
        source = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
        assets.duplicate_loaded_asset(source, PIPE_COPY)
    pipe = unreal.load_asset(PIPE_COPY)
    mesh = pipe.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    mesh.set_editor_property("build_nanite", True)
    mesh.set_editor_property("collision", False)   # bCollision: no collision shapes
    assets.save_asset(PIPE_COPY, only_if_is_dirty=False)
    return pipe.get_path_name()


def import_file(path: str, content_path: str, pipelines=None) -> None:
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = True
    if pipelines:
        params.override_pipelines = [unreal.SoftObjectPath(p) for p in pipelines]
    source = manager.create_source_data(path)
    ok = manager.import_asset(content_path, source, params)
    log(f"{'ok  ' if ok else 'FAIL'} {os.path.basename(path)} -> {content_path}")


def set_texture(path: str, normal: bool, srgb: bool) -> None:
    tex = unreal.load_asset(path)
    if not tex:
        return
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property("srgb", srgb)
    assets.save_asset(path, only_if_is_dirty=False)


def main():
    # A commandlet doesn't scan the asset registry up front; scan the folders this script reads or lists.
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game", "/Interchange"], True)
    pipe = pipeline_copy()
    for gltf in sorted(glob.glob(os.path.join(ART, "polyhaven", "*", "*.gltf"))):
        asset_id = os.path.basename(os.path.dirname(gltf))
        import_file(gltf, f"{DEST}/{asset_id}", [pipe, GLTF_PIPE])
    for hdr in sorted(glob.glob(os.path.join(ART, "polyhaven", "*", "*.hdr"))):
        import_file(hdr, f"{DEST}/{os.path.basename(os.path.dirname(hdr))}")
    for folder in sorted(glob.glob(os.path.join(ART, "ambientcg", "*"))):
        asset_id = os.path.basename(folder)
        for suffix in ("Color", "NormalGL", "Roughness", "AmbientOcclusion"):
            for f in glob.glob(os.path.join(folder, f"*_{suffix}.jpg")):
                import_file(f, f"{DEST}/{asset_id}")
    import_file(os.path.join(ART, "generated", "T_WaterRipples_N.png"), f"{DEST}/generated")
    manager.wait_until_all_tasks_done(False)

    # Texture settings Interchange can't know from a file name: normal maps and linear data maps.
    for path in assets.list_assets(DEST, recursive=True, include_folder=False):
        name = path.rsplit("/", 1)[-1].split(".")[0]
        if name.endswith("_NormalGL") or name == "T_WaterRipples_N":
            set_texture(path, normal=True, srgb=False)
        elif name.endswith(("_Roughness", "_AmbientOcclusion")):
            set_texture(path, normal=False, srgb=False)

    report = {}
    for path in assets.list_assets(DEST, recursive=True, include_folder=False):
        obj = unreal.load_asset(path)
        if isinstance(obj, unreal.StaticMesh):
            box = obj.get_bounding_box()
            report[obj.get_path_name()] = {
                "min": [box.min.x, box.min.y, box.min.z], "max": [box.max.x, box.max.y, box.max.z],
                "slots": [str(m.material_slot_name) + "=" + (m.material_interface.get_path_name() if m.material_interface else "None")
                          for m in obj.get_editor_property("static_materials")],
                "nanite": obj.get_editor_property("nanite_settings").enabled}
        elif isinstance(obj, (unreal.Texture2D, unreal.TextureCube)):
            report[obj.get_path_name()] = {"class": obj.get_class().get_name()}
    out = os.path.join(PROJECT, "Saved", "showcase_import_report.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    assets.save_directory(DEST, only_if_is_dirty=True, recursive=True)
    log(f"report -> {out} ({len(report)} assets)")


main()
