#!/usr/bin/env python3
"""Cross-platform Local PC Runner (Windows / macOS / Linux, NVIDIA GPU or CPU)
for the 3D Character & Mocap Pipeline.

Runs the full local workflow in one command:
  1. Optional 3D mesh generation:
     - --hunyuan-mode local : Runs local Hunyuan3D-2 / 2.1 on your NVIDIA CUDA GPU (unlimited, offline, 0 API keys)
     - --hunyuan-mode hf    : Calls Hugging Face Spaces (uses HF_TOKEN env var)
     - --hunyuan-mode skip  : Uses an existing or CC0 --input-glb directly
  2. Mixamo FBX retargeting + optional Verlet jiggle physics + Meshopt/WebP via Blender 4.2
  3. Zero-dependency <50ms GLB contract validation via Node.js

Usage (Windows / macOS / Linux):
  python scripts/run_local_pipeline.py \
    --input-glb ./knight_rigged.glb \
    --config ./clips_config.json \
    --output-glb ./out/knight_final.glb \
    --jiggle-bones cape_01,cape_02,cape_03 \
    --required-clips Idle,Walk,Attack,Slam,Hit,Die \
    --required-bones pelvis,hand_r,hand_l

  # With Local NVIDIA GPU Hunyuan3D-2.1 (offline, zero quota limits):
  python scripts/run_local_pipeline.py \
    --hunyuan-mode local \
    --front-image ./views/front.png \
    --config ./clips_config.json \
    --output-glb ./out/knight_final.glb
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
RETARGET_SCRIPT = SCRIPT_DIR / "retarget_mixamo.py"
VALIDATOR_SCRIPT = SCRIPT_DIR / "validate_glb_contract.js"


def find_blender(explicit_path: str | None) -> str:
    if explicit_path:
        return explicit_path
    found = shutil.which("blender")
    if found:
        return found
    sys_name = platform.system()
    candidates = []
    if sys_name == "Windows":
        for ver in ("4.3", "4.2", "4.1"):
            candidates.append(rf"C:\Program Files\Blender Foundation\Blender {ver}\blender.exe")
    elif sys_name == "Darwin":
        candidates.append("/Applications/Blender.app/Contents/MacOS/Blender")
    else:
        candidates.extend([
            str(Path.home() / ".local/blender-4.2/blender"),
            "/usr/local/bin/blender",
            "/usr/bin/blender",
        ])
    for c in candidates:
        if Path(c).exists():
            return c
    raise SystemExit(
        "Error: Blender 4.2+ not found in PATH. Install Blender 4.2 LTS or pass --blender /path/to/blender."
    )


def find_node() -> str:
    found = shutil.which("node")
    if not found:
        raise SystemExit("Error: Node.js 18+ not found in PATH. Install Node.js to run GLB contract validation.")
    return found


def run_local_hunyuan_gpu(front_image: Path, out_mesh: Path, low_vram: bool = False):
    """Run local Hunyuan3D-2 / 2.1 on an NVIDIA CUDA GPU (requires `pip install hy3dgen` + PyTorch CUDA)."""
    try:
        import torch
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        from hy3dgen.texgen import Hunyuan3DPaintPipeline
    except ImportError as exc:
        raise SystemExit(
            "Local GPU mode requires PyTorch (CUDA) and Tencent Hunyuan3D-2 installed locally:\n"
            "  git clone https://github.com/Tencent/Hunyuan3D-2.git\n"
            "  cd Hunyuan3D-2 && pip install -r requirements.txt && pip install -e .\n"
            f"Original import error: {exc}"
        )

    if not torch.cuda.is_available():
        raise SystemExit("Error: --hunyuan-mode local requires a CUDA-capable NVIDIA GPU (torch.cuda.is_available() is False).")

    device = "cuda"
    print(f"[LOCAL GPU] Running Hunyuan3D-2 on {torch.cuda.get_device_name(0)} (low_vram={low_vram})...", flush=True)
    shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2", device=device)
    mesh = shape_pipe(image=str(front_image), num_inference_steps=30, octree_resolution=256)[0]
    if low_vram:
        del shape_pipe
        torch.cuda.empty_cache()

    paint_pipe = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")
    textured_mesh = paint_pipe(mesh, image=str(front_image))
    out_mesh.parent.mkdir(parents=True, exist_ok=True)
    textured_mesh.export(str(out_mesh))
    print(f"[LOCAL GPU] Exported sculpted PBR mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)


def run_hf_hunyuan(front_image: Path, out_mesh: Path, hf_token: str | None):
    """Call tencent/Hunyuan3D-2.1 Space via gradio_client using HF_TOKEN."""
    try:
        from gradio_client import Client, handle_file
    except ImportError:
        raise SystemExit("Error: gradio_client not installed. Run: pip install gradio_client")

    tok = hf_token or os.environ.get("HF_TOKEN")
    if not tok:
        raise SystemExit("Error: --hunyuan-mode hf requires --hf-token or HF_TOKEN environment variable.")

    print("[HF SPACE] Calling tencent/Hunyuan3D-2.1 /generation_all...", flush=True)
    client = Client("tencent/Hunyuan3D-2.1", token=tok, verbose=False)
    res = client.predict(
        image=handle_file(str(front_image)),
        mv_image_front=None,
        mv_image_back=None,
        mv_image_left=None,
        mv_image_right=None,
        steps=30,
        guidance_scale=5.0,
        seed=42,
        octree_resolution=256,
        check_box_rembg=True,
        num_chunks=8000,
        randomize_seed=False,
        api_name="/generation_all",
    )
    item = res[1]
    src = item["value"] if isinstance(item, dict) and "value" in item else item
    out_mesh.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out_mesh)
    print(f"[HF SPACE] Downloaded PBR mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)


def parse_args():
    parser = argparse.ArgumentParser(description="Local PC Runner (Windows/macOS/Linux, GPU/CPU) for 3D Character Mocap Pipeline")
    parser.add_argument("--hunyuan-mode", choices=["skip", "local", "hf"], default="skip",
                        help="skip: use --input-glb; local: run Hunyuan3D on local NVIDIA GPU; hf: call HF Space")
    parser.add_argument("--front-image", type=str, help="Front A-pose image for --hunyuan-mode local|hf")
    parser.add_argument("--low-vram", action="store_true", help="Unload shape model before texture stage on 8-12GB GPUs")
    parser.add_argument("--hf-token", type=str, default=None, help="Optional HF Read token (or set HF_TOKEN env var)")
    parser.add_argument("--input-glb", type=str, help="Path to rigged GLB (required when --hunyuan-mode skip)")
    parser.add_argument("--config", type=str, required=True, help="Path to clips_config.json")
    parser.add_argument("--output-glb", type=str, required=True, help="Path to final animated GLB")
    parser.add_argument("--jiggle-bones", type=str, default="", help="Comma-separated cape/skirt/tail bones")
    parser.add_argument("--jiggle-addon-dir", type=str, default=None,
                        help="Parent BLENDER_USER_SCRIPTS directory containing addons/jiggle_physics")
    parser.add_argument("--blender", type=str, default=None, help="Explicit path to Blender 4.2+ executable")
    parser.add_argument("--gltf-transform", type=str, default=None, help="Explicit path to gltf-transform CLI")
    parser.add_argument("--no-optimize", action="store_true", help="Skip Meshopt/WebP compression")
    parser.add_argument("--required-clips", type=str, default="", help="Comma-separated clips for GLB contract check")
    parser.add_argument("--required-bones", type=str, default="pelvis,hand_r,hand_l", help="Comma-separated required bones")
    parser.add_argument("--min-rot-bones", type=int, default=6, help="Minimum active rotation channels per clip")
    return parser.parse_args()


def main():
    args = parse_args()
    blender_bin = find_blender(args.blender)
    node_bin = find_node()
    out_glb = Path(args.output_glb).resolve()
    cfg_path = Path(args.config).resolve()

    if args.hunyuan_mode in ("local", "hf"):
        if not args.front_image:
            raise SystemExit("Error: --front-image is required when --hunyuan-mode is local or hf.")
        gen_mesh = out_glb.with_suffix(".hunyuan_raw.glb")
        if args.hunyuan_mode == "local":
            run_local_hunyuan_gpu(Path(args.front_image).resolve(), gen_mesh, low_vram=args.low_vram)
        else:
            run_hf_hunyuan(Path(args.front_image).resolve(), gen_mesh, args.hf_token)
        print(
            f"[NEXT STEP] Generated raw unrigged PBR mesh at {gen_mesh}.\n"
            "Rig it in Blender (or Mixamo Auto-Rigger) and re-run with --hunyuan-mode skip --input-glb <rigged.glb>."
        )
        return

    if not args.input_glb:
        raise SystemExit("Error: --input-glb is required when --hunyuan-mode skip.")

    env = os.environ.copy()
    if args.jiggle_addon_dir:
        env["BLENDER_USER_SCRIPTS"] = str(Path(args.jiggle_addon_dir).resolve())
    elif Path("/tmp/blender_scripts/addons/jiggle_physics").exists() and "BLENDER_USER_SCRIPTS" not in env:
        env["BLENDER_USER_SCRIPTS"] = "/tmp/blender_scripts"

    cmd = [
        blender_bin, "--background", "--python", str(RETARGET_SCRIPT), "--",
        "--input-glb", str(Path(args.input_glb).resolve()),
        "--output-glb", str(out_glb),
        "--config", str(cfg_path),
    ]
    if args.jiggle_bones:
        cmd.extend(["--jiggle-bones", args.jiggle_bones])
    if args.gltf_transform:
        cmd.extend(["--gltf-transform", args.gltf_transform])
    if args.no_optimize:
        cmd.append("--no-optimize")

    print(f"[RUN] {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, env=env, check=True)

    val_cmd = [
        node_bin, str(VALIDATOR_SCRIPT), str(out_glb),
        "--bones", args.required_bones,
        "--min-rot-bones", str(args.min_rot_bones),
    ]
    if args.required_clips:
        val_cmd.extend(["--clips", args.required_clips, "--strict-clips"])
    print(f"[QA] {' '.join(val_cmd)}", flush=True)
    subprocess.run(val_cmd, check=True)


if __name__ == "__main__":
    main()
