import bpy
import json
import math
import os
import sys
import time
import warnings
from mathutils import Vector

warnings.filterwarnings("ignore", category=DeprecationWarning)  # Blender 5.x use_nodes uyarıları günlüğü kirletmesin

args = sys.argv[sys.argv.index("--") + 1:]
folder = args[0]
duration = float(args[1])
pose = (args[2] if len(args) > 2 else "anlatiyor") or "anlatiyor"
motion = (args[3] if len(args) > 3 else "") or ("el_salla" if pose == "selam" else "konusma")
camera_mode = (args[4] if len(args) > 4 else "yavas_gecis") or "yavas_gecis"

cfg = {}
if len(args) > 5 and args[5] and os.path.isfile(args[5]):
    try:
        with open(args[5], encoding="utf-8") as f:
            cfg = json.load(f) or {}
    except Exception:
        cfg = {}

pose = str(cfg.get("poz") or pose or "anlatiyor")
motion = str(cfg.get("hareket") or motion or ("el_salla" if pose == "selam" else "konusma"))
camera_mode = str(cfg.get("kamera") or camera_mode or "yavas_gecis")
karakter_turu = str(cfg.get("karakter_turu") or "3d_robot")
maskot_png = str(cfg.get("maskot_png") or "")
isik_modu = str(cfg.get("isik_modu") or "studyo")
arka_plan = str(cfg.get("arka_plan") or "seffaf")
dekor = str(cfg.get("dekor") or "yok")
isik_siddet = max(0.3, min(2.5, float(cfg.get("isik_siddet") or 1.0)))
kamera_lens = max(28.0, min(90.0, float(cfg.get("kamera_lens") or 54.0)))
kamera_hiz = max(0.3, min(2.5, float(cfg.get("kamera_hiz") or 1.0)))
tek_kare = bool(cfg.get("tek_kare", False))
res_w = max(256, min(1280, int(cfg.get("genislik") or 512)))
res_h = max(256, min(1280, int(cfg.get("yukseklik") or 512)))
ornek = max(4, min(64, int(cfg.get("ornek") or 16)))
zaman_siniri = float(cfg.get("zaman_siniri") or 0)
# Ağız/konuşma zarfı: kare başına 0..1 (24 fps). Yoksa "konusma" hareketinde hece ritminde yapay zarf.
agiz_zarf = [max(0.0, min(1.0, float(x))) for x in (cfg.get("agiz_zarf") or [])][:2000]
# Rhubarb vizemleri (isteğe bağlı): kare başına [genişlik, açıklık]; varsa genlik zarfı yerine ağız şeklini sürer
agiz_vizem = [(float(v[0]), float(v[1])) for v in (cfg.get("agiz_vizem") or [])][:2000]


def _renk_coz(val, varsayilan):
    if isinstance(val, str) and val.strip().startswith("#"):
        h = val.strip().lstrip("#")
        if len(h) == 6:
            try:
                return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)
            except ValueError:
                return varsayilan
    if isinstance(val, (list, tuple)) and len(val) >= 3:
        try:
            r, g, b = float(val[0]), float(val[1]), float(val[2])
            if max(r, g, b) > 1.0:
                r, g, b = r / 255.0, g / 255.0, b / 255.0
            return (max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))
        except (ValueError, TypeError):
            return varsayilan
    return varsayilan


bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
scene = bpy.context.scene
try:
    scene.render.engine = "BLENDER_EEVEE"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE_NEXT"

if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples = ornek

scene.render.film_transparent = (arka_plan == "seffaf")
scene.render.resolution_x, scene.render.resolution_y = res_w, res_h
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA" if arka_plan == "seffaf" else "RGB"
scene.render.image_settings.compression = 15
scene.frame_end = max(2, math.ceil(duration * 24))
if not agiz_zarf and motion == "konusma" and pose not in ("saskin", "kutluyor"):
    # Hece ritmi (~4 hece/sn) x yavaş vurgu dalgası: ağız sürekli açılıp kapanır, hiç donmaz
    agiz_zarf = [abs(math.sin(f * 0.52)) * (0.55 + 0.45 * math.sin(f * 0.13)) for f in range(scene.frame_end + 1)]


def zarf(frame):
    if not agiz_zarf:
        return 0.0
    return agiz_zarf[min(len(agiz_zarf) - 1, max(0, frame - 1))]


def make_mat(name, color, roughness=0.30, metallic=0.10, emission=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    if getattr(mat, "node_tree", None):
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*color, 1.0)
            if "Roughness" in bsdf.inputs:
                bsdf.inputs["Roughness"].default_value = roughness
            if "Metallic" in bsdf.inputs:
                bsdf.inputs["Metallic"].default_value = metallic
            if coat > 0.0 and "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = coat
            if emission > 0.0 and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
                bsdf.inputs["Emission Strength"].default_value = emission
    mat.diffuse_color = (*color, 1.0)
    return mat


def add_joint(name, location, parent=None, rot=(0, 0, 0)):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location, rotation=rot)
    j = bpy.context.object
    j.name = name
    if parent is not None:
        j.parent = parent
    return j


def add_mesh(name, shape, location, scale, mat, parent=None, rot=(0, 0, 0), subsurf=0, minor=0.11):
    if shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=20, location=location, rotation=rot)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, location=location, rotation=rot)
    elif shape == "torus":
        bpy.ops.mesh.primitive_torus_add(
            major_segments=48, minor_segments=18,
            major_radius=0.50, minor_radius=minor,
            location=location, rotation=rot,
        )
    elif shape == "cube":
        bpy.ops.mesh.primitive_cube_add(location=location, rotation=rot)
    elif shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=2.0, location=location, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=1.0, radius2=0.14, depth=1.5, location=location, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    if subsurf > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
    if shape != "plane":
        bpy.ops.object.shade_smooth()
    if parent is not None:
        obj.parent = parent
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


# ── Arka Plan Dünyası & Stüdyo Zemini ──
if arka_plan != "seffaf":
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    palet_arka = {
        "studyo_koyu": ((0.03, 0.05, 0.10), 1.0, (0.06, 0.09, 0.16), 0.35),
        "studyo_krem": ((0.94, 0.89, 0.80), 1.1, (0.90, 0.84, 0.74), 0.55),
        "neon_oda": ((0.03, 0.015, 0.08), 1.0, (0.05, 0.02, 0.12), 0.18),
        "uzay": ((0.008, 0.012, 0.035), 0.8, (0.015, 0.02, 0.05), 0.25),
    }
    bg_col, bg_str, floor_col, floor_rough = palet_arka.get(arka_plan, palet_arka["studyo_koyu"])
    if bg_node:
        bg_node.inputs["Color"].default_value = (*bg_col, 1.0)
        bg_node.inputs["Strength"].default_value = bg_str
    m_floor = make_mat("StudyoZemin", floor_col, roughness=floor_rough, metallic=0.12, coat=0.2)
    add_mesh("Zemin", "plane", (0, 0, -0.02), (9.0, 9.0, 1.0), m_floor)
    m_wall = make_mat("StudyoDuvar", bg_col, roughness=0.75, metallic=0.05)
    add_mesh("ArkaDuvar", "plane", (0, 4.2, 3.6), (9.0, 6.0, 1.0), m_wall, rot=(math.pi / 2, 0, 0))


# ── Seçili Karakterin Kurulumu ──
root = add_joint("Root", (0, 0, 0))
pelvis = add_joint("Pelvis", (0, 0, 0.78), parent=root)

if karakter_turu == "maskot_sahne" and maskot_png and os.path.isfile(maskot_png):
    # Seçili kullanıcının kendi maskot PNG'si: şeffaf alfa düzlemi + 3B stüdyo ışığı + yumuşak canlı animasyon
    img = bpy.data.images.load(maskot_png)
    iw, ih = max(1, img.size[0]), max(1, img.size[1])
    oran = iw / float(ih)
    kart_h = 2.75
    kart_w = min(2.9, max(1.4, kart_h * oran))

    mat_m = bpy.data.materials.new("SeciliMaskotMat")
    mat_m.use_nodes = True
    nt = mat_m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    # Hafif 3B ışık tepkisi + kendi parlaklığı dengeli (koyu sahnede bile net okunur)
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.42
    if "Emission Color" in bsdf.inputs and "Emission Strength" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.32
    if hasattr(mat_m, "blend_method"):
        mat_m.blend_method = "BLEND"

    kart_kok = add_joint("MaskotKartKok", (0, 0, 0.72), parent=pelvis)
    add_mesh(
        "MaskotDuzlem", "plane", (0, 0, 0.30),
        (kart_w * 0.5, kart_h * 0.5, 1.0), mat_m,
        parent=kart_kok, rot=(math.pi / 2, 0, 0),
    )

    step = 4
    for frame in range(1, scene.frame_end + step, step):
        t = (frame / 10.0) * kamera_hiz
        if motion == "zipla" or pose == "kutluyor":
            pelvis.location.z = 0.78 + abs(math.sin(t * 1.15)) * 0.24
            kart_kok.rotation_euler = (0.03 * math.sin(t * 1.15), 0.07 * math.sin(t * 1.15), 0.0)
        elif motion == "el_salla" or pose == "selam":
            pelvis.location.z = 0.78 + math.sin(t * 0.8) * 0.05
            kart_kok.rotation_euler = (0.02, 0.10 * math.sin(t * 1.6), 0.06 * math.sin(t * 0.9))
        elif motion == "bas_salla":
            pelvis.location.z = 0.78 + math.sin(t * 0.7) * 0.04
            kart_kok.rotation_euler = (0.09 * math.sin(t * 1.4), 0.02 * math.sin(t * 0.6), 0.0)
        elif motion == "sabit":
            pelvis.location.z = 0.78 + math.sin(t * 0.35) * 0.018
            kart_kok.rotation_euler = (0.0, 0.0, 0.0)
        else:  # konusma / anlatiyor
            pelvis.location.z = 0.78 + math.sin(t * 0.75) * 0.045
            kart_kok.rotation_euler = (0.025 * math.sin(t * 1.1), 0.045 * math.sin(t * 0.75), 0.03 * math.sin(t * 0.5))
        pelvis.keyframe_insert("location", frame=frame)
        kart_kok.keyframe_insert("rotation_euler", frame=frame)
    if agiz_zarf:
        # Tek PNG'de ağız yok: konuşma genliğiyle hafif esneme (squash & stretch)
        for frame in range(1, scene.frame_end + 1, 2):
            e = zarf(frame)
            kart_kok.scale = (1.0 - 0.025 * e, 1.0, 1.0 + 0.045 * e)
            kart_kok.keyframe_insert("scale", frame=frame)
else:
    # ── 3B EKLEM İSKELETLİ ROBOT MASKOT (renkleri prompt ile özelleştirilebilir!) ──
    c_white = _renk_coz(cfg.get("govde_renk"), (0.97, 0.98, 0.98))
    c_teal = _renk_coz(cfg.get("vurgu_renk"), (0.14, 0.62, 0.58))
    c_teal_dark = (c_teal[0] * 0.55, c_teal[1] * 0.65, c_teal[2] * 0.68)
    c_scarf = _renk_coz(cfg.get("atki_renk"), (0.85, 0.66, 0.22))
    c_eye = _renk_coz(cfg.get("goz_renk"), (0.12, 0.84, 0.80))

    m_white = make_mat("Beyaz", c_white, roughness=0.34, metallic=0.04, coat=0.15)
    m_teal = make_mat("Teal", c_teal, roughness=0.28, metallic=0.14, coat=0.30)
    m_teal_dark = make_mat("TealKoyu", c_teal_dark, roughness=0.30, metallic=0.22, coat=0.25)
    m_scarf = make_mat("Atki", c_scarf, roughness=0.70, metallic=0.0)
    m_ear_in = make_mat("IcKulak", (0.94, 0.62, 0.60), roughness=0.58, metallic=0.0)
    m_cheek = make_mat("Yanak", (0.97, 0.60, 0.60), roughness=0.62, metallic=0.0)
    m_eye_rim = make_mat("GozCerceve", (0.04, 0.08, 0.10), roughness=0.10, metallic=0.15, coat=0.7)
    m_eye_iris = make_mat("GozIris", c_eye, roughness=0.08, metallic=0.0, emission=1.6)
    m_eye_pupil = make_mat("GozBebek", (0.015, 0.06, 0.08), roughness=0.04, metallic=0.05, coat=0.95)
    m_glint = make_mat("Parilti", (1.0, 1.0, 1.0), roughness=0.02, metallic=0.0, emission=5.0)
    m_nose = make_mat("Burun", (0.08, 0.10, 0.12), roughness=0.22, metallic=0.1)
    m_tongue = make_mat("Dil", (0.94, 0.48, 0.50), roughness=0.45, metallic=0.0)
    m_metal = make_mat("Metal", (0.42, 0.50, 0.56), roughness=0.28, metallic=0.70)
    m_bulb = make_mat("Ampul", (1.0, 0.86, 0.34), roughness=0.12, metallic=0.0, emission=4.2)
    m_orange = make_mat("TuruncuTop", (0.96, 0.48, 0.28), roughness=0.25, metallic=0.05, emission=0.8)

    torso = add_joint("Torso", (0, 0, 0.26), parent=pelvis)
    neck = add_joint("Neck", (0, 0, 0.58), parent=torso)
    head = add_joint("Head", (0, 0, 0.72), parent=neck)

    add_mesh("GovdeBeyaz", "sphere", (0, 0, 0.06), (0.66, 0.52, 0.62), m_white, parent=torso)
    add_mesh("KalcaBand", "torus", (0, 0, -0.34), (1.16, 0.94, 0.85), m_teal, parent=torso)
    for sign in (-1, 1):
        add_mesh(f"TulumYan_{sign}", "sphere", (sign * 0.50, -0.02, -0.02), (0.20, 0.38, 0.44), m_teal, parent=torso)

    add_mesh("AtkiBoyun", "torus", (0, 0, 0.52), (1.18, 0.98, 0.82), m_scarf, parent=torso)
    add_mesh("AtkiOnUcgen", "cone", (0, -0.44, 0.28), (0.48, 0.16, 0.34), m_scarf, parent=torso, rot=(math.pi, 0, 0), subsurf=2)
    add_mesh("AtkiKuyruk", "cube", (0.56, 0.18, 0.06), (0.20, 0.08, 0.34), m_scarf, parent=torso, rot=(0.2, 0.15, -0.45), subsurf=2)

    for sign in (-1, 1):
        hip = add_joint(f"Hip_{sign}", (sign * 0.32, 0, -0.14), parent=pelvis)
        add_mesh(f"UstBacak_{sign}", "cylinder", (0, 0, -0.18), (0.19, 0.18, 0.18), m_white, parent=hip)
        add_mesh(f"BacakSerit_{sign}", "cylinder", (0, 0, -0.22), (0.20, 0.19, 0.055), m_teal, parent=hip)
        knee = add_joint(f"Knee_{sign}", (0, 0, -0.34), parent=hip)
        add_mesh(f"AltBacak_{sign}", "cylinder", (0, 0, -0.12), (0.17, 0.17, 0.12), m_white, parent=knee)
        ankle = add_joint(f"Ankle_{sign}", (0, 0, -0.24), parent=knee)
        add_mesh(f"Ayakkabi_{sign}", "sphere", (0, -0.07, -0.02), (0.22, 0.28, 0.12), m_teal, parent=ankle)

    add_mesh("KafaBeyaz", "sphere", (0, 0, 0), (1.02, 0.82, 0.80), m_white, parent=head)
    add_mesh("AlinYamasi", "sphere", (0, -0.22, 0.56), (0.36, 0.50, 0.30), m_teal, parent=head)
    add_mesh("AntenSap", "cylinder", (0, 0, 0.88), (0.04, 0.04, 0.16), m_metal, parent=head)
    add_mesh("AmpulDuy", "cylinder", (0, 0, 1.06), (0.095, 0.095, 0.055), m_metal, parent=head)
    add_mesh("AmpulCam", "sphere", (0, 0, 1.24), (0.17, 0.17, 0.18), m_bulb, parent=head)
    add_mesh("YanAntenSap", "cylinder", (-0.88, 0.0, 0.88), (0.032, 0.032, 0.22), m_teal_dark, parent=head, rot=(0, -0.75, 0))
    add_mesh("YanAntenTop", "sphere", (-1.03, 0.0, 1.03), (0.12, 0.12, 0.12), m_orange, parent=head)

    for sign in (-1, 1):
        add_mesh(f"KulakDis_{sign}", "cone", (sign * 0.66, 0.0, 0.74), (0.36, 0.22, 0.36), m_teal, parent=head, rot=(0.04, -sign * 0.32, 0), subsurf=2)
        add_mesh(f"KulakIc_{sign}", "cone", (sign * 0.65, -0.10, 0.71), (0.21, 0.12, 0.23), m_ear_in, parent=head, rot=(0.04, -sign * 0.32, 0), subsurf=2)
        add_mesh(f"YanPlaka_{sign}", "sphere", (sign * 0.90, -0.02, -0.16), (0.20, 0.34, 0.38), m_teal, parent=head)
        add_mesh(f"Kulaklik_{sign}", "sphere", (sign * 1.02, 0.0, -0.12), (0.11, 0.20, 0.22), m_teal_dark, parent=head)

    add_mesh("Burun", "sphere", (0, -0.82, -0.18), (0.085, 0.055, 0.058), m_nose, parent=head)
    if pose == "saskin":
        add_mesh("AgizSaskin", "sphere", (0, -0.78, -0.35), (0.10, 0.06, 0.12), m_eye_rim, parent=head)
    elif pose in ("selam", "kutluyor"):
        add_mesh("AgizIc", "sphere", (0, -0.78, -0.34), (0.15, 0.06, 0.10), m_eye_rim, parent=head)
        add_mesh("Dil", "sphere", (0, -0.81, -0.38), (0.09, 0.04, 0.055), m_tongue, parent=head)
    elif agiz_zarf:
        # Konuşan ağız: genliğe göre açılıp kapanan koyu ağız + dil (ses zarfı ile dudak senkronu)
        m_agiz = make_mat("AgizIcMat", (0.045, 0.012, 0.025), roughness=0.65, metallic=0.0)  # mat: parlama yapmasın
        agiz = add_joint("AgizKok", (0, -0.755, -0.35), parent=head)
        add_mesh("AgizIc", "sphere", (0, 0, 0), (0.17, 0.06, 0.12), m_agiz, parent=agiz)
        add_mesh("Dil", "sphere", (0, -0.03, -0.06), (0.10, 0.04, 0.05), m_tongue, parent=agiz)
        for frame in range(1, scene.frame_end + 1):
            if agiz_vizem:
                gx, gz = agiz_vizem[min(len(agiz_vizem) - 1, frame - 1)]
                agiz.scale = (gx, 1.0, 0.12 + 0.88 * gz)
            else:
                agiz.scale = (0.85 + 0.25 * zarf(frame), 1.0, 0.12 + 0.88 * zarf(frame))
            agiz.keyframe_insert("scale", frame=frame)
    else:
        for dx, dz in ((-0.09, -0.30), (-0.04, -0.33), (0.0, -0.29), (0.04, -0.33), (0.09, -0.30)):
            add_mesh("AgizNokta", "sphere", (dx, -0.80, dz), (0.036, 0.03, 0.03), m_nose, parent=head)

    eye_groups = []
    for sign in (-1, 1):
        add_mesh(f"Yanak_{sign}", "sphere", (sign * 0.62, -0.66, -0.28), (0.15, 0.05, 0.08), m_cheek, parent=head)
        eye_root = add_joint(f"GozKok_{sign}", (sign * 0.40, -0.70, -0.02), parent=head)
        add_mesh(f"GozCerceve_{sign}", "sphere", (0, 0, 0), (0.27, 0.12, 0.28), m_eye_rim, parent=eye_root)
        add_mesh(f"GozIris_{sign}", "sphere", (0, -0.055, -0.01), (0.23, 0.10, 0.24), m_eye_iris, parent=eye_root)
        add_mesh(f"GozBebek_{sign}", "sphere", (0, -0.10, 0.02), (0.175, 0.08, 0.185), m_eye_pupil, parent=eye_root)
        add_mesh(f"Parilti1_{sign}", "sphere", (-0.06, -0.165, 0.08), (0.062, 0.03, 0.062), m_glint, parent=eye_root)
        add_mesh(f"Parilti2_{sign}", "sphere", (0.06, -0.162, -0.06), (0.028, 0.02, 0.028), m_glint, parent=eye_root)
        eye_groups.append(eye_root)

    arm_rigs = {}
    for sign in (-1, 1):
        shoulder = add_joint(f"Shoulder_{sign}", (sign * 0.62, -0.02, 0.34), parent=torso)
        add_mesh(f"OmuzTop_{sign}", "sphere", (0, 0, 0), (0.16, 0.16, 0.16), m_teal, parent=shoulder)
        add_mesh(f"UstKol_{sign}", "cylinder", (0, 0, -0.17), (0.15, 0.14, 0.16), m_white, parent=shoulder)
        add_mesh(f"KolSerit_{sign}", "cylinder", (0, 0, -0.10), (0.155, 0.145, 0.045), m_teal, parent=shoulder)
        elbow = add_joint(f"Elbow_{sign}", (0, 0, -0.32), parent=shoulder)
        add_mesh(f"DirsekTop_{sign}", "sphere", (0, 0, 0), (0.145, 0.14, 0.145), m_white, parent=elbow)
        add_mesh(f"OnKol_{sign}", "cylinder", (0, 0, -0.13), (0.14, 0.13, 0.13), m_white, parent=elbow)
        wrist = add_joint(f"Wrist_{sign}", (0, 0, -0.26), parent=elbow)
        add_mesh(f"BilekBant_{sign}", "cylinder", (0, 0, 0.01), (0.148, 0.14, 0.035), m_teal_dark, parent=wrist)
        add_mesh(f"El_{sign}", "sphere", (0, -0.02, -0.10), (0.16, 0.13, 0.16), m_teal, parent=wrist)
        add_mesh(f"Basparmak_{sign}", "sphere", (-sign * 0.13, -0.04, -0.06), (0.065, 0.06, 0.085), m_teal, parent=wrist, rot=(0, sign * 0.5, 0))
        arm_rigs[sign] = (shoulder, elbow, wrist)

    sh_l, el_l, wr_l = arm_rigs[-1]
    sh_r, el_r, wr_r = arm_rigs[1]

    step = 6
    for frame in range(1, scene.frame_end + step, step):
        t = (frame / 10.0) * kamera_hiz
        if motion == "zipla" or pose == "kutluyor":
            pelvis.location.z = 0.78 + abs(math.sin(t * 1.0)) * 0.18
        elif motion == "sabit":
            pelvis.location.z = 0.78 + math.sin(t * 0.35) * 0.015
        else:
            pelvis.location.z = 0.78 + math.sin(t * 0.6) * 0.035
        pelvis.keyframe_insert("location", frame=frame)

        torso.rotation_euler = (0.02 * math.sin(t * 0.8), 0.03 * math.sin(t * 0.5), 0.0)
        torso.keyframe_insert("rotation_euler", frame=frame)

        if pose == "dusunuyor":
            neck.rotation_euler = (0.08 + 0.04 * math.sin(t), 0.14, 0.10)
        elif pose == "saskin":
            neck.rotation_euler = (-0.08 + 0.03 * math.sin(t * 1.4), 0.0, 0.0)
        elif motion == "bas_salla":
            neck.rotation_euler = (0.14 * math.sin(t * 1.2), 0.0, 0.0)
        else:
            neck.rotation_euler = (0.04 * math.sin(t * 1.3), 0.05 * math.sin(t * 0.7), 0.04 * math.sin(t * 0.6))
        neck.keyframe_insert("rotation_euler", frame=frame)

        if motion == "el_salla" or pose == "selam":
            sh_r.rotation_euler = (-0.15, -1.75, 0.0)
            el_r.rotation_euler = (0.0, -0.55 - 0.35 * math.sin(t * 2.0), 0.0)
            wr_r.rotation_euler = (0.0, -0.25 * math.sin(t * 2.0), 0.0)
            sh_l.rotation_euler = (0.0, 0.42, 0.0)
            el_l.rotation_euler = (0.0, -0.45, 0.0)
            wr_l.rotation_euler = (0.0, 0.0, 0.0)
        elif pose == "kutluyor" or motion == "zipla":
            sh_r.rotation_euler = (-0.2, -2.15 - 0.18 * math.sin(t * 1.8), 0.0)
            el_r.rotation_euler = (0.0, -0.25, 0.0)
            wr_r.rotation_euler = (0.0, 0.15 * math.sin(t * 1.8), 0.0)
            sh_l.rotation_euler = (-0.2, 2.15 + 0.18 * math.sin(t * 1.8), 0.0)
            el_l.rotation_euler = (0.0, 0.25, 0.0)
            wr_l.rotation_euler = (0.0, -0.15 * math.sin(t * 1.8), 0.0)
        elif pose == "dusunuyor":
            sh_r.rotation_euler = (-0.75, -0.65, 0.0)
            el_r.rotation_euler = (-0.95, 0.35, 0.0)
            wr_r.rotation_euler = (0.0, 0.0, 0.0)
            sh_l.rotation_euler = (0.0, 0.30, 0.0)
            el_l.rotation_euler = (0.0, -0.25, 0.0)
            wr_l.rotation_euler = (0.0, 0.0, 0.0)
        elif pose == "saskin":
            sh_r.rotation_euler = (-0.55, -0.95, 0.0)
            el_r.rotation_euler = (-0.85, -0.35, 0.0)
            wr_r.rotation_euler = (0.0, 0.0, 0.0)
            sh_l.rotation_euler = (-0.55, 0.95, 0.0)
            el_l.rotation_euler = (-0.85, 0.35, 0.0)
            wr_l.rotation_euler = (0.0, 0.0, 0.0)
        else:
            sh_r.rotation_euler = (-0.25, -0.55 - 0.18 * math.sin(t * 1.3), 0.0)
            el_r.rotation_euler = (-0.35, -0.30 - 0.15 * math.sin(t * 1.3), 0.0)
            wr_r.rotation_euler = (0.0, -0.12 * math.sin(t * 1.3), 0.0)
            sh_l.rotation_euler = (-0.12, 0.35 + 0.10 * math.sin(t * 1.1), 0.0)
            el_l.rotation_euler = (-0.20, 0.20, 0.0)
            wr_l.rotation_euler = (0.0, 0.0, 0.0)

        for j in (sh_r, el_r, wr_r, sh_l, el_l, wr_l):
            j.keyframe_insert("rotation_euler", frame=frame)

    for blink_start in range(30, scene.frame_end, 56):
        for eg in eye_groups:
            eg.scale = (1.0, 1.0, 1.0)
            eg.keyframe_insert("scale", frame=blink_start)
            eg.scale = (1.0, 1.0, 0.07)
            eg.keyframe_insert("scale", frame=blink_start + 2)
            eg.scale = (1.0, 1.0, 1.0)
            eg.keyframe_insert("scale", frame=blink_start + 5)


# ── 3B Prosedürel Sahne Dekorları (podyum, neon halka, yıldızlar, stüdyo ışıkları) ──
if dekor == "podyum":
    m_pod = make_mat("Podyum", (0.12, 0.16, 0.24), roughness=0.22, metallic=0.45, coat=0.4)
    m_pod_ring = make_mat("PodyumIsik", _renk_coz(cfg.get("kenar_isik_renk"), (0.15, 0.90, 0.88)), roughness=0.1, emission=1.6)
    add_mesh("PodyumTaban", "cylinder", (0, 0, -0.10), (1.45, 1.45, 0.16), m_pod)
    add_mesh("PodyumHalka", "torus", (0, 0, 0.05), (2.85, 2.85, 1.0), m_pod_ring, minor=0.025)
elif dekor == "neon_halka":
    m_ring = make_mat("NeonHalka", _renk_coz(cfg.get("kenar_isik_renk"), (0.20, 0.92, 1.0)), roughness=0.08, emission=2.2)
    m_ring2 = make_mat("NeonHalka2", _renk_coz(cfg.get("ana_isik_renk"), (1.0, 0.30, 0.72)), roughness=0.08, emission=1.8)
    add_mesh("NeonHalkaAna", "torus", (0, 1.2, 1.85), (3.6, 3.6, 3.6), m_ring, rot=(math.pi / 2, 0, 0), minor=0.012)
    add_mesh("NeonHalkaIc", "torus", (0, 1.5, 1.85), (3.0, 3.0, 3.0), m_ring2, rot=(math.pi / 2, 0.25, 0), minor=0.009)
elif dekor == "yildizlar":
    m_orb1 = make_mat("YildizAltin", (1.0, 0.86, 0.35), roughness=0.1, emission=4.2)
    m_orb2 = make_mat("YildizCyan", (0.30, 0.95, 1.0), roughness=0.1, emission=4.2)
    for idx_o, (ox, oy, oz, r_o) in enumerate((
        (-1.6, 0.8, 2.8, 0.11), (1.7, 0.9, 2.6, 0.13), (-1.4, 1.2, 1.3, 0.09),
        (1.5, 1.1, 1.2, 0.10), (0.0, 1.5, 3.3, 0.12), (-0.9, 1.4, 3.0, 0.08), (0.95, 1.3, 2.9, 0.09),
    )):
        orb = add_mesh(f"Yildiz_{idx_o}", "sphere", (ox, oy, oz), (r_o, r_o, r_o), m_orb1 if idx_o % 2 == 0 else m_orb2)
        for frame in (1, max(2, scene.frame_end // 2), scene.frame_end):
            dy = 0.16 if frame == max(2, scene.frame_end // 2) else 0.0
            orb.location.z = oz + (dy if idx_o % 2 == 0 else -dy)
            orb.keyframe_insert("location", frame=frame)
elif dekor == "studyo_isiklari":
    m_bar1 = make_mat("IsikBar1", _renk_coz(cfg.get("ana_isik_renk"), (0.98, 0.72, 0.30)), roughness=0.1, emission=4.5)
    m_bar2 = make_mat("IsikBar2", _renk_coz(cfg.get("kenar_isik_renk"), (0.25, 0.88, 1.0)), roughness=0.1, emission=4.5)
    add_mesh("StudyoBarSol", "cylinder", (-1.85, 0.85, 1.75), (0.06, 0.06, 1.55), m_bar1, rot=(0, 0.12, 0))
    add_mesh("StudyoBarSag", "cylinder", (1.85, 0.85, 1.75), (0.06, 0.06, 1.55), m_bar2, rot=(0, -0.12, 0))


# ── 3 noktalı stüdyo ışığı (ışık modu ve özel renklerle) ──
def add_light(loc, energy, color, size=5.0):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy, lamp.data.shape, lamp.data.size = energy * isik_siddet, "DISK", size
    lamp.data.color = color
    if hasattr(lamp.data, "use_shadow_jitter"):
        lamp.data.use_shadow_jitter = True  # EEVEE: yumuşak gölge örneklere yayılır, kumlanma kalkar
    lamp.rotation_euler = (Vector((0, 0, 1.8)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
    return lamp


ISIK_PALET = {
    "studyo": ((1.0, 0.98, 0.95), 850, (0.35, 0.95, 0.96), 480, (0.94, 0.96, 1.0), 380),
    "gun_batimi": ((1.0, 0.58, 0.24), 1100, (0.95, 0.36, 0.52), 560, (0.55, 0.62, 1.0), 260),
    "neon": ((0.28, 0.92, 1.0), 1050, (1.0, 0.26, 0.72), 840, (0.55, 0.45, 1.0), 420),
    "dramatik": ((1.0, 0.92, 0.82), 1280, (0.22, 0.72, 1.0), 680, (0.30, 0.35, 0.48), 110),
    "gece": ((0.46, 0.72, 1.0), 780, (0.35, 0.95, 0.90), 620, (0.25, 0.32, 0.55), 210),
    "sicak": ((1.0, 0.82, 0.58), 960, (1.0, 0.70, 0.35), 520, (1.0, 0.92, 0.82), 360),
}
k_col, k_en, r_col, r_en, f_col, f_en = ISIK_PALET.get(isik_modu, ISIK_PALET["studyo"])
k_col = _renk_coz(cfg.get("ana_isik_renk"), k_col)
r_col = _renk_coz(cfg.get("kenar_isik_renk"), r_col)

key_lamp = add_light((2.6, -5.0, 4.8), k_en, k_col, 5.5)
rim_lamp = add_light((-3.2, 2.8, 4.2), r_en, r_col, 4.2)
fill_lamp = add_light((-3.0, -4.2, 2.4), f_en, f_col, 6.0)

if camera_mode == "isik_degisimi" or motion == "isik_degisimi":
    for f, loc, col, en in (
        (1, (-3.4, -4.4, 3.8), (1.0, 0.62, 0.24), 1050 * isik_siddet),
        (max(2, scene.frame_end // 2), (0.0, -5.0, 4.8), (1.0, 0.96, 0.90), 850 * isik_siddet),
        (scene.frame_end, (3.6, -4.2, 4.2), (0.38, 0.78, 1.0), 1100 * isik_siddet),
    ):
        key_lamp.location = loc
        key_lamp.rotation_euler = (Vector((0, 0, 1.8)) - key_lamp.location).to_track_quat("-Z", "Y").to_euler()
        key_lamp.keyframe_insert("location", frame=f)
        key_lamp.keyframe_insert("rotation_euler", frame=f)
        key_lamp.data.color = col
        key_lamp.data.energy = en
        key_lamp.data.keyframe_insert("color", frame=f)
        key_lamp.data.keyframe_insert("energy", frame=f)
elif camera_mode == "isik_yonu":
    fill_lamp.data.energy = 140 * isik_siddet
    rim_lamp.data.energy = 260 * isik_siddet
    for f, loc, en in (
        (1, (-5.2, -3.4, 3.6), 1250 * isik_siddet),
        (max(2, scene.frame_end // 2), (0.0, -5.0, 4.6), 950 * isik_siddet),
        (scene.frame_end, (5.2, -3.4, 3.6), 1250 * isik_siddet),
    ):
        key_lamp.location = loc
        key_lamp.rotation_euler = (Vector((0, 0, 1.8)) - key_lamp.location).to_track_quat("-Z", "Y").to_euler()
        key_lamp.keyframe_insert("location", frame=f)
        key_lamp.keyframe_insert("rotation_euler", frame=f)
        key_lamp.data.color = k_col
        key_lamp.data.energy = en
        key_lamp.data.keyframe_insert("energy", frame=f)
elif camera_mode == "neon_studyo":
    key_lamp.data.color = _renk_coz(cfg.get("ana_isik_renk"), (0.30, 0.92, 1.0))
    key_lamp.data.energy = 1050 * isik_siddet
    rim_lamp.data.color = _renk_coz(cfg.get("kenar_isik_renk"), (1.0, 0.28, 0.72))
    rim_lamp.data.energy = 820 * isik_siddet
    fill_lamp.data.color = (0.55, 0.45, 1.0)
    fill_lamp.data.energy = 420 * isik_siddet

# ── Kamera ──
bpy.ops.object.camera_add()
scene.camera = bpy.context.object
scene.camera.data.lens = kamera_lens
target = Vector((0, 0, 1.80))
# Kadraj: karakter (yarı genişlik ~1.25, yarı yükseklik ~2.0) her en-boy oranında kenarlara değmeden sığsın
_yari = 18.0 / kamera_lens  # sensör 36 mm, AUTO uyum: uzun kenar
_yari_w = _yari if res_w >= res_h else _yari * res_w / res_h
_yari_h = _yari if res_h >= res_w else _yari * res_h / res_w
_k = max(6.15, max(2.0 / _yari_h, 1.25 / _yari_w) * 1.10) / 6.15


def _cam(x, y, z):
    return (x * _k, y * _k, target.z + (z - target.z) * _k)


def _set_cam(frame, loc):
    scene.camera.location = loc
    scene.camera.rotation_euler = (target - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera.keyframe_insert("location", frame=frame)
    scene.camera.keyframe_insert("rotation_euler", frame=frame)


if camera_mode in ("sabit", "isik_degisimi", "isik_yonu"):
    _set_cam(1, _cam(0.0, -6.15, 2.02))
    _set_cam(scene.frame_end, _cam(0.0, -6.15, 2.02))
elif camera_mode == "yakinlas":
    _set_cam(1, _cam(0.0, -6.45, 2.06))
    _set_cam(scene.frame_end, _cam(0.0, -5.55, 1.94))
elif camera_mode == "uzaklas":
    _set_cam(1, _cam(0.0, -5.55, 1.94))
    _set_cam(scene.frame_end, _cam(0.0, -6.45, 2.06))
elif camera_mode in ("orbit", "neon_studyo"):
    mid = max(2, scene.frame_end // 2)
    _set_cam(1, _cam(-0.95, -6.05, 2.02))
    _set_cam(mid, _cam(0.0, -6.20, 2.04))
    _set_cam(scene.frame_end, _cam(0.95, -6.05, 2.02))
else:
    _set_cam(1, _cam(-0.50, -6.15, 2.02))
    _set_cam(scene.frame_end, _cam(0.50, -6.15, 2.02))

if tek_kare:
    scene.frame_set(max(1, scene.frame_end // 2))
    scene.render.filepath = os.path.join(folder, "0001.png")
    bpy.ops.render.render(write_still=True)
else:
    scene.render.filepath = os.path.join(folder, "")
    _t0 = time.time()

    def _ilerleme(sc, *_):
        gecen = time.time() - _t0
        if sc.frame_current % 12 == 0 or sc.frame_current == sc.frame_end:
            print(f"BLENDER_KARE {sc.frame_current}/{sc.frame_end} {gecen:.1f}s", flush=True)
        if zaman_siniri and gecen > zaman_siniri:
            print(f"BLENDER_ZAMAN_ASIMI {zaman_siniri:.0f}s", flush=True)
            os._exit(124)

    bpy.app.handlers.render_write.append(_ilerleme)
    bpy.ops.render.render(animation=True)
