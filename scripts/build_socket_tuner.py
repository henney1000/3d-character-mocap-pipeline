#!/usr/bin/env python3
"""
Build a self-contained interactive 3D Weapon Socket & Transform Tuner HTML page
with any rigged character .glb and optional weapon .glb pre-embedded.

Works standalone (browser drag-and-drop) or pre-populated for Gemini Canvas / local preview:
  python scripts/build_socket_tuner.py \
    --char-glb ./out/character_web.glb \
    --weapon-glb ./out/weapon.glb \
    --output-html ./out/weapon_socket_tuner.html

If your character GLB uses Meshopt/WebP extensions or >12k triangles, pass --prepare-web
with Blender 4.2+ installed to weld vertices, decimate cleanly without holes, and export
a compact extension-free standard glTF 2.0 JPEG preview GLB automatically.
"""

import argparse
import base64
import json
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path


def detect_blender(explicit: str | None) -> str | None:
    if explicit and os.path.isfile(explicit):
        return explicit
    found = shutil.which("blender")
    if found:
        return found
    candidates = [
        os.path.expanduser("~/.local/blender-4.2/blender"),
        "/Applications/Blender.app/Contents/MacOS/Blender",
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def glb_has_extensions(path: Path) -> list[str]:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        return []
    jlen, _ = struct.unpack("<II", data[12:20])
    gltf = json.loads(data[20 : 20 + jlen].decode("utf-8"))
    return gltf.get("extensionsRequired") or []


def prepare_web_glb(src_glb: Path, dst_glb: Path, blender_bin: str, target_tris: int, tex_size: int, jpeg_q: int) -> None:
    blender_script = f"""
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath={str(src_glb)!r})

for img in bpy.data.images:
    if img.size[0] > {tex_size} or img.size[1] > {tex_size}:
        img.scale({tex_size}, {tex_size})
        img.pack()

for obj in bpy.data.objects:
    if obj.type == 'MESH':
        n_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        if n_tris > {target_tris}:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            # Weld split vertices first so Collapse Decimate never creates holes
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.remove_doubles(threshold=0.0005)
            bpy.ops.object.mode_set(mode='OBJECT')

            mod = obj.modifiers.new(name='DecimateWeb', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = float({target_tris}) / float(n_tris)
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
            bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.ops.export_scene.gltf(
    filepath={str(dst_glb)!r},
    export_format='GLB',
    export_image_format='JPEG',
    export_jpeg_quality={jpeg_q},
    export_tangents=False,
    export_vertex_color='NONE',
    export_animations=True,
    export_skins=True,
    export_draco_mesh_compression_enable=False,
)
"""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(blender_script)
        script_path = tf.name
    try:
        res = subprocess.run([blender_bin, "--background", "--python", script_path], capture_output=True, text=True)
        if res.returncode != 0 or not dst_glb.exists():
            raise RuntimeError(f"Blender web-GLB conversion failed:\n{res.stderr[-1000:]}")
    finally:
        if os.path.exists(script_path):
            os.remove(script_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build an interactive 3D Weapon Socket & Transform Tuner HTML.")
    parser.add_argument("--char-glb", type=Path, help="Path to rigged character .glb (optional; leave out for drag-and-drop mode)")
    parser.add_argument("--weapon-glb", type=Path, help="Path to weapon prop .glb (optional)")
    parser.add_argument("--output-html", type=Path, required=True, help="Output .html path")
    parser.add_argument("--template", type=Path, default=None, help="Override HTML template path")
    parser.add_argument("--prepare-web", action="store_true", help="Convert character GLB via Blender to a welded, extension-free JPEG preview GLB")
    parser.add_argument("--target-tris", type=int, default=5500, help="Target triangle count when --prepare-web is used (default: 5500)")
    parser.add_argument("--tex-size", type=int, default=512, help="Max texture size in px when --prepare-web is used (default: 512)")
    parser.add_argument("--jpeg-quality", type=int, default=70, help="JPEG quality 1-100 when --prepare-web is used (default: 70)")
    parser.add_argument("--blender", type=str, default=None, help="Explicit path to Blender binary")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    tpl_path = args.template or (script_dir.parent / "assets" / "weapon_socket_tuner_template.html")
    if not tpl_path.exists():
        raise FileNotFoundError(f"Template not found: {tpl_path}")

    html = tpl_path.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmpdir:
        if args.char_glb:
            char_src = args.char_glb.resolve()
            if not char_src.exists():
                raise FileNotFoundError(f"Character GLB not found: {char_src}")
            char_to_embed = char_src
            reqs = glb_has_extensions(char_src)
            if args.prepare_web:
                if "EXT_meshopt_compression" in reqs:
                    # Decompress via gltf-transform if available before Blender import
                    decomp = Path(tmpdir) / "char_decomp.glb"
                    gt = shutil.which("gltf-transform")
                    if not gt:
                        raise RuntimeError("Character GLB uses EXT_meshopt_compression; install @gltf-transform/cli or pass an uncompressed GLB.")
                    subprocess.run([gt, "copy", str(char_src), str(decomp)], check=True)
                    char_src = decomp
                blender_bin = detect_blender(args.blender)
                if not blender_bin:
                    raise RuntimeError("Blender not found; pass --blender /path/to/blender or omit --prepare-web.")
                web_glb = Path(tmpdir) / "char_web.glb"
                prepare_web_glb(char_src, web_glb, blender_bin, args.target_tris, args.tex_size, args.jpeg_quality)
                char_to_embed = web_glb
            elif reqs:
                print(f"[WARN] {char_src.name} requires glTF extensions {reqs}; pass --prepare-web for maximum browser compatibility.")

            char_b64 = base64.b64encode(char_to_embed.read_bytes()).decode("ascii")
            html = html.replace("__EMBEDDED_CHAR_B64__", char_b64, 1)
            html = html.replace("__CHAR_FILE_NAME__", args.char_glb.name, 1)

        if args.weapon_glb:
            weapon_src = args.weapon_glb.resolve()
            if not weapon_src.exists():
                raise FileNotFoundError(f"Weapon GLB not found: {weapon_src}")
            weapon_b64 = base64.b64encode(weapon_src.read_bytes()).decode("ascii")
            html = html.replace("__EMBEDDED_WEAPON_B64__", weapon_b64, 1)
            html = html.replace("__WEAPON_FILE_NAME__", args.weapon_glb.name, 1)

    args.output_html.parent.mkdir(parents=True, exist_ok=True)
    args.output_html.write_text(html, encoding="utf-8")
    print(f"Built {args.output_html} ({args.output_html.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
