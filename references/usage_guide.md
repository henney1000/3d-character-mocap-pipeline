# Detailed Usage Guide: 3D Character & Mocap Pipeline

This reference provides copy-paste prompts, Mixamo clip recommendations, full `clips_config.json` schemas and examples, engine integration snippets, and troubleshooting fixes.

## 1. End-to-End Walkthrough by Entry Path

### Path A: Start From a Free CC0 or Existing Mesh (0 API Keys)

1. Download a free CC0 humanoid or creature `.glb` (for example from Poly Pizza, Quaternius, or Sketchfab CC0) or use your own rigged `.glb`.
2. Download Mixamo `.fbx` clips (Section 2 below) into `./mixamo_fbx/`.
3. Generate and edit `clips_config.json` (Section 3 below).
4. Run `scripts/retarget_mixamo.py` in headless Blender 4.2.
5. Validate with `scripts/validate_glb_contract.js`.

### Path B: Brand-New 2D-to-3D Character Without Any API Key (0 API Keys)

1. Ask Gemini to generate a 4-view orthographic turnaround using this prompt template:

```text
4-view orthographic character turnaround sheet (Front, Back, Left, Right) of [CHARACTER DESCRIPTION], standing in a symmetrical neutral A-pose with arms angled 40 degrees downward, empty hands (no weapon held), clean full-body silhouette, even flat studio lighting with no cast shadows, solid light-gray background, game-ready PBR texture detail.
```

2. Open the free **Hunyuan3D** Hugging Face Spaces web UI (`Tencent/Hunyuan3D-2mv` for multi-view or `Hunyuan3D-2.1` for PBR textures) in your browser, upload the views, generate the textured `.glb`, and download it for free.
3. Attach the downloaded `.glb` and your Mixamo `.fbx` files in Gemini (or place them in your local folder) and run rigging + `scripts/retarget_mixamo.py` + `scripts/validate_glb_contract.js`.

### Path B-GPU: Local PC With NVIDIA CUDA GPU (0 API Keys, Unlimited, Offline)

If you have a local PC with an NVIDIA GPU (12GB+ VRAM recommended, or 8GB VRAM with `--low-vram`), you can run **Hunyuan3D-2 / 2.1**, **Blender 4.2**, **Verlet jiggle baking**, and **GLB QA** 100% offline with zero ZeroGPU quotas:

1. Install PyTorch with CUDA and Tencent Hunyuan3D-2 once in a Python 3.10/3.11 virtual environment:

```bash
git clone https://github.com/Tencent/Hunyuan3D-2.git
cd Hunyuan3D-2
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements.txt
pip install -e .
```

2. Generate a sculpted PBR `.glb` locally on your GPU from your front A-pose image:

```bash
python scripts/run_local_pipeline.py   --hunyuan-mode local   --low-vram   --front-image ./views/front.png   --config ./clips_config.json   --output-glb ./out/knight_final.glb
```

3. After rigging (in Blender or Mixamo Auto-Rigger), run Mixamo retargeting + Verlet physics + Meshopt/WebP + contract validation in one cross-platform command (Windows PowerShell, macOS, or Linux):

```bash
python scripts/run_local_pipeline.py   --hunyuan-mode skip   --input-glb ./knight_rigged.glb   --config ./clips_config.json   --output-glb ./out/knight_final.glb   --jiggle-bones cape_01,cape_02,cape_03   --jiggle-addon-dir ./blender_scripts   --required-clips Idle,Walk,Attack,Slam,Hit,Die
```

### Path C: Optional Free Hugging Face Token (`HF_TOKEN`) for Automation

1. Create a free account at `https://huggingface.co`, go to **Settings -> Access Tokens**, and create a free **Read** token.
2. Export it in your shell or pass it when running automated Space inference:

```bash
export HF_TOKEN="hf_your_free_read_token_here"
```

3. If you hit daily free ZeroGPU quota limits on Hugging Face Spaces, switch directly to Path B (browser UI) or Path A (CC0 mesh) without changing any downstream retargeting or QA steps.

## 2. Mixamo Download Guide & Recommended Free Clips

1. Sign in at `https://www.mixamo.com` with a free Adobe account or Google Sign-In.
2. Click **Animations** and search for each role you need.
3. Click **Download** with these exact settings:
   - **Format**: `FBX Binary (.fbx)`
   - **Skin**: `Without Skin`
   - **Frames per Second**: `30`
   - **Keyframe Reduction**: `none`
   - **In Place**: Check **ON** for `Walk` and `Run` clips; leave **OFF** for `Idle`, `Attack`, `Slam`, `Cast`, `Stagger`, `Hit`, and `Die`.

### Recommended Free Mixamo Clips by Role

- **Idle (upright)**: `Great Sword Idle.fbx` (set `rezero_yaw: true`, `is_loop: true`)
- **Idle (hunched beast)**: `Mutant Breathing Idle.fbx` (set `u_end: 0.60`, `is_loop: true`)
- **Walk (upright / graceful)**: `Walking.fbx` (check `In Place`, set `is_loop: true`, `use_walk_tuning: true`)
- **Walk (hunched beast)**: `Mutant Walking.fbx` (check `In Place`, set `is_loop: true`, `use_walk_tuning: true`, `profile: "hunched"`)
- **Melee Slash (right-dominant)**: `Great Sword Slash.fbx` or `Standing Melee Combo Attack Ver. 2.fbx` (set `damp_yaw: true`, `mirror_x: "auto"`)
- **Melee Swipe (left-dominant)**: `Mutant Swiping.fbx` or `Standing Torch Melee Attack 02.fbx` (set `mirror_x: "auto"` so it maps directly to `+X` weapon hand without mirroring!)
- **Heavy Slam**: `Standing Melee Attack Downward.fbx` (set `mirror_x: "auto"`)
- **Ranged Bow**: `Standing Draw Arrow.fbx` (set `rezero_yaw: true`, `mirror_x: true`)
- **Magic Cast / Roar**: `Standing 2H Magic Attack 01.fbx` or `Mutant Roaring.fbx` (set `rezero_yaw: true`)
- **Stagger / Dizzy**: `Dizzy Idle.fbx` (set `is_loop: true`)
- **Hit React**: `Standing React Small From Headshot.fbx` (set `rezero_yaw: true`)
- **Death**: `Standing React Death Right.fbx` (humanoid) or `Mutant Dying.fbx` (heavy/colossal), always with `is_death: true` and `rezero_yaw: true`

## 3. Complete `clips_config.json` Schema Reference

### Top-Level Fields

- `fbx_dir` (string): Path to the folder containing Mixamo `.fbx` files (absolute or relative to the JSON config file).
- `weapon_hand_side` (`"auto"` | `"+x"` | `"-x"`): Which world X-side holds the character's primary weapon. `"auto"` inspects `hand_r` in REST pose.
- `profile` (`"upright"` | `"graceful"` | `"hunched"`): Controls Walk cadence and stride tuning when `use_walk_tuning: true`.
- `robed` (boolean): When `true`, damps leg (`0.78`) and upperarm (`0.90`) swing angles during non-death animations to protect robes, coats, and armpits from polygon tearing.
- `jiggle_bones` (array of strings, optional): Secondary bones (`cape_01`, `cape_02`, `cape_03`, `tail_01`, etc.) to bake with Verlet jiggle physics. Can also be passed via `--jiggle-bones`.
- `bone_map` (object, optional): Maps your target rig's bone names (keys) to Mixamo bone names (values, mirrored side). Omit to use the standard 17-bone humanoid rig (`pelvis`, `spine`, `chest`, `neck`, `head`, `upperarm_r/l`, `forearm_r/l`, `hand_r/l`, `thigh_r/l`, `shin_r/l`, `foot_r/l`).

### Per-Clip Fields (inside `clips.<ClipName>`)

- `fbx` (string, required): Filename inside `fbx_dir` (or absolute path).
- `duration` (number or `"auto"`): Output clip duration in seconds at 30 fps. `"auto"` scales by character height (`sqrt(H / 2.0)` or pendulum Walk formula).
- `mirror_x` (`"auto"` | `true` | `false`): `"auto"` measures `RightHand` vs `LeftHand` travel in the FBX and mirrors only when needed so the dominant swinging arm drives `weapon_hand_side`.
- `is_loop` (boolean): Smoothly blends rotations and root displacement back to frame 0 over the final 12% of the clip.
- `is_death` (boolean): Allows full vertical/horizontal root collapse onto the floor and disables the end-of-clip return to origin.
- `rezero_yaw` (boolean): Subtracts frame-0 pelvis Z-yaw from every bone and root vector so angled Mixamo clips face forward.
- `damp_yaw` (boolean): Damps excessive pelvis/spine/chest Z-yaw (`0.35 / 0.45 / 0.55`) on wide melee swings.
- `use_walk_tuning` (boolean): Applies automatic height/width/profile-scaled Walk duration, `leg_scale`, `arm_scale`, `torso_scale`, and `bob_scale`.
- `u_start`, `u_end` (float `0.0..1.0`): Optional normalized sub-range slice of the Mixamo clip (useful for trimming wind-up or looping a clean sub-segment).
- `leg_scale`, `arm_scale`, `torso_scale`, `bob_scale` (float, optional): Manual amplitude multipliers (`0.5..1.2`) overriding defaults.

### Example Config 1: Upright Armed Knight With Cape

```json
{
  "fbx_dir": "./mixamo_fbx",
  "weapon_hand_side": "auto",
  "profile": "upright",
  "robed": false,
  "jiggle_bones": ["cape_01", "cape_02", "cape_03"],
  "clips": {
    "Idle":   { "fbx": "Great Sword Idle.fbx", "duration": "auto", "is_loop": true, "rezero_yaw": true, "mirror_x": true },
    "Walk":   { "fbx": "Walking.fbx", "duration": "auto", "is_loop": true, "use_walk_tuning": true, "mirror_x": true },
    "Attack": { "fbx": "Great Sword Slash.fbx", "duration": 0.95, "damp_yaw": true, "mirror_x": "auto" },
    "Slam":   { "fbx": "Standing Melee Attack Downward.fbx", "duration": 1.05, "mirror_x": "auto" },
    "Hit":    { "fbx": "Standing React Small From Headshot.fbx", "duration": 0.45, "rezero_yaw": true, "mirror_x": true },
    "Die":    { "fbx": "Standing React Death Right.fbx", "duration": 1.35, "is_death": true, "rezero_yaw": true, "mirror_x": true }
  }
}
```

### Example Config 2: Graceful Robed Caster With Tails

```json
{
  "fbx_dir": "./mixamo_fbx",
  "weapon_hand_side": "auto",
  "profile": "graceful",
  "robed": true,
  "jiggle_bones": ["tail_01", "tail_02", "tail_03", "skirt_01", "skirt_02"],
  "clips": {
    "Idle":    { "fbx": "Great Sword Idle.fbx", "duration": "auto", "is_loop": true, "rezero_yaw": true, "mirror_x": true },
    "Walk":    { "fbx": "Walking.fbx", "duration": "auto", "is_loop": true, "use_walk_tuning": true, "mirror_x": true },
    "Attack":  { "fbx": "Mutant Swiping.fbx", "duration": 0.85, "mirror_x": "auto" },
    "Cast":    { "fbx": "Standing 2H Magic Attack 01.fbx", "duration": 1.15, "rezero_yaw": true, "mirror_x": true },
    "Stagger": { "fbx": "Dizzy Idle.fbx", "duration": 1.40, "is_loop": true, "mirror_x": true },
    "Hit":     { "fbx": "Standing React Small From Headshot.fbx", "duration": 0.45, "rezero_yaw": true, "mirror_x": true },
    "Die":     { "fbx": "Standing React Death Right.fbx", "duration": 1.30, "is_death": true, "rezero_yaw": true, "mirror_x": true }
  }
}
```

## 4. Three.js Runtime Integration Snippet (Animation + Weapon Palm Socket)

Use `GLTFLoader` with `MeshoptDecoder` so Meshopt + WebP GLBs load at full speed, and attach separate weapon meshes directly to `hand_r`:

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);

const gltf = await loader.loadAsync('/assets/models/knight_final.glb');
const model = gltf.scene;
const mixer = new THREE.AnimationMixer(model);
const actions = Object.fromEntries(gltf.animations.map((clip) => [clip.name, mixer.clipAction(clip)]));

// Attach separate weapon prop to hand_r using REST-pose palm offset
const handR = model.getObjectByName('hand_r');
if (handR && weaponGroup) {
  weaponGroup.position.set(0.0, 0.06, 0.02); // tune once per character palm
  handR.add(weaponGroup);
}

// Play Idle loop; for Die use clampWhenFinished = true and LoopOnce
actions.Idle.play();
actions.Die.setLoop(THREE.LoopOnce, 1);
actions.Die.clampWhenFinished = true;
```

## 5. Troubleshooting Playbook

- **Arms clip into the chest or ribcage**: Target rig is A-pose without arm compensation, or Mixamo arm swing is too wide for a bulky chest. Confirm arm bones are named `upperarm_r/l`, `forearm_r/l`, `hand_r/l` (or mapped in `bone_map`) and lower `arm_scale` to `0.75-0.85`.
- **Character swings the empty hand instead of the weapon hand**: The Mixamo clip's dominant arm did not match `mirror_x`. Set `"mirror_x": "auto"`, or manually flip `true` <-> `false` for that clip.
- **Character faces 30-45 degrees sideways on Idle, Hit, or Cast**: Enable `"rezero_yaw": true` on that clip.
- **Walk looks too fast/floaty on a giant or too stiff on a slender character**: Enable `"use_walk_tuning": true` and set `"profile"` to `"upright"`, `"graceful"`, or `"hunched"`.
- **Character snaps back upright at the end of `Die`**: Add `"is_death": true` to the `Die` clip and set `clampWhenFinished = true` in your game engine.
- **Validator fails with `< 6 active rotation channels`**: Pose bones were in Euler mode when exported from Blender, or Mixamo bone names did not match `bone_map`. Always run `scripts/retarget_mixamo.py` (which enforces `QUATERNION` mode) and verify `bone_map` keys match your armature's exact bone names.
- **Validator fails with `_Armature` or `.001` suffix leak**: Blender auto-renamed actions during NLA/duplicate export. Re-export via `scripts/retarget_mixamo.py` with `export_nla_strips=False` and `export_animation_mode='ACTIONS'`.
- **Mesh height reads as 65535 or wildly wrong numbers**: You inspected a Meshopt-compressed GLB JSON directly. Decompress first with `gltf-transform copy in.glb out.glb` before reading bounds.


## 6. Interactive 3D Weapon Socket & Transform Tuner

Use the bundled interactive tuner (`assets/weapon_socket_tuner_template.html` + `scripts/build_socket_tuner.py`) to visually align any weapon prop on any character bone while scrubbing through retargeted Mixamo animations, then copy exact real-time coordinates back into your game engine or chat.

### Option A: Open Standalone in Browser (Drag-and-Drop)

Open `assets/weapon_socket_tuner_template.html` directly in Chrome, Edge, Safari, or Firefox and drag-and-drop your character `.glb` and weapon `.glb` onto the drop zones.

### Option B: Build a Pre-Loaded Single-File HTML (Canvas or Shareable Preview)

```bash
python scripts/build_socket_tuner.py \
  --char-glb ./out/obsidian_knight.glb \
  --weapon-glb ./out/obsidian_greatsword.glb \
  --output-html ./out/weapon_socket_tuner.html \
  --prepare-web \
  --target-tris 5500
```

- `--prepare-web` automatically decompresses Meshopt (if present), welds split vertices (`remove_doubles`) before decimating so the mesh stays watertight, and exports a compact extension-free glTF 2.0 JPEG preview GLB with all animations intact.

### Applying Copied Coordinates in Three.js

When you click **좌표 복사** in the tuner, you get:

```text
bone: "hand_r"
position: (0.000, -0.060, 0.000)
rotationDeg (XZY): (X: -85.0, Z: 0.0, Y: 0.0)
rotationRad (XZY): (-1.4835, 0.0000, 0.0000)
quaternion: (-0.6756, 0.0000, 0.0000, 0.7373)
scale: 1.00
```

Apply it directly to your weapon group in Three.js (zero Euler-order mismatch when using `quaternion` or explicit `'XZY'`):

```js
const socketBone = model.getObjectByName('hand_r');
if (socketBone && weaponGroup) {
  weaponGroup.position.set(0.000, -0.060, 0.000);
  weaponGroup.rotation.set(-1.4835, 0.0000, 0.0000, 'XZY');
  // Or equivalently: weaponGroup.quaternion.set(-0.6756, 0.0000, 0.0000, 0.7373);
  weaponGroup.scale.setScalar(1.00);
  socketBone.add(weaponGroup);
}
```
