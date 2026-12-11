# 3D Character & Mocap Pipeline

**Turn a 2D character concept into a rigged, motion-captured, mobile-ready 3D `.glb` + interactive 3D Weapon Socket Tuner — 100% FREE, directly inside AI agent apps like the Gemini App (no gaming PC, no GPU, no Blender install, no paid software required).**

![Example Character QA Sheet](docs/obsidian_knight_qa_sheet.png)

---

## Flagship Scenario: Zero-PC, 100% Free Execution in AI Agent Apps (Gemini App, etc.)

The biggest advantage of this skill is that **you don't need a high-end PC, an NVIDIA GPU, or even Blender installed on your device**. Even from a **phone or lightweight laptop**, an AI agent with a sandbox (such as the **Gemini App**) runs the entire AAA-style pipeline for **$0**:

1. **Install the Skill** — Import this repository (or the `.zip` package) into your AI assistant's Skills Manager (e.g., Gemini Skills).
2. **Send One Prompt (or Attach 2D Character Art)** — Ask Gemini to build or upgrade a 3D game character (e.g., *"Turn this character into a rigged 60fps mobile `.glb` with combat animations and a 3D weapon socket tuner"*).
3. **2D Concept Confirmation Gate** — Gemini generates or cleans a 3D-ready 1:1 concept image (or uses your existing T-pose / A-pose turnaround) and **always asks you to confirm the image** before spending any 3D generation step.
4. **Free Cloud 3D PBR Mesh** — Uses either:
   - **Free Hugging Face Read token (`HF_TOKEN`)** → calls `tencent/Hunyuan3D-2.1` on free ZeroGPU (**native 2K PBR** Albedo + Metallic + Roughness, 1 run/24h per free HF account), or
   - **0-Token Browser Path** → upload the confirmed image to free **Hunyuan3D / Tripo / Meshy** web UI and drop the `.glb` back into chat.
5. **Automated Headless Blender 4.2 Rigging, Mocap & Compression in the Sandbox** — The agent welds split vertices, decimates to ~12,000 tris (1 draw call), resizes PBR maps to 1024px WebP + Meshopt (**~640–800 KB**), binds to a 66-bone humanoid rig, retargets Mixamo `.fbx` clips (with T-pose/A-pose handling & optional Verlet cloth/tail physics), and visually QAs 4 combat poses.
6. **Live Interactive 3D Weapon Socket Tuner Right in Canvas** — The agent opens a live 3D viewer directly inside **Gemini Canvas** (desktop & mobile) so you can scrub all animations, drag/rotate weapons (`W`/`G`/`R`) on `hand_r`, copy exact `position` / `rotation` / `quaternion` / `scale`, and download the final `.glb`!

> **Real Production Benchmark**: A 40,000-tri, 5.0 MB raw `Hunyuan3D-2.1` character mesh is automatically converted inside Gemini into a **639 KB**, 12,000-tri, 1-draw-call, 66-bone, 8-animation native PBR `.glb` that runs at **60 fps on mobile browsers** — with zero local software installed.

---

## What's Included

- **Concept to 3D Mesh (4 Free Paths)**: 3D-ready 1:1 pure-white/transparent RGBA cutout + choice of free AI Agent ZeroGPU (`Hunyuan3D-2.1`), free browser Image-to-3D (Hunyuan3D / Tripo / Meshy), local PC NVIDIA GPU (`Hunyuan3D-2.1` or 8GB `Hunyuan3D-2mv`), or CC0 meshes.
- **Mixamo FBX Mocap Retargeting (`scripts/retarget_mixamo.py`)**:
  - Automatic T-pose to A-pose arm compensation (prevents torso clipping)
  - Automatic weapon-hand mirroring (`mirror_x: "auto"`)
  - Off-axis yaw zeroing (`rezero_yaw`) and size-scaled Walk pendulum tuning
  - Smooth loop closure vs. full floor collapse on `Die`
- **Verlet Cloth & Tail Physics Baking**: Optional headless Blender bake for capes, robes, and tails.
- **Interactive 3D Weapon Socket & Transform Tuner (`assets/weapon_socket_tuner_template.html` + `scripts/build_socket_tuner.py`)**:
  - Drag-and-drop any rigged character `.glb` and weapon `.glb` in your browser (or pre-embed them into a single shareable Canvas HTML file)
  - Live animation playback (`Idle`, `Walk`, `Attack`, `Slam`, `Hit`, `Die`) with timeline scrubber and speed control
  - Direct mouse-drag weapon translation (`W` / `G`), **3D spherical rotation gizmo (`R`)**, scale control, and one-click copy of exact `bone`, `position`, `rotationDeg/Rad (XZY)`, `quaternion`, and `scale`
- **Meshopt / WebP Compression & `<50ms` GLB Contract Gate (`scripts/validate_glb_contract.js`)**: Automated check for required clips, bones, active rotation channels, and clean action names.

---

## Companion Scenario: Local PC Runner (Windows / macOS / Linux)

When you want **unlimited offline batch runs** or have a local NVIDIA GPU, `scripts/run_local_pipeline.py` runs the exact same pipeline locally:

### 1. Prerequisites
- **Blender 4.2 LTS+** (`blender --version`)
- **Python 3.10+** & **Node.js 18+**
- **glTF-Transform CLI**: `npm install -g @gltf-transform/cli`
- Free **Mixamo** account (`https://www.mixamo.com`) for `.fbx` mocap clips (`Without Skin`, `30 fps`, `Keyframe Reduction: none`)

### 2. Generate 3D Mesh in One Command (Auto 1024×1024 RGBA Cutout)

```bash
# A) Free Cloud HF ZeroGPU (no local GPU needed; auto token check & quota guidance)
export HF_TOKEN=hf_xxxxx   # Windows CMD: set HF_TOKEN=hf_xxxxx
python scripts/run_local_pipeline.py \
  --hunyuan-mode hf \
  --front-image ./hero_tpose_front.png \
  --output-glb ./out/hero_pbr_raw.glb

# B) Local 8-12GB NVIDIA GPU (RTX 3070/4060/3060 12GB -> 4-view Hunyuan3D-2mv, unlimited)
python scripts/run_local_pipeline.py \
  --hunyuan-mode local --hunyuan-version 2.0 --low-vram \
  --front-image ./views/front.png \
  --mv-images ./views/front.png,./views/back.png,./views/left.png,./views/right.png \
  --output-glb ./out/hero_2mv_raw.glb

# C) Local 24GB+ NVIDIA GPU (Hunyuan3D-2.1 native 2K PBR, unlimited & offline)
python scripts/run_local_pipeline.py \
  --hunyuan-mode local --hunyuan-version 2.1 --low-vram \
  --front-image ./hero_3d_ready.png \
  --output-glb ./out/hero_pbr_raw.glb
```

### 3. One-Command Retarget + Physics + Optimize + QA + 3D Tuner HTML

```bash
python scripts/run_local_pipeline.py \
  --input-glb ./character_rigged.glb \
  --config ./clips_config.json \
  --output-glb ./out/character_final.glb \
  --jiggle-bones cape_01,cape_02,cape_03 \
  --required-clips Idle,Walk,Attack,Slam,Hit,Die \
  --weapon-glb ./out/weapon.glb \
  --tuner-html ./out/weapon_socket_tuner.html
```

---

## Hardware & Cloud Matrix (`Hunyuan3D-2.1` vs. `2mv`)

| Environment / GPU | Model & Mode | Output | Key Notes & Constraints |
| :--- | :--- | :--- | :--- |
| **Gemini App / AI Agent (Flagship — No PC Needed)** | `tencent/Hunyuan3D-2.1` (`--hunyuan-mode hf`) or Free Web `.glb` | **Native 2K PBR** → ~650KB mobile `.glb` + Canvas 3D Tuner | **Zero local install**, runs on phone or laptop. Free HF ZeroGPU gives 300s/day **per account** (`/generation_all` checks `>=270s` → 1 run/24h per free account). |
| **RTX 5090 / A100 (32GB+ VRAM)** | `Hunyuan3D-2.1` local | Native 2K PBR | Shape (10GB) + Paint (21GB) resident (~29GB); 32GB+ RAM, CUDA 12.1+, ~45GB SSD. |
| **RTX 3090 / 4090 / L4 (24GB VRAM)** | `Hunyuan3D-2.1` local (`--low-vram`) | Native 2K PBR | Unloads Shape before Paint (`empty_cache()`); 32GB+ RAM. |
| **RTX 3060 12GB / 4070 (12–16GB VRAM)** | `Hunyuan3D-2mv` (`--hunyuan-version 2.0`) | RGB Albedo | 2.1 Paint (21GB) auto-guarded against OOM; `2mv` fits natively (~12GB) with 4-view `--mv-images`. |
| **RTX 3070 / 4060 (8GB VRAM)** | `Hunyuan3D-2mv` (`--hunyuan-version 2.0 --low-vram`) | RGB Albedo | Auto-switches from 2.1 to `2mv` + CPU offload (`octree=256`, `chunks=8000`); author Metallic/Roughness in Blender. |

## Repository Structure

```text
├── SKILL.md                                   # AI Agent Skill definition & 6-stage workflow
├── references/
│   └── usage_guide.md                         # Turnaround prompts, GPU setup, Mixamo & Three.js guide
├── scripts/
│   ├── run_local_pipeline.py                  # One-command runner (Gemini sandbox + Win/macOS/Linux)
│   ├── retarget_mixamo.py                     # Headless Blender 4.2 Mixamo retarget + Verlet bake
│   ├── build_socket_tuner.py                  # Single-file interactive 3D Weapon Socket Tuner builder
│   └── validate_glb_contract.js               # Zero-dependency <50ms GLB contract validator
├── assets/
│   └── weapon_socket_tuner_template.html      # Standalone browser 3D Weapon Socket & Transform Tuner
└── docs/
    └── obsidian_knight_qa_sheet.png           # Sample rendered QA contact sheet
```

## License

MIT — free for personal and commercial game projects.
