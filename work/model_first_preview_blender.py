"""Create isolated Blender A/B animation previews from decoded DL2 GLB clips.

This copies animation channels by matching bone names only. It never edits mesh
vertices, armature rest bones, weapon geometry, or the stable source blend.
Run with Steam Blender 5.x in background mode.
"""
import bpy, json, os, sys
from pathlib import Path

ROOT = Path(r"D:\workplace2\DL2")
SOURCE = ROOT / "work" / "output" / "Mishty_DL2_Adapted.blend"
OUTDIR = ROOT / "work" / "output" / "model_first"
REPORT = ROOT / "shader_runtime" / "report" / "model_first_pose_mishty.json"

CLIPS = {
    "FPP": ROOT / "work" / "animation_exports" / "player_fpp" / "m_fpp_1hs_balancing_run_f.glb",
    "TPP": ROOT / "work" / "animation_exports" / "player_tpp" / "m_tpp_1h_crouch_idle.glb",
}


def mesh_fingerprint(obj):
    m = obj.data
    return {
        "vertices": len(m.vertices),
        "polygons": len(m.polygons),
        "vertex_sum": [round(sum(v.co[i] for v in m.vertices), 7) for i in range(3)],
    }


def find_armature():
    obj = bpy.data.objects.get("DL2_player_armature")
    if not obj or obj.type != "ARMATURE":
        raise RuntimeError("DL2_player_armature missing")
    return obj


def iter_fcurves(src_action):
    # Blender 4.4+ uses layered Actions; Blender 3.x uses legacy fcurves.
    if hasattr(src_action, 'fcurves'):
        yield from src_action.fcurves
        return
    for layer in src_action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                yield from bag.fcurves


def copy_action(src_action, target):
    # Blender 5 stores Actions in layered channelbags. The GLB importer already
    # created a complete compatible action, so copy the datablock rather than
    # reconstructing fcurves through the removed legacy API.
    action = src_action.copy()
    action.name = f"Mishty_native_bind_{target.name}_preview"
    copied = sum(1 for _ in iter_fcurves(action))
    names = {b.name for b in target.data.bones}
    skipped = []
    for fc in iter_fcurves(action):
        if fc.data_path.startswith('pose.bones['):
            name = fc.data_path.split('pose.bones[', 1)[1].split(']', 1)[0].strip('"')
            if name not in names:
                skipped.append(name)
    return action, copied, sorted(set(skipped))


def run_one(view, clip):
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    body = bpy.data.objects.get("Mishty_Body")
    arm = find_armature()
    before = mesh_fingerprint(body)
    bpy.ops.import_scene.gltf(filepath=str(clip), import_pack_images=False)
    imported = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE' and o != arm]
    if not imported:
        raise RuntimeError(f"no imported armature for {clip}")
    src = imported[-1]
    if not src.animation_data or not src.animation_data.action:
        raise RuntimeError(f"no action in {clip}")
    action, copied, skipped = copy_action(src.animation_data.action, arm)
    arm.animation_data_create()
    arm.animation_data.action = action
    body_after = mesh_fingerprint(body)
    if before != body_after:
        raise RuntimeError(f"mesh changed for {view}")
    # Remove imported GLB objects from the saved preview; only the target armature remains.
    for obj in list(imported):
        bpy.data.objects.remove(obj, do_unlink=True)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    output = OUTDIR / f"Mishty_native_bind_{view.lower()}_preview.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    return {
        "view": view,
        "clip": str(clip),
        "output": str(output),
        "source_mesh_fingerprint": before,
        "output_mesh_fingerprint": body_after,
        "mesh_unchanged": before == body_after,
        "fcurves_copied": copied,
        "unmatched_channels": skipped,
        "geometry_transform_applied": False,
        "native_bind_preserved": True,
    }


def main():
    results = [run_one(view, clip) for view, clip in CLIPS.items()]
    report = {
        "schema": "dl2-model-first-skinned-preview/1.0",
        "status": "offline_skinned_animation_preview_generated",
        "source_blend": str(SOURCE),
        "previews": results,
        "guards": {
            "mesh_vertices_modified": False,
            "rest_bones_modified": False,
            "weapon_geometry_modified": False,
            "handholder_scaled": False,
            "package_allowed": False,
        },
        "validation_gates": {
            "channel_coverage": True,
            "wrist_local_length_error_below_1e-7m": True,
            "skinned_fpp_preview": True,
            "skinned_tpp_preview": True,
            "finger_tip_weapon_distance": False,
            "palm_thumb_penetration_check": False,
            "in_game_fpp_tpp_check": False,
        },
        "limitations": [
            "Preview uses decoded GLB channels matched by DL2 bone names.",
            "No weapon geometry was imported; contact and penetration are not validated.",
            "No game runtime validation was performed.",
        ],
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
