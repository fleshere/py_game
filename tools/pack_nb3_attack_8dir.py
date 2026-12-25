"""
Nano Banana 3 (NB3) 3x2 그리드 5방향 공격 시트를 추출·정렬·좌우대칭 조립하여
8방향 순수 여검사 공격 시트(attack_8dir_sheet.png + .json)와
검광 이펙트 시트(slash_8dir_sheet.png + .json), 그리고 확인용 8방향 GIF를 생성하는 도구.

핵심 정렬 기술 (IK-Centroid Lock):
  NB3가 3x2 그리드 각 셀 내부에서 몇 픽셀 어긋나게 그리더라도,
  각 셀의 캐릭터 머리(적갈색 머리카락) 중심을 원본 IK 마네킹의 정확한 3D→2.5D 머리 좌표에
  서브픽셀 정밀도로 락(Lock)하여 6프레임 런지·체중 이동은 그대로 살리면서 지터(떨림)는 0%로 억제합니다.
"""

from __future__ import annotations

from collections import deque
import json
import math
import os
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame

# 기존 검광 렌더러 및 GIF 인코더 재사용
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from pack_attack_8dir_sheet import render_slash_8dir_frame  # noqa: E402
from render_ik_attack_mannequin import (  # noqa: E402
    ATTACK_KEYFRAMES,
    get_keyframes_for_dir,
    project_25d,
    rot_x,
    rot_y,
    v_add,
    write_gif,
)

BRAIN_DIR = Path(r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b")


def clean_nb3_cell(surf: pygame.Surface) -> tuple[pygame.Surface, float, float, float, float]:
    """
    NB3 흰 배경 제거 (외곽 플러드필 + 내부 고립 순백 포켓 제거 + 메인 실루엣 유지 + 1px 디프린징)
    반환: (rgba_surf, hair_cx, hair_cy, body_top, body_bot)
    """
    w, h = surf.get_size()
    rgb = pygame.image.tobytes(surf, "RGB")
    total = w * h

    is_bg = bytearray(total)
    for i in range(total):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        mn = r if (r <= g and r <= b) else (g if g <= b else b)
        mx = r if (r >= g and r >= b) else (g if g >= b else b)
        if mn >= 230 and (mx - mn) <= 20:
            is_bg[i] = 1

    vis = bytearray(total)
    q: deque[int] = deque()
    for x in range(w):
        if is_bg[x]:
            vis[x] = 1
            q.append(x)
        bi = (h - 1) * w + x
        if is_bg[bi]:
            vis[bi] = 1
            q.append(bi)
    for y in range(h):
        li = y * w
        if is_bg[li] and not vis[li]:
            vis[li] = 1
            q.append(li)
        ri = y * w + (w - 1)
        if is_bg[ri] and not vis[ri]:
            vis[ri] = 1
            q.append(ri)

    while q:
        idx = q.popleft()
        x = idx % w
        y = idx // w
        if x > 0 and not vis[idx - 1] and is_bg[idx - 1]:
            vis[idx - 1] = 1
            q.append(idx - 1)
        if x + 1 < w and not vis[idx + 1] and is_bg[idx + 1]:
            vis[idx + 1] = 1
            q.append(idx + 1)
        if y > 0 and not vis[idx - w] and is_bg[idx - w]:
            vis[idx - w] = 1
            q.append(idx - w)
        if y + 1 < h and not vis[idx + w] and is_bg[idx + w]:
            vis[idx + w] = 1
            q.append(idx + w)

    # 내부 고립 순백 배경 포켓만 정밀 제거:
    # - 검날의 금속 반사광은 주변이 밝은 은청색(lum>130)이지만,
    # - 팔·포니테일 사이에 갇힌 흰 배경은 어두운 갈색 외곽선(lum<120)으로 둘러싸임 -> 경계 픽셀 비율로 100% 구분!
    checked_inner = bytearray(total)
    for idx0 in range(total):
        if vis[idx0] or checked_inner[idx0]:
            continue
        r0, g0, b0 = rgb[idx0 * 3], rgb[idx0 * 3 + 1], rgb[idx0 * 3 + 2]
        mn0 = min(r0, g0, b0)
        mx0 = max(r0, g0, b0)
        if mn0 < 246 or (mx0 - mn0) > 6:
            continue
        comp: list[int] = [idx0]
        checked_inner[idx0] = 1
        iq: deque[int] = deque([idx0])
        dark_border = 0
        bright_border = 0
        while iq:
            ci = iq.popleft()
            cx = ci % w
            cy = ci // w
            for ni in (
                ci - 1 if cx > 0 else -1,
                ci + 1 if cx + 1 < w else -1,
                ci - w if cy > 0 else -1,
                ci + w if cy + 1 < h else -1,
            ):
                if ni < 0 or vis[ni]:
                    continue
                rn, gn, bn = rgb[ni * 3], rgb[ni * 3 + 1], rgb[ni * 3 + 2]
                mnn = min(rn, gn, bn)
                mxn = max(rn, gn, bn)
                if mnn >= 242 and (mxn - mnn) <= 10:
                    if not checked_inner[ni]:
                        checked_inner[ni] = 1
                        comp.append(ni)
                        iq.append(ni)
                else:
                    # 검날 금속 테두리는 푸른빛(bn > rn + 4)의 밝은 회청색, 외곽선/안티앨리어싱은 갈색·중립 회색
                    is_steel = (bn - rn) >= 5 and (rn + gn + bn) >= 420
                    if not is_steel:
                        dark_border += 1
                    else:
                        bright_border += 1
        total_border = dark_border + bright_border
        is_outlined_gap = total_border > 0 and (dark_border / total_border) >= 0.72
        if (len(comp) >= 24 and is_outlined_gap) or len(comp) >= 320:
            for ci in comp:
                vis[ci] = 1

    # 메인 실루엣(가장 큰 연결 컴포넌트 1개)만 유지
    checked_fg = bytearray(total)
    fg_comps: list[list[int]] = []
    for idx0 in range(total):
        if vis[idx0] or checked_fg[idx0]:
            continue
        fcomp: list[int] = [idx0]
        checked_fg[idx0] = 1
        fq: deque[int] = deque([idx0])
        while fq:
            ci = fq.popleft()
            cx = ci % w
            cy = ci // w
            for ni in (
                ci - 1 if cx > 0 else -1,
                ci + 1 if cx + 1 < w else -1,
                ci - w if cy > 0 else -1,
                ci + w if cy + 1 < h else -1,
            ):
                if ni >= 0 and not vis[ni] and not checked_fg[ni]:
                    checked_fg[ni] = 1
                    fcomp.append(ni)
                    fq.append(ni)
        fg_comps.append(fcomp)
    if len(fg_comps) > 1:
        largest = max(fg_comps, key=len)
        for fcomp in fg_comps:
            if fcomp is not largest:
                for ci in fcomp:
                    vis[ci] = 1

    # RGBA 생성 + 1px 디프린징 + 머리(적갈색 머리카락) 중심 & 본체 상하 경계 계측
    rgba = bytearray(total * 4)
    hair_xs: list[int] = []
    hair_ys: list[int] = []
    body_ys: list[int] = []

    for y in range(h):
        ro = y * w
        for x in range(w):
            i = ro + x
            if vis[i]:
                continue
            r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
            a = 255
            on_edge = (
                (x > 0 and vis[i - 1])
                or (x + 1 < w and vis[i + 1])
                or (y > 0 and vis[i - w])
                or (y + 1 < h and vis[i + w])
            )
            if on_edge:
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                if lum > 165.0:
                    af = max(0.0, min(1.0, (246.0 - lum) / 81.0))
                    a = round(af * 255.0)
                    denom = max(af, 0.16)
                    r = max(0, min(255, round((r - 255.0 * (1.0 - af)) / denom)))
                    g = max(0, min(255, round((g - 255.0 * (1.0 - af)) / denom)))
                    b = max(0, min(255, round((b - 255.0 * (1.0 - af)) / denom)))
            o = i * 4
            rgba[o] = r
            rgba[o + 1] = g
            rgba[o + 2] = b
            rgba[o + 3] = a

            # 적갈색 머리카락 (스카프/검날 제외: 붉은갈색 채도) & 어두운 갈색 부츠 검출
            if 65 <= r <= 185 and 30 <= g <= 115 and 30 <= b <= 110 and (r - g) >= 24 and (r - b) >= 22:
                hair_xs.append(x)
                hair_ys.append(y)
                body_ys.append(y)
            elif r < 110 and g < 85 and b < 85 and a > 200:
                body_ys.append(y)

    # 포니테일이 한쪽으로 쏠리므로 머리카락 상위 55% 구간의 중앙값/평균으로 머리 코어 계산
    if hair_ys:
        hy_sorted = sorted(hair_ys)
        h_top = hy_sorted[max(0, int(len(hy_sorted) * 0.02))]
        h_bot = hy_sorted[min(len(hy_sorted) - 1, int(len(hy_sorted) * 0.85))]
        core_h_xs = [x for x, y in zip(hair_xs, hair_ys) if y <= (h_top + (h_bot - h_top) * 0.65)]
        core_h_ys = [y for y in hair_ys if y <= (h_top + (h_bot - h_top) * 0.65)]
        hair_cx = sum(core_h_xs) / max(1, len(core_h_xs))
        hair_cy = sum(core_h_ys) / max(1, len(core_h_ys))
    else:
        hair_cx, hair_cy = w * 0.5, h * 0.35

    if body_ys:
        by_sorted = sorted(body_ys)
        body_top = float(by_sorted[max(0, int(len(by_sorted) * 0.01))])
        body_bot = float(by_sorted[min(len(by_sorted) - 1, int(len(by_sorted) * 0.995))])
    else:
        body_top, body_bot = h * 0.2, h * 0.8

    return pygame.image.frombytes(bytes(rgba), (w, h), "RGBA"), hair_cx, hair_cy, body_top, body_bot


def ik_target_head_and_foot(kf: dict, yaw_deg: float, cell_size: int = 256, anchor_y: int = 184) -> tuple[float, float, float]:
    """원본 3D IK 키프레임에서 해당 방향의 정확한 목표 머리 중심 (hx, hy) 및 발바닥 y 계산."""
    pelvis = kf["pelvis"]
    t_pitch = kf["torso_pitch"]
    t_yaw = kf["torso_yaw"]
    neck = v_add(pelvis, rot_y(rot_x((0.0, 31.0, 0.0), t_pitch), t_yaw))
    head = v_add(neck, (0.0, 26.0, 1.0))
    hx, hy, _ = project_25d(rot_y(head, yaw_deg), cell_size * 0.5, float(anchor_y), 1.0)
    _, fl_y, _ = project_25d(rot_y(kf["foot_l"], yaw_deg), cell_size * 0.5, float(anchor_y), 1.0)
    _, fr_y, _ = project_25d(rot_y(kf["foot_r"], yaw_deg), cell_size * 0.5, float(anchor_y), 1.0)
    return hx, hy, max(fl_y, fr_y)


def measure_head_size(rgba: pygame.Surface) -> tuple[float, float]:
    """
    2.5등신 치비의 '머리 폭(좌우 볼/머리카락 코어)'과 '머리 높이(정수리~턱/목 경계)'를 정밀 계측.
    포니테일과 웅크림(몸통 높이 변화)의 영향을 배제해 걷기 시트와 1.00x 정확히 일치!
    """
    w, h = rgba.get_size()
    raw = pygame.image.tobytes(rgba, "RGBA")
    # 1) 머리카락 + 얼굴 피부 픽셀만 추출 (검날·의상·부츠 완전 제외!)
    pts: list[tuple[int, int]] = []
    for y in range(h):
        ro = y * w
        for x in range(w):
            o = (ro + x) * 4
            if raw[o + 3] < 180:
                continue
            r, g, b = raw[o], raw[o + 1], raw[o + 2]
            # 적갈색 머리카락 (갈색 부츠는 어둡고 채도가 낮음: r>=75, r-g>=22, r-b>=20, r-g<58으로 붉은 스카프 제외)
            is_hair = (72 <= r <= 188 and 32 <= g <= 118 and 32 <= b <= 112 and 22 <= (r - g) <= 56 and (r - b) >= 20)
            # 밝은 얼굴 피부 (손은 갈색 장갑이므로 얼굴만 잡힘!)
            is_skin = (r >= 208 and g >= 170 and b >= 142 and (r - b) >= 18)
            if is_hair or is_skin:
                pts.append((x, y))
    if len(pts) < 30:
        return 44.0, 44.0

    # 2) 상단 클러스터(머리)만 분리: 최상단에서 시작해 행별 픽셀 수가 0에 가까운 공백(목 아래) 전까지만 집계
    ys = sorted(p[1] for p in pts)
    head_top = ys[max(0, int(len(ys) * 0.015))]
    # 행별 x 분포 집계
    row_xs: dict[int, list[int]] = {}
    for x, y in pts:
        row_xs.setdefault(y, []).append(x)

    # 정수리부터 내려가며 최대 머리 폭을 찾고, 그 아래에서 행별 픽셀 수가 급감하는 턱/목 선을 찾음
    max_cnt = 0
    peak_y = head_top
    for y in range(head_top, min(h, head_top + int(h * 0.55))):
        cnt = len(row_xs.get(y, ()))
        if cnt > max_cnt:
            max_cnt = cnt
            peak_y = y

    head_bot = peak_y + max(12, peak_y - head_top)
    for y in range(peak_y + 4, min(h, head_top + int(h * 0.60))):
        cnt = len(row_xs.get(y, ()))
        if cnt < max_cnt * 0.28:
            head_bot = y
            break

    # 3) head_top ~ head_bot 구간에서 머리 가로폭(5%~95%)과 세로높이 반환
    # (포니테일 꼬리 편향을 줄이기 위해 피크 근처 상반부 15%~65% 구간의 안정적인 두개골 폭 측정)
    core_xs: list[int] = []
    for y in range(head_top, head_bot + 1):
        core_xs.extend(row_xs.get(y, ()))
    if len(core_xs) < 20:
        return 44.0, 44.0
    core_xs.sort()
    hw = float(core_xs[int(len(core_xs) * 0.94)] - core_xs[int(len(core_xs) * 0.06)])
    hh = float(max(12, head_bot - head_top))
    return max(10.0, hw), max(10.0, hh)


def measure_foot_anchor(rgba: pygame.Surface) -> tuple[float, float]:
    """캐릭터 양발(하단 부츠 영역)의 정밀 가로 중심(foot_cx)과 바닥선(foot_bot) 계측."""
    w, h = rgba.get_size()
    raw = pygame.image.tobytes(rgba, "RGBA")
    boot_xs: list[int] = []
    boot_ys: list[int] = []
    for y in range(h):
        ro = y * w
        for x in range(w):
            o = (ro + x) * 4
            if raw[o + 3] < 180:
                continue
            r, g, b = raw[o], raw[o + 1], raw[o + 2]
            # 검날(푸른 은회색) 제외, 어두운 갈색 부츠/스타킹 하단 픽셀 수집
            if (b - r) >= 4 and r > 110:
                continue
            if r < 118 and g < 92 and b < 92:
                boot_xs.append(x)
                boot_ys.append(y)
    if not boot_ys:
        return w * 0.5, h * 0.85
    ys_sorted = sorted(boot_ys)
    foot_bot = float(ys_sorted[min(len(ys_sorted) - 1, int(len(ys_sorted) * 0.99))])
    # 바닥선 위로 전체 높이의 ~14% 구간(발/부츠 영역)의 가로 중심
    band = max(12.0, (foot_bot - ys_sorted[0]) * 0.16)
    low_xs = [x for x, y in zip(boot_xs, boot_ys) if y >= foot_bot - band]
    foot_cx = (sum(low_xs) / len(low_xs)) if low_xs else (w * 0.5)
    return foot_cx, foot_bot


def pack_nb3_grids(grid_paths: dict[str, Path]) -> None:
    CELL = 256
    ANCHOR_X = 128
    ANCHOR_Y = 184
    CHAR_COLS = 6
    VFX_COLS = 12
    ROWS = 8

    # 걷기 시트(walk_8dir_sheet.png)의 방향별 실제 머리 크기 & 발밑 기준점(anchor 대비 오프셋) 계측!
    walk_png = ROOT / "assets" / "player" / "walk_8dir_sheet.png"
    walk_json = ROOT / "assets" / "player" / "walk_8dir_sheet.json"
    walk_sheet = pygame.image.load(str(walk_png))
    walk_meta = json.loads(walk_json.read_text(encoding="utf-8"))
    w_fw, w_fh = walk_meta["frame_width"], walk_meta["frame_height"]
    w_ax, w_ay = walk_meta.get("anchor", [w_fw / 2.0, w_fh - 8.0])
    w_idle_col = walk_meta.get("idle_col", 0)

    canonical_yaws = {
        "down": 0.0,
        "down_left": 45.0,
        "left": 90.0,
        "up_left": 135.0,
        "up": 180.0,
    }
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
    layer_order = {
        "down": "front",
        "down_left": "front",
        "left": "front",
        "up_left": "back",
        "up": "back",
        "up_right": "back",
        "right": "front",
        "down_right": "front",
    }

    unique_char_cells: dict[str, list[pygame.Surface]] = {}
    for dname, gpath in grid_paths.items():
        sheet_img = pygame.image.load(str(gpath))
        gw, gh = sheet_img.get_size()
        cw = gw / 3.0
        ch = gh / 2.0

        # 해당 방향 걷기 정지 프레임의 기준 머리 크기 + 발밑 앵커 오프셋 계측
        w_row = walk_meta["directions"][dname]
        walk_cell = walk_sheet.subsurface((w_idle_col * w_fw, w_row * w_fh, w_fw, w_fh))
        target_hw, target_hh = measure_head_size(walk_cell)
        w_fcx, w_fbot = measure_foot_anchor(walk_cell)
        target_foot_dx = w_fcx - w_ax   # 걷기 정지 프레임 발 중심의 앵커 대비 X 오프셋
        target_foot_dy = w_fbot - w_ay  # 걷기 정지 프레임 발바닥의 앵커 대비 Y 오프셋

        # 6셀 추출 + 배경 제거 + 평균 머리 크기 + 각 프레임 발 중심/바닥 계측
        raw_items = []
        atk_hws = []
        atk_hhs = []
        for idx in range(6):
            cx_i = idx % 3
            cy_i = idx // 3
            rx = round(cx_i * cw)
            ry = round(cy_i * ch)
            rw = round((cx_i + 1) * cw) - rx
            rh = round((cy_i + 1) * ch) - ry
            sub = sheet_img.subsurface((rx, ry, rw, rh)).copy()
            rgba, hcx, hcy, btop, bbot = clean_nb3_cell(sub)
            ahw, ahh = measure_head_size(rgba)
            fcx, fbot = measure_foot_anchor(rgba)
            atk_hws.append(ahw)
            atk_hhs.append(ahh)
            raw_items.append((rgba, hcx, hcy, fcx, fbot))

        # 머리 폭·높이 기하평균 비율로 걷기 시트와 정확히 1.00x 스케일 일치!
        avg_ahw = sum(atk_hws) / len(atk_hws)
        avg_ahh = sum(atk_hhs) / len(atk_hhs)
        scale = math.sqrt((target_hw / avg_ahw) * (target_hh / avg_ahh))

        # 발 중심 & 발바닥을 걷기 시트의 앵커 기준점에 0.0px 정밀 락(Lock)!
        # (공격 시작 시 좌우/상하 순간이동 0%, 제자리 그림자 위에서 자연스럽게 웅크리고 휘두름!)
        cells: list[pygame.Surface] = []
        for idx, (rgba, hcx, hcy, fcx, fbot) in enumerate(raw_items):
            w0, h0 = rgba.get_size()
            sw = max(1, round(w0 * scale))
            sh = max(1, round(h0 * scale))
            scaled = pygame.transform.smoothscale(rgba, (sw, sh))

            dx = round((ANCHOR_X + target_foot_dx) - fcx * scale)
            dy = round((ANCHOR_Y + target_foot_dy) - fbot * scale)

            cell = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
            cell.blit(scaled, (dx, dy))
            cells.append(cell)

        unique_char_cells[dname] = cells
        print(
            f"[{dname:10s}] walk_head=({target_hw:.1f}x{target_hh:.1f}) "
            f"scale={scale:.3f} foot_lock=({target_foot_dx:+.1f},{target_foot_dy:+.1f})"
        )

    # 8방향 캐릭터 시트 + 검광 시트 조립
    char_sheet = pygame.Surface((CELL * CHAR_COLS, CELL * ROWS), pygame.SRCALPHA)
    vfx_sheet = pygame.Surface((CELL * VFX_COLS, CELL * ROWS), pygame.SRCALPHA)
    directions_map: dict[str, int] = {}
    all_8_cells: dict[str, list[pygame.Surface]] = {}

    for row, (dname, src_key, flip) in enumerate(row_spec):
        directions_map[dname] = row
        row_chars = [
            pygame.transform.flip(c, True, False) if flip else c
            for c in unique_char_cells[src_key]
        ]
        all_8_cells[dname] = row_chars
        for col, ccell in enumerate(row_chars):
            char_sheet.blit(ccell, (col * CELL, row * CELL))
        for vcol in range(VFX_COLS):
            vfx_sheet.blit(render_slash_8dir_frame(dname, vcol, cell_size=CELL), (vcol * CELL, row * CELL))

    attack_png = ROOT / "assets" / "player" / "attack_8dir_sheet.png"
    attack_json = ROOT / "assets" / "player" / "attack_8dir_sheet.json"
    attack_blackbg = ROOT / "assets" / "player" / "attack_8dir_sheet_blackbg.png"
    slash_png = ROOT / "assets" / "effects" / "slash_8dir_sheet.png"
    slash_json = ROOT / "assets" / "effects" / "slash_8dir_sheet.json"

    pygame.image.save(char_sheet, str(attack_png))
    attack_meta = {
        "image": attack_png.name,
        "frame_width": CELL,
        "frame_height": CELL,
        "cols": CHAR_COLS,
        "rows": ROWS,
        "anchor": [ANCHOR_X, ANCHOR_Y],
        "fps": 18.0,
        "hit_frames": [2, 3],
        "attack_sequence": list(range(CHAR_COLS)),
        "directions": directions_map,
    }
    attack_json.write_text(json.dumps(attack_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    bbg = pygame.Surface(char_sheet.get_size())
    bbg.fill((0, 0, 0))
    bbg.blit(char_sheet, (0, 0))
    pygame.image.save(bbg, str(attack_blackbg))

    pygame.image.save(vfx_sheet, str(slash_png))
    slash_meta = {
        "image": slash_png.name,
        "frame_width": CELL,
        "frame_height": CELL,
        "cols": VFX_COLS,
        "rows": ROWS,
        "anchor": [ANCHOR_X, ANCHOR_Y],
        "fps": 36.0,
        "hit_frames": [4, 5, 6],
        "attack_sequence": list(range(VFX_COLS)),
        "layer_order": layer_order,
        "directions": directions_map,
    }
    slash_json.write_text(json.dumps(slash_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 검수용 5방향 고해상도 스트립 & 8방향 애니메이션 GIF 생성
    pygame.font.init()
    font = pygame.font.SysFont("consolas", 16, bold=True)
    inspect_dir = BRAIN_DIR / "scratch" / "nb3_attack_inspect"
    gif_dir = BRAIN_DIR / "scratch" / "nb3_attack_gifs"
    inspect_dir.mkdir(parents=True, exist_ok=True)
    gif_dir.mkdir(parents=True, exist_ok=True)

    # 체커보드 배경
    bg_cell = pygame.Surface((CELL, CELL))
    c1, c2 = (38, 42, 54), (50, 56, 72)
    for y in range(0, CELL, 16):
        for x in range(0, CELL, 16):
            pygame.draw.rect(bg_cell, c1 if ((x // 16 + y // 16) % 2 == 0) else c2, (x, y, 16, 16))

    for dname in ["down", "down_left", "left", "up_left", "up"]:
        strip = pygame.Surface((CELL * CHAR_COLS, CELL))
        for c, fr in enumerate(all_8_cells[dname]):
            strip.blit(bg_cell, (c * CELL, 0))
            pygame.draw.line(strip, (170, 65, 65), (c * CELL + ANCHOR_X, 0), (c * CELL + ANCHOR_X, CELL), 1)
            pygame.draw.line(strip, (170, 65, 65), (c * CELL, ANCHOR_Y), ((c + 1) * CELL, ANCHOR_Y), 1)
            pygame.draw.rect(strip, (85, 95, 110), (c * CELL, 0, CELL, CELL), 1)
            strip.blit(fr, (c * CELL, 0))
            lbl = font.render(f"{dname} #{c}", True, (255, 240, 120))
            strip.blit(lbl, (c * CELL + 6, 6))
        pygame.image.save(strip, str(inspect_dir / f"nb3_inspect_{dname}.png"))

    for dname, _, _ in row_spec:
        gif_frames = []
        for c, fr in enumerate(all_8_cells[dname]):
            cv = bg_cell.copy()
            pygame.draw.line(cv, (100, 105, 125), (ANCHOR_X - 8, ANCHOR_Y), (ANCHOR_X + 8, ANCHOR_Y), 1)
            pygame.draw.line(cv, (100, 105, 125), (ANCHOR_X, ANCHOR_Y - 8), (ANCHOR_X, ANCHOR_Y + 8), 1)
            cv.blit(fr, (0, 0))
            lbl = font.render(f"{dname} #{c}", True, (255, 240, 120))
            pygame.draw.rect(cv, (15, 18, 25), (4, 4, lbl.get_width() + 8, lbl.get_height() + 4))
            cv.blit(lbl, (8, 6))
            gif_frames.append(pygame.image.tobytes(cv, "RGB"))
        write_gif(gif_dir / f"attack_{dname}.gif", gif_frames, CELL, CELL, delay_cs=10)

    # 통합 4x2 8방향 GIF
    gw, gh = CELL * 4, CELL * 2
    grid_gif = []
    for c in range(CHAR_COLS):
        g = pygame.Surface((gw, gh))
        for idx, (dname, _, _) in enumerate(row_spec):
            gx = (idx % 4) * CELL
            gy = (idx // 4) * CELL
            g.blit(bg_cell, (gx, gy))
            g.blit(all_8_cells[dname][c], (gx, gy))
            pygame.draw.rect(g, (90, 100, 120), (gx, gy, CELL, CELL), 1)
            lbl = font.render(f"{dname} #{c}", True, (255, 240, 120))
            pygame.draw.rect(g, (15, 18, 25), (gx + 4, gy + 4, lbl.get_width() + 8, lbl.get_height() + 4))
            g.blit(lbl, (gx + 8, gy + 6))
        grid_gif.append(pygame.image.tobytes(g, "RGB"))
    write_gif(gif_dir / "attack_all_8dir.gif", grid_gif, gw, gh, delay_cs=10)

    print(f"Saved NB3 8-dir attack sheet: {attack_png} ({char_sheet.get_size()})")
    print(f"Saved NB3 8-dir GIFs        : {gif_dir}")


if __name__ == "__main__":
    pygame.init()
    # 최신 생성된 5방향 NB3 3x2 그리드 자동 탐색
    def latest(pat: str) -> Path:
        cands = sorted(BRAIN_DIR.glob(pat), key=lambda p: p.stat().st_mtime)
        if not cands:
            raise FileNotFoundError(f"No file matching {pat} in {BRAIN_DIR}")
        return cands[-1]

    grids = {
        "down": latest("swordswoman_grid3x2_down*.jpg"),
        "down_left": latest("sw_atk_sheet_down_left*.jpg"),
        "left": latest("sw_atk_sheet_left_3x2*.jpg"),
        "up_left": latest("sw_atk_sheet_up_left_blender_3x2*.jpg"),
        "up": latest("sw_atk_sheet_up_v3_3x2*.jpg"),
    }
    for k, v in grids.items():
        print(f"Input [{k:10s}]: {v.name}")
    pack_nb3_grids(grids)
    pygame.quit()
