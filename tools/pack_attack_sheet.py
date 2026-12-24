"""
순수 직선 검 휘두르기(Wan 2.2 I2V) 프레임을 캐릭터 전용 공격 시트(attack_sheet)로 패킹하고,
4방향 100% 대칭·통일된 애니메 셀 셰이딩 반달 검광 이펙트를 별도의 독립 시트(slash_sheet)로
분리 생성하는 도구.

이펙트 분리 설계 장점:
  - 파워업(사거리 확대·속성 부여)이나 무기 교체 시 캐릭터 시트를 다시 뽑지 않고
    slash_sheet만 교체/스케일/색조 변환해 런타임 합성 가능
  - attack_sheet.json과 slash_sheet.json이 동일한 셀(192x192)·앵커([96, 152])·6프레임 규약을 공유
  - slash_sheet.json의 layer_order("front" | "back")에 따라 up 방향은 캐릭터 뒤, 나머지는 앞에 렌더링

실행 방법:
    d:\\Study\\py_game\\.venv\\Scripts\\python.exe tools\\pack_attack_sheet.py <wan_sword_clean_dir>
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
    """
    순수 직선 검 캐릭터 프레임의 흰 배경을 외곽 Flood-Fill로 투명화하고,
    1px 안티앨리어싱 흰 테두리(halo)를 제거합니다.
    반환값: (RGBA Surface, head_cx, foot_bot_y)
    """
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

    # 캐릭터 머리 중심(head_cx) 추정: 중앙 머리 밴드(x: 185..327, y: 120..240)
    hx_sum = h_cnt = 0
    for y in range(120, 240):
        ro = y * w
        for x in range(185, 327):
            if not vis[ro + x]:
                hx_sum += x
                h_cnt += 1
    head_cx = (hx_sum / h_cnt) if h_cnt > 50 else 256.0

    # 발밑 y 추정 (중앙 하단 갈색 부츠 최하단)
    foot_bot = 415
    for y in range(430, 330, -1):
        ro = y * w
        found = False
        for x in range(195, 317):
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


def render_slash_frame(
    direction: str,
    frame_idx: int,
    cell_size: int = 192,
) -> pygame.Surface:
    """
    4방향 완전 대칭·통일된 12프레임(36 FPS, 기존 2배 컷수) 애니메 셀 셰이딩 검광 스미어를
    4x 슈퍼샘플링으로 부드럽게 렌더링합니다.
      frame 0     : 없음 (순수 준비 자세)
      frame 1~3   : 가속하며 뻗어 나가는 선단
      frame 4~6   : 임팩트 정점 (가장 굵고 시원한 반달 스윕)
      frame 7~8   : 끝단 도달 후 꼬리가 빠르게 따라오며 날렵하게 좁아짐
      frame 9~10  : 3가닥 시안-골드 스트릭으로 자연스럽게 흩어지며 소멸
      frame 11    : 없음 (순수 마무리 자세)
    """
    out = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
    if frame_idx <= 0 or frame_idx >= 11:
        return out

    SS = 4
    hi = pygame.Surface((cell_size * SS, cell_size * SS), pygame.SRCALPHA)

    cfg = {
        # down: 다리·무릎 앞쪽을 낮게 가로지르는 하단 반달(⌣) — 검날(a16->a24) 궤적과 정확히 일치!
        "down": (96.0, 102.0, 74.0, 56.0, 10.0, 170.0),
        # up: down과 대칭되는 상단 전방 반달(⌒)
        "up": (96.0, 96.0, 74.0, 56.0, -170.0, -10.0),
        # left: 얼굴·몸 전방 좌측에만 펼쳐지는 수직 반달(()
        "left": (90.0, 102.0, 66.0, 68.0, -102.0, -258.0),
        # right: left의 정확한 좌우 대칭 반달())
        "right": (102.0, 102.0, 66.0, 68.0, -78.0, 78.0),
    }
    cx, cy, rx, ry, full_a0, full_a1 = cfg[direction]
    cx *= SS
    cy *= SS
    rx *= SS
    ry *= SS

    # 12프레임 부드러운 커브: (t0, t1, max_thick, alpha_mul, fragment_mode)
    anim_params = {
        1: (0.00, 0.26, 8.5 * SS, 0.72, False),
        2: (0.00, 0.46, 13.5 * SS, 0.90, False),
        3: (0.02, 0.66, 18.5 * SS, 0.98, False),
        4: (0.05, 0.83, 22.0 * SS, 1.00, False),
        5: (0.12, 0.94, 21.0 * SS, 1.00, False),
        6: (0.21, 1.00, 18.5 * SS, 0.96, False),
        7: (0.33, 1.00, 15.0 * SS, 0.90, False),
        8: (0.46, 1.00, 11.5 * SS, 0.80, False),
        9: (0.56, 1.00, 9.5 * SS, 0.72, True),
        10: (0.68, 1.00, 6.5 * SS, 0.44, True),
    }
    t0, t1, thick, alpha_mul, fragment = anim_params[frame_idx]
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


def pack_separated_sheets(
    wan_dir: Path,
    attack_png: Path,
    attack_json: Path,
    slash_sheet_png: Path,
    slash_sheet_json: Path,
    effect_png: Path | None = None,
    preview_png: Path | None = None,
) -> None:
    """
    1) assets/player/attack_sheet.png + .json  : 순수 캐릭터 직선 검 휘두르기 시트 (이펙트 미포함)
    2) assets/effects/slash_sheet.png + .json  : 독립 4방향 검광 이펙트 시트 (파워업/무기 변경 대응)
    """
    picks: dict[str, tuple[str, list[int], bool]] = {
        # down: 검날이 우측 허리(a16) -> 우하단(a18) -> 다리 정중앙 하단(a20) -> 좌하단(a21,22) -> 좌측(a24)으로 낮게 베기!
        "down": ("sword_down_low_a", [16, 18, 20, 21, 22, 24], False),
        "left": ("sword_left", [9, 12, 14, 15, 17, 20], False),
        "right": ("sword_left", [9, 12, 14, 15, 17, 20], True),
        "up": ("sword_up", [12, 13, 15, 16, 18, 20], False),
    }
    layer_order = {"down": "front", "left": "front", "right": "front", "up": "back"}

    EXACT_SCALE = 112.0 / 280.0
    CELL = 192
    ANCHOR_X = 96
    ANCHOR_Y = 152
    CHAR_COLS = 6
    VFX_COLS = 12  # 검광 이펙트는 캐릭터 컷수의 2배(12프레임, 36 FPS)로 초매끄럽게!
    ROWS = 4
    row_order = ["down", "left", "right", "up"]

    char_sheet = pygame.Surface((CELL * CHAR_COLS, CELL * ROWS), pygame.SRCALPHA)
    vfx_sheet = pygame.Surface((CELL * VFX_COLS, CELL * ROWS), pygame.SRCALPHA)
    composed_preview = pygame.Surface((CELL * VFX_COLS, CELL * ROWS), pygame.SRCALPHA)

    for row, dname in enumerate(row_order):
        sub, fidxs, flip = picks[dname]
        base_surf = pygame.image.load(str(wan_dir / sub / f"{sub}_00001_.png"))
        if flip:
            base_surf = pygame.transform.flip(base_surf, True, False)
        _, base_hcx, base_foot = remove_white_bg_clean(base_surf)
        print(f"[{dname:5s}] base_hcx={base_hcx:.1f}, base_foot={base_foot}")

        char_cells: list[pygame.Surface] = []
        for col, fidx in enumerate(fidxs):
            p = wan_dir / sub / f"{sub}_{fidx:05d}_.png"
            surf = pygame.image.load(str(p))
            if flip:
                surf = pygame.transform.flip(surf, True, False)
            rgba, hcx, _ = remove_white_bg_clean(surf)
            blended_cx = hcx * 0.65 + base_hcx * 0.35
            char_cell = place_in_attack_cell(
                rgba,
                head_cx=blended_cx,
                foot_bot=base_foot,
                scale=EXACT_SCALE,
                cell_size=CELL,
                anchor_x=ANCHOR_X,
                anchor_y=ANCHOR_Y,
            )
            char_sheet.blit(char_cell, (col * CELL, row * CELL))
            char_cells.append(char_cell)

        for vcol in range(VFX_COLS):
            slash_cell = render_slash_frame(dname, vcol, cell_size=CELL)
            vfx_sheet.blit(slash_cell, (vcol * CELL, row * CELL))
            char_cell = char_cells[vcol // 2]
            if layer_order[dname] == "back":
                composed_preview.blit(slash_cell, (vcol * CELL, row * CELL))
                composed_preview.blit(char_cell, (vcol * CELL, row * CELL))
            else:
                composed_preview.blit(char_cell, (vcol * CELL, row * CELL))
                composed_preview.blit(slash_cell, (vcol * CELL, row * CELL))

    # 1) 순수 캐릭터 공격 시트 저장 (6열 x 4행, 18 FPS)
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
        "directions": {"down": 0, "left": 1, "right": 2, "up": 3},
    }
    attack_json.write_text(json.dumps(attack_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2) 독립 검광 이펙트 시트 저장 (12열 x 4행, 36 FPS -> 캐릭터 공격 시간과 100% 동기화!)
    slash_sheet_png.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(vfx_sheet, str(slash_sheet_png))
    slash_meta = {
        "image": slash_sheet_png.name,
        "frame_width": CELL,
        "frame_height": CELL,
        "cols": VFX_COLS,
        "rows": ROWS,
        "anchor": [ANCHOR_X, ANCHOR_Y],
        "fps": 36.0,
        "hit_frames": [4, 5, 6],
        "attack_sequence": list(range(VFX_COLS)),
        "layer_order": layer_order,
        "directions": {"down": 0, "left": 1, "right": 2, "up": 3},
    }
    slash_sheet_json.write_text(json.dumps(slash_meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 3) 단독 검기 아이콘/스틸 에셋
    if effect_png is not None:
        effect_png.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(render_slash_frame("right", 4, cell_size=CELL), str(effect_png))

    # 4) 검증용 프리뷰 (런타임 합성 시 어떻게 보이는지 확인)
    if preview_png is not None:
        bg = pygame.Surface(composed_preview.get_size())
        c1, c2 = (76, 128, 70), (96, 152, 86)
        for y in range(0, bg.get_height(), 16):
            for x in range(0, bg.get_width(), 16):
                bg.fill(c1 if ((x // 16 + y // 16) % 2 == 0) else c2, (x, y, 16, 16))
        bg.blit(composed_preview, (0, 0))
        pygame.image.save(bg, str(preview_png))

    print(f"Saved pure character attack sheet: {attack_png} ({char_sheet.get_size()})")
    print(f"Saved independent slash VFX sheet: {slash_sheet_png} ({vfx_sheet.get_size()})")


if __name__ == "__main__":
    pygame.init()
    default_wan = Path(
        r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\wan_sword_clean"
    )
    wan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_wan
    root = Path(__file__).resolve().parent.parent
    pack_separated_sheets(
        wan_dir=wan_path,
        attack_png=root / "assets" / "player" / "attack_sheet.png",
        attack_json=root / "assets" / "player" / "attack_sheet.json",
        slash_sheet_png=root / "assets" / "effects" / "slash_sheet.png",
        slash_sheet_json=root / "assets" / "effects" / "slash_sheet.json",
        effect_png=root / "assets" / "effects" / "slash.png",
        preview_png=default_wan.parent / "attack_separated_preview.png",
    )
    pygame.quit()
