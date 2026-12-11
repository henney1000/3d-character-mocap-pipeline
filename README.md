# 3D Character & Mocap Pipeline

A 100% free, end-to-end **2D-to-3D game character pipeline** runnable inside AI assistant environments (Gemini Skills, Claude Code, etc.) or locally on your own PC (**Windows, macOS, Linux** — CPU or NVIDIA CUDA GPU) using **Blender 4.2 LTS**, with **no paid DCC software** and **no mandatory API keys**.

![Example Character QA Sheet](docs/obsidian_knight_qa_sheet.png)

## What's Included

- **Concept to 3D Mesh (4 Free Paths)**: 4-view orthographic turnaround + choice of free browser Image-to-3D (Hunyuan3D / Tripo / Meshy), local NVIDIA GPU `Hunyuan3D-2.1`, optional free Hugging Face token, or CC0 meshes.
- **Mixamo FBX Mocap Retargeting (`scripts/retarget_mixamo.py`)**:
  - Automatic T-pose to A-pose arm compensation (prevents torso clipping)
  - Automatic weapon-hand mirroring (`mirror_x: "auto"`)
  - Off-axis yaw zeroing (`rezero_yaw`) and size-scaled Walk pendulum tuning
  - Smooth loop closure vs. full floor collapse on `Die`
- **Verlet Cloth & Tail Physics Baking**: Optional headless Blender bake for capes, robes, and tails.
- **Interactive 3D Weapon Socket & Transform Tuner (`assets/weapon_socket_tuner_template.html` + `scripts/build_socket_tuner.py`)**:
  - Drag-and-drop any rigged character `.glb` and weapon `.glb` in your browser (or pre-embed them into a single shareable HTML file)
  - Live animation playback (`Idle`, `Walk`, `Attack`, `Slam`, `Hit`, `Die`) with timeline scrubber and speed control
  - Direct mouse-drag weapon translation (`W` / `G`), **3D spherical rotation gizmo (`R`)**, scale control, and one-click copy of exact `bone`, `position`, `rotationDeg/Rad (XZY)`, `quaternion`, and `scale`
- **Meshopt / WebP Compression & `<50ms` GLB Contract Gate (`scripts/validate_glb_contract.js`)**: Automated check for required clips, bones, active rotation channels, and clean action names.

## Repository Structure

```text
├── SKILL.md                                   # AI Agent Skill definition & 6-stage workflow
├── references/
│   └── usage_guide.md                         # Turnaround prompts, GPU setup, Mixamo & Three.js guide
├── scripts/
│   ├── run_local_pipeline.py                  # One-command local PC runner (Win/macOS/Linux)
│   ├── retarget_mixamo.py                     # Headless Blender 4.2 Mixamo retarget + Verlet bake
│   ├── build_socket_tuner.py                  # Single-file interactive 3D Weapon Socket Tuner builder
│   └── validate_glb_contract.js               # Zero-dependency <50ms GLB contract validator
├── assets/
│   └── weapon_socket_tuner_template.html      # Standalone browser 3D Weapon Socket & Transform Tuner
└── docs/
    └── obsidian_knight_qa_sheet.png           # Sample rendered QA contact sheet
```

## Quick Start (Local PC)

### 1. Prerequisites

- **Blender 4.2 LTS+** (`blender --version`)
- **Python 3.10+** & **Node.js 18+**
- **glTF-Transform CLI**: `npm install -g @gltf-transform/cli`
- Free **Mixamo** account (`https://www.mixamo.com`) for `.fbx` mocap clips (`Without Skin`, `30 fps`, `Keyframe Reduction: none`)

### 2. Run the Full Retarget + Physics + Optimize + QA Pipeline

```bash
python scripts/run_local_pipeline.py \
  --input-glb ./character_rigged.glb \
  --config ./clips_config.json \
  --output-glb ./out/character_final.glb \
  --jiggle-bones cape_01,cape_02,cape_03 \
  --required-clips Idle,Walk,Attack,Slam,Hit,Die
```

### 3. Tune Weapon Placement Interactively in 3D

Open `assets/weapon_socket_tuner_template.html` directly in any browser and drag-and-drop your `.glb` files, or pre-bundle them into a single HTML file:

```bash
python scripts/build_socket_tuner.py \
  --char-glb ./out/character_final.glb \
  --weapon-glb ./out/weapon.glb \
  --output-html ./out/weapon_socket_tuner.html \
  --prepare-web
```

- **Move weapon**: Press `W` or `G` and drag the weapon directly (or use the XYZ arrows)
- **Rotate weapon**: Press `R` to show the 3D spherical rotation guide and drag with your mouse
- **Copy coordinates**: Click **Copy** to grab exact bone-local `position`, `rotation (XZY)`, `quaternion`, and `scale` for Three.js, Unity, Godot, or Unreal

## Using as an AI Skill

Import this repository (or `SKILL.md` + `scripts/` + `references/` + `assets/`) directly into your AI assistant's Skills Manager, then ask it to create, rig, retarget, or align weapons for any 3D game character.

## License

MIT — free for personal and commercial game projects.

## 3D-Ready Concept Image & One-Line PC Generation

For the sharpest **Hunyuan3D-2.1** native 2K PBR output, use a **single standalone 1:1 front full-body sculpt render on a pure `#FFFFFF` white background** (zero floor, zero shadow, zero weapons on the body, symmetric 35–45° A-pose, high-contrast sculpted folds and materials).

`scripts/run_local_pipeline.py` now automatically cleans uniform white/grey backgrounds into a centered `1024x1024` transparent RGBA cutout (and passes `check_box_rembg=False` so `rembg` never creates a grey floor slab):

```bash
# 1) Local NVIDIA CUDA GPU (Hunyuan3D-2.1 native 2K PBR, unlimited & offline)
python scripts/run_local_pipeline.py \
  --hunyuan-mode local --low-vram \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_pbr_raw.glb

# 2) From your PC via Hugging Face ZeroGPU (no local GPU required)
export HF_TOKEN=hf_xxxxx   # Windows CMD: set HF_TOKEN=hf_xxxxx
python scripts/run_local_pipeline.py \
  --hunyuan-mode hf \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_pbr_raw.glb

# 3) Fast ~30s TRELLIS fallback (single or 4-view --mv-images)
python scripts/run_local_pipeline.py \
  --hunyuan-mode trellis \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_trellis_raw.glb
```

## Local PC Hardware & Fallback Matrix (`Hunyuan3D-2.1` vs. `2mv`)

| GPU / Environment | Model & Mode | Output | Key Constraints |
| :--- | :--- | :--- | :--- |
| **RTX 5090 / A100 (32GB+ VRAM)** | `Hunyuan3D-2.1` local | Native 2K PBR (Albedo + Metallic + Roughness) | Shape (10GB) + Paint (21GB) resident (~29GB); 32GB+ RAM, CUDA 12.1+, C++ Build Tools, ~45GB SSD. |
| **RTX 3090 / 4090 / L4 (24GB VRAM)** | `Hunyuan3D-2.1` local (`--low-vram`) | Native 2K PBR | Unload Shape before Paint (`empty_cache()`); 32GB+ RAM. |
| **RTX 3060 12GB / 4070 (12–16GB VRAM)** | `Hunyuan3D-2mv` (`--hunyuan-version 2.0`) | RGB Albedo only | 2.1 Paint (21GB) OOMs; `2mv` fits natively (~12GB). Requires 4 consistent orthographic views. |
| **RTX 3070 / 4060 (8GB VRAM)** | `Hunyuan3D-2mv` (`--hunyuan-version 2.0 --low-vram`) | RGB Albedo only | 2.1 OOMs; `2mv` Shape uses ~6GB. Unload Shape before Paint + CPU offload (`octree=256`, `chunks=8000`); author Metallic/Roughness in Blender. |
| **No Local GPU (Cloud Free)** | `tencent/Hunyuan3D-2.1` (`--hunyuan-mode hf`) | Native 2K PBR | 300s/day **per HF account**; `/generation_all` checks `>=270s` -> **1 run/24h per free account** (same-account tokens share quota). |

See `references/usage_guide.md` (Section 1, Path B-GPU & Path C) for full CUDA installation commands, CPU offload rules, and ZeroGPU quota details.
