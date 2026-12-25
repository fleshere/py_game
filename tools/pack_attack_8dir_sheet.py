"""
여검사 5방향(down, down_left, left, up_left, up) 순수 직선 검 휘두르기(Wan 2.2 I2V) 프레임을
8방향 순수 캐릭터 공격 시트(attack_8dir_sheet.png + .json)로 패킹하고,
4방향/8방향 완전 대칭 12컷(36 FPS) 검광 이펙트 시트(slash_8dir_sheet.png + .json)를
완전히 분리 생성하는 도구.

행 순서 (walk_8dir_sheet.json과 동일한 시계 방향):
  Row 0: down       (S  - 남)
  Row 1: down_left  (SW - 남서)
  Row 2: left       (W  - 서)
  Row 3: up_left    (NW - 북서)
  Row 4: up         (N  - 북)
  Row 5: up_right   (NE - 북동, up_left 좌우 대칭)
  Row 6: right      (E  - 동,   left 좌우 대칭)
  Row 7: down_right (SE - 남동, down_left 좌우 대칭)

실행 방법:
    d:\\Study\\py_game\\.venv\\Scripts\\python.exe tools\\pack_attack_8dir_sheet.py <wan_sw_attack_dir>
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


def remove_white_bg_clean(surf: pygame.Surface) -> tuple[pygame.Surface, float, int]:
    """외곽 4변 Flood-Fill 흰 배경 투명화 + 1px 디프린징 + 머리 가로 중심/발밑 계측."""
    w, h = surf.get_size()
    clean = surf.copy()
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, w, 8))
    pygame.draw.rect(clean, (255, 255, 255), (0, h - 10, w, 10))
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, 8, h))
    pygame.draw.rect(clean, (255, 255, 255), (w - 8, 0, 8, h))

    rgb = pygame.image.tobytes(clean, "RGB")
    total = w * h

    is_bg = bytearray(total)
    for i in range(total):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        mn = r if (r <= g and r <= b) else (g if g <= b else b)
        mx = r if (r >= g and r >= b) else (g if g >= b else b)
        if mn >= 226 and (mx - mn) <= 24:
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

    # 내부에 갇힌 순백 배경 포켓(팔·검·포니테일·스카프 사이) 제거
    # 캐릭터 흰 셔츠/리본은 따뜻한 크림/음영색(채도 또는 명도 차)이므로 순백(mn>=242, sat<=10) 덩어리(>=35px)만 안전하게 제거
    checked_inner = bytearray(total)
    for idx0 in range(total):
        if vis[idx0] or checked_inner[idx0]:
            continue
        r0, g0, b0 = rgb[idx0 * 3], rgb[idx0 * 3 + 1], rgb[idx0 * 3 + 2]
        mn0 = r0 if (r0 <= g0 and r0 <= b0) else (g0 if g0 <= b0 else b0)
        mx0 = r0 if (r0 >= g0 and r0 >= b0) else (g0 if g0 >= b0 else b0)
        if mn0 < 242 or (mx0 - mn0) > 10:
            continue
        comp: list[int] = [idx0]
        checked_inner[idx0] = 1
        iq: deque[int] = deque([idx0])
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
                if ni < 0 or vis[ni] or checked_inner[ni]:
                    continue
                rn, gn, bn = rgb[ni * 3], rgb[ni * 3 + 1], rgb[ni * 3 + 2]
                mnn = rn if (rn <= gn and rn <= bn) else (gn if gn <= bn else bn)
                mxn = rn if (rn >= gn and rn >= bn) else (gn if gn >= bn else bn)
                if mnn >= 238 and (mxn - mnn) <= 14:
                    checked_inner[ni] = 1
                    comp.append(ni)
                    iq.append(ni)
        if len(comp) >= 35:
            for ci in comp:
                vis[ci] = 1

    # 캐릭터 실루엣(가장 큰 연결 컴포넌트 1개)만 남기고 분리된 모든 부유 잔여물 제거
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

    rgba = bytearray(total * 4)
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
                if lum > 160.0:
                    af = max(0.0, min(1.0, (246.0 - lum) / 86.0))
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

    hx_sum = h_cnt = 0
    for y in range(120, 240):
        ro = y * w
        for x in range(185, 327):
            if not vis[ro + x]:
                hx_sum += x
                h_cnt += 1
    head_cx = (hx_sum / h_cnt) if h_cnt > 50 else 256.0

    foot_bot = 415
    for y in range(435, 330, -1):
        ro = y * w
        found = False
        for x in range(190, 322):
            i = ro + x
            if vis[i]:
                continue
            r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
            if r < 145 and g < 115 and b < 115:
                foot_bot = y
                found = True
                break
        if found:
            break

    return pygame.image.frombytes(bytes(rgba), (w, h), "RGBA"), head_cx, foot_bot


def _build_tapered_ribbon(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    a_start_deg: float,
    a_end_deg: float,
    max_thickness: float,
    outer_bias: float = 0.0,
    steps: int = 44,
    lead_power: float = 0.42,
    tail_power: float = 1.65,
) -> list[tuple[float, float]]:
    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []
    a0 = math.radians(a_start_deg)
    a1 = math.radians(a_end_deg)

    for k in range(steps + 1):
        t = k / steps
        ang = a0 + (a1 - a0) * t
        envelope = (t ** tail_power) * ((1.0 - t) ** lead_power)
        peak_t = tail_power / (tail_power + lead_power)
        peak_val = (peak_t ** tail_power) * ((1.0 - peak_t) ** lead_power)
        w_t = max_thickness * (envelope / max(peak_val, 1e-6))

        ca, sa = math.cos(ang), math.sin(ang)
        r_out_x = rx + outer_bias + w_t * 0.35
        r_out_y = ry + outer_bias + w_t * 0.35
        r_in_x = max(2.0, rx + outer_bias - w_t * 0.65)
        r_in_y = max(2.0, ry + outer_bias - w_t * 0.65)

        outer_pts.append((cx + ca * r_out_x, cy + sa * r_out_y))
        inner_pts.append((cx + ca * r_in_x, cy + sa * r_in_y))

    return outer_pts + list(reversed(inner_pts))


def render_slash_8dir_frame(
    direction: str,
    frame_idx: int,
    cell_size: int = 192,
) -> pygame.Surface:
    """
    8방향 완전 대칭 12프레임(36 FPS) 애니메 셀 셰이딩 반달 검광 스미어 (4x 슈퍼샘플링).
    우측 계열(down_right, right, up_right)은 좌측 계열을 정확히 좌우 미러링해 100% 대칭!
    """
    mirror_map = {
        "down_right": "down_left",
        "right": "left",
        "up_right": "up_left",
    }
    if direction in mirror_map:
        src = render_slash_8dir_frame(mirror_map[direction], frame_idx, cell_size=cell_size)
        return pygame.transform.flip(src, True, False)

    out = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
    if frame_idx <= 0 or frame_idx >= 11:
        return out

    SS = 4
    hi = pygame.Surface((cell_size * SS, cell_size * SS), pygame.SRCALPHA)

    # 고유 5방향 실측 검끝(tip) 궤적 기반 중심(cx, cy), 반경(rx, ry), 시작각->끝각 (256x256 셀 좌표계 기준!)
    # 수학 각도: 0°=+X(우), +90°=+Y(하), ±180°=-X(좌), -90°=-Y(상)
    # (양의 span = 시계 방향 CW, 음의 span = 반시계 방향 CCW)
    cfg = {
        # S (down): 좌(+178°) -> 하단 다리 앞(+90°) -> 우(+12°) [반시계 CCW, 검끝 실측 동기화!]
        "down": (126.0, 142.0, 74.0, 48.0, 178.0, 12.0),
        # SW (down_left): 좌상(-142°) -> 좌하(-195°) -> 하단(-255°) -> 우하(-312°) [반시계 CCW]
        "down_left": (118.0, 146.0, 76.0, 50.0, -142.0, -312.0),
        # W (left): 상단(-108°) -> 좌측 정면(-175°) -> 하단(-252°) [반시계 CCW]
        "left": (124.0, 142.0, 72.0, 56.0, -108.0, -252.0),
        # NW (up_left): 좌측(-200°) -> 좌상 정면(-135°) -> 머리 조금 지난 지점(-62°)에서 깔끔하게 종료 (138° 균형 범위!)
        "up_left": (122.0, 146.0, 76.0, 66.0, -200.0, -62.0),
        # N (up): 좌측(-168°) -> 좌상(-120°) -> 상단 정면(-85°) -> 우상(-45°) -> 우측(-8°) [시계 CW!]
        "up": (128.0, 144.0, 80.0, 76.0, -168.0, -8.0),
    }
    cx, cy, rx, ry, full_a0, full_a1 = cfg[direction]
    scale_c = cell_size / 256.0
    cx = cx * scale_c * SS
    cy = cy * scale_c * SS
    rx = rx * scale_c * SS
    ry = ry * scale_c * SS

    # 12프레임(36 FPS) 선단(t1)을 6컷 캐릭터 은검 끝단 진행도에 1:1 위상 동기화!
    # (검광이 칼보다 먼저 앞서 나가지 않고, 항상 은검 날 끝 바로 뒤를 추격하며 소멸!)
    anim_params = {
        1: None,
        2: (0.00, 0.20, 9.5 * SS, 0.74, False),
        3: (0.02, 0.30, 14.0 * SS, 0.90, False),
        4: (0.05, 0.44, 18.5 * SS, 0.98, False),
        5: (0.09, 0.56, 21.5 * SS, 1.00, False),
        6: (0.16, 0.72, 21.0 * SS, 1.00, False),
        7: (0.26, 0.84, 18.0 * SS, 0.95, False),
        8: (0.38, 0.95, 14.5 * SS, 0.86, False),
        9: (0.52, 1.00, 11.0 * SS, 0.76, True),
        10: (0.68, 1.00, 7.5 * SS, 0.48, True),
    }
    param = anim_params.get(frame_idx)
    if param is None:
        return out
    t0, t1, thick, alpha_mul, fragment = param
    span = full_a1 - full_a0
    a0 = full_a0 + span * t0
    a1 = full_a0 + span * t1

    if not fragment:
        pts_glow = _build_tapered_ribbon(cx, cy, rx, ry, a0, a1, thick * 1.28, outer_bias=1.2 * SS)
        pygame.draw.polygon(hi, (30, 210, 255, round(72 * alpha_mul)), pts_glow)

        pts_cyan = _build_tapered_ribbon(cx, cy, rx, ry, a0, a1, thick * 0.96, outer_bias=0.6 * SS)
        pygame.draw.polygon(hi, (28, 218, 255, round(230 * alpha_mul)), pts_cyan)

        pts_gold = _build_tapered_ribbon(
            cx, cy, rx, ry,
            a0 + (a1 - a0) * 0.14, a1,
            thick * 0.56, outer_bias=thick * 0.18,
        )
        pygame.draw.polygon(hi, (255, 232, 108, round(238 * alpha_mul)), pts_gold)

        pts_core = _build_tapered_ribbon(
            cx, cy, rx, ry,
            a0 + (a1 - a0) * 0.30, a1,
            thick * 0.28, outer_bias=thick * 0.28,
        )
        pygame.draw.polygon(hi, (255, 255, 248, round(250 * alpha_mul)), pts_core)

        if frame_idx in (3, 4, 5, 6, 7):
            pts_sub = _build_tapered_ribbon(
                cx, cy, rx * 0.85, ry * 0.85,
                a0, a0 + (a1 - a0) * 0.72,
                thick * 0.20, outer_bias=0.0,
            )
            pygame.draw.polygon(hi, (130, 242, 255, round(170 * alpha_mul)), pts_sub)
    else:
        segs = [
            (0.00, 0.38, 1.00, thick * 0.65, (60, 226, 255, round(165 * alpha_mul))),
            (0.30, 0.80, 1.03, thick * 0.78, (255, 235, 130, round(185 * alpha_mul))),
            (0.62, 1.00, 0.96, thick * 0.52, (160, 248, 255, round(175 * alpha_mul))),
        ]
        for s0, s1, r_mul, th, col in segs:
            sa0 = a0 + (a1 - a0) * s0
            sa1 = a0 + (a1 - a0) * s1
            pts = _build_tapered_ribbon(cx, cy, rx * r_mul, ry * r_mul, sa0, sa1, th, steps=24)
            pygame.draw.polygon(hi, col, pts)

    return pygame.transform.smoothscale(hi, (cell_size, cell_size))


def place_in_attack_cell(
    rgba: pygame.Surface,
    head_cx: float,
    foot_bot: int,
    scale: float,
    cell_size: int = 192,
    anchor_x: int = 96,
    anchor_y: int = 152,
) -> pygame.Surface:
    w, h = rgba.get_size()
    sw = max(1, round(w * scale))
    sh = max(1, round(h * scale))
    scaled = pygame.transform.smoothscale(rgba, (sw, sh))
    dx = round(anchor_x - head_cx * scale)
    dy = round(anchor_y - foot_bot * scale)
    cell = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
    cell.blit(scaled, (dx, dy))
    return cell


def pack_8dir_attack_and_slash(
    wan_dir: Path,
    attack_png: Path,
    attack_json: Path,
    attack_blackbg_png: Path,
    slash_png: Path,
    slash_json: Path,
    preview_png: Path | None = None,
) -> None:
    # First-Last-Frame (17프레임) 고유 5방향에서 선별한 6프레임 (준비 -> 가속 -> 정점 -> 임팩트 -> 팔로우스루 -> 마무리)
    unique_picks: dict[str, tuple[str, list[int]]] = {
        "down": ("flf_down", [1, 4, 7, 10, 13, 17]),
        "down_left": ("flf_down_left", [1, 4, 7, 10, 13, 17]),
        "left": ("flf_left", [1, 4, 7, 10, 13, 17]),
        "up_left": ("flf_up_left", [1, 4, 7, 10, 13, 17]),
        "up": ("flf_up", [1, 4, 7, 10, 13, 17]),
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

    # 걷기 시트 본체 높이(112px)와 정확히 일치시키되, 256x256 넉넉한 셀로 검 휘두르기 동작이 잘리지 않게 확장
    EXACT_SCALE = 112.0 / 250.0
    CELL = 256
    ANCHOR_X = 128
    ANCHOR_Y = 184
    CHAR_COLS = 6
    VFX_COLS = 12
    ROWS = 8

    # 고유 5방향 캐릭터 셀 먼저 생성
    unique_char_cells: dict[str, list[pygame.Surface]] = {}
    for dname, (sub, fidxs) in unique_picks.items():
        base_surf = pygame.image.load(str(wan_dir / sub / f"{sub}_00001_.png"))
        _, base_hcx, base_foot = remove_white_bg_clean(base_surf)
        print(f"[{dname:10s}] base_hcx={base_hcx:.1f}, base_foot={base_foot}")
        cells: list[pygame.Surface] = []
        for fidx in fidxs:
            surf = pygame.image.load(str(wan_dir / sub / f"{sub}_{fidx:05d}_.png"))
            rgba, hcx, _ = remove_white_bg_clean(surf)
            blended_cx = hcx * 0.65 + base_hcx * 0.35
            cells.append(
                place_in_attack_cell(
                    rgba, blended_cx, base_foot, EXACT_SCALE, CELL, ANCHOR_X, ANCHOR_Y
                )
            )
        unique_char_cells[dname] = cells

    char_sheet = pygame.Surface((CELL * CHAR_COLS, CELL * ROWS), pygame.SRCALPHA)
    vfx_sheet = pygame.Surface((CELL * VFX_COLS, CELL * ROWS), pygame.SRCALPHA)
    # 6열 요약 프리뷰(임팩트 중심) 생성
    preview_sheet = pygame.Surface((CELL * CHAR_COLS, CELL * ROWS), pygame.SRCALPHA)
    directions_map: dict[str, int] = {}

    for row, (dname, src_key, flip) in enumerate(row_spec):
        directions_map[dname] = row
        row_chars = [
            pygame.transform.flip(c, True, False) if flip else c
            for c in unique_char_cells[src_key]
        ]
        for col, ccell in enumerate(row_chars):
            char_sheet.blit(ccell, (col * CELL, row * CELL))
            # 요약 프리뷰에는 짝수 검광 프레임(col*2) 합성
            scell = render_slash_8dir_frame(dname, min(VFX_COLS - 1, col * 2), cell_size=CELL)
            if layer_order[dname] == "back":
                preview_sheet.blit(scell, (col * CELL, row * CELL))
                preview_sheet.blit(ccell, (col * CELL, row * CELL))
            else:
                preview_sheet.blit(ccell, (col * CELL, row * CELL))
                preview_sheet.blit(scell, (col * CELL, row * CELL))

        for vcol in range(VFX_COLS):
            vfx_sheet.blit(render_slash_8dir_frame(dname, vcol, cell_size=CELL), (vcol * CELL, row * CELL))

    # 1) 순수 캐릭터 8방향 공격 시트 저장
    attack_png.parent.mkdir(parents=True, exist_ok=True)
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

    # 나노바나나 리파인용 흑배경 시트
    bbg = pygame.Surface(char_sheet.get_size())
    bbg.fill((0, 0, 0))
    bbg.blit(char_sheet, (0, 0))
    pygame.image.save(bbg, str(attack_blackbg_png))

    # 2) 독립 8방향 12컷 검광 이펙트 시트 저장
    slash_png.parent.mkdir(parents=True, exist_ok=True)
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

    if preview_png is not None:
        bg = pygame.Surface(preview_sheet.get_size())
        c1, c2 = (76, 128, 70), (96, 152, 86)
        for y in range(0, bg.get_height(), 16):
            for x in range(0, bg.get_width(), 16):
                bg.fill(c1 if ((x // 16 + y // 16) % 2 == 0) else c2, (x, y, 16, 16))
        bg.blit(preview_sheet, (0, 0))
        pygame.image.save(bg, str(preview_png))

    print(f"Saved 8-dir attack sheet: {attack_png} ({char_sheet.get_size()})")
    print(f"Saved 8-dir slash sheet : {slash_png} ({vfx_sheet.get_size()})")


if __name__ == "__main__":
    pygame.init()
    default_wan = Path(
        r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\wan_sw_flf"
    )
    wan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_wan
    root = Path(__file__).resolve().parent.parent
    pack_8dir_attack_and_slash(
        wan_dir=wan_path,
        attack_png=root / "assets" / "player" / "attack_8dir_sheet.png",
        attack_json=root / "assets" / "player" / "attack_8dir_sheet.json",
        attack_blackbg_png=root / "assets" / "player" / "attack_8dir_sheet_blackbg.png",
        slash_png=root / "assets" / "effects" / "slash_8dir_sheet.png",
        slash_json=root / "assets" / "effects" / "slash_8dir_sheet.json",
        preview_png=default_wan.parent / "sw_attack_8dir_preview.png",
    )
    pygame.quit()
