#!/usr/bin/env python3
"""Cross-platform Local PC Runner (Windows / macOS / Linux, NVIDIA GPU or CPU)
for the 3D Character & Mocap Pipeline.

Runs the full local workflow in one command:
  1. Automatic 3D-Ready Image Pre-Processing (clean RGBA 1024x1024 cutout so rembg
     never hallucinates a grey floor plane)
  2. Optional 3D PBR mesh generation:
     - --hunyuan-mode local   : Runs local Hunyuan3D-2.1 / 2.0 on your NVIDIA CUDA GPU (unlimited, offline, 0 API keys)
     - --hunyuan-mode hf      : Calls tencent/Hunyuan3D-2.1 HF Space (uses HF_TOKEN env var, auto RGBA cutout)
     - --hunyuan-mode trellis : Calls trellis-community/TRELLIS (~30s fast fallback, supports single or --mv-images)
     - --hunyuan-mode skip    : Uses an existing or CC0 --input-glb directly for Mixamo retargeting
  3. Mixamo FBX retargeting + optional Verlet jiggle physics + Meshopt/WebP via Blender 4.2
  4. Zero-dependency <50ms GLB contract validation via Node.js

Quick Examples (Windows / macOS / Linux):
  # A) Generate 2K PBR GLB locally on your NVIDIA GPU (unlimited, offline):
  python scripts/run_local_pipeline.py \
    --hunyuan-mode local \
    --front-image ./hero_3d_ready.png \
    --output-glb ./out/hero_pbr_raw.glb \
    --low-vram

  # B) Generate 2K PBR GLB from your PC via Hugging Face ZeroGPU (no local GPU needed):
  set HF_TOKEN=hf_xxxxx   # (macOS/Linux: export HF_TOKEN=hf_xxxxx)
  python scripts/run_local_pipeline.py \
    --hunyuan-mode hf \
    --front-image ./hero_3d_ready.png \
    --output-glb ./out/hero_pbr_raw.glb

  # C) Retarget Mixamo FBX clips + bake jiggle physics + Meshopt/WebP + QA check:
  python scripts/run_local_pipeline.py \
    --input-glb ./hero_rigged.glb \
    --config ./clips_config.json \
    --output-glb ./out/hero_final.glb \
    --jiggle-bones cape_01,cape_02,cape_03 \
    --required-clips Idle,Walk,Attack,Hit,Die \
    --required-bones pelvis,hand_r,hand_l
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from collections import deque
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


def normalize_hf_token(raw_token: str | None) -> str:
    tok = (raw_token or os.environ.get("HF_TOKEN") or "").strip()
    if tok.startswith("Hf_"):
        tok = "hf_" + tok[3:]
    if not tok:
        raise SystemExit(
            "Error: HF mode requires --hf-token or HF_TOKEN environment variable.\n"
            "  Windows PowerShell: $env:HF_TOKEN='hf_...'\n"
            "  Windows CMD:        set HF_TOKEN=hf_...\n"
            "  macOS / Linux:      export HF_TOKEN=hf_..."
        )
    return tok


def prepare_3d_input_image(src_image: Path, out_rgba: Path | None = None, canvas_size: int = 1024) -> Path:
    """Clean uniform white/grey studio background into a centered 1024x1024 RGBA PNG.

    Prevents rembg from misclassifying mid-grey backgrounds as a floor plane and
    normalizes aspect ratio & padding for Hunyuan3D-2.1 / TRELLIS.
    """
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        print("[PREP] Pillow/numpy not installed; using original image as-is.", flush=True)
        return src_image

    img = Image.open(src_image).convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    H, W = arr.shape[:2]

    # If image already has substantial transparency (>20% transparent pixels), just tight-crop & center
    already_transparent = (arr[:, :, 3] < 20).mean() > 0.20
    if not already_transparent:
        corners = np.array([arr[4, 4, :3], arr[4, W - 5, :3], arr[H - 5, 4, :3], arr[H - 5, W - 5, :3]])
        bg = np.median(corners, axis=0)
        dist = np.linalg.norm(arr[:, :, :3] - bg[None, None, :], axis=2)

        # Border flood-fill removal
        bg_mask = np.zeros((H, W), dtype=bool)
        thresh = 20.0
        q = deque()
        for x in range(W):
            for y in (0, H - 1):
                if dist[y, x] < thresh and not bg_mask[y, x]:
                    bg_mask[y, x] = True
                    q.append((y, x))
        for y in range(H):
            for x in (0, W - 1):
                if dist[y, x] < thresh and not bg_mask[y, x]:
                    bg_mask[y, x] = True
                    q.append((y, x))

        while q:
            cy, cx = q.popleft()
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < H and 0 <= nx < W and not bg_mask[ny, nx]:
                    if dist[ny, nx] < thresh:
                        bg_mask[ny, nx] = True
                        q.append((ny, nx))

        # Soft 1px feathering on boundary
        alpha = np.where(bg_mask, 0.0, 255.0)
        # Keep soft transition where dist is close to bg right next to bg_mask
        pad = np.pad(bg_mask, 1, mode="edge")
        nbr = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
        edge = nbr & (~bg_mask)
        alpha = np.where(edge & (dist < 32.0), np.clip((dist - 16.0) / 16.0, 0.0, 1.0) * 255.0, alpha)
        arr[:, :, 3] = alpha

    cleaned = Image.fromarray(arr.astype(np.uint8), "RGBA")
    bbox = cleaned.getbbox()
    if bbox is None:
        return src_image
    cropped = cleaned.crop(bbox)
    cw, ch = cropped.size
    target_h = int(canvas_size * 0.90)
    scale = min(target_h / max(ch, 1), int(canvas_size * 0.90) / max(cw, 1))
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.LANCZOS)

    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    canvas.paste(resized, ((canvas_size - nw) // 2, (canvas_size - nh) // 2), resized)

    dst = out_rgba or src_image.with_name(f"{src_image.stem}_rgba_{canvas_size}.png")
    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst)
    print(f"[PREP] Saved clean 3D-ready RGBA cutout: {dst} ({canvas_size}x{canvas_size})", flush=True)
    return dst


def run_local_hunyuan_gpu(front_image: Path, out_mesh: Path, version: str = "2.1", low_vram: bool = False):
    """Run local Hunyuan3D-2.1 (native PBR) or 2.0 on an NVIDIA CUDA GPU."""
    try:
        import torch
    except ImportError as exc:
        raise SystemExit(
            "Error: PyTorch (CUDA) not installed.\n"
            "Install PyTorch with CUDA first: https://pytorch.org/get-started/locally/\n"
            f"Original error: {exc}"
        )

    if not torch.cuda.is_available():
        raise SystemExit(
            "Error: --hunyuan-mode local requires an NVIDIA CUDA GPU (torch.cuda.is_available() is False).\n"
            "Tip: If you don't have an NVIDIA GPU, use --hunyuan-mode hf with a free HF_TOKEN instead."
        )

    print(
        f"[LOCAL GPU] Detected {torch.cuda.get_device_name(0)} | Hunyuan3D-{version} (low_vram={low_vram})",
        flush=True,
    )

    if version == "2.1":
        # Hunyuan3D-2.1 official repo (https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1)
        try:
            from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
            from textureGenPipeline import Hunyuan3DPaintPipeline, Hunyuan3DPaintConfig
        except ImportError:
            # Fall back to Hunyuan3D-2 package layout if user installed Hunyuan3D-2
            print(
                "[LOCAL GPU] Hunyuan3D-2.1 modules (hy3dshape/textureGenPipeline) not found on PYTHONPATH.\n"
                "  To use Hunyuan3D-2.1 native 2K PBR locally:\n"
                "    git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git\n"
                "    cd Hunyuan3D-2.1 && pip install -r requirements.txt\n"
                "  Trying Hunyuan3D-2 (hy3dgen) fallback...",
                flush=True,
            )
            version = "2.0"

    if version == "2.1":
        from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
        from textureGenPipeline import Hunyuan3DPaintPipeline, Hunyuan3DPaintConfig

        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2.1")
        mesh = shape_pipe(image=str(front_image))[0]
        if low_vram:
            del shape_pipe
            torch.cuda.empty_cache()

        conf = Hunyuan3DPaintConfig(max_num_view=6, resolution=512)
        paint_pipe = Hunyuan3DPaintPipeline(conf)
        out_mesh.parent.mkdir(parents=True, exist_ok=True)
        tmp_obj = out_mesh.with_suffix(".shape_tmp.obj")
        mesh.export(str(tmp_obj))
        paint_pipe(mesh_path=str(tmp_obj), image_path=str(front_image), output_mesh_path=str(out_mesh))
        if tmp_obj.exists():
            tmp_obj.unlink()
        print(f"[LOCAL GPU] Exported Hunyuan3D-2.1 PBR mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)
        return

    # Hunyuan3D-2.0 (`hy3dgen`)
    try:
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        from hy3dgen.texgen import Hunyuan3DPaintPipeline
    except ImportError as exc:
        raise SystemExit(
            "Local GPU mode requires Tencent Hunyuan3D-2.1 or Hunyuan3D-2 installed locally:\n"
            "  # Recommended (2.1 Native PBR):\n"
            "  git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git\n"
            "  # Or 2.0:\n"
            "  git clone https://github.com/Tencent/Hunyuan3D-2.git && cd Hunyuan3D-2 && pip install -e .\n"
            f"Original import error: {exc}"
        )

    shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2", device="cuda")
    mesh = shape_pipe(image=str(front_image), num_inference_steps=30, octree_resolution=256)[0]
    if low_vram:
        del shape_pipe
        torch.cuda.empty_cache()

    paint_pipe = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")
    textured_mesh = paint_pipe(mesh, image=str(front_image))
    out_mesh.parent.mkdir(parents=True, exist_ok=True)
    textured_mesh.export(str(out_mesh))
    print(f"[LOCAL GPU] Exported Hunyuan3D-2.0 PBR mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)


def run_hf_hunyuan(front_image: Path, out_mesh: Path, hf_token: str | None, space: str, use_rembg: bool):
    """Call tencent/Hunyuan3D-2.1 Space via gradio_client using HF_TOKEN."""
    try:
        from gradio_client import Client, handle_file
    except ImportError:
        raise SystemExit("Error: gradio_client not installed. Run: pip install gradio_client pillow numpy")

    tok = normalize_hf_token(hf_token)
    print(f"[HF SPACE] Calling {space} /generation_all (check_box_rembg={use_rembg})...", flush=True)
    client = Client(space, token=tok, verbose=False)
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
        check_box_rembg=use_rembg,
        num_chunks=8000,
        randomize_seed=False,
        api_name="/generation_all",
    )
    item = res[1]
    src = item["value"] if isinstance(item, dict) and "value" in item else item
    out_mesh.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out_mesh)
    print(f"[HF SPACE] Downloaded PBR mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)


def run_hf_trellis(front_image: Path, mv_images: list[Path], out_mesh: Path, hf_token: str | None):
    """Call trellis-community/TRELLIS Space (~30s fast fallback, supports single or 4-view)."""
    try:
        from gradio_client import Client, handle_file
    except ImportError:
        raise SystemExit("Error: gradio_client not installed. Run: pip install gradio_client pillow numpy")

    tok = normalize_hf_token(hf_token)
    print(f"[HF TRELLIS] Calling trellis-community/TRELLIS (views={max(1, len(mv_images))})...", flush=True)
    client = Client("trellis-community/TRELLIS", token=tok, verbose=False)
    client.predict(api_name="/start_session")
    multi = [{"image": handle_file(str(p))} for p in mv_images] if mv_images else []
    res = client.predict(
        image=handle_file(str(front_image)),
        multiimages=multi,
        seed=42,
        ss_guidance_strength=7.5,
        ss_sampling_steps=12,
        slat_guidance_strength=3.0,
        slat_sampling_steps=12,
        multiimage_algo="multidiffusion" if multi else "stochastic",
        mesh_simplify=0.95,
        texture_size=1024,
        api_name="/generate_and_extract_glb",
    )
    item = res[2]
    src = item["value"] if isinstance(item, dict) and "value" in item else item
    out_mesh.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out_mesh)
    print(f"[HF TRELLIS] Downloaded mesh: {out_mesh} ({out_mesh.stat().st_size / 1024:.1f} KB)", flush=True)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Local PC Runner (Windows/macOS/Linux, GPU/CPU) for 3D Character Mocap Pipeline"
    )
    parser.add_argument(
        "--hunyuan-mode",
        choices=["skip", "local", "hf", "trellis"],
        default="skip",
        help="skip: retarget --input-glb; local: local NVIDIA GPU Hunyuan3D; hf: HF Space Hunyuan3D-2.1; trellis: fast TRELLIS HF Space",
    )
    parser.add_argument("--hunyuan-version", choices=["2.1", "2.0"], default="2.1", help="Local GPU Hunyuan3D version (default: 2.1)")
    parser.add_argument("--space", type=str, default="tencent/Hunyuan3D-2.1", help="HF Space ID for --hunyuan-mode hf")
    parser.add_argument("--front-image", type=str, help="1:1 pure-white front A-pose image for local|hf|trellis")
    parser.add_argument("--mv-images", type=str, default="", help="Optional comma-separated multi-view images for --hunyuan-mode trellis")
    parser.add_argument("--prep-only", action="store_true", help="Only run automatic RGBA 1024x1024 cutout pre-processing and exit")
    parser.add_argument("--no-auto-cutout", action="store_true", help="Skip automatic background removal pre-processing")
    parser.add_argument("--low-vram", action="store_true", help="Unload shape model before texture stage on 8-12GB GPUs")
    parser.add_argument("--hf-token", type=str, default=None, help="Optional HF Read token (or set HF_TOKEN env var)")
    parser.add_argument("--input-glb", type=str, help="Path to rigged GLB (required when --hunyuan-mode skip)")
    parser.add_argument("--config", type=str, default=None, help="Path to clips_config.json (required when --hunyuan-mode skip)")
    parser.add_argument("--output-glb", type=str, default="./out/character_final.glb", help="Path to output GLB")
    parser.add_argument("--jiggle-bones", type=str, default="", help="Comma-separated cape/skirt/tail bones")
    parser.add_argument(
        "--jiggle-addon-dir",
        type=str,
        default=None,
        help="Parent BLENDER_USER_SCRIPTS directory containing addons/jiggle_physics",
    )
    parser.add_argument("--blender", type=str, default=None, help="Explicit path to Blender 4.2+ executable")
    parser.add_argument("--gltf-transform", type=str, default=None, help="Explicit path to gltf-transform CLI")
    parser.add_argument("--no-optimize", action="store_true", help="Skip Meshopt/WebP compression")
    parser.add_argument("--required-clips", type=str, default="", help="Comma-separated clips for GLB contract check")
    parser.add_argument("--required-bones", type=str, default="pelvis,hand_r,hand_l", help="Comma-separated required bones")
    parser.add_argument("--min-rot-bones", type=int, default=6, help="Minimum active rotation channels per clip")
    return parser.parse_args()


def main():
    args = parse_args()
    out_glb = Path(args.output_glb).resolve()

    if args.prep_only:
        if not args.front_image:
            raise SystemExit("Error: --front-image is required with --prep-only.")
        prepare_3d_input_image(Path(args.front_image).resolve())
        return

    if args.hunyuan_mode in ("local", "hf", "trellis"):
        if not args.front_image:
            raise SystemExit("Error: --front-image is required when --hunyuan-mode is local, hf, or trellis.")
        src_img = Path(args.front_image).resolve()
        if args.no_auto_cutout:
            clean_img = src_img
            use_rembg = True
        else:
            clean_img = prepare_3d_input_image(src_img)
            use_rembg = False

        if args.hunyuan_mode == "local":
            run_local_hunyuan_gpu(clean_img, out_glb, version=args.hunyuan_version, low_vram=args.low_vram)
        elif args.hunyuan_mode == "hf":
            run_hf_hunyuan(clean_img, out_glb, args.hf_token, space=args.space, use_rembg=use_rembg)
        else:
            mv_list = [prepare_3d_input_image(Path(p.strip()).resolve()) if not args.no_auto_cutout else Path(p.strip()).resolve()
                       for p in args.mv_images.split(",") if p.strip()]
            run_hf_trellis(clean_img, mv_list, out_glb, args.hf_token)

        print(
            f"[DONE] Generated raw PBR mesh at: {out_glb}\n"
            "Next: Rig it in Blender (or Mixamo Auto-Rigger) and run with --hunyuan-mode skip --input-glb <rigged.glb> --config <clips_config.json>."
        )
        return

    if not args.input_glb or not args.config:
        raise SystemExit("Error: --input-glb and --config are required when --hunyuan-mode skip.")

    blender_bin = find_blender(args.blender)
    node_bin = find_node()
    cfg_path = Path(args.config).resolve()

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
