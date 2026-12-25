"""
Wan 2.2 I2V 5방향(down, down_left, left, up_left, up) 프레임 시퀀스를 자동 루프 탐색 +
헤드-락 안정화(Head-Lock Stabilization) + 배경 투명화하여
8방향 9열×8행 스프라이트 시트(walk_8dir_sheet.png + .json + 나노바나나 리파인용 흑배경 PNG)로 패킹하는 도구.

행 순서 (시계 방향, 참조 이미지와 동일):
  Row 0: down       (S  - 남)
  Row 1: down_left  (SW - 남서)
  Row 2: left       (W  - 서)
  Row 3: up_left    (NW - 북서)
  Row 4: up         (N  - 북)
  Row 5: up_right   (NE - 북동, up_left 좌우 대칭)
  Row 6: right      (E  - 동,   left 좌우 대칭)
  Row 7: down_right (SE - 남동, down_left 좌우 대칭)

실행 방법:
    d:\\Study\\py_game\\.venv\\Scripts\\python.exe tools\\pack_walk_8dir_sheet.py <wan_sw_8dir_dir>
"""

from __future__ import annotations

from collections import deque
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame


def remove_white_bg_floodfill(surf: pygame.Surface) -> tuple[pygame.Surface, float, int, int]:
    """외곽 4변 Flood-Fill 흰 배경 투명화 + 1px 디프린징 + 머리 가로 중심(head_cx) 계측."""
    w, h = surf.get_size()
    clean = surf.copy()
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, w, 10))
    pygame.draw.rect(clean, (255, 255, 255), (0, h - 18, w, 18))
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, 10, h))
    pygame.draw.rect(clean, (255, 255, 255), (w - 10, 0, 10, h))

    rgb = pygame.image.tobytes(clean, "RGB")
    total = w * h

    is_bg = bytearray(total)
    for i in range(total):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        mn = r if (r <= g and r <= b) else (g if g <= b else b)
        mx = r if (r >= g and r >= b) else (g if g >= b else b)
        if mn >= 225 and (mx - mn) <= 28:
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
    y_top, y_bot = h, 0
    for y in range(h):
        ro = y * w
        for x in range(w):
            i = ro + x
            if vis[i]:
                continue
            if y < y_top:
                y_top = y
            if y > y_bot:
                y_bot = y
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
                if lum > 155.0:
                    af = max(0.0, min(1.0, (245.0 - lum) / 90.0))
                    a = round(af * 255.0)
                    denom = max(af, 0.15)
                    r = max(0, min(255, round((r - 255.0 * (1.0 - af)) / denom)))
                    g = max(0, min(255, round((g - 255.0 * (1.0 - af)) / denom)))
                    b = max(0, min(255, round((b - 255.0 * (1.0 - af)) / denom)))
            o = i * 4
            rgba[o] = r
            rgba[o + 1] = g
            rgba[o + 2] = b
            rgba[o + 3] = a

    head_cut = y_top + int((y_bot - y_top) * 0.36)
    hx_sum = h_cnt = 0
    for y in range(y_top, head_cut):
        ro = y * w
        for x in range(w):
            if not vis[ro + x]:
                hx_sum += x
                h_cnt += 1
    head_cx = hx_sum / max(1, h_cnt)

    return pygame.image.frombytes(bytes(rgba), (w, h), "RGBA"), head_cx, y_top, y_bot


def stabilize_to_cell(
    rgba: pygame.Surface,
    head_cx: float,
    y_top: int,
    y_bot: int,
    ref_height: float,
    cell_size: int = 128,
    target_char_h: float = 112.0,
    baseline_y: int = 120,
    y_bounce_px: float = 0.0,
) -> pygame.Surface:
    w, h = rgba.get_size()
    cur_h = max(1.0, float(y_bot - y_top + 1))
    eff_h = ref_height * 0.65 + cur_h * 0.35
    scale = target_char_h / eff_h

    sw = max(1, round(w * scale))
    sh = max(1, round(h * scale))
    scaled = pygame.transform.smoothscale(rgba, (sw, sh))

    dx = round((cell_size / 2.0) - head_cx * scale)
    dy = round((baseline_y - y_bounce_px) - y_bot * scale)

    cell = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
    cell.blit(scaled, (dx, dy))
    return cell


def find_best_8frame_loop(cells: dict[int, pygame.Surface]) -> list[int]:
    """1..33 프레임 중 가장 매끄럽게 이어지는 8프레임 보행 루프 인덱스를 자동 탐색합니다."""
    thumbs = {
        i: pygame.image.tobytes(pygame.transform.smoothscale(s, (48, 48)), "RGBA")
        for i, s in cells.items()
    }

    def mad(a: bytes, b: bytes) -> float:
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

    best_score = 1e9
    best_idxs = [6, 9, 12, 15, 18, 21, 24, 27]
    for s in range(5, 19):
        for e in range(s + 12, min(33, s + 22) + 1):
            idxs = [round(s + k * (e - s) / 8.0) for k in range(8)]
            if len(set(idxs)) < 8:
                continue
            diffs = [mad(thumbs[idxs[k]], thumbs[idxs[(k + 1) % 8]]) for k in range(8)]
            avg_step = sum(diffs) / 8.0
            # 움직임이 너무 없는 정지 구간 제외
            if avg_step < 2.2:
                continue
            seam = diffs[7]
            mstep = max(diffs)
            idle_err = mad(thumbs[1], thumbs[idxs[0]])
            score = seam * 1.45 + mstep * 0.8 + idle_err * 0.30
            if score < best_score:
                best_score = score
                best_idxs = idxs
    return best_idxs


def pack_8dir_sheet(
    wan_dir: Path,
    out_png: Path,
    out_json: Path,
    blackbg_png: Path,
    preview_png: Path | None = None,
) -> None:
    CELL = 128
    COLS = 9  # Col 0 = 대기(#1), Col 1..8 = 8프레임 보행 루프
    ROWS = 8
    bounce_pattern = [0.0, 0.0, 1.0, 1.5, 0.5, 0.0, 1.0, 1.5, 0.5]

    # 기준 높이(down 1번 프레임)
    idle_surf = pygame.image.load(str(wan_dir / "walk_down" / "walk_down_00001_.png"))
    _, _, iy0, iy1 = remove_white_bg_floodfill(idle_surf)
    ref_height = float(iy1 - iy0 + 1)

    # 고유 5방향 로드 & 헤드-락 안정화 & 최적 8프레임 루프 선택
    unique_dirs = ["down", "down_left", "left", "up_left", "up"]
    selected_rows: dict[str, list[pygame.Surface]] = {}

    # 각 방향에서 양발이 가장 가지런히 땅에 딛고 선 정지(idle) 프레임 (한 발 든 #1 대신 사용)
    calm_idle = {
        "down": 17,
        "down_left": 23,
        "left": 22,
        "up_left": 22,
        "up": 25,
    }
    for dname in unique_dirs:
        wdir = f"walk_{dname}"
        all_cells: dict[int, pygame.Surface] = {}
        for i in range(1, 34):
            p = wan_dir / wdir / f"{wdir}_{i:05d}_.png"
            surf = pygame.image.load(str(p))
            rgba, hcx, y0, y1 = remove_white_bg_floodfill(surf)
            all_cells[i] = stabilize_to_cell(
                rgba, hcx, y0, y1, ref_height, cell_size=CELL, target_char_h=112.0, baseline_y=120
            )
        loop_idxs = find_best_8frame_loop(all_cells)
        chosen = [calm_idle[dname]] + loop_idxs
        # 미세 바운스 적용된 최종 9셀 생성
        row_cells: list[pygame.Surface] = []
        for col, fidx in enumerate(chosen):
            c_surf = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
            c_surf.blit(all_cells[fidx], (0, -round(bounce_pattern[col])))
            row_cells.append(c_surf)
        selected_rows[dname] = row_cells
        print(f"[{dname:10s}] selected frames = {chosen}")

    # 나머지 3방향은 정확한 좌우 대칭 미러링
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

    sheet = pygame.Surface((CELL * COLS, CELL * ROWS), pygame.SRCALPHA)
    directions_map: dict[str, int] = {}

    for row, (dname, src_key, flip) in enumerate(row_spec):
        directions_map[dname] = row
        for col, cell in enumerate(selected_rows[src_key]):
            out_cell = pygame.transform.flip(cell, True, False) if flip else cell
            sheet.blit(out_cell, (col * CELL, row * CELL))

    # 1) 투명 RGBA PNG + JSON 저장
    out_png.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, str(out_png))

    meta = {
        "image": out_png.name,
        "frame_width": CELL,
        "frame_height": CELL,
        "cols": COLS,
        "rows": ROWS,
        "idle_col": 0,
        "walk_sequence": [1, 2, 3, 4, 5, 6, 7, 8],
        "directions": directions_map,
    }
    out_json.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 2) 나노바나나 리파인용 순수 검은 배경 시트 저장 (참조 이미지와 동일한 9x8 흑배경 포맷!)
    black_bg = pygame.Surface(sheet.get_size())
    black_bg.fill((0, 0, 0))
    black_bg.blit(sheet, (0, 0))
    pygame.image.save(black_bg, str(blackbg_png))

    # 3) 녹색 체커보드 투명도 검증 프리뷰
    if preview_png is not None:
        bg = pygame.Surface(sheet.get_size())
        c1, c2 = (76, 128, 70), (96, 152, 86)
        for y in range(0, bg.get_height(), 16):
            for x in range(0, bg.get_width(), 16):
                bg.fill(c1 if ((x // 16 + y // 16) % 2 == 0) else c2, (x, y, 16, 16))
        bg.blit(sheet, (0, 0))
        pygame.image.save(bg, str(preview_png))

    print(f"Saved 8-dir transparent sheet: {out_png} ({sheet.get_size()})")
    print(f"Saved Nano Banana black-bg   : {blackbg_png} ({sheet.get_size()})")


if __name__ == "__main__":
    pygame.init()
    default_wan = Path(
        r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\wan_sw_8dir"
    )
    wan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_wan
    root = Path(__file__).resolve().parent.parent
    pack_8dir_sheet(
        wan_dir=wan_path,
        out_png=root / "assets" / "player" / "walk_8dir_sheet.png",
        out_json=root / "assets" / "player" / "walk_8dir_sheet.json",
        blackbg_png=root / "assets" / "player" / "walk_8dir_sheet_blackbg.png",
        preview_png=default_wan.parent / "sw_8dir_preview.png",
    )
    pygame.quit()
