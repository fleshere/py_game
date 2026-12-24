"""
Wan 2.2 I2V 프레임 시퀀스를 헤드-락 안정화(Head-Lock Stabilization) + 배경 투명화해
pygame 4방향 걷기 스프라이트 시트(walk_4dir_sheet.png + .json)로 패킹하는 도구.

실행 방법:
    d:\\Study\\py_game\\.venv\\Scripts\\python.exe tools\\pack_walk_sheet.py <wan_frames_dir>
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
    """
    외곽 4변에서 시작하는 Flood-Fill로 흰 배경을 투명화하고,
    1px 안티앨리어싱 흰 테두리(halo)를 제거합니다.
    반환값: (RGBA Surface, head_cx, y_top, y_bottom)
    """
    w, h = surf.get_size()
    clean = surf.copy()
    # Wan 2.2 출력 외곽에 간혹 생기는 1~2px 미세 테두리 정리
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, w, 10))
    pygame.draw.rect(clean, (255, 255, 255), (0, h - 18, w, 18))
    pygame.draw.rect(clean, (255, 255, 255), (0, 0, 10, h))
    pygame.draw.rect(clean, (255, 255, 255), (w - 10, 0, 10, h))

    rgb = pygame.image.tobytes(clean, "RGB")
    total = w * h

    # 밝고 채도가 낮은 픽셀(거의 흰색)을 배경 후보로 마킹
    is_bg = bytearray(total)
    for i in range(total):
        r, g, b = rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]
        mn = r if (r <= g and r <= b) else (g if g <= b else b)
        mx = r if (r >= g and r >= b) else (g if g >= b else b)
        if mn >= 225 and (mx - mn) <= 28:
            is_bg[i] = 1

    # 4변에서 BFS flood-fill (캐릭터 내부 흰 옷/은발에는 절대 침투하지 않음)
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

    # RGBA 버퍼 구성 + 배경과 맞닿은 밝은 1px 경계 픽셀 디프린징(halo 제거)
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
            # 인접 4방향 중 배경이 있는 경계 픽셀인지 검사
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

    # 머리 영역(상단 36%)의 가로 중심(head_cx) 계산 → 망토/다리 흔들림에 영향받지 않음
    head_cut = y_top + int((y_bot - y_top) * 0.36)
    hx_sum = h_cnt = 0
    for y in range(y_top, head_cut):
        ro = y * w
        for x in range(w):
            if not vis[ro + x]:
                hx_sum += x
                h_cnt += 1
    head_cx = hx_sum / max(1, h_cnt)

    out_surf = pygame.image.frombytes(bytes(rgba), (w, h), "RGBA")
    return out_surf, head_cx, y_top, y_bot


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
    """
    머리 가로 중심(head_cx)을 셀 정중앙(cell_size / 2)에 완전히 고정(0px 흔들림)하고,
    발밑 기준선을 baseline_y에 맞춰 128x128 셀로 깔끔하게 축소·배치합니다.
    """
    w, h = rgba.get_size()
    # 스케일은 전 프레임 일정하게 유지하되, 앞뒤 걷기 미세 확대/축소 드리프트만 부드럽게 보정
    cur_h = max(1.0, float(y_bot - y_top + 1))
    # 급격한 신축을 막기 위해 ref_height와 cur_h를 70:30 블렌딩
    eff_h = ref_height * 0.65 + cur_h * 0.35
    scale = target_char_h / eff_h

    sw = max(1, round(w * scale))
    sh = max(1, round(h * scale))
    scaled = pygame.transform.smoothscale(rgba, (sw, sh))

    # 스케일된 좌표계에서 머리 중심과 발밑 위치
    s_head_cx = head_cx * scale
    s_y_bot = y_bot * scale

    dx = round((cell_size / 2.0) - s_head_cx)
    dy = round((baseline_y - y_bounce_px) - s_y_bot)

    cell = pygame.Surface((cell_size, cell_size), pygame.SRCALPHA)
    cell.blit(scaled, (dx, dy))
    return cell


def pack_sheet(
    wan_dir: Path,
    out_png: Path,
    out_json: Path,
    preview_png: Path | None = None,
) -> None:
    """
    Col 0 = 차분한 대기 자세(#1), Col 1..8 = 전진 방향 연속 8프레임 보행 루프.
    """
    picks: dict[str, list[tuple[int, bool]]] = {
        # 정면(down): d7(중립) -> 왼발(d9,11,13) -> 중립(d15) -> 오른발(d17,19,21) -> d7 루프 (눈 깜빡임 없음)
        "down": [(f, False) for f in [1, 7, 9, 11, 13, 15, 17, 19, 21]],
        # 측면(left): l12(중립, 대기 l1과 거의 동일) -> 스트라이드A(14,17) -> 중립(20) -> 스트라이드B(22,24,27) -> 복귀(30)
        "left": [(f, False) for f in [1, 12, 14, 17, 20, 22, 24, 27, 30]],
        # 우측(right): left 좌우 대칭 반전 (100% 대칭)
        "right": [(f, True) for f in [1, 12, 14, 17, 20, 22, 24, 27, 30]],
        # 후면(up): u10(양발 중립) -> 왼발(13,16,18) -> 양발 중립(21) -> 오른발(24,27,30) -> u10 연속 루프!
        "up": [(f, False) for f in [1, 10, 13, 16, 18, 21, 24, 27, 30]],
    }

    # 걷기 사이클의 자연스러운 리듬감 (중립=0px, 보폭 정점=+1.5px 미세 바운스)
    bounce_pattern = [0.0, 0.0, 1.0, 1.5, 0.5, 0.0, 1.0, 1.5, 0.5]

    CELL = 128
    COLS = 9
    ROWS = 4
    row_order = ["down", "left", "right", "up"]
    sheet = pygame.Surface((CELL * COLS, CELL * ROWS), pygame.SRCALPHA)

    # 기준 높이(down 대기 자세)
    idle_surf = pygame.image.load(str(wan_dir / "walk_down" / "walk_down_00001_.png"))
    _, _, iy0, iy1 = remove_white_bg_floodfill(idle_surf)
    ref_height = float(iy1 - iy0 + 1)

    for row, dname in enumerate(row_order):
        wdir = "walk_left" if dname == "right" else f"walk_{dname}"
        row_cells: list[pygame.Surface] = []
        for col, (fidx, flip) in enumerate(picks[dname]):
            p = wan_dir / wdir / f"{wdir}_{fidx:05d}_.png"
            surf = pygame.image.load(str(p))
            if flip:
                surf = pygame.transform.flip(surf, True, False)
            rgba, hcx, y0, y1 = remove_white_bg_floodfill(surf)
            cell = stabilize_to_cell(
                rgba,
                head_cx=hcx,
                y_top=y0,
                y_bot=y1,
                ref_height=ref_height,
                cell_size=CELL,
                target_char_h=112.0,
                baseline_y=120,
                y_bounce_px=bounce_pattern[col],
            )
            sheet.blit(cell, (col * CELL, row * CELL))
            row_cells.append(cell)

        # 연속성 수치 검증 (idle->f1, 인접 프레임 평균, 마지막->첫 프레임 루프 심)
        def diff_cells(a: pygame.Surface, b: pygame.Surface) -> float:
            ba = pygame.image.tobytes(a, "RGBA")
            bb = pygame.image.tobytes(b, "RGBA")
            return sum(abs(x - y) for x, y in zip(ba, bb)) / len(ba)

        step_errs = [diff_cells(row_cells[1 + k], row_cells[1 + ((k + 1) % 8)]) for k in range(8)]
        idle_err = diff_cells(row_cells[0], row_cells[1])
        print(
            f"[{dname:5s}] idle->f1={idle_err:5.2f} | "
            f"avg_step={sum(step_errs)/8:5.2f} | max_step={max(step_errs):5.2f} | "
            f"loop_seam(f8->f1)={step_errs[7]:5.2f}"
        )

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
        "directions": {"down": 0, "left": 1, "right": 2, "up": 3},
    }
    out_json.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if preview_png is not None:
        bg = pygame.Surface(sheet.get_size())
        c1, c2 = (76, 128, 70), (96, 152, 86)
        for y in range(0, sheet.get_height(), 16):
            for x in range(0, sheet.get_width(), 16):
                bg.fill(c1 if ((x // 16 + y // 16) % 2 == 0) else c2, (x, y, 16, 16))
        # 정중앙 기준선(빨간 미세 점선)을 표시하지 않고 깔끔한 프리뷰 저장
        bg.blit(sheet, (0, 0))
        pygame.image.save(bg, str(preview_png))
    print(f"Saved stabilized sheet: {out_png} ({sheet.get_size()})")


if __name__ == "__main__":
    pygame.init()
    default_wan = Path(
        r"C:\Users\flesh\.gemini\antigravity\brain\d32e1e04-543b-4cc7-962c-ec45a8081e0b\scratch\wan_frames_v2"
    )
    wan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_wan
    root = Path(__file__).resolve().parent.parent
    pack_sheet(
        wan_dir=wan_path,
        out_png=root / "assets" / "player" / "walk_4dir_sheet.png",
        out_json=root / "assets" / "player" / "walk_4dir_sheet.json",
        preview_png=default_wan.parent / "walk_v2_sheet_preview.png",
    )
    pygame.quit()
