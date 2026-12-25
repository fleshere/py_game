"""
Blender 5.3+ 헤드리스 3D 치비 여검사 마네킹 리그 생성 및 2.5D 탑다운 툰 렌더링 스크립트.

기능:
  1) 2.5등신 치비 여검사 3D 마네킹 + 직선 검 + 2-Bone IK 동적 공격 포즈(6프레임)를 생성하고
     `assets/blender/chibi_swordswoman_rig.blend` 로 저장 (블렌더 GUI에서 직접 열어 수정 가능!)
  2) EEVEE 2톤 플랫 셀 셰이딩 + Inverted-Hull 검정 외곽선 + 순백(#FFFFFF) 배경으로
     요청한 방향(기본: up_left)의 6프레임을 렌더링.

실행 방법:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python tools\\blender_chibi_mannequin.py -- --dir up_left --out <out_dir>
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# CLI 인자 파싱 ('--' 이후 인자)
# ---------------------------------------------------------------------------
argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
TARGET_DIR = "up_left"
OUT_DIR = Path(
    r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\blender_mannequin"
)
BLEND_OUT = Path(r"d:\Study\py_game\assets\blender\chibi_swordswoman_rig.blend")

i = 0
while i < len(argv):
    if argv[i] == "--dir" and i + 1 < len(argv):
        TARGET_DIR = argv[i + 1]
        i += 2
    elif argv[i] == "--out" and i + 1 < len(argv):
        OUT_DIR = Path(argv[i + 1])
        i += 2
    elif argv[i] == "--blend" and i + 1 < len(argv):
        BLEND_OUT = Path(argv[i + 1])
        i += 2
    else:
        i += 1


# ---------------------------------------------------------------------------
# 3D 해석적 2-Bone IK (Blender Vector, 캐릭터 로컬 좌표: +Y 전방, +Z 상방, +X 오른편/-X 왼편)
# ---------------------------------------------------------------------------
def solve_2bone_ik(root: Vector, target: Vector, l1: float, l2: float, pole: Vector) -> tuple[Vector, Vector]:
    diff = target - root
    dist = diff.length
    if dist < 1e-5:
        d_dir = Vector((0.0, 0.0, -1.0))
    else:
        d_dir = diff / dist
    clamped = max(abs(l1 - l2) + 0.005, min(l1 + l2 - 0.005, dist))
    end_pos = root + d_dir * clamped

    cos_a = (l1 * l1 + clamped * clamped - l2 * l2) / max(2.0 * l1 * clamped, 1e-6)
    cos_a = max(-1.0, min(1.0, cos_a))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    pole_v = pole - root
    proj = pole_v - d_dir * pole_v.dot(d_dir)
    if proj.length < 1e-4:
        proj = d_dir.cross(Vector((0.0, 0.0, 1.0)))
        if proj.length < 1e-4:
            proj = Vector((1.0, 0.0, 0.0))
    bend_dir = proj.normalized()
    mid_pos = root + d_dir * (l1 * cos_a) + bend_dir * (l1 * sin_a)
    return mid_pos, end_pos


def rot_z_vec(v: Vector, deg: float) -> Vector:
    return Matrix.Rotation(math.radians(deg), 3, "Z") @ v


def rot_x_vec(v: Vector, deg: float) -> Vector:
    return Matrix.Rotation(math.radians(deg), 3, "X") @ v


# ---------------------------------------------------------------------------
# 역동적인 깊은 런지 6프레임 공격 키프레임 (1 unit = 100px 스케일)
# 캐릭터 로컬 좌표: +Y 전방(공격 목표), +Z 위, +X 캐릭터 오른편(검손), -X 캐릭터 왼편
# ---------------------------------------------------------------------------
DYNAMIC_UP_LEFT_KFS = [
    # Frame 1 (#0): 낮은 웅크림 + 왼쪽 아래(7:30) 깊은 두 손 준비!
    {
        "pelvis": Vector((-0.02, -0.06, 0.25)),
        "torso_pitch": -18.0,  # Blender +X축 음수 회전 = 앞으로 숙임(+Y쪽으로 숙임)!
        "torso_yaw": 22.0,     # 왼쪽(-X)으로 몸통 코일
        "foot_l": Vector((-0.14, 0.12, 0.04)),
        "foot_r": Vector((0.15, -0.14, 0.04)),
        "hand_r": Vector((-0.28, 0.20, 0.28)),
        "two_handed": True,
        "sword_dir": Vector((-0.82, 0.28, -0.50)),
        "sword_len": 0.86,
    },
    # Frame 2 (#1): 폭발적 앞발 내딛기 + 좌측 수평(9:15) 두 손 가속!
    {
        "pelvis": Vector((-0.01, 0.04, 0.24)),
        "torso_pitch": -24.0,
        "torso_yaw": 12.0,
        "foot_l": Vector((-0.14, 0.24, 0.05)),
        "foot_r": Vector((0.16, -0.22, 0.04)),
        "hand_r": Vector((-0.26, 0.30, 0.42)),
        "two_handed": True,
        "sword_dir": Vector((-0.68, 0.72, 0.14)),
        "sword_len": 0.88,
    },
    # Frame 3 (#2): 최대 저자세 히로익 런지 임팩트! (10:45 좌상단 정면 폭발 베기!)
    {
        "pelvis": Vector((0.02, 0.12, 0.20)),   # 확 낮춘 역동적인 저자세 런지!
        "torso_pitch": -30.0,                   # 상체를 앞으로 강하게 내밀어 실루엣 극대화!
        "torso_yaw": -6.0,
        "foot_l": Vector((-0.15, 0.31, 0.04)),  # 앞발 깊게 딛고 무릎 굽힘
        "foot_r": Vector((0.17, -0.29, 0.06)),  # 뒷발 길게 뻗어 뒤꿈치 들림!
        "hand_r": Vector((-0.12, 0.40, 0.50)),
        "two_handed": True,
        "sword_dir": Vector((-0.18, 0.89, 0.42)),
        "sword_len": 0.90,
    },
    # Frame 4 (#3): 깊은 런지 유지 + 머리 위(12:00) 통과 & 왼손 왼허리 쪽으로 차분히 분리!
    {
        "pelvis": Vector((0.03, 0.12, 0.21)),
        "torso_pitch": -26.0,
        "torso_yaw": -24.0,
        "foot_l": Vector((-0.15, 0.30, 0.04)),
        "foot_r": Vector((0.17, -0.28, 0.05)),
        "hand_r": Vector((0.14, 0.34, 0.56)),
        "hand_l": Vector((-0.15, 0.04, 0.28)),  # 왼허리 옆 차분한 위치
        "two_handed": False,
        "sword_dir": Vector((0.52, 0.52, 0.68)),
        "sword_len": 0.88,
    },
    # Frame 5 (#4): 몸통 우측 활짝 오픈 + 우상단(1:45) 오른손 한 손 광폭 팔로스루!
    {
        "pelvis": Vector((0.04, 0.09, 0.23)),
        "torso_pitch": -18.0,
        "torso_yaw": -42.0,
        "foot_l": Vector((-0.14, 0.25, 0.04)),
        "foot_r": Vector((0.16, -0.23, 0.04)),
        "hand_r": Vector((0.40, 0.14, 0.45)),   # 포니테일 바깥으로 시원하게 뽑아냄!
        "hand_l": Vector((-0.16, 0.02, 0.27)),
        "two_handed": False,
        "sword_dir": Vector((0.94, 0.20, 0.26)),
        "sword_len": 0.92,
    },
    # Frame 6 (#5): 역동적 스탠스 유지한 채 우측 바깥(3:00) 멀리 마무리!
    {
        "pelvis": Vector((0.02, 0.04, 0.26)),
        "torso_pitch": -10.0,
        "torso_yaw": -26.0,
        "foot_l": Vector((-0.13, 0.17, 0.04)),
        "foot_r": Vector((0.14, -0.15, 0.04)),
        "hand_r": Vector((0.36, -0.02, 0.36)),
        "hand_l": Vector((-0.15, 0.02, 0.29)),
        "two_handed": False,
        "sword_dir": Vector((0.96, -0.18, -0.18)),
        "sword_len": 0.86,
    },
]


# ---------------------------------------------------------------------------
# 씬 초기화 & 2톤 플랫 셀 셰이더 / Inverted-Hull 검정 외곽선 머티리얼
# ---------------------------------------------------------------------------
def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_cel_material(name: str, light_rgba: tuple, dark_rgba: tuple) -> bpy.types.Material:
    """노이즈 0%, 선명한 2톤 애니메 셀 셰이딩 Emission 머티리얼."""
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = dark_rgba
    ramp.color_ramp.elements[1].position = 0.42
    ramp.color_ramp.elements[1].color = light_rgba

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    # 좌상단 앞쪽에서 비추는 일정한 툰 라이트 방향
    dot.inputs[1].default_value = Vector((-0.35, -0.45, 0.82)).normalized()

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -1.0
    map_r.inputs["From Max"].default_value = 1.0
    map_r.inputs["To Min"].default_value = 0.0
    map_r.inputs["To Max"].default_value = 1.0

    nt.links.new(geom.outputs["Normal"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def make_outline_material(name: str = "Mat_Outline") -> bpy.types.Material:
    """Inverted-Hull Solidify 전용 검정 외곽선 머티리얼 (Backface Culling)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (0.04, 0.04, 0.06, 1.0)
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def add_toon_outline(obj: bpy.types.Object, outline_mat: bpy.types.Material, thickness: float = 0.017) -> None:
    obj.data.materials.append(outline_mat)
    mod = obj.modifiers.new(name="Outline", type="SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.material_offset = 1


# ---------------------------------------------------------------------------
# 3D 지오메트리 빌더 (부드러운 캡슐·구체·직선 검)
# ---------------------------------------------------------------------------
def create_capsule_obj(name: str, mat: bpy.types.Material, outline_mat: bpy.types.Material, radius: float = 0.06) -> bpy.types.Object:
    """로컬 Z축 0 -> 1 단위 길이를 가지는 둥근 캡슐(실린더+양끝 반구) 메쉬 생성."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    # 구체 정점을 위/아래로 벌려 단위 길이 캡슐 형태로 변환
    for v in obj.data.vertices:
        v.co.x *= radius
        v.co.y *= radius
        if v.co.z >= 0.0:
            v.co.z = 1.0 + v.co.z * radius
        else:
            v.co.z = v.co.z * radius
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    add_toon_outline(obj, outline_mat, thickness=0.016)
    return obj


def orient_segment(obj: bpy.types.Object, p1: Vector, p2: Vector, frame: int) -> None:
    """캡슐 오브젝트의 양 끝(z=0 -> z=1)을 정확히 p1 -> p2에 배치하고 키프레임 삽입."""
    diff = p2 - p1
    length = max(0.01, diff.length)
    rot_q = diff.normalized().to_track_quat("Z", "Y")
    obj.location = p1
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = rot_q
    obj.scale = (1.0, 1.0, length)
    obj.keyframe_insert(data_path="location", frame=frame)
    obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    obj.keyframe_insert(data_path="scale", frame=frame)


def create_sword_rig(
    blade_mat: bpy.types.Material,
    guard_mat: bpy.types.Material,
    hilt_mat: bpy.types.Material,
    outline_mat: bpy.types.Material,
) -> bpy.types.Object:
    """직선 은검 3D 그룹(Empty 루트, 로컬 +Z축이 칼날 방향, 원점이 오른손 파지 위치)."""
    root = bpy.data.objects.new("Sword_Root", None)
    bpy.context.scene.collection.objects.link(root)

    # 손잡이(Hilt): z = -0.15 ~ +0.04
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.028, depth=0.19, location=(0, 0, -0.055))
    hilt = bpy.context.active_object
    hilt.name = "Sword_Hilt"
    bpy.ops.object.shade_smooth()
    hilt.data.materials.append(hilt_mat)
    add_toon_outline(hilt, outline_mat, thickness=0.013)
    hilt.parent = root

    # 십자 코등이(Crossguard): X축으로 넓게
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
    guard = bpy.context.active_object
    guard.name = "Sword_Guard"
    guard.scale = (0.22, 0.055, 0.048)
    bpy.ops.object.transform_apply(scale=True)
    guard.data.materials.append(guard_mat)
    add_toon_outline(guard, outline_mat, thickness=0.013)
    guard.parent = root

    # 날카로운 직선 검날(Blade): z = 0.06 ~ 1.00 (굵고 선명한 외곽선용 두툼한 다이아몬드 단면)
    mesh = bpy.data.meshes.new("Sword_Blade_Mesh")
    bw = 0.064
    bt = 0.032
    verts = [
        # 기저(z=0.06)
        (-bw, 0.0, 0.06), (0.0, bt, 0.06), (bw, 0.0, 0.06), (0.0, -bt, 0.06),
        # 어깨(z=0.84)
        (-bw * 0.84, 0.0, 0.84), (0.0, bt * 0.85, 0.84), (bw * 0.84, 0.0, 0.84), (0.0, -bt * 0.85, 0.84),
        # 칼끝(z=1.00)
        (0.0, 0.0, 1.00),
    ]
    faces = [
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        (4, 5, 8), (5, 6, 8), (6, 7, 8), (7, 4, 8),
        (3, 2, 1, 0),
    ]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    blade = bpy.data.objects.new("Sword_Blade", mesh)
    bpy.context.scene.collection.objects.link(blade)
    blade.data.materials.append(blade_mat)
    add_toon_outline(blade, outline_mat, thickness=0.024)
    blade.parent = root

    return root


def build_scene_and_render() -> None:
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 384
    scene.render.resolution_y = 384
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # 순백(#FFFFFF) 플랫 배경 + Standard 색관리(색상 왜곡/회색화 방지!)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    world = bpy.data.worlds.new("WhiteWorld")
    scene.world = world
    wnt = world.node_tree
    bg = wnt.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0

    # 머티리얼 팔레트 (CC0 IK 스타일 명암 구분 + 직선 청은검)
    mat_outline = make_outline_material()
    mat_head = make_cel_material("Mat_Head", (0.78, 0.79, 0.82, 1.0), (0.60, 0.62, 0.67, 1.0))
    mat_torso = make_cel_material("Mat_Torso", (0.88, 0.89, 0.92, 1.0), (0.68, 0.70, 0.76, 1.0))
    mat_belt = make_cel_material("Mat_Belt", (0.46, 0.48, 0.54, 1.0), (0.34, 0.36, 0.42, 1.0))
    mat_left = make_cel_material("Mat_Limb_L", (0.92, 0.93, 0.96, 1.0), (0.74, 0.76, 0.82, 1.0))
    mat_right = make_cel_material("Mat_Limb_R", (0.64, 0.67, 0.74, 1.0), (0.48, 0.50, 0.58, 1.0))
    mat_boot_l = make_cel_material("Mat_Boot_L", (0.58, 0.56, 0.58, 1.0), (0.40, 0.39, 0.42, 1.0))
    mat_boot_r = make_cel_material("Mat_Boot_R", (0.42, 0.41, 0.45, 1.0), (0.28, 0.27, 0.32, 1.0))
    mat_eye = make_cel_material("Mat_Eye", (0.06, 0.06, 0.08, 1.0), (0.04, 0.04, 0.06, 1.0))
    mat_blade = make_cel_material("Mat_Blade", (0.34, 0.70, 0.98, 1.0), (0.18, 0.48, 0.82, 1.0))
    mat_guard = make_cel_material("Mat_Guard", (0.98, 0.80, 0.24, 1.0), (0.78, 0.58, 0.14, 1.0))
    mat_hilt = make_cel_material("Mat_Hilt", (0.45, 0.30, 0.20, 1.0), (0.30, 0.19, 0.12, 1.0))

    # 치비 머리 그룹 (구체 + 앞쪽 눈 점 2개)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1.0)
    head = bpy.context.active_object
    head.name = "Chibi_Head"
    head.scale = (0.255, 0.245, 0.235)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    head.data.materials.append(mat_head)
    add_toon_outline(head, mat_outline, thickness=0.018)

    for sgn, ename in ((-1, "Eye_L"), (1, "Eye_R")):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=1.0)
        eye = bpy.context.active_object
        eye.name = ename
        eye.scale = (0.028, 0.025, 0.056)
        bpy.ops.object.transform_apply(scale=True)
        eye.location = (sgn * 0.082, 0.232, -0.02)
        eye.data.materials.append(mat_eye)
        eye.parent = head

    # 몸통 + 허리띠
    torso = create_capsule_obj("Chibi_Torso", mat_torso, mat_outline, radius=0.132)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.142, depth=0.055)
    belt = bpy.context.active_object
    belt.name = "Chibi_Belt"
    bpy.ops.object.shade_smooth()
    belt.data.materials.append(mat_belt)
    add_toon_outline(belt, mat_outline, thickness=0.013)

    # 사지 캡슐 (왼쪽=밝은 회색, 오른쪽=중간 진회색으로 좌우 구분 명확)
    thigh_l = create_capsule_obj("Thigh_L", mat_left, mat_outline, radius=0.068)
    shin_l = create_capsule_obj("Shin_L", mat_boot_l, mat_outline, radius=0.062)
    thigh_r = create_capsule_obj("Thigh_R", mat_right, mat_outline, radius=0.068)
    shin_r = create_capsule_obj("Shin_R", mat_boot_r, mat_outline, radius=0.062)

    uarm_l = create_capsule_obj("UpperArm_L", mat_left, mat_outline, radius=0.056)
    farm_l = create_capsule_obj("Forearm_L", mat_left, mat_outline, radius=0.050)
    uarm_r = create_capsule_obj("UpperArm_R", mat_right, mat_outline, radius=0.058)
    farm_r = create_capsule_obj("Forearm_R", mat_right, mat_outline, radius=0.052)

    sword = create_sword_rig(mat_blade, mat_guard, mat_hilt, mat_outline)

    # 6프레임 타임라인 키프레임 베이킹!
    scene.frame_start = 1
    scene.frame_end = len(DYNAMIC_UP_LEFT_KFS)

    for idx, kf in enumerate(DYNAMIC_UP_LEFT_KFS):
        fr = idx + 1
        pelvis: Vector = kf["pelvis"]
        tpitch: float = kf["torso_pitch"]
        tyaw: float = kf["torso_yaw"]

        def tpt(off: Vector) -> Vector:
            return pelvis + rot_z_vec(rot_x_vec(off, tpitch), tyaw)

        chest = tpt(Vector((0.0, 0.0, 0.23)))
        neck = tpt(Vector((0.0, 0.0, 0.29)))
        head_pos = neck + Vector((0.0, 0.02, 0.24))

        sh_l = tpt(Vector((-0.15, 0.0, 0.23)))
        sh_r = tpt(Vector((0.15, 0.0, 0.23)))
        hip_l = pelvis + rot_z_vec(Vector((-0.09, 0.0, -0.02)), tyaw * 0.4)
        hip_r = pelvis + rot_z_vec(Vector((0.09, 0.0, -0.02)), tyaw * 0.4)

        # 다리 2-Bone IK (무릎은 전방 +Y + 바깥쪽)
        foot_l: Vector = kf["foot_l"]
        foot_r: Vector = kf["foot_r"]
        knee_l, foot_l_ik = solve_2bone_ik(hip_l, foot_l, 0.175, 0.175, hip_l + Vector((-0.06, 0.30, -0.04)))
        knee_r, foot_r_ik = solve_2bone_ik(hip_r, foot_r, 0.175, 0.175, hip_r + Vector((0.06, 0.30, -0.04)))

        # 팔 2-Bone IK (팔꿈치는 절대 등 뒤 -Y로 넘어가지 않도록 +Y 전방/측면 유지!)
        hand_r: Vector = kf["hand_r"]
        s_dir = kf["sword_dir"].normalized()
        pole_r = sh_r + Vector((0.18, 0.34 if hand_r.x < 0.10 else 0.10, -0.08))
        elbow_r, hand_r_ik = solve_2bone_ik(sh_r, hand_r, 0.21, 0.22, pole_r)

        if kf.get("two_handed"):
            pommel = hand_r_ik - s_dir * 0.08
            pole_l = sh_l + Vector((-0.20, 0.28, -0.10))
            elbow_l, hand_l_ik = solve_2bone_ik(sh_l, pommel, 0.20, 0.20, pole_l)
        else:
            hand_l: Vector = kf["hand_l"]
            pole_l = sh_l + Vector((-0.08, 0.06, -0.18))
            elbow_l, hand_l_ik = solve_2bone_ik(sh_l, hand_l, 0.175, 0.175, pole_l)

        # 머리·몸통·허리띠·사지·검 배치 및 키프레임 기록
        head.location = head_pos
        head.rotation_mode = "XYZ"
        head.rotation_euler = (math.radians(tpitch * 0.25), 0.0, 0.0)
        head.keyframe_insert(data_path="location", frame=fr)
        head.keyframe_insert(data_path="rotation_euler", frame=fr)

        orient_segment(torso, pelvis, chest, fr)
        belt.location = pelvis.lerp(chest, 0.28)
        belt.rotation_mode = "XYZ"
        belt.rotation_euler = (math.radians(tpitch), 0.0, math.radians(tyaw))
        belt.keyframe_insert(data_path="location", frame=fr)
        belt.keyframe_insert(data_path="rotation_euler", frame=fr)

        orient_segment(thigh_l, hip_l, knee_l, fr)
        orient_segment(shin_l, knee_l, foot_l_ik, fr)
        orient_segment(thigh_r, hip_r, knee_r, fr)
        orient_segment(shin_r, knee_r, foot_r_ik, fr)

        orient_segment(uarm_l, sh_l, elbow_l, fr)
        orient_segment(farm_l, elbow_l, hand_l_ik, fr)
        orient_segment(uarm_r, sh_r, elbow_r, fr)
        orient_segment(farm_r, elbow_r, hand_r_ik, fr)

        sword.location = hand_r_ik
        sword.rotation_mode = "QUATERNION"
        sword.rotation_quaternion = s_dir.to_track_quat("Z", "Y")
        sword.scale = (1.0, 1.0, kf["sword_len"])
        sword.keyframe_insert(data_path="location", frame=fr)
        sword.keyframe_insert(data_path="rotation_quaternion", frame=fr)
        sword.keyframe_insert(data_path="scale", frame=fr)

    # 2.5D 탑다운 직교 카메라 (앙각 28°, 5개 정규 방향 자동 매핑)
    dir_azimuth = {
        "up": 0.0,
        "up_left": -45.0,
        "left": -90.0,
        "down_left": -135.0,
        "down": 180.0,
    }
    az = math.radians(dir_azimuth[TARGET_DIR])
    elev = math.radians(28.0)
    dist = 4.5
    look_at = Vector((0.0, 0.02, 0.48))
    cam_pos = look_at + Vector((
        math.sin(az) * math.cos(elev) * dist,
        -math.cos(az) * math.cos(elev) * dist,
        math.sin(elev) * dist,
    ))

    cam_data = bpy.data.cameras.new("Cam_25D")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.65  # 넉넉한 여백으로 검 끝 절대 잘리지 않게!
    cam_obj = bpy.data.objects.new("Cam_25D", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = cam_pos
    cam_obj.rotation_mode = "QUATERNION"
    cam_obj.rotation_quaternion = (look_at - cam_pos).normalized().to_track_quat("-Z", "Y")
    scene.camera = cam_obj

    # .blend 프로젝트 파일 저장 (사용자가 블렌더에서 바로 열어 확인·수정 가능!)
    BLEND_OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print(f"Saved editable Blender rig: {BLEND_OUT}")

    # 6프레임 렌더링!
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fr in range(1, len(DYNAMIC_UP_LEFT_KFS) + 1):
        scene.frame_set(fr)
        out_png = OUT_DIR / f"blender_{TARGET_DIR}_f{fr:02d}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        print(f"Rendered {out_png.name}")


if __name__ == "__main__":
    build_scene_and_render()
