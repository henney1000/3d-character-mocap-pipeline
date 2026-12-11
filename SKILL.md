---
name: 3d-character-mocap-pipeline
description: Free end-to-end 2D-to-3D game character pipeline runnable directly in Gemini or locally on a PC (Windows, macOS, Linux, with optional NVIDIA CUDA GPU) using Blender 4.2 without paid DCC software or mandatory API keys. Covers mandatory mesh-source confirmation (free browser Image-to-3D, local PC GPU Hunyuan3D, optional Hugging Face token, or CC0 mesh), 4-view concept turnaround, rigging, Mixamo FBX mocap retargeting (with T-pose to A-pose compensation, automatic weapon-hand mirroring, off-axis yaw zeroing, and size-scaled Walk tuning), Verlet cloth and tail jiggle physics baking, interactive 3D Weapon Socket & Transform Tuner (XYZ translation, XZY rotation, scale, live animation playback, and real-time coordinate copy), Meshopt/WebP optimization, and automated GLB contract and visual QA. Use whenever creating, rigging, animating, retargeting, aligning weapons/sockets, or polishing 3D game characters, bosses, NPCs, or monsters for Three.js, WebGL, Unity, Godot, or Unreal.
---
# 3D Character & Mocap Pipeline (Free End-to-End Stack)

## Flagship Scenario: Zero-PC, 100% Free Execution Inside AI Agent Apps (Gemini App, etc.)

**The #1 advantage of this skill is running the entire 2D-to-3D game character pipeline for $0 directly inside an AI agent sandbox (like the Gemini App — even from a phone or lightweight laptop) with ZERO local GPU, ZERO Blender install, and ZERO paid DCC software (no Maya, MotionBuilder, or Substance).**

Inside Gemini or any sandbox-enabled AI agent, one conversation takes you all the way from:
1. **2D Concept (or existing T-pose / A-pose art)** → mandatory user confirmation gate
2. **Free Cloud Native 2K PBR 3D Mesh** (`tencent/Hunyuan3D-2.1` via free HF ZeroGPU or 0-token free browser `.glb` upload)
3. **Headless Blender 4.2 Rigging, Mixamo Mocap Retargeting, Verlet Cloth/Tail Physics & Mobile Meshopt/WebP Compression** (`~640–800 KB`, 12K tris, 1 draw call, 60 fps mobile)
4. **Live Interactive 3D Weapon Socket & Transform Tuner** rendered directly inside **Gemini Canvas** (preview animations, drag/rotate weapons on `hand_r`, copy exact transforms, and download the production `.glb`)

When unlimited offline batch runs or local GPU inference are needed, the exact same `scripts/run_local_pipeline.py` also runs on **Windows / macOS / Linux PCs** (with automatic 8GB VRAM guard for `Hunyuan3D-2mv` 4-view, pre-flight HF account/quota verification, and one-step `--tuner-html` generation).

For full copy-paste examples (Gemini turnaround prompts, local GPU PC setup, Mixamo clip catalog, complete `clips_config.json` templates, Three.js runtime loader, interactive Weapon Socket Tuner usage, and troubleshooting), read `references/usage_guide.md`.

## Mandatory Checkpoint & Quality Guardrail (ALWAYS Ask Before Stage 2)

1. **ALWAYS ask the user which 3D mesh source to use before attempting Stage 2**, unless the user has already attached a `.glb`/`.fbx` mesh or already provided `HF_TOKEN` in their request:
   - **Option 1 (0 API keys, Free Browser Image-to-3D)**: Gemini generates the Stage 1 4-view orthographic turnaround first, then pauses so the user can upload it to the free **Hunyuan3D / Tripo / Meshy** web UI in their browser and attach the resulting high-detail `.glb` back into chat.
   - **Option 2 (0 API keys, Local PC NVIDIA GPU - Unlimited & Offline)**: Run `Hunyuan3D-2.1` (**24GB+ VRAM** recommended; 10GB Shape / 21GB PBR Paint / ~29GB combined) or fallback **`Hunyuan3D-2mv` / `2.0`** (**8–12GB VRAM**, e.g., RTX 3070 8GB with `--low-vram`) locally via `scripts/run_local_pipeline.py --hunyuan-mode local` with zero quotas and zero cloud tokens.
   - **Option 3 (Optional Free `HF_TOKEN`, One-Click Cloud Automation)**: The user provides a free Hugging Face Read token (`HF_TOKEN`) so Gemini can call `Hunyuan3D-2.1` automatically from the 4-view turnaround.
   - **Option 4 (0 API keys, CC0 or Existing Mesh)**: The user attaches or selects a free CC0 humanoid/creature `.glb`/`.fbx` (Poly Pizza, Quaternius, Sketchfab CC0) to skip Image-to-3D and go straight to rigging, Mixamo retargeting, Verlet physics, and optimization.
2. **NEVER silently fall back to procedural Blender primitive shapes (cubes, cylinders, spheres) without explicit user approval.** Primitive blockouts do not match sculpted game-character quality. If Image-to-3D fails or hits a ZeroGPU quota limit at any point, **stop immediately**, report the exact error, show the Stage 1 4-view turnaround, and ask the user to pick Option 1, 2, 3, or 4.

## Prerequisites, Accounts & Local PC Setup

### Only Recommended Free Account: Mixamo

- Sign in to **Mixamo** (`https://www.mixamo.com`) with a free Adobe account or Google Sign-In to download unlimited free `.fbx` mocap clips (no Creative Cloud plan required).

### Free Local PC / Sandbox Tools (Windows, macOS, Linux)

Install once on your PC or sandbox:

```bash
# 1. Verify Blender 4.2+ and Node.js 18+
blender --version
node --version

# 2. Install gltf-transform CLI (Meshopt + WebP optimization)
npm install -g @gltf-transform/cli

# 3. (Optional) Install free Verlet cloth/tail jiggle physics addon for Blender
mkdir -p ./blender_scripts/addons
git clone --depth 1 https://github.com/naelstrof/blender-jiggle-physics.git \
  ./blender_scripts/addons/jiggle_physics
```

### One-Command Local PC Runner (`scripts/run_local_pipeline.py`)

Run the retargeting, Verlet jiggle bake, Meshopt/WebP compression, and `<50ms` GLB contract validation in a single command on Windows, macOS, or Linux (auto-detects `blender` and `node`):

```bash
python scripts/run_local_pipeline.py \
  --input-glb ./character_rigged.glb \
  --config ./clips_config.json \
  --output-glb ./out/character_final.glb \
  --jiggle-bones cape_01,cape_02,cape_03 \
  --jiggle-addon-dir ./blender_scripts \
  --required-clips Idle,Walk,Attack,Slam,Hit,Die \
  --weapon-glb ./out/weapon.glb \
  --tuner-html ./out/weapon_socket_tuner.html
```

One-line 3D PBR mesh generation directly from your PC (auto-cleans background to `1024x1024` RGBA):

```bash
# Option A-1: Local 24GB+ VRAM NVIDIA GPU (Hunyuan3D-2.1 native 2K PBR, unlimited & offline)
python scripts/run_local_pipeline.py \
  --hunyuan-mode local --hunyuan-version 2.1 --low-vram \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_pbr_raw.glb

# Option A-2: Local 8-12GB VRAM NVIDIA GPU (RTX 3070/4060/3060 12GB -> Hunyuan3D-2mv / 2.0)
python scripts/run_local_pipeline.py \
  --hunyuan-mode local --hunyuan-version 2.0 --low-vram \
  --front-image ./views/front.png \
  --mv-images ./views/front.png,./views/back.png,./views/left.png,./views/right.png \
  --output-glb ./out/hero_2mv_raw.glb

# Option B: Cloud HF ZeroGPU from your PC (no local GPU needed; 1 run/24h per free HF account)
export HF_TOKEN=hf_xxxxx   # Windows CMD: set HF_TOKEN=hf_xxxxx
python scripts/run_local_pipeline.py \
  --hunyuan-mode hf \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_pbr_raw.glb

# Option C: Fast ~30s TRELLIS fallback (single or 4-view --mv-images; 5-8 runs/day free)
python scripts/run_local_pipeline.py \
  --hunyuan-mode trellis \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_trellis_raw.glb
```

### Hardware & Model Selection Matrix (`Hunyuan3D-2.1` vs. `2mv` / Cloud)

| Environment / GPU VRAM | Recommended Model & Mode | Texture / Output | Key Constraints & Rules |
| :--- | :--- | :--- | :--- |
| **Local 32GB+ VRAM** (RTX 5090 / A100) | `Hunyuan3D-2.1` (`--hunyuan-mode local`) | Native 2K PBR (Albedo + Metallic + Roughness) | Full Shape (10GB) + Paint (21GB) resident (~29GB); single-view 1:1 RGBA input; 32GB+ RAM, CUDA 12.1+. |
| **Local 24GB VRAM** (RTX 3090 / 4090 / L4) | `Hunyuan3D-2.1` (`--hunyuan-mode local --low-vram`) | Native 2K PBR | Unload Shape (`torch.cuda.empty_cache()`) before Paint; 32GB+ RAM, 45GB SSD, C++ Build Tools for `custom_rasterizer`. |
| **Local 12–16GB VRAM** (RTX 3060 12GB / 4070) | `Hunyuan3D-2mv` / `2.0` (`--hunyuan-version 2.0`) | RGB Albedo only (no native Metallic/Roughness) | 2.1 Paint (21GB) OOMs; `2mv` full Shape+Paint fits natively (~12GB). Needs 4 strictly consistent orthographic views. |
| **Local 8GB VRAM** (RTX 3070 / 4060 8GB) | `Hunyuan3D-2mv` (`--hunyuan-version 2.0 --low-vram`) | RGB Albedo only | 2.1 OOMs; `2mv` Shape uses ~6GB VRAM. Must unload Shape before Paint + CPU offload (`octree=256`, `chunks=8000`). Author metallic/roughness in Blender. |
| **No GPU / AMD / Mac** (Cloud Free) | `tencent/Hunyuan3D-2.1` (`--hunyuan-mode hf`) | Native 2K PBR | **Per-account** 300s/day ZeroGPU cap; `/generation_all` requires `>=270s` remaining -> **strictly 1 run/24h per free HF account** (new tokens on same account share quota; logged-out web UI fails). |
| **Cloud Fast Fallback** (Quota hit) | `trellis-community/TRELLIS` or Tripo/Meshy web | RGB Albedo (softer detail) | ~30s/run (5–8/day free on HF); never silently substitute without user approval. Do NOT use public `tencent/Hunyuan3D-2mv` HF Space (paint-stage `.ply` error). |

For full local NVIDIA GPU installation, OS/CUDA requirements, and `2.1` vs `2mv` troubleshooting, see Section 1B of `references/usage_guide.md`.

## Quick-Start Workflow (End-to-End)

Follow these 6 stages in order for any new or existing 3D character:

### Stage 0: Confirm 3D Mesh Source (Mandatory)

If the user has not yet attached a `.glb`/`.fbx` or provided `HF_TOKEN`, ask them to choose Option 1 (free browser Image-to-3D), Option 2 (local PC GPU Hunyuan3D), Option 3 (`HF_TOKEN` automated Hunyuan3D), or Option 4 (CC0 / existing mesh) before building any 3D geometry. If they want a brand-new character, generate the Stage 1 4-view turnaround first and then pause right after Stage 1 to confirm the 3D mesh path.

### Stage 1: 3D-Ready Concept Image (Skip if Using Option 4)

1. **For single-view PBR generators (`Hunyuan3D-2.1`, Tripo, Meshy — Recommended):** Generate a **single standalone 1:1 square front-facing full-body sculpt render** on a **pure solid white (`#FFFFFF`) background** with zero floor and zero ground shadow. Do **NOT** crop a 4-panel sheet on `#808080` grey for `Hunyuan3D-2.1` (panel crops halve pixel density and mid-grey backgrounds cause `rembg` to hallucinate a flat floor slab).
2. **Design for crisp 3D & PBR reconstruction:** Use a **clean symmetric 35–45° A-pose** with empty open hands slightly separated from the hips, feet shoulder-width apart, sculpted cloth folds, high-contrast material separation (matte cloth vs. oiled leather vs. metallic trim), and accessories firmly seated against the waist/body (avoid hair-thin floating threads). Keep all handheld or back-strapped weapons **out of the body image**; build weapons as separate `.glb` props attached to sockets at runtime.
3. **For multi-view generators (`TRELLIS` multi-view, `Hunyuan3D-2mv`) or manual modeling:** Generate a 4-view orthographic turnaround sheet (Front, Back, Left, Right) on pure `#FFFFFF` white background, then split and keep only the largest foreground component per panel.
4. **Automatic RGBA Pre-Cutout (`check_box_rembg=False`):** Before sending any concept image to `Hunyuan3D-2.1` or `TRELLIS`, run `scripts/run_local_pipeline.py` (which automatically strips uniform white/grey backgrounds into a centered `1024x1024` transparent RGBA PNG and passes `check_box_rembg=False`).
5. If the user has not yet confirmed the 3D mesh source (or chose Option 1 or 2), **stop here**, show the 3D-ready concept image, and wait for the `.glb` (or `HF_TOKEN`) before continuing to Stage 2.

### Stage 2: 3D Mesh, Rig & True Scale Measurement

1. Obtain the sculpted/textured 3D mesh via the user-confirmed path (Option 1, 2, 3, or 4). Never substitute primitive shapes silently if Image-to-3D is unavailable.
2. Ensure the mesh has a humanoid armature (default bone names: `pelvis`, `spine`, `chest`, `neck`, `head`, `upperarm_r/l`, `forearm_r/l`, `hand_r/l`, `thigh_r/l`, `shin_r/l`, `foot_r/l`, or map custom bone names in `clips_config.json`).
3. **Never measure character height or width directly from a Meshopt-compressed GLB JSON accessor.** Meshopt quantizes positions into `0..65535` integers. Always decompress first (`gltf-transform copy in.glb tmp.glb`) and measure REST pose bounds in Blender (`scripts/retarget_mixamo.py` handles this automatically).
4. Always set `bpy.context.scene.render.fps = 30` **before** `bpy.ops.import_scene.gltf(...)` so Blender imports animation timing at 30 fps instead of 24 fps.

### Stage 3: Download Mixamo Clips & Configure Retargeting

1. Download your desired clips from Mixamo with these exact export settings:
   - **Format**: `FBX Binary (.fbx)`
   - **Skin**: `Without Skin`
   - **Frames per Second**: `30`
   - **Keyframe Reduction**: `none`
   - **In Place**: Checked (`ON`) for `Walk` / `Run`; unchecked (`OFF`) for `Idle`, `Attack`, `Cast`, `Hit`, and `Die`.
2. Generate a starter JSON config using the bundled script:

```bash
python3 scripts/retarget_mixamo.py --print-sample-config > clips_config.json
```

3. Edit `clips_config.json` to point `fbx_dir` at your Mixamo FBX folder and set per-character options:
   - `profile`: `"upright"` (standard humanoids/knights/monsters), `"graceful"` (agile/feminine stride), or `"hunched"` (stooped beasts).
   - `robed`: `true` for long coats, robes, or dresses (damps leg/upperarm angles to prevent armpit/hem tearing).
   - `weapon_hand_side`: `"auto"` (auto-detects from `hand_r`), `"+x"`, or `"-x"`.
   - Per-clip flags: `mirror_x` (`"auto"`, `true`, `false`), `is_loop` (`true` on Idle/Walk/Stagger), `is_death` (`true` on Die), `rezero_yaw` (`true` on off-axis clips), `damp_yaw` (`true` on wide melee swings), `use_walk_tuning` (`true` on Walk).

### Core Retargeting Rules (Why They Matter)

- **T-Pose to A-Pose Compensation**: Computes per-bone `t_to_a_inv` from `(±1, 0, 0)` to the target rest arm vector so Mixamo T-pose arms never clip into an A-pose torso.
- **Weapon-Hand Mirroring (`mirror_x`)**: Compares Mixamo's dominant swinging arm (`RightHand` vs `LeftHand`) against the target rig's armed hand (`+X` vs `-X`). Mirrors via `(w, x, -y, -z)` and `(-dx, dy, dz)` when opposite, or maps directly (`mirror_x: false`) when already on the same side so single-weapon characters never swing an empty hand.
- **Off-Axis Yaw Zeroing (`rezero_yaw`)**: Subtracts frame-0 pelvis Z-yaw so angled Mixamo clips face straight forward.
- **Loop Closure vs. Death Collapse**: Loops blend smoothly back to frame 0 over the final 12%; non-death one-shots ease root displacement to zero over the final 15%; `is_death: true` preserves full floor collapse without snapping upright.
- **Size-Scaled Walk Tuning**: Scales Walk cadence by pendulum physics `T ~ sqrt(H / 1.48)` and scales stride/arm/torso/bob smoothly down for taller or wider characters.

### Stage 4: Run Retargeting + Optional Verlet Cloth/Tail Physics Bake

Run via `scripts/run_local_pipeline.py` (recommended on PC) or call headless Blender directly:

```bash
BLENDER_USER_SCRIPTS=/tmp/blender_scripts \
blender --background --python scripts/retarget_mixamo.py -- \
  --input-glb path/to/character_rigged.glb \
  --output-glb path/to/character_final.glb \
  --config clips_config.json \
  --jiggle-bones cape_01,cape_02,cape_03,tail_01,tail_02
```

For each action, the script clears stale jiggle fcurves, settles 8 frames at frame 0 (`substeps=2`), records simulated quaternions, disables live jiggle, bakes keyframes, enforces `QUATERNION` rotation mode on all pose bones, strips `_Armature`/`.001` suffixes, exports GLB, and runs `gltf-transform optimize --compress meshopt --texture-compress webp --simplify false`.

Pass `--no-optimize` if you want an uncompressed `.glb` for inspection or engine import (such as Unity/Unreal pipelines that recompress assets internally).

### Stage 5: Weapon Socket Alignment & Interactive 3D Transform Tuner

When attaching a separate 3D weapon prop to `hand_r` or `hand_l` (or any socket bone) in Three.js, Godot, Unity, or Unreal:

1. **Automated First Pass**: Measure the REST-pose vector from the hand bone head to the mesh palm center (`palmOffset`), parent the weapon group directly under the animated hand bone, and apply `palmOffset` in local bone space so the grip stays locked through every Mixamo swing.
2. **Interactive Fine-Tuning (`assets/weapon_socket_tuner_template.html` + `scripts/build_socket_tuner.py`)**: Whenever exact grip placement, blade angle, or scale needs visual tuning across animations, build and launch the bundled **3D Weapon Socket & Transform Tuner** (either in Gemini Canvas or any desktop/mobile browser):

```bash
python scripts/build_socket_tuner.py \
  --char-glb ./out/character_final.glb \
  --weapon-glb ./out/weapon.glb \
  --output-html ./out/weapon_socket_tuner.html \
  --prepare-web
```

- **Features**: Loads the rigged character + all retargeted animations (`Idle`, `Walk`, `Attack`, `Slam`, `Hit`, `Die`) with play/pause, timeline scrubber, and speed control; supports `.glb` drag-and-drop; switches attachment bones (`hand_r`, `hand_l`, etc.); adjusts **Position XYZ (m)**, **Rotation XZY (deg)**, and **Scale** via sliders, fine `+/-` buttons, numeric inputs, or a live 3D Local/World gizmo; and provides one-click copy of exact `bone`, `position`, `rotationDeg (XZY)`, `rotationRad (XZY)`, `quaternion`, and `scale` values to paste straight back into chat or game code.
- **Web Preview Reliability Rules** (built into the template and builder):
  - `OrbitControls.js`, `TransformControls.js`, and `GLTFLoader.js` (Three.js r128) are **inlined directly** inside `assets/weapon_socket_tuner_template.html` so sandboxed viewers never fail on blocked addon CDNs.
  - Always use `--prepare-web` when embedding a Meshopt/WebP or high-poly character GLB: it **welds split vertices (`remove_doubles`) before applying Collapse Decimate at modifier index 0** (preventing shredded/holey meshes) and exports a compact extension-free standard glTF 2.0 JPEG preview GLB (`extensionsRequired: []`).
  - Never silently fall back to primitive cylinders when a character GLB fails to load; surface the real parse error in the status badge.

### Stage 6: Automated Contract Gate & Visual QA

1. Run the zero-dependency `<50ms` GLB contract validator on a single `.glb` or an entire character folder:

```bash
node scripts/validate_glb_contract.js path/to/character_final.glb \
  --clips Idle,Walk,Attack,Hit,Die \
  --bones pelvis,hand_r,hand_l \
  --min-rot-bones 6 \
  --strict-clips
```

2. Render a headless Cycles contact sheet (`view_transform='Standard'`, `look='None'`; CPU or local GPU CUDA/OptiX/Metal) from your game's camera angle covering `Idle`, `Walk` mid-stride, `Attack` peak swing, and `Die` final frame, and verify visually:
   - Arms clear the torso cleanly (if clipping, check `t_to_a_inv` or reduce `arm_scale`).
   - Armed hand swings the weapon (if empty hand swings, flip `mirror_x`).
   - Character faces forward on Idle/Attack/Hit (enable `rezero_yaw: true`).
   - Character collapses fully and stays down on `Die` (enable `is_death: true`).
   - Robe/cape edges stay clean without armpit stretching (enable `robed: true`).
