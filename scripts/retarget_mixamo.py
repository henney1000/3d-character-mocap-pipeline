"""Universal Blender 4.2 Mixamo FBX -> GLB Retargeter + Verlet Jiggle Baker + Meshopt/WebP Optimizer.

Usage:
  BLENDER_USER_SCRIPTS=/tmp/blender_scripts \\
  blender --background --python scripts/retarget_mixamo.py -- \\
    --input-glb character_rigged.glb \\
    --output-glb character_animated.glb \\
    --config clips_config.json \\
    [--jiggle-bones cape_01,cape_02,tail_01] \\
    [--weapon-hand-side auto|+x|-x] \\
    [--gltf-transform gltf-transform] \\
    [--no-optimize]

  python3 scripts/retarget_mixamo.py --print-sample-config
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SAMPLE_CONFIG = {
    "fbx_dir": "./mixamo_fbx",
    "weapon_hand_side": "auto",
    "profile": "upright",
    "robed": False,
    "bone_map": {
        "pelvis": "mixamorig:Hips",
        "spine": "mixamorig:Spine1",
        "chest": "mixamorig:Spine2",
        "neck": "mixamorig:Neck",
        "head": "mixamorig:Head",
        "upperarm_r": "mixamorig:RightArm",
        "forearm_r": "mixamorig:RightForeArm",
        "hand_r": "mixamorig:RightHand",
        "upperarm_l": "mixamorig:LeftArm",
        "forearm_l": "mixamorig:LeftForeArm",
        "hand_l": "mixamorig:LeftHand",
        "thigh_r": "mixamorig:RightUpLeg",
        "shin_r": "mixamorig:RightLeg",
        "foot_r": "mixamorig:RightFoot",
        "thigh_l": "mixamorig:LeftUpLeg",
        "shin_l": "mixamorig:LeftLeg",
        "foot_l": "mixamorig:LeftFoot",
    },
    "clips": {
        "Idle": {
            "fbx": "Great Sword Idle.fbx",
            "duration": "auto",
            "is_loop": True,
            "rezero_yaw": True,
            "mirror_x": "auto",
        },
        "Walk": {
            "fbx": "Walking.fbx",
            "duration": "auto",
            "is_loop": True,
            "use_walk_tuning": True,
            "mirror_x": "auto",
        },
        "Attack": {
            "fbx": "Great Sword Slash.fbx",
            "duration": 0.95,
            "damp_yaw": True,
            "mirror_x": "auto",
        },
        "Hit": {
            "fbx": "Standing React Small From Headshot.fbx",
            "duration": 0.45,
            "rezero_yaw": True,
            "mirror_x": True,
        },
        "Die": {
            "fbx": "Standing React Death Right.fbx",
            "duration": 1.35,
            "is_death": True,
            "rezero_yaw": True,
            "mirror_x": True,
        },
    },
}

DEFAULT_BONE_MAP_MIRROR = [
    ("pelvis", "mixamorig:Hips"),
    ("spine", "mixamorig:Spine1"),
    ("chest", "mixamorig:Spine2"),
    ("neck", "mixamorig:Neck"),
    ("head", "mixamorig:Head"),
    ("upperarm_r", "mixamorig:RightArm"),
    ("forearm_r", "mixamorig:RightForeArm"),
    ("hand_r", "mixamorig:RightHand"),
    ("upperarm_l", "mixamorig:LeftArm"),
    ("forearm_l", "mixamorig:LeftForeArm"),
    ("hand_l", "mixamorig:LeftHand"),
    ("thigh_r", "mixamorig:RightUpLeg"),
    ("shin_r", "mixamorig:RightLeg"),
    ("foot_r", "mixamorig:RightFoot"),
    ("thigh_l", "mixamorig:LeftUpLeg"),
    ("shin_l", "mixamorig:LeftLeg"),
    ("foot_l", "mixamorig:LeftFoot"),
]

ARM_BONES_R = {"upperarm_r", "forearm_r", "hand_r"}
ARM_BONES_L = {"upperarm_l", "forearm_l", "hand_l"}
LEG_BONES = {"thigh_r", "shin_r", "foot_r", "thigh_l", "shin_l", "foot_l"}
TORSO_BONES = {"pelvis", "spine", "chest", "neck", "head"}


def parse_args(argv):
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    parser = argparse.ArgumentParser(description="Universal Blender 4.2 Mixamo FBX -> GLB Retargeter")
    parser.add_argument("--print-sample-config", action="store_true", help="Print sample JSON config and exit")
    parser.add_argument("--input-glb", type=str, help="Path to input rigged GLB")
    parser.add_argument("--output-glb", type=str, help="Path to output animated GLB")
    parser.add_argument("--config", type=str, help="Path to JSON retargeting config")
    parser.add_argument("--jiggle-bones", type=str, default="", help="Comma-separated secondary bones for Verlet jiggle")
    parser.add_argument("--weapon-hand-side", type=str, choices=["auto", "+x", "-x"], default=None)
    parser.add_argument("--gltf-transform", type=str, default=None, help="Path to gltf-transform CLI")
    parser.add_argument("--no-optimize", action="store_true", help="Skip gltf-transform Meshopt/WebP optimization")
    return parser.parse_args(argv)


def main():
    args = parse_args(sys.argv[1:])
    if args.print_sample_config:
        print(json.dumps(SAMPLE_CONFIG, indent=2))
        return

    if not args.input_glb or not args.output_glb or not args.config:
        raise SystemExit("Error: --input-glb, --output-glb, and --config are required (or use --print-sample-config).")

    import bpy
    from mathutils import Quaternion, Vector

    cfg_path = Path(args.config).resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    fbx_dir = Path(cfg.get("fbx_dir", cfg_path.parent))
    if not fbx_dir.is_absolute():
        fbx_dir = (cfg_path.parent / fbx_dir).resolve()

    gltf_transform = args.gltf_transform or shutil.which("gltf-transform") or "/home/spark/.local/bin/gltf-transform"
    has_gltf_transform = Path(gltf_transform).exists() or shutil.which(gltf_transform) is not None

    def mirror_quat_x(q: Quaternion) -> Quaternion:
        return Quaternion((q.w, q.x, -q.y, -q.z)).normalized()

    def damp_quat_z_yaw(q: Quaternion, factor: float = 0.5, max_deg: float = 36.0) -> Quaternion:
        e = q.to_euler("XYZ")
        lim = math.radians(max_deg)
        e.z = max(-lim, min(lim, e.z * factor))
        return e.to_quaternion().normalized()

    def scale_quat_angle(q: Quaternion, scale: float) -> Quaternion:
        return Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(q, scale).normalized()

    def swap_lr_mixamo(src_name: str) -> str:
        if "Right" in src_name:
            return src_name.replace("Right", "Left")
        if "Left" in src_name:
            return src_name.replace("Left", "Right")
        return src_name

    def build_bone_maps(custom_map: dict | None):
        if custom_map:
            mirror_pairs = list(custom_map.items())
        else:
            mirror_pairs = list(DEFAULT_BONE_MAP_MIRROR)
        direct_pairs = [(dst, swap_lr_mixamo(src)) for dst, src in mirror_pairs]
        return mirror_pairs, direct_pairs

    mirror_map, direct_map = build_bone_maps(cfg.get("bone_map"))

    def measure_rest_bounds(arm):
        mins = Vector((1e9, 1e9, 1e9))
        maxs = Vector((-1e9, -1e9, -1e9))
        found = False
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            mw = obj.matrix_world
            for v in obj.data.vertices:
                p = mw @ v.co
                mins.x = min(mins.x, p.x)
                mins.y = min(mins.y, p.y)
                mins.z = min(mins.z, p.z)
                maxs.x = max(maxs.x, p.x)
                maxs.y = max(maxs.y, p.y)
                maxs.z = max(maxs.z, p.z)
                found = True
        if not found:
            return 1.8, 0.9
        return max(0.5, maxs.z - mins.z), max(0.3, maxs.x - mins.x)

    def detect_weapon_hand_side(arm, override_side):
        if override_side in ("+x", "-x"):
            return override_side
        if "hand_r" in arm.data.bones:
            pos = arm.matrix_world @ arm.data.bones["hand_r"].head_local
            return "+x" if pos.x >= 0.0 else "-x"
        return "+x"

    def load_mixamo_fbx(fbx_path: Path, mirror_mode, weapon_side: str, is_loop_hint: bool):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        if arm is None or not arm.animation_data or not arm.animation_data.action:
            raise RuntimeError(f"No animated armature found in {fbx_path}")

        act = arm.animation_data.action
        f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
        arm_world = arm.matrix_world.copy()
        arm_rot = arm_world.to_3x3().normalized()

        # Auto-detect dominant swinging arm in Mixamo when mirror_x == "auto"
        if mirror_mode == "auto":
            r_name = "mixamorig:RightHand"
            l_name = "mixamorig:LeftHand"
            r_travel, l_travel = 0.0, 0.0
            prev_r, prev_l = None, None
            for fr in range(f0, f1 + 1):
                bpy.context.scene.frame_set(fr)
                bpy.context.view_layer.update()
                if r_name in arm.pose.bones:
                    pr = arm_world @ arm.pose.bones[r_name].head
                    if prev_r is not None:
                        r_travel += (pr - prev_r).length
                    prev_r = pr
                if l_name in arm.pose.bones:
                    pl = arm_world @ arm.pose.bones[l_name].head
                    if prev_l is not None:
                        l_travel += (pl - prev_l).length
                    prev_l = pl
            # In Mixamo FBX, RightHand rests at -X and LeftHand rests at +X
            dominant_side = "-x" if r_travel >= l_travel else "+x"
            mirror_x = (dominant_side != weapon_side)
        else:
            mirror_x = bool(mirror_mode)

        bmap = mirror_map if mirror_x else direct_map
        active_bmap = [(dst, src) for dst, src in bmap if src in arm.data.bones]

        rest_rot_inv = {}
        for _, src_bn in active_bmap:
            b = arm.data.bones[src_bn]
            r_rest = (arm_rot @ b.matrix_local.to_3x3()).to_quaternion().normalized()
            rest_rot_inv[src_bn] = r_rest.inverted()

        hips_src = dict(active_bmap).get("pelvis", "mixamorig:Hips")
        hips_rest_pos = arm_world @ arm.data.bones[hips_src].head_local
        frames_rot = {dst_bn: [] for dst_bn, _ in active_bmap}
        frames_hips_disp = []

        for fr in range(f0, f1 + 1):
            bpy.context.scene.frame_set(fr)
            bpy.context.view_layer.update()
            for dst_bn, src_bn in active_bmap:
                pb = arm.pose.bones[src_bn]
                r_pose = (arm_rot @ pb.matrix.to_3x3()).to_quaternion().normalized()
                dq = (r_pose @ rest_rot_inv[src_bn]).normalized()
                dq_out = mirror_quat_x(dq) if mirror_x else dq
                if frames_rot[dst_bn] and dq_out.dot(frames_rot[dst_bn][-1]) < 0.0:
                    dq_out = -dq_out
                frames_rot[dst_bn].append(dq_out)

            hp = arm_world @ arm.pose.bones[hips_src].head
            disp = hp - hips_rest_pos
            frames_hips_disp.append(Vector((-disp.x, disp.y, disp.z)) if mirror_x else Vector((disp.x, disp.y, disp.z)))

        if is_loop_hint:
            n = len(frames_hips_disp)
            mx = sum(v.x for v in frames_hips_disp) / n
            my = sum(v.y for v in frames_hips_disp) / n
            mz = sum(v.z for v in frames_hips_disp) / n
            frames_hips_disp = [Vector((v.x - mx, v.y - my, v.z - mz)) for v in frames_hips_disp]
        else:
            v0 = frames_hips_disp[0].copy()
            frames_hips_disp = [Vector((v.x - v0.x, v.y - v0.y, v.z - v0.z)) for v in frames_hips_disp]

        return {
            "n_frames": len(frames_hips_disp),
            "rots": frames_rot,
            "hips_disp": frames_hips_disp,
            "mirror_x": mirror_x,
        }

    def sample_clip(clip_data: dict, u: float):
        n = clip_data["n_frames"]
        pos = max(0.0, min(1.0, u)) * (n - 1)
        i0 = int(math.floor(pos))
        i1 = min(n - 1, i0 + 1)
        t = pos - i0
        rots = {bn: qlist[i0].slerp(qlist[i1], t).normalized() for bn, qlist in clip_data["rots"].items()}
        disp = clip_data["hips_disp"][i0].lerp(clip_data["hips_disp"][i1], t)
        return rots, disp

    def compute_walk_tuning(height: float, width: float, profile: str, robed: bool):
        base_dur = round(0.95 * math.sqrt(max(0.8, height) / 1.48), 2)
        if profile == "hunched":
            return {"dur": base_dur, "leg_scale": 0.92, "arm_scale": 0.90, "torso_scale": 0.92, "bob_scale": 0.90}
        if profile == "graceful":
            dur = round(max(1.10, min(1.24, 1.19 * math.sqrt(height / 2.35))), 2)
            return {"dur": dur, "leg_scale": 0.76, "arm_scale": 0.78, "torso_scale": 0.80, "bob_scale": 0.72}
        sz = max(0.0, min(1.0, (height - 1.64) / 1.31))
        wide = max(0.0, min(1.0, (width - 1.25) / 0.65))
        dur = round(max(0.92, min(1.36, base_dur * (1.0 + 0.04 * sz))), 2)
        return {
            "dur": dur,
            "leg_scale": round((0.86 - 0.14 * sz - 0.05 * wide) * (0.90 if robed else 1.00), 3),
            "arm_scale": round(0.88 - 0.14 * sz - 0.06 * wide, 3),
            "torso_scale": round(0.88 - 0.14 * sz, 3),
            "bob_scale": round((0.88 - 0.16 * sz) * (0.82 if robed else 1.00), 3),
        }

    def retarget_clip(arm, action_name: str, clip_data: dict, target_dur: float, height: float, robed: bool, opts: dict):
        is_loop = bool(opts.get("is_loop", False))
        is_death = bool(opts.get("is_death", False))
        rezero_yaw = bool(opts.get("rezero_yaw", False))
        damp_yaw = bool(opts.get("damp_yaw", False))
        u_start = float(opts.get("u_start", 0.0))
        u_end = float(opts.get("u_end", 1.0))
        leg_scale = opts.get("leg_scale")
        arm_scale = opts.get("arm_scale")
        torso_scale = opts.get("torso_scale")
        bob_scale = float(opts.get("bob_scale", 1.0))
        arm_scale_robed = float(opts.get("arm_scale_robed", 0.90))

        old = bpy.data.actions.get(action_name)
        if old is not None:
            bpy.data.actions.remove(old)
        act = bpy.data.actions.new(name=action_name)
        act.use_fake_user = True
        arm.animation_data.action = act

        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)

        arm_world = arm.matrix_world.copy()
        arm_rot = arm_world.to_3x3().normalized()
        ordered_bones = [bn for bn, _ in mirror_map if bn in arm.pose.bones and bn in clip_data["rots"]]

        rest_world_q = {}
        t_to_a_inv = {}
        for bn in ordered_bones:
            b = arm.data.bones[bn]
            rw = (arm_rot @ b.matrix_local.to_3x3()).to_quaternion().normalized()
            rest_world_q[bn] = rw
            if bn in ARM_BONES_R or bn in ARM_BONES_L:
                v_rest = (arm_world @ b.tail_local) - (arm_world @ b.head_local)
                if v_rest.length > 1e-5:
                    v_rest.normalize()
                    # Detect which X-side this arm actually points toward in REST pose
                    sign = 1.0 if v_rest.x >= 0.0 else -1.0
                    v_tpose = Vector((sign, 0.0, 0.0))
                    t_to_a_inv[bn] = v_tpose.rotation_difference(v_rest).normalized().inverted()
                else:
                    t_to_a_inv[bn] = Quaternion((1.0, 0.0, 0.0, 0.0))

        n_out = max(12, int(round(target_dur * 30.0)))
        h_scale = min(height / 1.80, 1.15)
        if is_death:
            max_z, max_xy = 1.25 * h_scale, 1.40 * h_scale
        elif is_loop:
            max_z, max_xy = 0.075, 0.042
        else:
            max_z, max_xy = 0.17, 0.24

        rots_0, disp_0 = sample_clip(clip_data, u_start)
        yaw_fix_q = Quaternion((1.0, 0.0, 0.0, 0.0))
        if rezero_yaw and "pelvis" in rots_0:
            yaw0 = rots_0["pelvis"].to_euler("XYZ").z
            yaw_fix_q = Quaternion((0.0, 0.0, 1.0), -yaw0)
            rots_0 = {bn: (yaw_fix_q @ q).normalized() for bn, q in rots_0.items()}
            disp_0 = yaw_fix_q @ disp_0

        pelvis_b = arm.data.bones.get("pelvis")
        pelvis_rest_rot_inv = (arm_rot @ pelvis_b.matrix_local.to_3x3()).inverted() if pelvis_b else None

        for fr in range(0, n_out + 1):
            frac = fr / float(n_out)
            u = u_start + frac * (u_end - u_start)
            rots, disp = sample_clip(clip_data, u)

            if rezero_yaw:
                rots = {bn: (yaw_fix_q @ q).normalized() for bn, q in rots.items()}
                disp = yaw_fix_q @ disp

            if is_loop and frac > 0.88:
                w = (frac - 0.88) / 0.12
                w = w * w * (3.0 - 2.0 * w)
                for bn in rots:
                    rots[bn] = rots[bn].slerp(rots_0[bn], w).normalized()
                disp = disp.lerp(disp_0, w)

            if (not is_loop) and (not is_death) and frac > 0.85:
                w = (frac - 0.85) / 0.15
                w = w * w * (3.0 - 2.0 * w)
                disp = Vector((disp.x * (1.0 - w), disp.y * (1.0 - w), disp.z * (1.0 - w)))

            if pelvis_rest_rot_inv is not None and "pelvis" in arm.pose.bones:
                dx = max(-max_xy, min(max_xy, disp.x * h_scale * bob_scale))
                dy = max(-max_xy, min(max_xy, disp.y * h_scale * bob_scale))
                dz = max(-max_z, min(max_z, disp.z * h_scale * bob_scale))
                pb_pelvis = arm.pose.bones["pelvis"]
                pb_pelvis.location = pelvis_rest_rot_inv @ Vector((dx, dy, dz))
                pb_pelvis.keyframe_insert(data_path="location", frame=fr)

            solved_world_q = {}
            for bn in ordered_bones:
                dq = rots[bn]
                if damp_yaw and bn in ("pelvis", "spine", "chest"):
                    params = {"pelvis": (0.35, 28.0), "spine": (0.45, 36.0), "chest": (0.55, 46.0)}[bn]
                    dq = damp_quat_z_yaw(dq, factor=params[0], max_deg=params[1])

                if torso_scale is not None and bn in TORSO_BONES:
                    dq = scale_quat_angle(dq, torso_scale)
                if leg_scale is not None and bn in LEG_BONES:
                    dq = scale_quat_angle(dq, leg_scale)
                elif robed and not is_death and bn in LEG_BONES:
                    dq = scale_quat_angle(dq, 0.78)

                if arm_scale is not None and bn in t_to_a_inv:
                    boss_dq = scale_quat_angle((dq @ t_to_a_inv[bn]).normalized(), arm_scale)
                    target_wq = (boss_dq @ rest_world_q[bn]).normalized()
                elif bn in t_to_a_inv:
                    if robed and not is_death and bn in ("upperarm_r", "upperarm_l") and not is_loop:
                        boss_dq = scale_quat_angle((dq @ t_to_a_inv[bn]).normalized(), arm_scale_robed)
                        target_wq = (boss_dq @ rest_world_q[bn]).normalized()
                    else:
                        target_wq = (dq @ t_to_a_inv[bn] @ rest_world_q[bn]).normalized()
                else:
                    target_wq = (dq @ rest_world_q[bn]).normalized()

                solved_world_q[bn] = target_wq
                b = arm.data.bones[bn]
                if b.parent and b.parent.name in solved_world_q:
                    parent_wq = solved_world_q[b.parent.name]
                    parent_rw = rest_world_q[b.parent.name]
                elif b.parent:
                    parent_rw = (arm_rot @ b.parent.matrix_local.to_3x3()).to_quaternion().normalized()
                    parent_wq = parent_rw
                else:
                    parent_rw = Quaternion((1.0, 0.0, 0.0, 0.0))
                    parent_wq = parent_rw

                base_wq = (parent_wq @ parent_rw.inverted() @ rest_world_q[bn]).normalized()
                local_q = (base_wq.inverted() @ target_wq).normalized()
                pb = arm.pose.bones[bn]
                pb.rotation_quaternion = local_q
                pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)

        return n_out

    def bake_jiggle(arm, jiggle_bones: list[str], clip_names: list[str]):
        if not jiggle_bones:
            return
        if "jiggle_physics" not in bpy.context.preferences.addons:
            bpy.ops.preferences.addon_enable(module="jiggle_physics")
        if hasattr(bpy.context.scene, "jiggle"):
            bpy.context.scene.jiggle.enable = True
            bpy.context.scene.jiggle.substeps = 2

        jiggle_pbs = []
        for bn in jiggle_bones:
            if bn not in arm.pose.bones:
                continue
            pb = arm.pose.bones[bn]
            if not hasattr(pb, "jiggle"):
                continue
            pb.jiggle.enable = True
            if bn.startswith("tail"):
                pb.jiggle.stiffness, pb.jiggle.dampening, pb.jiggle.gravity, pb.jiggle.air_drag = 0.22, 0.14, 0.18, 0.08
            elif bn.endswith("_01"):
                pb.jiggle.stiffness, pb.jiggle.dampening, pb.jiggle.gravity, pb.jiggle.air_drag = 0.34, 0.16, 0.30, 0.10
            elif bn.endswith("_02"):
                pb.jiggle.stiffness, pb.jiggle.dampening, pb.jiggle.gravity, pb.jiggle.air_drag = 0.22, 0.13, 0.36, 0.12
            else:
                pb.jiggle.stiffness, pb.jiggle.dampening, pb.jiggle.gravity, pb.jiggle.air_drag = 0.16, 0.11, 0.40, 0.14
            jiggle_pbs.append(pb)

        if not jiggle_pbs:
            return

        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = arm
        arm.select_set(True)

        for cname in clip_names:
            act = bpy.data.actions.get(cname)
            if act is None:
                continue
            arm.animation_data.action = act
            f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
            for fc in list(act.fcurves):
                if any(f'pose.bones["{pb.name}"]' in fc.data_path for pb in jiggle_pbs):
                    act.fcurves.remove(fc)

            bpy.context.scene.frame_set(f0)
            bpy.context.view_layer.update()
            if hasattr(bpy.ops.jiggle, "reset"):
                try:
                    bpy.ops.jiggle.reset()
                except Exception:
                    pass
            for _ in range(8):
                bpy.context.scene.frame_set(f0)
                bpy.context.view_layer.update()

            recorded = {pb.name: [] for pb in jiggle_pbs}
            for fr in range(f0, f1 + 1):
                bpy.context.scene.frame_set(fr)
                bpy.context.view_layer.update()
                for pb in jiggle_pbs:
                    recorded[pb.name].append((fr, pb.rotation_quaternion.copy()))

            for pb in jiggle_pbs:
                pb.jiggle.enable = False
            for pb in jiggle_pbs:
                for fr, q in recorded[pb.name]:
                    pb.rotation_quaternion = q
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=fr)
            for pb in jiggle_pbs:
                pb.jiggle.enable = True

        for pb in jiggle_pbs:
            pb.jiggle.enable = False
        if hasattr(bpy.context.scene, "jiggle"):
            bpy.context.scene.jiggle.enable = False

    # Step 1: Decompress input GLB if gltf-transform is available (avoids Meshopt quantization issues)
    input_glb = Path(args.input_glb).resolve()
    output_glb = Path(args.output_glb).resolve()
    tmp_dir = Path(tempfile.mkdtemp(prefix="retarget_mixamo_"))
    try:
        dec_glb = tmp_dir / "input_dec.glb"
        if has_gltf_transform:
            subprocess.run([gltf_transform, "copy", str(input_glb), str(dec_glb)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            shutil.copy2(input_glb, dec_glb)

        # Peek target rig bounds and weapon-hand side before loading Mixamo FBX clips
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        bpy.ops.import_scene.gltf(filepath=str(dec_glb))
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
        if arm is None:
            raise RuntimeError(f"No armature found in {input_glb}")
        height, width = measure_rest_bounds(arm)
        weapon_side = detect_weapon_hand_side(arm, args.weapon_hand_side or cfg.get("weapon_hand_side", "auto"))
        print(f"[TARGET] H={height:.2f}m W={width:.2f}m weapon_hand_side={weapon_side}")

        # Step 2: Load all referenced Mixamo FBX clips
        loaded_clips = {}
        for clip_name, cspec in cfg["clips"].items():
            fbx_path = Path(cspec["fbx"])
            if not fbx_path.is_absolute():
                fbx_path = (fbx_dir / fbx_path).resolve()
            if not fbx_path.exists():
                raise FileNotFoundError(f"Missing Mixamo FBX for {clip_name}: {fbx_path}")
            loaded_clips[clip_name] = load_mixamo_fbx(
                fbx_path, cspec.get("mirror_x", "auto"), weapon_side, bool(cspec.get("is_loop", False))
            )
            print(f"  [MIXAMO] {clip_name:10s} <- {fbx_path.name} (mirror_x={loaded_clips[clip_name]['mirror_x']}, frames={loaded_clips[clip_name]['n_frames']})")

        # Step 3: Reload target character cleanly and retarget every clip
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        bpy.ops.import_scene.gltf(filepath=str(dec_glb))
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        if arm.animation_data:
            for tr in list(arm.animation_data.nla_tracks):
                arm.animation_data.nla_tracks.remove(tr)
        else:
            arm.animation_data_create()
        for act in list(bpy.data.actions):
            bpy.data.actions.remove(act)

        robed = bool(cfg.get("robed", False))
        profile = cfg.get("profile", "upright")
        size_t = math.sqrt(max(0.8, height) / 2.0)

        for clip_name, cspec in cfg["clips"].items():
            opts = dict(cspec)
            dur = opts.get("duration", "auto")
            if opts.get("use_walk_tuning"):
                wt = compute_walk_tuning(height, width, profile, robed)
                if dur == "auto":
                    dur = wt["dur"]
                opts.setdefault("leg_scale", wt["leg_scale"])
                opts.setdefault("arm_scale", wt["arm_scale"])
                opts.setdefault("torso_scale", wt["torso_scale"])
                opts.setdefault("bob_scale", wt["bob_scale"])
            elif dur == "auto":
                dur = round(max(0.6, (loaded_clips[clip_name]["n_frames"] / 30.0) * size_t), 2)
            n_out = retarget_clip(arm, clip_name, loaded_clips[clip_name], float(dur), height, robed, opts)
            print(f"  [BAKED]  {clip_name:10s} dur={float(dur):.2f}s ({n_out}f)")

        # Step 4: Optional Verlet jiggle physics bake
        jiggle_bones = [b.strip() for b in args.jiggle_bones.split(",") if b.strip()]
        if not jiggle_bones:
            jiggle_bones = cfg.get("jiggle_bones", [])
        if jiggle_bones:
            bake_jiggle(arm, jiggle_bones, list(cfg["clips"].keys()))
            print(f"  [JIGGLE] Baked {len(jiggle_bones)} secondary bones")

        # Step 5: Export GLB and optionally optimize with Meshopt + WebP
        output_glb.parent.mkdir(parents=True, exist_ok=True)
        raw_glb = tmp_dir / "output_raw.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(raw_glb),
            export_format="GLB",
            export_animations=True,
            export_nla_strips=False,
            export_animation_mode="ACTIONS",
            export_bake_animation=True,
            export_optimize_animation_size=True,
            export_materials="EXPORT",
            export_yup=True,
        )
        if not args.no_optimize and has_gltf_transform:
            subprocess.run(
                [
                    gltf_transform, "optimize", str(raw_glb), str(output_glb),
                    "--compress", "meshopt", "--texture-compress", "webp", "--simplify", "false",
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            shutil.copy2(raw_glb, output_glb)
        print(f"[DONE] Saved {output_glb} ({output_glb.stat().st_size / 1024:.1f} KB)")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
