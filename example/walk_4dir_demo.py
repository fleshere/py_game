"""
4방향(상·하·좌·우) 걷기 애니메이션 및 이동 예제 (pygame-ce).

실행 방법 (가상환경 활성화 후):
    python example\\walk_4dir_demo.py

조작법:
    - 이동 / 방향 전환: 방향키 (↑ ↓ ← →) 또는 W / A / S / D
    - 달리기: Shift 유지
    - 종료: ESC 또는 창 닫기 버튼
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pygame

# ---------------------------------------------------------------------------
# 1. 기본 설정 상수
# ---------------------------------------------------------------------------
WIDTH = 800
HEIGHT = 600
FPS = 60

TILE_SIZE = 48
GRASS_LIGHT = (114, 178, 96)
GRASS_DARK = (104, 168, 88)
GRID_LINE = (94, 152, 80)
SHADOW_COLOR = (30, 55, 25, 90)
HUD_BG = (18, 24, 36, 195)
TEXT_MAIN = (242, 246, 255)
TEXT_SUB = (175, 190, 215)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets" / "player"
SHEET_JSON = ASSETS_DIR / "walk_4dir_sheet.json"


# ---------------------------------------------------------------------------
# 2. 스프라이트 시트 로더
# ---------------------------------------------------------------------------
class SpriteSheet4Dir:
    """3×4(또는 N×4) 4방향 걷기 스프라이트 시트를 로드하고 프레임별로 잘라 보관합니다."""

    def __init__(self, meta_path: Path, scale: float = 1.0) -> None:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        sheet_path = meta_path.parent / meta["image"]
        sheet = pygame.image.load(str(sheet_path)).convert_alpha()

        fw: int = meta["frame_width"]
        fh: int = meta["frame_height"]
        cols: int = meta["cols"]

        self.idle_col: int = meta.get("idle_col", 1)
        self.walk_sequence: list[int] = meta.get("walk_sequence", [0, 1, 2, 1])
        self.frames: dict[str, list[pygame.Surface]] = {}

        for direction, row in meta["directions"].items():
            row_frames: list[pygame.Surface] = []
            for col in range(cols):
                rect = pygame.Rect(col * fw, row * fh, fw, fh)
                frame = sheet.subsurface(rect).copy()
                if scale != 1.0:
                    new_size = (round(fw * scale), round(fh * scale))
                    frame = pygame.transform.smoothscale(frame, new_size)
                row_frames.append(frame)
            self.frames[direction] = row_frames

        sample = self.frames["down"][0]
        self.frame_width = sample.get_width()
        self.frame_height = sample.get_height()


# ---------------------------------------------------------------------------
# 3. 4방향 플레이어 클래스
# ---------------------------------------------------------------------------
class Player:
    """화살표키 4방향 이동, 방향 전환, 걷기/대기 애니메이션을 담당합니다."""

    def __init__(self, x: float, y: float, sprites: SpriteSheet4Dir) -> None:
        self.x = x
        self.y = y
        self.sprites = sprites

        self.direction = "down"  # "down" | "left" | "right" | "up"
        self.walk_speed = 210.0
        self.run_multiplier = 1.6

        self.is_moving = False
        self.anim_index = 0
        self.anim_timer = 0.0
        self.base_anim_fps = 8.0

        # 대각선 입력 시 가장 최근에 누른 방향을 우선 바라보도록 기록
        self.last_horizontal = "right"
        self.last_vertical = "down"

    def handle_keydown(self, key: int) -> None:
        if key in (pygame.K_LEFT, pygame.K_a):
            self.last_horizontal = "left"
            self.direction = "left"
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.last_horizontal = "right"
            self.direction = "right"
        elif key in (pygame.K_UP, pygame.K_w):
            self.last_vertical = "up"
            self.direction = "up"
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.last_vertical = "down"
            self.direction = "down"

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        dx = 0.0
        dy = 0.0

        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        up = keys[pygame.K_UP] or keys[pygame.K_w]
        down = keys[pygame.K_DOWN] or keys[pygame.K_s]

        if left:
            dx -= 1.0
        if right:
            dx += 1.0
        if up:
            dy -= 1.0
        if down:
            dy += 1.0

        moving_now = (dx != 0.0) or (dy != 0.0)

        # 방향 결정: 단일 축이면 그 방향, 대각선이면 현재 유지 중인 방향 우선
        if dx != 0.0 and dy == 0.0:
            self.direction = "left" if dx < 0 else "right"
        elif dy != 0.0 and dx == 0.0:
            self.direction = "up" if dy < 0 else "down"
        elif dx != 0.0 and dy != 0.0:
            if self.direction in ("left", "right"):
                self.direction = "left" if dx < 0 else "right"
            else:
                self.direction = "up" if dy < 0 else "down"

        # 대각선 이동 속도 정규화
        if dx != 0.0 and dy != 0.0:
            inv_sqrt2 = 1.0 / math.sqrt(2.0)
            dx *= inv_sqrt2
            dy *= inv_sqrt2

        is_running = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        speed = self.walk_speed * (self.run_multiplier if is_running else 1.0)

        self.x += dx * speed * dt
        self.y += dy * speed * dt

        # 화면 경계 클램핑 (발밑 기준)
        half_w = self.sprites.frame_width * 0.35
        self.x = max(half_w, min(WIDTH - half_w, self.x))
        self.y = max(self.sprites.frame_height * 0.85, min(HEIGHT - 12.0, self.y))

        # 걷기 / 대기 애니메이션 갱신
        if moving_now:
            if not self.is_moving:
                # 정지 -> 이동 전환 시 바로 발걸음 프레임(0)부터 시작
                self.anim_index = 0
                self.anim_timer = 0.0
            anim_fps = self.base_anim_fps * (1.35 if is_running else 1.0)
            self.anim_timer += dt
            frame_dur = 1.0 / anim_fps
            while self.anim_timer >= frame_dur:
                self.anim_timer -= frame_dur
                self.anim_index = (self.anim_index + 1) % len(self.sprites.walk_sequence)
        else:
            self.anim_timer = 0.0

        self.is_moving = moving_now

    @property
    def current_col(self) -> int:
        if not self.is_moving:
            return self.sprites.idle_col
        return self.sprites.walk_sequence[self.anim_index]

    def draw(self, surface: pygame.Surface) -> None:
        # 발밑 그림자
        shadow = pygame.Surface((60, 20), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, SHADOW_COLOR, shadow.get_rect())
        surface.blit(shadow, (round(self.x) - 30, round(self.y) - 14))

        # 발밑 기준(bottom-center)으로 스프라이트 그리기
        frame = self.sprites.frames[self.direction][self.current_col]
        draw_x = round(self.x - self.sprites.frame_width / 2)
        draw_y = round(self.y - self.sprites.frame_height + 10)
        surface.blit(frame, (draw_x, draw_y))


# ---------------------------------------------------------------------------
# 4. 배경 및 HUD 그리기
# ---------------------------------------------------------------------------
def build_grass_background() -> pygame.Surface:
    bg = pygame.Surface((WIDTH, HEIGHT))
    for row in range(0, HEIGHT, TILE_SIZE):
        for col in range(0, WIDTH, TILE_SIZE):
            is_even = ((row // TILE_SIZE) + (col // TILE_SIZE)) % 2 == 0
            color = GRASS_LIGHT if is_even else GRASS_DARK
            rect = pygame.Rect(col, row, TILE_SIZE, TILE_SIZE)
            pygame.draw.rect(bg, color, rect)
            pygame.draw.rect(bg, GRID_LINE, rect, 1)
    return bg


def draw_hud(
    surface: pygame.Surface,
    font: pygame.font.Font,
    player: Player,
    clock: pygame.time.Clock,
) -> None:
    panel = pygame.Surface((330, 82), pygame.SRCALPHA)
    pygame.draw.rect(panel, HUD_BG, panel.get_rect(), border_radius=10)
    surface.blit(panel, (12, 12))

    state = "WALK" if player.is_moving else "IDLE"
    line1 = font.render(
        f"DIR: {player.direction.upper():<5} | {state:<4} | FRAME: {player.current_col}",
        True,
        TEXT_MAIN,
    )
    line2 = font.render(
        f"POS: ({round(player.x)}, {round(player.y)}) | FPS: {clock.get_fps():.0f}",
        True,
        TEXT_SUB,
    )
    line3 = font.render("Arrows / WASD: Move | Shift: Run | ESC: Quit", True, TEXT_SUB)

    surface.blit(line1, (24, 20))
    surface.blit(line2, (24, 44))
    surface.blit(line3, (24, 68))


# ---------------------------------------------------------------------------
# 5. 메인 게임 루프
# ---------------------------------------------------------------------------
def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("4-Direction Walk Animation Demo (pygame-ce)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 15)

    sprites = SpriteSheet4Dir(SHEET_JSON, scale=0.85)
    player = Player(WIDTH / 2, HEIGHT / 2, sprites)
    background = build_grass_background()

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                else:
                    player.handle_keydown(event.key)

        keys = pygame.key.get_pressed()
        player.update(dt, keys)

        screen.blit(background, (0, 0))
        player.draw(screen)
        draw_hud(screen, font, player, clock)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
