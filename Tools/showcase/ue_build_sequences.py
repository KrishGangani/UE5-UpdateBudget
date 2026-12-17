"""Cameras, Level Sequences and Movie Render Queue presets for the Showcase map (media only).

Runs inside the editor (UE 5.8.4 Python) through the queue, after ue_build_scene.py:
    Tools/showcase/ue_python.bat Tools/showcase/ue_build_sequences.py
Reads Tools/showcase/shots.json:
  "stills": one fixed camera each -> SEQ_Preview (2 frames per camera; Movie Render Queue treats every camera cut as a shot
            and runs its warm-up frames before each one, so Lumen and TSR settle before the frame is kept)
  "shots":  camera moves (keys of location + look-at point) -> one SEQ_<name> each, so every shot can be rendered with its
            own console variables (for example the debug view)
  "live":   the camera path of the packaged real-time run -> SEQ_Live, auto-played (looping) by a Level Sequence Actor in
            the copy /Game/Showcase/Maps/Showcase_Live
Writes the presets CFG_Preview (1920x1080, 1 sample), CFG_Final (3840x2160, 4 temporal samples) and CFG_Still (3840x2160,
16 temporal samples) to /Game/Showcase/Cinematics. Output goes to <project>/Saved/MovieRenders/<sequence>/.
"""
import json
import math
import os

import unreal

MAP = "/Game/Showcase/Maps/Showcase"
LIVE_MAP = "/Game/Showcase/Maps/Showcase_Live"
CINE = "/Game/Showcase/Cinematics"
PROJECT = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
SHOTS = os.path.join(PROJECT, "..", "Tools", "showcase", "shots.json")
assets = unreal.EditorAssetLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()


def log(msg):
    unreal.log("SHOWCASE_SEQ " + msg)


def look_rotation(loc, look):
    dx, dy, dz = (look[i] - loc[i] for i in range(3))
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return pitch, yaw


def make_camera(name, focal, fstop, focus):
    cam = actors.spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector(0, 0, 0))
    cam.set_actor_label(name)
    cam.set_folder_path("Cameras")
    comp = cam.get_cine_camera_component()
    comp.set_editor_property("current_focal_length", float(focal))
    comp.set_editor_property("current_aperture", float(fstop))
    fs = comp.get_editor_property("focus_settings")
    fs.set_editor_property("focus_method", unreal.CameraFocusMethod.MANUAL)
    fs.set_editor_property("manual_focus_distance", float(focus))
    comp.set_editor_property("focus_settings", fs)
    return cam


def new_sequence(name, frames, fps):
    path = f"{CINE}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    seq = tools.create_asset(name, CINE, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(frames)
    return seq


def add_camera_cut(seq, binding, start, end):
    tracks = seq.find_tracks_by_type(unreal.MovieSceneCameraCutTrack)
    track = tracks[0] if tracks else seq.add_track(unreal.MovieSceneCameraCutTrack)
    section = track.add_section()
    section.set_range(start, end)
    section.set_camera_binding_id(seq.get_binding_id(binding))


def key_transform(seq, binding, keys, fps, start=0):
    """keys: [(frame, loc, (pitch, yaw))]. Auto (smooth) tangents: two keys give an ease-in/ease-out move."""
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    section = track.add_section()
    section.set_range(start, start + max(k[0] for k in keys) + 1)
    ch = section.get_all_channels()      # location X Y Z, rotation X(roll) Y(pitch) Z(yaw), scale X Y Z
    prev_yaw = None
    for frame, loc, (pitch, yaw) in keys:
        if prev_yaw is not None:          # unwrap, so a key pair never spins the long way round
            while yaw - prev_yaw > 180.0:
                yaw -= 360.0
            while yaw - prev_yaw < -180.0:
                yaw += 360.0
        prev_yaw = yaw
        t = unreal.FrameNumber(start + frame)
        for i in range(3):
            ch[i].add_key(t, float(loc[i]))
        ch[3].add_key(t, 0.0)
        ch[4].add_key(t, float(pitch))
        ch[5].add_key(t, float(yaw))
        for i in range(6, 9):
            ch[i].add_key(t, 1.0)


def make_config(name, width, height, temporal, warmup):
    path = f"{CINE}/{name}"
    if assets.does_asset_exist(path):
        assets.delete_asset(path)
    cfg = tools.create_asset(name, CINE, unreal.MoviePipelinePrimaryConfig, unreal.MoviePipelinePrimaryConfigFactory())
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.set_editor_property("output_directory", unreal.DirectoryPath(os.path.join(PROJECT, "Saved", "MovieRenders").replace("\\", "/")))
    out.set_editor_property("output_resolution", unreal.IntPoint(width, height))
    out.set_editor_property("file_name_format", "{sequence_name}/{shot_name}.{frame_number}")
    out.set_editor_property("zero_pad_frame_numbers", 4)
    out.set_editor_property("override_existing_output", True)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.set_editor_property("spatial_sample_count", 1)
    aa.set_editor_property("temporal_sample_count", temporal)
    aa.set_editor_property("engine_warm_up_count", warmup)
    aa.set_editor_property("render_warm_up_frames", True)
    aa.set_editor_property("use_camera_cut_for_warm_up", False)
    go = cfg.find_or_add_setting_by_class(unreal.MoviePipelineGameOverrideSetting)
    go.set_editor_property("cinematic_quality_settings", True)
    assets.save_loaded_asset(cfg)
    return cfg


def build_shot(s, fps):
    """One camera move -> SEQ_<name>: a possessable CineCameraActor in the map, keyed location and look-at rotation."""
    frames = int(round(s["seconds"] * fps))
    seq = new_sequence("SEQ_" + s["name"], frames, fps)
    cam = make_camera("CAM_" + s["name"], s["focal"], s["fstop"], s["focus"])
    binding = seq.add_possessable(cam)
    keys = [(int(round(k["t"] * fps)), k["loc"], look_rotation(k["loc"], k["look"])) for k in s["keys"]]
    key_transform(seq, binding, keys, fps)
    add_camera_cut(seq, binding, 0, frames)
    assets.save_loaded_asset(seq)
    log(f"SEQ_{s['name']}: {frames} frames")
    return seq


def build_live_map(les, live_shot, fps):
    """Showcase_Live = the Showcase map plus a Level Sequence Actor that auto-plays SEQ_Live in a loop. Only the packaged
    real-time run uses it (it needs a camera without Movie Render Queue); the Showcase map itself has no auto-playing
    sequence, so a Movie Render Queue render never has two sequences fighting over the camera. The live camera and SEQ_Live
    are made while the copy is the loaded level: a possessable binding made in the Showcase map did not resolve in the
    duplicate (checked with MovieSceneSequenceExtensions.locate_bound_objects: no object), so the packaged game showed the
    player start view instead of the camera path."""
    if assets.does_asset_exist(LIVE_MAP):
        assets.delete_asset(LIVE_MAP)
    if not assets.duplicate_asset(MAP, LIVE_MAP):
        raise RuntimeError("duplicate_asset failed")
    if not les.load_level(LIVE_MAP):
        raise RuntimeError("load_level (live) failed")
    for a in actors.get_all_level_actors():
        if str(a.get_folder_path()) == "Cameras":
            actors.destroy_actor(a)
    live_seq = build_shot(live_shot, fps)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for b in live_seq.get_bindings():
        if not unreal.MovieSceneSequenceExtensions.locate_bound_objects(live_seq, b, world):
            raise RuntimeError(f"SEQ_Live binding {b.get_display_name()} does not resolve in {LIVE_MAP}")
    lsa = actors.spawn_actor_from_class(unreal.LevelSequenceActor, unreal.Vector(0, 0, 0))
    lsa.set_actor_label("LiveSequence")
    lsa.set_folder_path("Cameras")
    lsa.set_sequence(live_seq)
    ps = lsa.get_editor_property("playback_settings")
    ps.set_editor_property("auto_play", True)                       # MovieSceneSequencePlaybackSettings.h:70
    loop = ps.get_editor_property("loop_count")                     # :74; -1 = loop forever
    loop.set_editor_property("value", -1)
    ps.set_editor_property("loop_count", loop)
    lsa.set_editor_property("playback_settings", ps)
    if not les.save_current_level():
        raise RuntimeError("save_current_level (live) failed")
    log(f"live map saved: {LIVE_MAP}")


def main():
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game"], True)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(MAP):
        raise RuntimeError("load_level failed")
    for a in actors.get_all_level_actors():
        if str(a.get_folder_path()) == "Cameras":
            actors.destroy_actor(a)

    data = json.load(open(SHOTS, encoding="utf-8"))
    fps = data["fps"]

    stills = data["stills"]
    seq = new_sequence("SEQ_Preview", 2 * len(stills), fps)
    for i, s in enumerate(stills):
        cam = make_camera("CAM_" + s["name"], s["focal"], s["fstop"], s["focus"])
        binding = seq.add_possessable(cam)
        key_transform(seq, binding, [(0, s["loc"], look_rotation(s["loc"], s["look"]))], fps, start=2 * i)
        add_camera_cut(seq, binding, 2 * i, 2 * i + 2)
    assets.save_loaded_asset(seq)
    log(f"SEQ_Preview: {len(stills)} stills")

    for s in data["shots"]:
        build_shot(s, fps)

    make_config("CFG_Preview", 1920, 1080, 1, 64)
    make_config("CFG_Final", 3840, 2160, 4, 64)
    make_config("CFG_Still", 3840, 2160, 16, 96)
    if not les.save_current_level():
        raise RuntimeError("save_current_level failed")
    build_live_map(les, data["live"], fps)
    log("done")


main()
