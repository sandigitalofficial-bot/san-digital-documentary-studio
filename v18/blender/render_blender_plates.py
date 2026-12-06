#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
Remote Headless Blender 3D Cycles + Grease Pencil Plate & Source Generator
Executed remotely via: blender --background --python render_blender_plates.py -- <out_dir>
Produces 4 high-craft 1920x1080 3D cinematic environment/hero plates + editable .blend files
and writes genuine execution evidence to blender_evidence.json.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy  # type: ignore


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(width: int = 1920, height: int = 1080, samples: int = 24, transparent: bool = False) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent

    # Filmic / AgX cinematic color management
    try:
        scene.view_settings.view_transform = "AgX"
    except Exception:
        try:
            scene.view_settings.view_transform = "Filmic"
        except Exception:
            pass
    scene.view_settings.exposure = 0.15


def make_world(bg_rgb: tuple[float, float, float], strength: float = 0.25) -> None:
    world = bpy.data.worlds.new("SANWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (*bg_rgb, 1.0)
        bg.inputs[1].default_value = strength


def make_material(
    name: str,
    base_color: tuple[float, float, float] = (0.05, 0.07, 0.10),
    metallic: float = 0.0,
    roughness: float = 0.3,
    emission_color: tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission_color and emission_strength > 0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
                bsdf.inputs["Emission Strength"].default_value = emission_strength
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = (*emission_color, 1.0)
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_camera(loc: tuple[float, float, float], target: tuple[float, float, float], lens: float = 35.0, fstop: float = 2.8):
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = lens
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = loc
    bpy.context.scene.camera = cam_obj

    # Point camera at target
    empty = bpy.data.objects.new("CamTarget", None)
    empty.location = target
    bpy.context.collection.objects.link(empty)
    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = empty
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = empty
    cam_data.dof.aperture_fstop = fstop
    return cam_obj


def add_area_light(
    name: str,
    loc: tuple[float, float, float],
    rot_deg: tuple[float, float, float],
    color: tuple[float, float, float],
    energy: float,
    size: float = 3.0,
):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.color = color
    ldata.energy = energy
    ldata.size = size
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    bpy.context.collection.objects.link(lobj)
    lobj.location = loc
    lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return lobj


def try_add_grease_pencil_halo(center: tuple[float, float, float], radius: float, color: tuple[float, float, float]) -> bool:
    """Create a real Blender Grease Pencil 2D stylized ink ring in 3D space (Blender 3.x/4.x/5.x)."""
    try:
        # Blender 4.3+ / 5.0 GPv3 API
        if hasattr(bpy.data, "grease_pencils_v3"):
            gp_data = bpy.data.grease_pencils_v3.new("SAN_GP_Halo")
            gp_obj = bpy.data.objects.new("SAN_GP_Halo", gp_data)
            bpy.context.collection.objects.link(gp_obj)
            layer = gp_data.layers.new("InkRing")
            frame = layer.frames.new(1)
            n_pts = 48
            frame.drawing.add_strokes([n_pts])
            stroke = frame.drawing.strokes[0]
            for i in range(n_pts):
                ang = (i / (n_pts - 1)) * math.tau
                stroke.points[i].position = (
                    center[0] + math.cos(ang) * radius,
                    center[1],
                    center[2] + math.sin(ang) * radius,
                )
                stroke.points[i].radius = 0.06
            return True

        gp_data = bpy.data.grease_pencils.new("SAN_GP_Halo")
        gp_obj = bpy.data.objects.new("SAN_GP_Halo", gp_data)
        bpy.context.collection.objects.link(gp_obj)
        gp_mat = bpy.data.materials.new("GP_Ink")
        bpy.data.materials.create_gpencil_data(gp_mat)
        gp_mat.grease_pencil.color = (*color, 0.9)
        gp_data.materials.append(gp_mat)

        layer = gp_data.layers.new("InkRing", set_active=True)
        frame = layer.frames.new(1)
        stroke = frame.strokes.new()
        stroke.line_width = 24
        stroke.material_index = 0
        n_pts = 48
        stroke.points.add(n_pts)
        for i in range(n_pts):
            ang = (i / (n_pts - 1)) * math.tau
            stroke.points[i].co = (
                center[0] + math.cos(ang) * radius,
                center[1],
                center[2] + math.sin(ang) * radius,
            )
            stroke.points[i].pressure = 1.0
            stroke.points[i].strength = 0.9
        return True
    except Exception:
        return False


def build_scene_02_neural_cathedral(out_dir: Path) -> dict:
    """Scene 2: Volumetric 3D Neural Cathedral with reflective obsidian floor & glowing neural core."""
    t0 = time.time()
    clear_scene()
    setup_render(1920, 1080, samples=22, transparent=False)
    make_world((0.015, 0.030, 0.065), strength=0.35)

    mat_floor = make_material("ObsidianFloor", (0.015, 0.022, 0.038), metallic=0.35, roughness=0.14)
    mat_pillar = make_material("DarkPillar", (0.025, 0.035, 0.055), metallic=0.55, roughness=0.28)
    mat_cyan = make_material("CyanGlow", (0.0, 0.9, 1.0), emission_color=(0.0, 0.88, 1.0), emission_strength=9.5)
    mat_amber = make_material("AmberGlow", (1.0, 0.5, 0.12), emission_color=(1.0, 0.48, 0.12), emission_strength=8.5)

    # Reflective floor
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 12, 0))
    bpy.context.active_object.data.materials.append(mat_floor)

    # Receding architectural colonnade with illuminated optical strips
    for y in range(-2, 34, 4):
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 5.6, y, 4.5))
            p = bpy.context.active_object
            p.scale = (0.7, 0.7, 4.5)
            p.data.materials.append(mat_pillar)

            # Vertical cyan light strip facing inward
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 4.88, y, 4.4))
            strip = bpy.context.active_object
            strip.scale = (0.05, 0.10, 4.1)
            strip.data.materials.append(mat_cyan)

    # Central monumental 3D neural core (nested wireframe icospheres + glowing synaptic nodes)
    core_center = (0.0, 15.0, 4.2)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=2.3, location=core_center)
    core = bpy.context.active_object
    wf = core.modifiers.new("Wireframe", "WIREFRAME")
    wf.thickness = 0.045
    core.data.materials.append(mat_cyan)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=core_center)
    inner = bpy.context.active_object
    inner.data.materials.append(mat_amber)

    # Floating synaptic spheres orbiting in 3D space
    for i in range(28):
        ang = i * 0.85
        r = 3.2 + (i % 4) * 1.1
        z = 1.6 + (i % 7) * 0.95
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.14 + (i % 3) * 0.05,
            location=(math.cos(ang) * r, 15.0 + math.sin(ang) * r, z),
        )
        bpy.context.active_object.data.materials.append(mat_amber if i % 3 == 0 else mat_cyan)

    gp_ok = try_add_grease_pencil_halo(core_center, 3.6, (0.0, 0.9, 1.0))

    add_area_light("KeyCyan", (0.0, 10.0, 9.5), (15, 0, 0), (0.2, 0.85, 1.0), 420.0, 6.0)
    add_area_light("RimAmber", (0.0, 22.0, 6.0), (-30, 0, 0), (1.0, 0.55, 0.2), 550.0, 5.0)
    add_camera(loc=(0.0, -5.5, 2.3), target=(0.0, 15.0, 4.0), lens=28.0, fstop=2.4)

    blend_path = out_dir / "source_blend" / "scene_02_neural_cathedral.blend"
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    png_path = out_dir / "plate_02_neural_cathedral.png"
    bpy.context.scene.render.filepath = str(png_path)
    bpy.ops.render.render(write_still=True)
    return {
        "scene": "SCENE-02",
        "plate": str(png_path.name),
        "blend": str(blend_path.name),
        "grease_pencil_verified": gp_ok,
        "render_seconds": round(time.time() - t0, 2),
    }


def build_scene_03_protein_chess(out_dir: Path) -> dict:
    """Scene 3: Dramatic Macro Chiaroscuro — Sculpted 3D Chess King & Glowing Folded Protein Ribbon."""
    t0 = time.time()
    clear_scene()
    setup_render(1920, 1080, samples=24, transparent=False)
    make_world((0.02, 0.025, 0.038), strength=0.20)

    mat_table = make_material("SlateTable", (0.02, 0.025, 0.032), metallic=0.25, roughness=0.12)
    mat_chess = make_material("ObsidianKing", (0.04, 0.05, 0.07), metallic=0.85, roughness=0.16)
    mat_gold = make_material("GoldAccent", (0.95, 0.62, 0.20), metallic=0.92, roughness=0.18, emission_color=(1.0, 0.55, 0.15), emission_strength=1.2)
    mat_prot_c = make_material("ProteinCyan", (0.0, 0.88, 1.0), metallic=0.2, roughness=0.15, emission_color=(0.0, 0.85, 1.0), emission_strength=4.5)
    mat_prot_a = make_material("ProteinAmber", (1.0, 0.5, 0.15), metallic=0.2, roughness=0.15, emission_color=(1.0, 0.48, 0.14), emission_strength=4.0)

    # Reflective slate studio tabletop
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(mat_table)

    # LEFT: Sculpted 3D Chess King (tilted dramatically as if checkmated in slow motion)
    king_parts = [
        ("cyl", (0, 0, 0.18), (0.65, 0.65, 0.18), mat_chess),
        ("cyl", (0, 0, 0.45), (0.48, 0.48, 0.14), mat_gold),
        ("cone", (0, 0, 1.20), (0.42, 0.42, 0.72), mat_chess),
        ("torus", (0, 0, 1.88), (0.42, 0.42, 0.42), mat_gold),
        ("cone", (0, 0, 2.28), (0.36, 0.36, 0.36), mat_chess),
        ("cube", (0, 0, 2.86), (0.08, 0.08, 0.28), mat_gold),
        ("cube", (0, 0, 2.90), (0.22, 0.08, 0.07), mat_gold),
    ]
    king_parent = bpy.data.objects.new("ChessKing", None)
    king_parent.location = (-2.1, 0.2, 0.0)
    king_parent.rotation_euler = (math.radians(8), math.radians(-14), math.radians(18))
    bpy.context.collection.objects.link(king_parent)

    for kind, loc, sc, mat in king_parts:
        if kind == "cyl":
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, location=loc)
        elif kind == "cone":
            bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=1.0, radius2=0.55, location=loc)
        elif kind == "torus":
            bpy.ops.mesh.primitive_torus_add(major_radius=0.85, minor_radius=0.22, location=loc)
        else:
            bpy.ops.mesh.primitive_cube_add(size=2.0, location=loc)
        obj = bpy.context.active_object
        obj.scale = sc
        obj.data.materials.append(mat)
        obj.parent = king_parent

    # RIGHT: 3D Folded Protein Ribbon Sculpture suspended in laboratory light
    px, py, pz = 1.85, 0.0, 1.85
    for i in range(44):
        u = i / 43.0
        t_ang = u * math.tau * 3.0
        rx = px + math.cos(t_ang) * (0.95 + 0.35 * math.sin(u * math.pi * 2))
        ry = py + math.sin(t_ang) * (0.95 + 0.35 * math.cos(u * math.pi * 3))
        rz = 0.55 + u * 2.55 + 0.28 * math.sin(t_ang * 1.5)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.19, location=(rx, ry, rz))
        bpy.context.active_object.data.materials.append(mat_prot_c if i % 4 != 0 else mat_prot_a)

    # Dramatic museum chiaroscuro lighting
    add_area_light("WarmKey", (-5.0, -3.5, 4.8), (48, 0, -52), (1.0, 0.72, 0.42), 260.0, 3.2)
    add_area_light("CoolRim", (5.2, 2.8, 4.2), (55, 0, 128), (0.15, 0.85, 1.0), 310.0, 3.5)
    add_camera(loc=(0.0, -6.2, 2.15), target=(0.0, 0.0, 1.55), lens=48.0, fstop=2.2)

    blend_path = out_dir / "source_blend" / "scene_03_protein_chess.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    png_path = out_dir / "plate_03_protein_chess.png"
    bpy.context.scene.render.filepath = str(png_path)
    bpy.ops.render.render(write_still=True)
    return {
        "scene": "SCENE-03",
        "plate": str(png_path.name),
        "blend": str(blend_path.name),
        "render_seconds": round(time.time() - t0, 2),
    }


def build_scene_05_orbital_nexus(out_dir: Path) -> dict:
    """Scene 5: Transparent RGBA 3D Holographic Orbital Nexus for 2.5D Megacity Compositing."""
    t0 = time.time()
    clear_scene()
    setup_render(1920, 1080, samples=20, transparent=True)
    make_world((0.0, 0.0, 0.0), strength=0.0)

    mat_metal = make_material("GyroMetal", (0.12, 0.18, 0.28), metallic=0.92, roughness=0.18)
    mat_cyan = make_material("NexusCyan", (0.0, 0.92, 1.0), emission_color=(0.0, 0.90, 1.0), emission_strength=10.0)
    mat_gold = make_material("NexusGold", (1.0, 0.62, 0.18), emission_color=(1.0, 0.58, 0.18), emission_strength=9.0)

    center = (0.0, 0.0, 0.5)
    ring_specs = [
        (2.4, 0.06, (25, 18, 0), mat_cyan),
        (1.85, 0.08, (-40, 32, 15), mat_metal),
        (1.42, 0.05, (62, -25, 40), mat_gold),
        (0.98, 0.04, (-18, -55, 10), mat_cyan),
    ]
    for mr, minr, rot, mat in ring_specs:
        bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=20, major_radius=mr, minor_radius=minr, location=center)
        obj = bpy.context.active_object
        obj.rotation_euler = tuple(math.radians(a) for a in rot)
        obj.data.materials.append(mat)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.58, location=center)
    bpy.context.active_object.data.materials.append(mat_cyan)

    add_area_light("TopGlow", (0.0, -4.0, 5.0), (50, 0, 0), (0.6, 0.9, 1.0), 220.0, 4.0)
    add_camera(loc=(0.0, -7.2, 0.3), target=center, lens=42.0, fstop=4.0)

    blend_path = out_dir / "source_blend" / "scene_05_orbital_nexus.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    png_path = out_dir / "plate_05_orbital_nexus.png"
    bpy.context.scene.render.filepath = str(png_path)
    bpy.ops.render.render(write_still=True)
    return {
        "scene": "SCENE-05",
        "plate": str(png_path.name),
        "blend": str(blend_path.name),
        "render_seconds": round(time.time() - t0, 2),
    }


def build_scene_07_crimson_monolith(out_dir: Path) -> dict:
    """Scene 7: Dramatic Noir 3D Obsidian Monolith with Glowing Crimson Aperture & Lone Human Scale."""
    t0 = time.time()
    clear_scene()
    setup_render(1920, 1080, samples=24, transparent=False)
    make_world((0.03, 0.008, 0.010), strength=0.22)

    mat_water = make_material("DarkBasaltWater", (0.015, 0.012, 0.016), metallic=0.4, roughness=0.09)
    mat_mono = make_material("ObsidianMonolith", (0.02, 0.022, 0.028), metallic=0.72, roughness=0.22)
    mat_crimson = make_material("CrimsonEye", (1.0, 0.08, 0.06), emission_color=(1.0, 0.08, 0.06), emission_strength=18.0)
    mat_sil = make_material("HumanSilhouette", (0.01, 0.01, 0.015), metallic=0.0, roughness=0.8)

    # Reflective dark floor
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 12, 0))
    bpy.context.active_object.data.materials.append(mat_water)

    # Towering central obsidian monolith
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 13.0, 6.2))
    mono = bpy.context.active_object
    mono.scale = (2.2, 0.9, 6.2)
    mono.data.materials.append(mat_mono)

    # Glowing crimson AI aperture embedded in monolith
    bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=20, major_radius=1.05, minor_radius=0.11, location=(0.0, 12.05, 7.6))
    ring = bpy.context.active_object
    ring.rotation_euler = (math.radians(90), 0, 0)
    ring.data.materials.append(mat_crimson)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.38, location=(0.0, 12.05, 7.6))
    bpy.context.active_object.data.materials.append(mat_crimson)

    # Flanking fractured basalt shards for dramatic depth
    for sx, sy, sh, rotz in [(-5.8, 10.5, 3.6, 22), (5.5, 11.2, 4.1, -18), (-8.5, 15.0, 5.2, 35), (8.2, 16.0, 4.8, -28)]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, sy, sh * 0.5))
        sh_obj = bpy.context.active_object
        sh_obj.scale = (1.1, 0.8, sh * 0.5)
        sh_obj.rotation_euler = (math.radians(8), math.radians(-10 if sx < 0 else 10), math.radians(rotz))
        sh_obj.data.materials.append(mat_mono)

    # Tiny lone human silhouette standing in foreground facing monolith
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=1.15, location=(0.0, 3.2, 0.65))
    bpy.context.active_object.data.materials.append(mat_sil)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(0.0, 3.2, 1.42))
    bpy.context.active_object.data.materials.append(mat_sil)

    add_area_light("CrimsonKey", (0.0, 10.0, 8.2), (65, 0, 0), (1.0, 0.14, 0.10), 680.0, 3.5)
    add_area_light("ColdBackRim", (0.0, 17.0, 9.5), (-45, 0, 0), (0.25, 0.45, 0.75), 320.0, 6.0)
    add_camera(loc=(0.0, -1.8, 1.35), target=(0.0, 12.5, 5.2), lens=24.0, fstop=2.2)

    blend_path = out_dir / "source_blend" / "scene_07_crimson_monolith.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    png_path = out_dir / "plate_07_crimson_monolith.png"
    bpy.context.scene.render.filepath = str(png_path)
    bpy.ops.render.render(write_still=True)
    return {
        "scene": "SCENE-07",
        "plate": str(png_path.name),
        "blend": str(blend_path.name),
        "render_seconds": round(time.time() - t0, 2),
    }


def main() -> int:
    argv = sys.argv
    out_dir = Path(argv[argv.index("--") + 1]) if "--" in argv else Path("build/blender_plates")
    out_dir.mkdir(parents=True, exist_ok=True)

    results = [
        build_scene_02_neural_cathedral(out_dir),
        build_scene_03_protein_chess(out_dir),
        build_scene_05_orbital_nexus(out_dir),
        build_scene_07_crimson_monolith(out_dir),
    ]
    evidence = {
        "engine": "Blender Headless Cycles CPU + Grease Pencil",
        "blender_version": bpy.app.version_string,
        "plates_rendered": len(results),
        "scenes": results,
    }
    (out_dir / "blender_evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(f"[BlenderStudio] Rendered {len(results)} Cycles 3D plates on Blender {bpy.app.version_string}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
