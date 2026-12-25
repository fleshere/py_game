"""
2.5등신 치비 여검사 전용 3D→2.5D 2-Bone IK 검 공격 마네킹 스트립 & GIF 생성기.
nb3-pixel-character-craft의 'CC0 IK Mannequin -> NB3 Output' 방식을 8방향 검 공격에 확장.

출력물:
  1) 5개 원본 방향(down, down_left, left, up_left, up)의 6컷 가로 마네킹 스트립 PNG (NB3 입력용)
  2) 8방향(좌우 대칭 3방향 자동 미러링 포함) 전체 마네킹 검사 스트립 & 애니메이션 GIF
"""

from __future__ import annotations

import math
import os
import struct
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

OUT_DIR = Path(
    r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\ik_mannequin"
)


# ---------------------------------------------------------------------------
# 3D 벡터 & 2-Bone IK 유틸리티
# ---------------------------------------------------------------------------
Vec3 = tuple[float, float, float]


def v_add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_len(a: Vec3) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def v_norm(a: Vec3) -> Vec3:
    ln = v_len(a)
    if ln < 1e-6:
        return (0.0, 1.0, 0.0)
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def rot_y(p: Vec3, deg: float) -> Vec3:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0] * c - p[2] * s, p[1], p[0] * s + p[2] * c)


def rot_x(p: Vec3, deg: float) -> Vec3:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c)


def solve_2bone_ik(root: Vec3, target: Vec3, l1: float, l2: float, pole: Vec3) -> tuple[Vec3, Vec3]:
    """해석적 3D 2-Bone IK: (관절 위치, 실제 끝점 위치) 반환."""
    diff = v_sub(target, root)
    dist = v_len(diff)
    max_reach = l1 + l2 - 0.5
    min_reach = abs(l1 - l2) + 0.5
    d_dir = v_norm(diff)

    clamped = max(min_reach, min(max_reach, dist))
    end_pos = v_add(root, v_mul(d_dir, clamped))

    # 코사인 법칙으로 root->mid 각도 계산
    cos_a = (l1 * l1 + clamped * clamped - l2 * l2) / max(2.0 * l1 * clamped, 1e-6)
    cos_a = max(-1.0, min(1.0, cos_a))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    # pole 벡터를 d_dir에 수직으로 투영
    pole_v = v_sub(pole, root)
    proj = v_sub(pole_v, v_mul(d_dir, v_dot(pole_v, d_dir)))
    if v_len(proj) < 1e-4:
        proj = v_cross(d_dir, (0.0, 1.0, 0.0))
        if v_len(proj) < 1e-4:
            proj = (1.0, 0.0, 0.0)
    bend_dir = v_norm(proj)

    mid_pos = v_add(
        root,
        v_add(v_mul(d_dir, l1 * cos_a), v_mul(bend_dir, l1 * sin_a)),
    )
    return mid_pos, end_pos


# ---------------------------------------------------------------------------
# 2.5등신 치비 검 공격 6프레임 로컬 3D 키프레임 정의
# 해부학적으로 100% 자연스러운 "두 손 왼쪽·상단 준비 -> 광폭 정면 베기 -> 오른손 한 손 오른쪽 오픈 마무리"
# (팔이 등 뒤로 꺾이는 현상 원천 차단: 모든 팔꿈치 Pole은 전방/바깥쪽 유지!)
# 로컬 좌표계: +Z 전방(공격 방향), +Y 상방, +X 캐릭터 왼편(-X 캐릭터 오른편/검손)
# ---------------------------------------------------------------------------
ATTACK_KEYFRAMES = [
    # Frame 0: 두 손 준비(Two-Hand Windup) - 몸통을 왼쪽으로 자연스럽게 비틀고 두 손으로 검을 왼쪽 어깨 앞·위로 치켜듦
    # (torso_yaw를 +24°로 제한하고 hand_r.z=+24로 앞쪽에 둬 뒷모습에서 오른팔이 등 위로 절대 넘어가지 않게 보장!)
    {
        "pelvis": (2.0, 30.0, -6.0),
        "torso_pitch": -4.0,
        "torso_yaw": 24.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -11.0),
        "foot_r": (-11.0, 0.0, 10.0),
        "hand_r": (20.0, 62.0, 24.0),
        "hand_l": (22.0, 56.0, 22.0),  # 두 손으로 손잡이 함께 파지!
        "two_handed": True,
        "sword_dir": (0.86, 0.48, -0.16),
        "sword_len": 82.0,
    },
    # Frame 1: 두 손 가속(Two-Hand Launch) - 앞발 런지 시작, 두 손으로 검을 왼쪽 전방으로 강하게 휘두르기 시작
    {
        "pelvis": (1.0, 31.0, 4.0),
        "torso_pitch": 10.0,
        "torso_yaw": 14.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -17.0),
        "foot_r": (-12.0, 3.0, 20.0),
        "hand_r": (24.0, 56.0, 30.0),
        "hand_l": (24.0, 52.0, 24.0),  # 두 손 가속 유지!
        "two_handed": True,
        "sword_dir": (0.80, 0.24, 0.55),
        "sword_len": 84.0,
    },
    # Frame 2: 폭발적 임팩트(Impact!) - 깊은 앞발 런지 + 정면 중앙을 가로지르는 광폭 베기 (왼손 분리 시작)
    {
        "pelvis": (-1.0, 26.0, 14.0),
        "torso_pitch": 18.0,
        "torso_yaw": -8.0,
        "head_yaw": 0.0,
        "foot_l": (14.0, 0.0, -22.0),
        "foot_r": (-13.0, 0.0, 26.0),
        "hand_r": (2.0, 44.0, 42.0),
        "hand_l": (22.0, 46.0, 14.0),  # 왼손 자연스럽게 분리
        "two_handed": False,
        "sword_dir": (0.26, 0.04, 0.96),
        "sword_len": 86.0,
    },
    # Frame 3: 오른손 한 손 가르기(One-Hand Sweep Right) - 왼손은 왼쪽으로 균형, 오른팔이 오른쪽 전방으로 시원하게 열림!
    {
        "pelvis": (-3.0, 25.0, 14.0),
        "torso_pitch": 16.0,
        "torso_yaw": -30.0,
        "head_yaw": -3.0,
        "foot_l": (15.0, 0.0, -21.0),
        "foot_r": (-13.0, 0.0, 26.0),
        "hand_r": (-24.0, 44.0, 34.0),
        "hand_l": (25.0, 46.0, -10.0),
        "two_handed": False,
        "sword_dir": (-0.64, 0.02, 0.77),
        "sword_len": 86.0,
    },
    # Frame 4: 오른손 완전 팔로스루(One-Hand Full Follow-Through) - 오른팔이 오른어깨 바깥으로 활짝 열려 마무리
    {
        "pelvis": (-3.0, 26.0, 11.0),
        "torso_pitch": 12.0,
        "torso_yaw": -42.0,
        "head_yaw": -4.0,
        "foot_l": (14.0, 0.0, -18.0),
        "foot_r": (-13.0, 0.0, 22.0),
        "hand_r": (-35.0, 42.0, 16.0),
        "hand_l": (25.0, 44.0, -16.0),
        "two_handed": False,
        "sword_dir": (-0.94, -0.06, 0.34),
        "sword_len": 84.0,
    },
    # Frame 5: 한 손 빠른 회수(One-Hand Recovery) - 오른손 그대로 자세를 세우며 검을 자연스럽게 오른쪽 아래로 수습
    {
        "pelvis": (-1.0, 30.0, 4.0),
        "torso_pitch": 4.0,
        "torso_yaw": -18.0,
        "head_yaw": 0.0,
        "foot_l": (11.0, 0.0, -10.0),
        "foot_r": (-10.0, 0.0, 11.0),
        "hand_r": (-28.0, 36.0, 14.0),
        "hand_l": (19.0, 40.0, -4.0),
        "two_handed": False,
        "sword_dir": (-0.88, -0.34, 0.32),
        "sword_len": 78.0,
    },
]


# ---------------------------------------------------------------------------
# 상단(up) 전용 6프레임 키프레임:
#  - 시작점(#0)을 훨씬 더 왼쪽(-78°)에 두고,
#  - #0~#2(왼팔 우측 가동 한계인 정면 상단~살짝 우측)까지 두 손으로 힘차게 베다가,
#  - #3에서 왼손이 가슴 앞에서 자연스럽게 놓여 왼허리 옆으로 차분히 내려오고(과한 벌림 0%),
#  - #3~#5는 오른손 한 손으로 우측 마무리!
# ---------------------------------------------------------------------------
UP_ATTACK_KEYFRAMES = [
    # Frame 0: 깊은 좌측 두 손 준비 (칼 시작점을 훨씬 더 왼쪽·수평 가까이 두고 시작! 오른팔은 가슴 앞쪽 z=26 유지)
    {
        "pelvis": (2.0, 30.0, -5.0),
        "torso_pitch": -3.0,
        "torso_yaw": 16.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -10.0),
        "foot_r": (-11.0, 0.0, 10.0),
        "hand_r": (34.0, 44.0, 26.0),
        "hand_l": (35.0, 41.0, 24.0),
        "two_handed": True,
        "sword_dir": (0.98, -0.04, 0.20),
        "sword_len": 84.0,
    },
    # Frame 1: 두 손 좌상단 가속 (-45°)
    {
        "pelvis": (1.0, 31.0, 4.0),
        "torso_pitch": 8.0,
        "torso_yaw": 14.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -16.0),
        "foot_r": (-12.0, 3.0, 19.0),
        "hand_r": (22.0, 56.0, 28.0),
        "hand_l": (24.0, 52.0, 26.0),
        "two_handed": True,
        "sword_dir": (0.72, 0.24, 0.65),
        "sword_len": 84.0,
    },
    # Frame 2: 두 손 정면 상단 임팩트 — 왼팔 우측 가동 한계 근방까지 두 손 파지 유지! (+6°)
    {
        "pelvis": (-1.0, 27.0, 13.0),
        "torso_pitch": 16.0,
        "torso_yaw": -6.0,
        "head_yaw": 0.0,
        "foot_l": (14.0, 0.0, -21.0),
        "foot_r": (-13.0, 0.0, 25.0),
        "hand_r": (-4.0, 56.0, 36.0),
        "hand_l": (2.0, 52.0, 34.0),
        "two_handed": True,
        "sword_dir": (-0.12, 0.26, 0.96),
        "sword_len": 86.0,
    },
    # Frame 3: 왼손 자연 분리(가슴 앞->왼허리 쪽 차분히 내려놓음) + 오른손 우상단 가르기 (+42°)
    {
        "pelvis": (-3.0, 26.0, 14.0),
        "torso_pitch": 15.0,
        "torso_yaw": -24.0,
        "head_yaw": -2.0,
        "foot_l": (14.0, 0.0, -20.0),
        "foot_r": (-13.0, 0.0, 25.0),
        "hand_r": (-24.0, 50.0, 30.0),
        "hand_l": (14.0, 34.0, 6.0),  # 과하게 옆으로 뻗지 않고 몸통 가까이 차분히 내려옴!
        "two_handed": False,
        "sword_dir": (-0.64, 0.16, 0.75),
        "sword_len": 86.0,
    },
    # Frame 4: 오른손 한 손 완전 팔로스루 (+68°), 왼팔은 왼허리 옆 자연스러운 휴식
    {
        "pelvis": (-3.0, 27.0, 11.0),
        "torso_pitch": 11.0,
        "torso_yaw": -36.0,
        "head_yaw": -3.0,
        "foot_l": (13.0, 0.0, -17.0),
        "foot_r": (-13.0, 0.0, 21.0),
        "hand_r": (-34.0, 44.0, 18.0),
        "hand_l": (15.0, 31.0, 2.0),  # 왼허리 옆 차분한 자연 자세!
        "two_handed": False,
        "sword_dir": (-0.90, 0.04, 0.43),
        "sword_len": 84.0,
    },
    # Frame 5: 오른손 한 손 회수 (+82°), 왼팔 차분히 유지
    {
        "pelvis": (-1.0, 30.0, 4.0),
        "torso_pitch": 4.0,
        "torso_yaw": -18.0,
        "head_yaw": 0.0,
        "foot_l": (11.0, 0.0, -10.0),
        "foot_r": (-10.0, 0.0, 11.0),
        "hand_r": (-28.0, 38.0, 14.0),
        "hand_l": (14.0, 32.0, 2.0),
        "two_handed": False,
        "sword_dir": (-0.92, -0.22, 0.32),
        "sword_len": 78.0,
    },
]


# ---------------------------------------------------------------------------
# 좌상단(up_left, 135° / 대칭 up_right) 전용 6프레임 키프레임:
#  - 시작점(#0)을 왼쪽 아래(7:30~8:00)로 훨씬 멀리 빼서 크게 웅크려 준비하고,
#  - #0~#2(좌측 9:15 -> 좌상단 10:45 정면 임팩트)까지 두 손으로 강하게 끌어올린 뒤,
#  - #3(머리 위 12:00)에서 왼손이 왼허리 쪽으로 차분히 놓이고,
#  - #4(우상단 1:45) -> #5(우측 수평 2:45)까지 오른손 한 손으로 멀리 활짝 열어 190° 광폭 마무리!
# ---------------------------------------------------------------------------
UP_LEFT_ATTACK_KEYFRAMES = [
    # Frame 0: 왼쪽 아래(7:30~8:00) 깊은 두 손 준비!
    {
        "pelvis": (2.0, 29.0, -5.0),
        "torso_pitch": 4.0,
        "torso_yaw": 20.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -10.0),
        "foot_r": (-11.0, 0.0, 10.0),
        "hand_r": (30.0, 34.0, 18.0),
        "hand_l": (31.0, 31.0, 17.0),
        "two_handed": True,
        "sword_dir": (0.82, -0.50, 0.28),
        "sword_len": 84.0,
    },
    # Frame 1: 좌측 수평(9:15) 두 손 가속!
    {
        "pelvis": (1.0, 30.0, 4.0),
        "torso_pitch": 10.0,
        "torso_yaw": 12.0,
        "head_yaw": 0.0,
        "foot_l": (13.0, 0.0, -16.0),
        "foot_r": (-12.0, 2.0, 19.0),
        "hand_r": (28.0, 48.0, 28.0),
        "hand_l": (29.0, 45.0, 26.0),
        "two_handed": True,
        "sword_dir": (0.68, 0.14, 0.72),
        "sword_len": 86.0,
    },
    # Frame 2: 좌상단(10:45) 폭발적 정면 임팩트 (두 손 파지 한계까지 유지!)
    {
        "pelvis": (-1.0, 27.0, 13.0),
        "torso_pitch": 16.0,
        "torso_yaw": -4.0,
        "head_yaw": 0.0,
        "foot_l": (14.0, 0.0, -21.0),
        "foot_r": (-13.0, 0.0, 25.0),
        "hand_r": (14.0, 58.0, 38.0),
        "hand_l": (17.0, 54.0, 35.0),
        "two_handed": True,
        "sword_dir": (0.18, 0.42, 0.89),
        "sword_len": 88.0,
    },
    # Frame 3: 머리 위(12:00) 통과 + 왼손 왼허리 쪽으로 차분히 분리!
    {
        "pelvis": (-2.0, 26.0, 13.0),
        "torso_pitch": 14.0,
        "torso_yaw": -22.0,
        "head_yaw": -2.0,
        "foot_l": (14.0, 0.0, -20.0),
        "foot_r": (-13.0, 0.0, 25.0),
        "hand_r": (-14.0, 62.0, 32.0),
        "hand_l": (14.0, 34.0, 4.0),
        "two_handed": False,
        "sword_dir": (-0.52, 0.68, 0.52),
        "sword_len": 86.0,
    },
    # Frame 4: 우상단(1:45) 오른손 한 손 광폭 오픈 팔로스루!
    {
        "pelvis": (-3.0, 27.0, 10.0),
        "torso_pitch": 10.0,
        "torso_yaw": -36.0,
        "head_yaw": -3.0,
        "foot_l": (13.0, 0.0, -17.0),
        "foot_r": (-13.0, 0.0, 21.0),
        "hand_r": (-34.0, 52.0, 14.0),
        "hand_l": (15.0, 31.0, 2.0),
        "two_handed": False,
        "sword_dir": (-0.94, 0.24, 0.24),
        "sword_len": 86.0,
    },
    # Frame 5: 우측 바깥(2:45) 끝점 멀리 마무리 & 왼팔 차분히 휴식!
    {
        "pelvis": (-1.0, 30.0, 4.0),
        "torso_pitch": 4.0,
        "torso_yaw": -24.0,
        "head_yaw": 0.0,
        "foot_l": (11.0, 0.0, -10.0),
        "foot_r": (-10.0, 0.0, 11.0),
        "hand_r": (-36.0, 40.0, -2.0),
        "hand_l": (14.0, 32.0, 2.0),
        "two_handed": False,
        "sword_dir": (-0.96, -0.22, -0.18),
        "sword_len": 84.0,
    },
]


def get_keyframes_for_dir(dname: str) -> list[dict]:
    if dname == "up":
        return UP_ATTACK_KEYFRAMES
    if dname == "up_left":
        return UP_LEFT_ATTACK_KEYFRAMES
    return ATTACK_KEYFRAMES


# ---------------------------------------------------------------------------
# 2.5D 투영 & CC0 IK 스타일 캡슐 렌더링 (4x 슈퍼샘플링 후 깔끔하게 다운샘플)
# ---------------------------------------------------------------------------
def project_25d(p_world: Vec3, cx: float, cy: float, scale: float = 1.0) -> tuple[float, float, float]:
    """2.5D 탑다운 경사 투영 -> (sx, sy, depth_z). depth_z가 클수록 카메라에 가까움(앞)."""
    x, y, z = p_world
    sx = cx + x * scale
    sy = cy - y * 0.92 * scale + z * 0.46 * scale
    return sx, sy, z


def draw_outlined_capsule(
    surf: pygame.Surface,
    p1: tuple[float, float],
    p2: tuple[float, float],
    radius: float,
    fill_col: tuple[int, int, int],
    outline_w: float,
) -> None:
    """nb3-pixel-character-craft 스타일의 둥근 알약(캡슐) 관절 렌더."""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy)

    # 외곽선(검정) 먼저, 안쪽 채움 나중 -> 두 레이어 호출 헬퍼
    def _draw_pill(rad: float, col: tuple[int, int, int]) -> None:
        r_i = max(1, round(rad))
        pygame.draw.circle(surf, col, (round(x1), round(y1)), r_i)
        pygame.draw.circle(surf, col, (round(x2), round(y2)), r_i)
        if ln > 0.5:
            nx, ny = -dy / ln * rad, dx / ln * rad
            pts = [
                (x1 + nx, y1 + ny),
                (x2 + nx, y2 + ny),
                (x2 - nx, y2 - ny),
                (x1 - nx, y1 - ny),
            ]
            pygame.draw.polygon(surf, col, pts)

    _draw_pill(radius + outline_w, (20, 22, 28))
    _draw_pill(radius, fill_col)


def draw_outlined_sword(
    surf: pygame.Surface,
    grip_2d: tuple[float, float],
    tip_2d: tuple[float, float],
    scale: float,
    outline_w: float,
) -> None:
    """검날(시안-실버), 코등이(골드), 손잡이(다크브라운)를 명확히 구분해 NB3가 100% 직선 검으로 인식."""
    gx, gy = grip_2d
    tx, ty = tip_2d
    dx, dy = tx - gx, ty - gy
    ln = max(1.0, math.hypot(dx, dy))
    ux, uy = dx / ln, dy / ln
    nx, ny = -uy, ux

    # 손잡이(pommel -> guard)
    pommel = (gx - ux * 13 * scale, gy - uy * 13 * scale)
    guard = (gx + ux * 5 * scale, gy + uy * 5 * scale)
    draw_outlined_capsule(surf, pommel, guard, 3.6 * scale, (112, 78, 52), outline_w)

    # 직선 검날 다각형 (guard -> shoulder -> tip)
    bw = 5.4 * scale
    tip_shoulder = (tx - ux * 11 * scale, ty - uy * 11 * scale)
    blade_pts = [
        (guard[0] + nx * bw, guard[1] + ny * bw),
        (tip_shoulder[0] + nx * (bw * 0.85), tip_shoulder[1] + ny * (bw * 0.85)),
        (tx, ty),
        (tip_shoulder[0] - nx * (bw * 0.85), tip_shoulder[1] - ny * (bw * 0.85)),
        (guard[0] - nx * bw, guard[1] - ny * bw),
    ]
    # 검날 외곽선
    bw_o = bw + outline_w
    tip_o = (tx + ux * outline_w * 1.4, ty + uy * outline_w * 1.4)
    blade_out = [
        (guard[0] + nx * bw_o, guard[1] + ny * bw_o),
        (tip_shoulder[0] + nx * (bw_o * 0.88), tip_shoulder[1] + ny * (bw_o * 0.88)),
        tip_o,
        (tip_shoulder[0] - nx * (bw_o * 0.88), tip_shoulder[1] - ny * (bw_o * 0.88)),
        (guard[0] - nx * bw_o, guard[1] - ny * bw_o),
    ]
    pygame.draw.polygon(surf, (20, 22, 28), blade_out)
    pygame.draw.polygon(surf, (152, 212, 248), blade_pts)
    # 검날 중앙 능선(밝은 면)
    ridge_pts = [
        guard,
        (guard[0] + nx * bw * 0.85, guard[1] + ny * bw * 0.85),
        (tip_shoulder[0] + nx * (bw * 0.72), tip_shoulder[1] + ny * (bw * 0.72)),
        (tx, ty),
    ]
    pygame.draw.polygon(surf, (218, 244, 255), ridge_pts)

    # 십자 코등이(골드)
    gw = 12.5 * scale
    g1 = (guard[0] + nx * gw, guard[1] + ny * gw)
    g2 = (guard[0] - nx * gw, guard[1] - ny * gw)
    draw_outlined_capsule(surf, g1, g2, 3.2 * scale, (238, 198, 72), outline_w)


def render_mannequin_frame(
    kf: dict,
    facing_yaw_deg: float,
    cell_size: int = 256,
    anchor_y: int = 184,
    bg_color: tuple[int, int, int] = (255, 255, 255),
    body_scale: float = 1.0,
) -> pygame.Surface:
    """단일 프레임을 2x 슈퍼샘플링으로 깔끔하게 렌더링."""
    SS = 2
    W = cell_size * SS
    H = cell_size * SS
    surf = pygame.Surface((W, H))
    surf.fill(bg_color)

    cx = W * 0.5
    cy = anchor_y * SS
    scale = float(SS) * body_scale
    outline_w = 2.4 * scale

    # 로컬 -> 월드 회전 헬퍼
    def to_world(p_local: Vec3) -> Vec3:
        return rot_y(p_local, facing_yaw_deg)

    pelvis_l: Vec3 = kf["pelvis"]
    t_pitch: float = kf["torso_pitch"]
    t_yaw: float = kf["torso_yaw"]

    def torso_point(offset: Vec3) -> Vec3:
        p = rot_x(offset, t_pitch)
        p = rot_y(p, t_yaw)
        return v_add(pelvis_l, p)

    # 핵심 상체 관절 (2.5등신 치비 체형)
    chest_l = torso_point((0.0, 24.0, 0.0))
    neck_l = torso_point((0.0, 31.0, 0.0))
    head_l = v_add(neck_l, (0.0, 26.0, 1.0))

    sh_l_l = torso_point((15.0, 25.0, 0.0))
    sh_r_l = torso_point((-15.0, 25.0, 0.0))
    hip_l_l = v_add(pelvis_l, rot_y((8.5, -2.0, 0.0), t_yaw * 0.45))
    hip_r_l = v_add(pelvis_l, rot_y((-8.5, -2.0, 0.0), t_yaw * 0.45))

    # 2-Bone IK로 팔꿈치·무릎 계산
    foot_l_l: Vec3 = kf["foot_l"]
    foot_r_l: Vec3 = kf["foot_r"]
    hand_l_l: Vec3 = kf["hand_l"]
    hand_r_l: Vec3 = kf["hand_r"]
    s_dir_raw: Vec3 = kf["sword_dir"]

    # 2.5D 탑다운 가독성 보정: 상단(up/up_left) 방향에서 큰 치비 머리 뒤로 검이 가려지지 않도록
    # 전방 중앙 스윙 시에만 팔과 검을 자연스럽게 머리 위로 들어 올림 (좌/우 끝단 시작·마무리 각도는 그대로 유지!)
    back_factor = max(0.0, -math.cos(math.radians(facing_yaw_deg)))  # up=1.0, up_left=0.71, 그 외 0
    center_weight = max(0.0, min(1.0, (32.0 - abs(hand_r_l[0])) / 16.0))
    if back_factor > 0.01 and hand_r_l[2] > 10.0 and center_weight > 0.01:
        lift_y = 26.0 * back_factor * center_weight
        lift_z = 10.0 * back_factor * center_weight
        hand_r_l = (hand_r_l[0], hand_r_l[1] + lift_y, hand_r_l[2] + lift_z)
        if kf.get("two_handed"):
            hand_l_l = (hand_l_l[0], hand_l_l[1] + lift_y, hand_l_l[2] + lift_z)
        s_dir_raw = (s_dir_raw[0], s_dir_raw[1] + 0.52 * back_factor * center_weight, s_dir_raw[2])

    # 정면 하단(down) 임팩트 프레임(#2)에서 검이 카메라 정축과 겹쳐 짧아 보이지 않도록 횡방향 각도 강화
    front_factor = max(0.0, math.cos(math.radians(facing_yaw_deg)))  # down=1.0, down_left=0.71
    if front_factor > 0.5 and abs(s_dir_raw[2]) > 0.85:
        s_dir_raw = (s_dir_raw[0] + 0.38 * front_factor, s_dir_raw[1] - 0.14 * front_factor, s_dir_raw[2] * 0.72)

    knee_l_l, foot_l_ik = solve_2bone_ik(
        hip_l_l, foot_l_l, 16.5, 16.5, v_add(hip_l_l, (5.0, -5.0, 26.0))
    )
    knee_r_l, foot_r_ik = solve_2bone_ik(
        hip_r_l, foot_r_l, 16.5, 16.5, v_add(hip_r_l, (-5.0, -5.0, 26.0))
    )
    # 핵심 해부학 수정: 팔꿈치 Pole이 절대 등 뒤(-Z)로 넘어가지 않고 항상 가슴 앞/바깥쪽(+Z 또는 측면)을 향하도록 강제!
    # 왼팔이 휴식 자세(hand_l.x <= 18)일 때는 몸통 옆으로 자연스럽게 내려오도록 팔꿈치를 과하게 벌리지 않음
    pole_l = v_add(
        sh_l_l,
        (20.0, -10.0, 28.0) if kf.get("two_handed") else (8.0, -18.0, 6.0),
    )
    pole_r = v_add(sh_r_l, (-16.0, -8.0, 36.0 if hand_r_l[0] > -10.0 else 8.0))
    elbow_l_l, hand_l_ik = solve_2bone_ik(sh_l_l, hand_l_l, 18.0, 18.0, pole_l)
    elbow_r_l, hand_r_ik = solve_2bone_ik(sh_r_l, hand_r_l, 21.0, 22.0, pole_r)

    # 두 손 파지 프레임(#0, #1)에서는 왼손이 정확히 검 손잡이(오른손 뒤 8px)를 잡도록 정밀 결합
    s_dir_l = v_norm(s_dir_raw)
    if kf.get("two_handed"):
        pommel_grip_l = v_sub(hand_r_ik, v_mul(s_dir_l, 8.0))
        elbow_l_l, hand_l_ik = solve_2bone_ik(sh_l_l, pommel_grip_l, 20.0, 20.0, pole_l)

    # 검 끝점 계산
    sword_tip_l = v_add(hand_r_ik, v_mul(s_dir_l, kf["sword_len"]))

    # 월드 변환 + 2.5D 투영
    def P(pl: Vec3) -> tuple[float, float, float]:
        return project_25d(to_world(pl), cx, cy, scale)

    p_pelvis = P(pelvis_l)
    p_chest = P(chest_l)
    p_head = P(head_l)
    p_hip_l, p_knee_l, p_foot_l = P(hip_l_l), P(knee_l_l), P(foot_l_ik)
    p_hip_r, p_knee_r, p_foot_r = P(hip_r_l), P(knee_r_l), P(foot_r_ik)
    p_sh_l, p_el_l, p_ha_l = P(sh_l_l), P(elbow_l_l), P(hand_l_ik)
    p_sh_r, p_el_r, p_ha_r = P(sh_r_l), P(elbow_r_l), P(hand_r_ik)
    p_sword_tip = P(sword_tip_l)

    # 좌/우 사지 명암 자동 결정 (카메라에 가까운 쪽 밝은 회색, 먼 쪽 어두운 회색 - CC0 IK 스타일)
    col_near = (232, 232, 238)
    col_far = (132, 134, 144)
    col_mid = (198, 200, 208)

    left_arm_col = col_near if p_sh_l[2] >= p_sh_r[2] else col_far
    right_arm_col = col_near if p_sh_r[2] > p_sh_l[2] else (175, 182, 196)  # 검손은 약간 밝게 유지
    left_leg_col = col_near if p_hip_l[2] >= p_hip_r[2] else col_far
    right_leg_col = col_near if p_hip_r[2] > p_hip_l[2] else col_far

    # Painter's algorithm 렌더링 리스트: (depth_z, draw_fn)
    drawables: list[tuple[float, callable]] = []

    def add_seg(a, b, rad, col, z_bias=0.0):
        z_avg = (a[2] + b[2]) * 0.5 + z_bias
        drawables.append(
            (z_avg, lambda a=a, b=b, rad=rad, col=col: draw_outlined_capsule(surf, (a[0], a[1]), (b[0], b[1]), rad * scale, col, outline_w))
        )

    # 다리
    add_seg(p_hip_l, p_knee_l, 7.2, left_leg_col)
    add_seg(p_knee_l, p_foot_l, 6.4, left_leg_col)
    add_seg(p_hip_r, p_knee_r, 7.2, right_leg_col)
    add_seg(p_knee_r, p_foot_r, 6.4, right_leg_col)

    # 몸통 + 허리띠 구분
    def draw_torso():
        draw_outlined_capsule(surf, (p_pelvis[0], p_pelvis[1]), (p_chest[0], p_chest[1]), 14.5 * scale, (216, 218, 224), outline_w)
        # 허리띠(어두운 회색) - 몸통 비틀림 가독성 향상
        waist_x = p_pelvis[0] * 0.72 + p_chest[0] * 0.28
        waist_y = p_pelvis[1] * 0.72 + p_chest[1] * 0.28
        pygame.draw.ellipse(
            surf,
            (142, 144, 154),
            (round(waist_x - 13.5 * scale), round(waist_y - 4.5 * scale), round(27.0 * scale), round(9.0 * scale)),
        )

    drawables.append(((p_pelvis[2] + p_chest[2]) * 0.5, draw_torso))

    # 팔
    add_seg(p_sh_l, p_el_l, 5.8, left_arm_col)
    add_seg(p_el_l, p_ha_l, 5.2, left_arm_col)
    add_seg(p_sh_r, p_el_r, 6.0, right_arm_col)
    add_seg(p_el_r, p_ha_r, 5.4, right_arm_col)

    # 검 (검손과 끝점의 평균 depth에 약간의 bias)
    sword_z = (p_ha_r[2] * 0.6 + p_sword_tip[2] * 0.4) + 1.5
    drawables.append(
        (sword_z, lambda: draw_outlined_sword(surf, (p_ha_r[0], p_ha_r[1]), (p_sword_tip[0], p_sword_tip[1]), scale, outline_w))
    )

    # 머리 (2.5등신 큼직한 치비 머리 + 방향을 알려주는 검은 눈 점 2개)
    def draw_head():
        hrx = 26.5 * scale
        hry = 24.5 * scale
        hx, hy = p_head[0], p_head[1]
        pygame.draw.ellipse(
            surf,
            (20, 22, 28),
            (round(hx - hrx - outline_w), round(hy - hry - outline_w), round((hrx + outline_w) * 2), round((hry + outline_w) * 2)),
        )
        pygame.draw.ellipse(
            surf,
            col_mid,
            (round(hx - hrx), round(hy - hry), round(hrx * 2), round(hry * 2)),
        )
        # 시선 방향(facing_yaw + head_yaw) 기준으로 눈 점 2개 투영 (뒷모습이면 보이지 않음)
        total_head_yaw = facing_yaw_deg + kf.get("head_yaw", 0.0)
        for ex_local in (-8.5, 8.5):
            eye_l = (ex_local, -2.0, 23.5)
            eye_w = rot_y(eye_l, total_head_yaw)
            if eye_w[2] > 2.5:  # 앞면일 때만 표시
                esx = hx + eye_w[0] * scale
                esy = hy - eye_w[1] * 0.92 * scale + eye_w[2] * 0.14 * scale
                ew = max(2, round(3.4 * scale * min(1.0, eye_w[2] / 14.0)))
                eh = max(3, round(6.5 * scale))
                pygame.draw.rect(
                    surf,
                    (20, 22, 28),
                    (round(esx - ew * 0.5), round(esy - eh * 0.5), ew, eh),
                    border_radius=max(1, round(1.5 * scale)),
                )

    drawables.append((p_head[2] + 0.5, draw_head))

    # 깊이 정렬 후 그리기
    drawables.sort(key=lambda item: item[0])
    for _, fn in drawables:
        fn()

    return pygame.transform.smoothscale(surf, (cell_size, cell_size))


# ---------------------------------------------------------------------------
# 순수 Python GIF89a 인코더
# ---------------------------------------------------------------------------
def build_palette():
    pal = []
    levels = [0, 51, 102, 153, 204, 255]
    for r in levels:
        for g in levels:
            for b in levels:
                pal.append((r, g, b))
    for i in range(40):
        v = int(round(i * 255 / 39))
        pal.append((v, v, v))
    return pal


def build_lut():
    lut = bytearray(32 * 32 * 32)
    levels = [0, 51, 102, 153, 204, 255]
    for r5 in range(32):
        r = (r5 * 255) // 31
        ri = min(range(6), key=lambda i: abs(levels[i] - r))
        for g5 in range(32):
            g = (g5 * 255) // 31
            gi = min(range(6), key=lambda i: abs(levels[i] - g))
            for b5 in range(32):
                b = (b5 * 255) // 31
                bi = min(range(6), key=lambda i: abs(levels[i] - b))
                best_idx = ri * 36 + gi * 6 + bi
                best_d = (levels[ri] - r) ** 2 + (levels[gi] - g) ** 2 + (levels[bi] - b) ** 2
                if max(r, g, b) - min(r, g, b) < 28:
                    gray = (r + g + b) // 3
                    gi_g = min(39, max(0, int(round(gray * 39 / 255))))
                    gv = int(round(gi_g * 255 / 39))
                    gd = (gv - r) ** 2 + (gv - g) ** 2 + (gv - b) ** 2
                    if gd < best_d:
                        best_idx = 216 + gi_g
                lut[(r5 << 10) | (g5 << 5) | b5] = best_idx
    return lut


def lzw_encode(indices, min_code_size=8):
    clear_code = 1 << min_code_size
    eoi_code = clear_code + 1
    out = bytearray()
    bit_buf = 0
    bit_cnt = 0

    def emit(code, size):
        nonlocal bit_buf, bit_cnt
        bit_buf |= code << bit_cnt
        bit_cnt += size
        while bit_cnt >= 8:
            out.append(bit_buf & 0xFF)
            bit_buf >>= 8
            bit_cnt -= 8

    code_size = min_code_size + 1
    next_code = eoi_code + 1
    table = {}
    emit(clear_code, code_size)
    if indices:
        prefix = indices[0]
        for k in indices[1:]:
            key = (prefix << 8) | k
            if key in table:
                prefix = table[key]
            else:
                emit(prefix, code_size)
                if next_code < 4096:
                    table[key] = next_code
                    next_code += 1
                    if next_code > (1 << code_size) and code_size < 12:
                        code_size += 1
                else:
                    emit(clear_code, code_size)
                    table.clear()
                    code_size = min_code_size + 1
                    next_code = eoi_code + 1
                prefix = k
        emit(prefix, code_size)
    emit(eoi_code, code_size)
    if bit_cnt > 0:
        out.append(bit_buf & 0xFF)
    return bytes(out)


def write_gif(path: Path, frames_rgb: list[bytes], width: int, height: int, delay_cs: int = 10) -> None:
    pal = build_palette()
    lut = build_lut()
    buf = bytearray()
    buf += b"GIF89a"
    buf += struct.pack("<HHBBB", width, height, 0xF7, 0, 0)
    for r, g, b in pal:
        buf += bytes((r, g, b))
    buf += b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00"
    n_pix = width * height
    for rgb in frames_rgb:
        buf += b"\x21\xF9\x04\x04" + struct.pack("<H", delay_cs) + b"\x00\x00"
        buf += b"\x2C" + struct.pack("<HHHHB", 0, 0, width, height, 0)
        idxs = bytearray(n_pix)
        for i in range(n_pix):
            p = i * 3
            idxs[i] = lut[((rgb[p] >> 3) << 10) | ((rgb[p + 1] >> 3) << 5) | (rgb[p + 2] >> 3)]
        encoded = lzw_encode(idxs, 8)
        buf.append(8)
        for pos in range(0, len(encoded), 255):
            chunk = encoded[pos:pos + 255]
            buf.append(len(chunk))
            buf += chunk
        buf.append(0)
    buf.append(0x3B)
    path.write_bytes(bytes(buf))


def main() -> None:
    pygame.init()
    pygame.font.init()
    font = pygame.font.SysFont("consolas", 16, bold=True)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CELL = 256
    ANCHOR_Y = 184
    COLS = len(ATTACK_KEYFRAMES)

    # 고유 5방향 (나머지 3방향은 좌우 미러링)
    canonical = [
        ("down", 0.0),
        ("down_left", 45.0),
        ("left", 90.0),
        ("up_left", 135.0),
        ("up", 180.0),
    ]
    row_spec = [
        ("down", "down", False),
        ("down_left", "down_left", False),
        ("left", "left", False),
        ("up_left", "up_left", False),
        ("up", "up", False),
        ("up_right", "up_left", True),
        ("right", "left", True),
        ("down_right", "down_left", True),
    ]

    frames_by_dir: dict[str, list[pygame.Surface]] = {}
    for dname, yaw in canonical:
        kfs = get_keyframes_for_dir(dname)
        dir_frames = [
            render_mannequin_frame(kf, yaw, cell_size=CELL, anchor_y=ANCHOR_Y)
            for kf in kfs
        ]
        frames_by_dir[dname] = dir_frames

        # 1) NB3 입력용 순수 흰 배경 6컷 가로 스트립 (선·글자 없음!)
        strip = pygame.Surface((CELL * COLS, CELL))
        strip.fill((255, 255, 255))
        for c, fr in enumerate(dir_frames):
            strip.blit(fr, (c * CELL, 0))
        pygame.image.save(strip, str(OUT_DIR / f"mannequin_strip_{dname}.png"))

        # 1b) NB3 3:2 고해상도 입력용 3x2 그리드 (768x512, 넉넉한 여백으로 검 끝 잘림 0%)
        grid_frames = [
            render_mannequin_frame(kf, yaw, cell_size=CELL, anchor_y=176, body_scale=0.84)
            for kf in kfs
        ]
        grid3x2 = pygame.Surface((CELL * 3, CELL * 2))
        grid3x2.fill((255, 255, 255))
        for c, fr in enumerate(grid_frames):
            gx = (c % 3) * CELL
            gy = (c // 3) * CELL
            grid3x2.blit(fr, (gx, gy))
        pygame.image.save(grid3x2, str(OUT_DIR / f"mannequin_grid3x2_{dname}.png"))

        # 2) 검수용 가이드 라인 + 프레임 번호 스트립
        guide = pygame.Surface((CELL * COLS, CELL))
        guide.fill((242, 240, 232))
        for c, fr in enumerate(dir_frames):
            guide.blit(fr, (c * CELL, 0))
            pygame.draw.line(guide, (220, 110, 110), (c * CELL + CELL // 2, 0), (c * CELL + CELL // 2, CELL), 1)
            pygame.draw.line(guide, (220, 110, 110), (c * CELL, ANCHOR_Y), ((c + 1) * CELL, ANCHOR_Y), 1)
            pygame.draw.rect(guide, (180, 180, 190), (c * CELL, 0, CELL, CELL), 1)
            lbl = font.render(f"{dname} #{c}", True, (30, 35, 50))
            guide.blit(lbl, (c * CELL + 8, 8))
        pygame.image.save(guide, str(OUT_DIR / f"mannequin_guide_{dname}.png"))

    # 8방향 개별 GIF + 통합 4x2 GIF 생성
    all_frames_by_8: dict[str, list[pygame.Surface]] = {}
    for dname, src, flip in row_spec:
        flist = [
            pygame.transform.flip(f, True, False) if flip else f
            for f in frames_by_dir[src]
        ]
        all_frames_by_8[dname] = flist

        gif_frames = []
        for c, fr in enumerate(flist):
            canvas = fr.copy()
            pygame.draw.line(canvas, (230, 140, 140), (CELL // 2 - 10, ANCHOR_Y), (CELL // 2 + 10, ANCHOR_Y), 1)
            pygame.draw.line(canvas, (230, 140, 140), (CELL // 2, ANCHOR_Y - 10), (CELL // 2, ANCHOR_Y + 10), 1)
            lbl = font.render(f"{dname} #{c}", True, (25, 30, 45))
            canvas.blit(lbl, (8, 8))
            gif_frames.append(pygame.image.tobytes(canvas, "RGB"))
        write_gif(OUT_DIR / f"mannequin_{dname}.gif", gif_frames, CELL, CELL, delay_cs=10)

    # 통합 4x2 8방향 마네킹 GIF
    gw, gh = CELL * 4, CELL * 2
    grid_gif = []
    for c in range(COLS):
        g = pygame.Surface((gw, gh))
        g.fill((255, 255, 255))
        for idx, (dname, _, _) in enumerate(row_spec):
            gx = (idx % 4) * CELL
            gy = (idx // 4) * CELL
            g.blit(all_frames_by_8[dname][c], (gx, gy))
            pygame.draw.rect(g, (190, 195, 205), (gx, gy, CELL, CELL), 1)
            lbl = font.render(f"{dname} #{c}", True, (25, 30, 45))
            g.blit(lbl, (gx + 8, gy + 8))
        grid_gif.append(pygame.image.tobytes(g, "RGB"))
    write_gif(OUT_DIR / "mannequin_all_8dir.gif", grid_gif, gw, gh, delay_cs=10)
    print(f"Generated 5 NB3 mannequin strips + 8-dir GIFs in {OUT_DIR}")


if __name__ == "__main__":
    main()
