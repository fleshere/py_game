"""
탑뷰(위에서 바라보는 2.5D) 단차 점프 탈출 플랫포머 샘플 (pygame-ce).

실행 방법 (가상환경 활성화 후):
    python example\\topdown_escape.py

조작법:
    - 이동 / 방향 전환: 방향키 (↑ ↓ ← →) 또는 W / A / S / D
    - 점프: Space
    - 달리기(멀리 뛰기): Shift 유지
    - 체크포인트 복귀: C (3단 체크포인트 활성화 후 사용 가능)
    - 처음부터 재시작: R
    - 종료: ESC 또는 창 닫기 버튼

핵심 구현 포인트:
    1. 바닥 평면 좌표 (x, y) + 높이 z / 수직 속도 vz 분리 (2.5D 점프)
    2. 그림자는 '발아래 지면 높이(support_z)'에, 캐릭터는 '현재 높이(z)'에 그려 입체감 표현
    3. 단차 발판 (x, y, w, h, top_z): z가 낮으면 옆벽 충돌, 점프로 넘으면 윗면 착지
    4. 넓은 월드(1600x1200) 카메라 추적, 움직이는 발판 탑승, 미니맵 및 탈출 포탈
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import random
from pathlib import Path

import pygame

# ---------------------------------------------------------------------------
# 1. 화면 · 월드 · 물리 상수
# ---------------------------------------------------------------------------
WIDTH = 960
HEIGHT = 640
WORLD_W = 1600
WORLD_H = 1200
FPS = 60

STEP_Z = 52  # 1단 높이 단위 (1단=52, 2단=104, 3단=156, 4단=208, 5단=260)
GRAVITY = 1380.0
JUMP_SPEED = (
    510.0  # 최대 점프 높이 약 94px -> 1단(52px)은 거뜬히 넘고 2단(104px) 스킵은 불가
)

TILE_SIZE = 64
GRASS_A = (108, 172, 92)
GRASS_B = (98, 162, 84)
GRASS_LINE = (88, 148, 76)

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets" / "player"
TILES_DIR = Path(__file__).resolve().parent.parent / "assets" / "tiles"
EFFECTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "effects"
SHEET_8DIR_JSON = ASSETS_DIR / "walk_8dir_sheet.json"
SHEET_JSON = SHEET_8DIR_JSON if SHEET_8DIR_JSON.exists() else (ASSETS_DIR / "walk_4dir_sheet.json")
ATTACK_8DIR_JSON = ASSETS_DIR / "attack_8dir_sheet.json"
ATTACK_JSON = ATTACK_8DIR_JSON if ATTACK_8DIR_JSON.exists() else (ASSETS_DIR / "attack_sheet.json")
SLASH_8DIR_JSON = EFFECTS_DIR / "slash_8dir_sheet.json"
SLASH_JSON = SLASH_8DIR_JSON if SLASH_8DIR_JSON.exists() else (EFFECTS_DIR / "slash_sheet.json")

DIR8_TO_DIR4: dict[str, str] = {
    "down": "down",
    "left": "left",
    "right": "right",
    "up": "up",
    "down_left": "left",
    "up_left": "left",
    "down_right": "right",
    "up_right": "right",
}

VEC_TO_DIR8: dict[tuple[int, int], str] = {
    (0, 1): "down",
    (-1, 1): "down_left",
    (-1, 0): "left",
    (-1, -1): "up_left",
    (0, -1): "up",
    (1, -1): "up_right",
    (1, 0): "right",
    (1, 1): "down_right",
}

# 단차(층)별 상판 / 옆벽 / 테두리 색상 팔레트
TIER_PALETTES: dict[
    int, tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]
] = {
    1: ((216, 184, 136), (156, 122, 78), (112, 84, 50)),  # 1단: 사암
    2: ((136, 196, 168), (82, 136, 114), (52, 96, 80)),  # 2단: 이끼석
    3: ((132, 176, 224), (78, 116, 164), (48, 78, 118)),  # 3단: 푸른 슬레이트
    4: ((182, 154, 224), (122, 94, 168), (82, 58, 120)),  # 4단: 자수정
    5: ((246, 218, 126), (186, 148, 64), (128, 96, 32)),  # 5단: 황금 제단(정상)
}


# ---------------------------------------------------------------------------
# 2. 스프라이트 시트 로더
# ---------------------------------------------------------------------------
class SpriteSheet4Dir:
    """walk_4dir_sheet.json 메타데이터 기반으로 4방향 프레임을 로드합니다."""

    def __init__(self, meta_path: Path, scale: float = 0.78) -> None:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        sheet_path = meta_path.parent / meta["image"]
        sheet = pygame.image.load(str(sheet_path)).convert_alpha()

        fw: int = meta["frame_width"]
        fh: int = meta["frame_height"]
        cols: int = meta["cols"]

        self.idle_col: int = meta.get("idle_col", 1)
        self.walk_sequence: list[int] = meta.get("walk_sequence", [0, 1, 2, 1])
        self.attack_sequence: list[int] = meta.get(
            "attack_sequence", list(range(cols))
        )
        self.fps: float = float(meta.get("fps", 18.0))
        self.hit_frames: set[int] = set(meta.get("hit_frames", []))
        self.layer_order: dict[str, str] = meta.get("layer_order", {})
        raw_anchor = meta.get("anchor", [fw / 2.0, fh - 8.0])
        self.anchor_x: int = round(raw_anchor[0] * scale)
        self.anchor_y: int = round(raw_anchor[1] * scale)
        self.frames: dict[str, list[pygame.Surface]] = {}
        self.silhouettes: dict[str, list[pygame.Surface]] = {}

        for direction, row in meta["directions"].items():
            row_frames: list[pygame.Surface] = []
            row_sil: list[pygame.Surface] = []
            for col in range(cols):
                rect = pygame.Rect(col * fw, row * fh, fw, fh)
                frame = sheet.subsurface(rect).copy()
                if scale != 1.0:
                    new_size = (round(fw * scale), round(fh * scale))
                    frame = pygame.transform.smoothscale(frame, new_size)
                row_frames.append(frame)

                # 높은 기둥 뒤에 가려졌을 때 위치를 알려줄 반투명 실루엣 생성
                mask = pygame.mask.from_surface(frame)
                sil = mask.to_surface(
                    setcolor=(255, 255, 255, 95), unsetcolor=(0, 0, 0, 0)
                )
                row_sil.append(sil)

            self.frames[direction] = row_frames
            self.silhouettes[direction] = row_sil

        sample = self.frames["down"][0]
        self.frame_width = sample.get_width()
        self.frame_height = sample.get_height()


class TileSet:
    """assets/tiles/의 심리스 바닥·발판 텍스쳐를 로드하고 캐시합니다 (미존재 시 단색 폴백)."""

    def __init__(self, tiles_dir: Path) -> None:
        self.grass_tiles: list[pygame.Surface] = []
        for name in (
            "floor_grass_0.png",
            "floor_grass_1.png",
            "floor_grass_flower.png",
        ):
            p = tiles_dir / name
            if p.exists():
                self.grass_tiles.append(pygame.image.load(str(p)).convert())

        self.plat_top: dict[int, pygame.Surface] = {}
        self.plat_wall: dict[int, pygame.Surface] = {}
        fallback_top = self._load_opt(tiles_dir / "plat_top_stone.png")
        fallback_wall = self._load_opt(tiles_dir / "plat_wall_stone.png")

        for tier in range(1, 6):
            top_img = (
                self._load_opt(tiles_dir / f"plat_top_{tier}f.png") or fallback_top
            )
            wall_img = (
                self._load_opt(tiles_dir / f"plat_wall_{tier}f.png") or fallback_wall
            )
            if top_img is not None:
                self.plat_top[tier] = top_img
            if wall_img is not None:
                self.plat_wall[tier] = wall_img

        self._baked_cache: dict[tuple[str, int, int, int], pygame.Surface] = {}

    @staticmethod
    def _load_opt(path: Path) -> pygame.Surface | None:
        return pygame.image.load(str(path)).convert() if path.exists() else None

    @staticmethod
    def _tile_fill(tile: pygame.Surface, w: int, h: int) -> pygame.Surface:
        surf = pygame.Surface((w, h)).convert()
        tw, th = tile.get_size()
        for y in range(0, h, th):
            for x in range(0, w, tw):
                surf.blit(tile, (x, y))
        return surf

    @staticmethod
    def _apply_round_mask(
        src: pygame.Surface,
        radius_top: int = 0,
        radius_bottom: int = 0,
    ) -> pygame.Surface:
        w, h = src.get_size()
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        out.blit(src, (0, 0))
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(
            mask,
            (255, 255, 255, 255),
            mask.get_rect(),
            border_top_left_radius=radius_top,
            border_top_right_radius=radius_top,
            border_bottom_left_radius=radius_bottom,
            border_bottom_right_radius=radius_bottom,
        )
        out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return out

    def get_platform_top(self, tier: int, w: int, h: int) -> pygame.Surface | None:
        tile = self.plat_top.get(tier)
        if tile is None:
            return None
        key = ("top", tier, w, h)
        cached = self._baked_cache.get(key)
        if cached is None:
            filled = self._tile_fill(tile, w, h)
            cached = self._apply_round_mask(filled, radius_top=6, radius_bottom=6)
            self._baked_cache[key] = cached
        return cached

    def get_platform_wall(self, tier: int, w: int, h: int) -> pygame.Surface | None:
        tile = self.plat_wall.get(tier)
        if tile is None:
            return None
        key = ("wall", tier, w, h)
        cached = self._baked_cache.get(key)
        if cached is None:
            filled = self._tile_fill(tile, w, h)
            cached = self._apply_round_mask(filled, radius_top=0, radius_bottom=6)
            self._baked_cache[key] = cached
        return cached


# ---------------------------------------------------------------------------
# 3. 발판 · 파티클 오브젝트
# ---------------------------------------------------------------------------
@dataclass
class Platform25D:
    """바닥 평면 영역(rect)과 높이(top_z)를 가지는 2.5D 발판."""

    rect: pygame.Rect
    top_z: float
    tier: int
    label: str = ""
    move_axis: str = ""  # "" | "x" | "y"
    move_min: float = 0.0
    move_max: float = 0.0
    move_speed: float = 0.0
    move_dir: int = 1
    pos_f: float = 0.0  # 소수점 이동 누적용
    last_dx: float = 0.0
    last_dy: float = 0.0

    def __post_init__(self) -> None:
        if self.move_axis == "x":
            self.pos_f = float(self.rect.x)
        elif self.move_axis == "y":
            self.pos_f = float(self.rect.y)

    def update(self, dt: float) -> None:
        self.last_dx = 0.0
        self.last_dy = 0.0
        if not self.move_axis:
            return

        old_x, old_y = self.rect.x, self.rect.y
        self.pos_f += self.move_dir * self.move_speed * dt
        if self.pos_f >= self.move_max:
            self.pos_f = self.move_max
            self.move_dir = -1
        elif self.pos_f <= self.move_min:
            self.pos_f = self.move_min
            self.move_dir = 1

        if self.move_axis == "x":
            self.rect.x = round(self.pos_f)
        else:
            self.rect.y = round(self.pos_f)

        self.last_dx = float(self.rect.x - old_x)
        self.last_dy = float(self.rect.y - old_y)

    def draw(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        font_sm: pygame.font.Font,
        tileset: TileSet | None = None,
    ) -> None:
        top_col, wall_col, border_col = TIER_PALETTES.get(self.tier, TIER_PALETTES[1])
        sx = round(self.rect.x - cam_x)
        sy = round(self.rect.y - cam_y)
        w, h = self.rect.w, self.rect.h
        tz = round(self.top_z)

        # 화면 밖 컬링
        if sx + w < -40 or sx > WIDTH + 40 or sy + h < -40 or sy - tz > HEIGHT + 40:
            return

        # 1) 바닥에 드리우는 발판 그림자 (z=0 평면)
        shadow_surf = pygame.Surface((w + 10, h + 10), pygame.SRCALPHA)
        pygame.draw.rect(
            shadow_surf, (20, 38, 18, 70), shadow_surf.get_rect(), border_radius=8
        )
        surface.blit(shadow_surf, (sx + 6, sy + 6))

        # 2) 앞쪽 수직 절벽면(두께): 상판 아랫변(sy + h - tz) ~ 바닥 아랫변(sy + h)
        if tz > 0:
            wall_rect = pygame.Rect(sx, sy + h - tz, w, tz)
            wall_tex = tileset.get_platform_wall(self.tier, w, tz) if tileset else None
            if wall_tex is not None:
                surface.blit(wall_tex, wall_rect.topleft)
            else:
                pygame.draw.rect(
                    surface,
                    wall_col,
                    wall_rect,
                    border_bottom_left_radius=6,
                    border_bottom_right_radius=6,
                )
            # 단차 높이를 눈으로 쉽게 가늠할 수 있도록 STEP_Z 간격 층 무늬 표시
            for step in range(STEP_Z, tz, STEP_Z):
                ly = sy + h - step
                pygame.draw.line(surface, border_col, (sx + 2, ly), (sx + w - 3, ly), 2)
            pygame.draw.rect(
                surface,
                border_col,
                wall_rect,
                2,
                border_bottom_left_radius=6,
                border_bottom_right_radius=6,
            )

        # 3) 윗면(상판): 실제 바닥 좌표에서 top_z 만큼 위로 올려 그림
        top_rect = pygame.Rect(sx, sy - tz, w, h)
        top_tex = tileset.get_platform_top(self.tier, w, h) if tileset else None
        if top_tex is not None:
            surface.blit(top_tex, top_rect.topleft)
        else:
            pygame.draw.rect(surface, top_col, top_rect, border_radius=6)
        # 상판 안쪽 밝은 하이라이트 테두리
        hl = tuple(min(255, c + 28) for c in top_col)
        pygame.draw.rect(surface, hl, top_rect.inflate(-6, -6), 2, border_radius=4)
        pygame.draw.rect(surface, border_col, top_rect, 2, border_radius=6)

        # 움직이는 발판 화살표 또는 층수 라벨 표시 (타일 위에서도 선명하게 보이도록 반투명 배지)
        tag = f"{self.tier}F" + (
            " <>" if self.move_axis == "x" else (" ^v" if self.move_axis == "y" else "")
        )
        txt = font_sm.render(tag, True, (250, 252, 255))
        badge = pygame.Surface(
            (txt.get_width() + 10, txt.get_height() + 4), pygame.SRCALPHA
        )
        pygame.draw.rect(badge, (20, 26, 36, 155), badge.get_rect(), border_radius=4)
        surface.blit(badge, (top_rect.x + 6, top_rect.y + 5))
        surface.blit(txt, (top_rect.x + 11, top_rect.y + 7))


@dataclass
class DustParticle:
    """점프·착지·클리어 연출용 간단한 원형 파티클."""

    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    life: float
    max_life: float
    radius: float
    color: tuple[int, int, int]

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z = max(0.0, self.z + self.vz * dt)
        self.life -= dt
        return self.life > 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, round(self.radius * ratio))
        sx = round(self.x - cam_x)
        sy = round(self.y - self.z - cam_y)
        pygame.draw.circle(surface, self.color, (sx, sy), r)


# ---------------------------------------------------------------------------
# 4. 2.5D 플레이어 클래스
# ---------------------------------------------------------------------------
class Player25D:
    """4방향 이동 + z축 점프/착지/벽 충돌을 처리하는 플레이어."""

    FOOT_W = 28
    FOOT_H = 18

    def __init__(
        self,
        x: float,
        y: float,
        sprites: SpriteSheet4Dir,
        attack_sprites: SpriteSheet4Dir | None = None,
        slash_sprites: SpriteSheet4Dir | None = None,
    ) -> None:
        self.x = x
        self.y = y
        self.z = 0.0
        self.vz = 0.0
        self.sprites = sprites
        self.attack_sprites = attack_sprites
        self.slash_sprites = slash_sprites

        self.direction = "right"
        self.walk_speed = 225.0
        self.run_multiplier = 1.45

        self.on_ground = True
        self.support_z = 0.0
        self.standing_plat: Platform25D | None = None

        # 조작감을 부드럽게 해 주는 코요테 타임 & 점프 선입력 버퍼
        self.coyote_timer = 0.0
        self.jump_buffer = 0.0
        self.jump_count = 0

        self.is_moving = False
        self.anim_index = 0
        self.anim_timer = 0.0
        self.base_anim_fps = 10.0

        # 공격 모션 상태 (Z 키 / 마우스 좌클릭)
        self.is_attacking = False
        self.attack_index = 0
        self.attack_timer = 0.0
        self.attack_cooldown = 0.0
        self.attack_spark_emitted = False
        self.show_slash_vfx = True  # V 키로 검광 이펙트 실시간 ON/OFF 토글 가능

    @property
    def foot_rect(self) -> pygame.Rect:
        return pygame.Rect(
            round(self.x - self.FOOT_W / 2),
            round(self.y - self.FOOT_H / 2),
            self.FOOT_W,
            self.FOOT_H,
        )

    def start_attack(self, aim_dir: str | None = None) -> None:
        """공격 모션을 시작합니다 (aim_dir 지정 시 해당 방향을 바라보고 공격)."""
        if self.attack_sprites is None or self.is_attacking or self.attack_cooldown > 0.0:
            return
        if aim_dir in DIR8_TO_DIR4:
            self.direction = aim_dir
        self.is_attacking = True
        self.attack_index = 0
        self.attack_timer = 0.0
        self.attack_spark_emitted = False

    def handle_keydown(self, key: int) -> None:
        if key == pygame.K_v:
            self.show_slash_vfx = not self.show_slash_vfx
            return
        if key == pygame.K_z:
            self.start_attack()
            return
        if key == pygame.K_SPACE:
            self.jump_buffer = 0.11
            return
        if self.is_attacking:
            return
        if key in (pygame.K_LEFT, pygame.K_a):
            self.direction = "left"
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.direction = "right"
        elif key in (pygame.K_UP, pygame.K_w):
            self.direction = "up"
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.direction = "down"

    def _move_axis(self, dx: float, dy: float, platforms: list[Platform25D]) -> None:
        """현재 높이(z)보다 높은 발판은 벽으로 간주해 x, y 축별로 밀어냅니다."""
        wall_margin = 4.0

        if dx != 0.0:
            self.x += dx
            self.x = max(24.0, min(WORLD_W - 24.0, self.x))
            frect = self.foot_rect
            for p in platforms:
                if self.z < p.top_z - wall_margin and frect.colliderect(p.rect):
                    if dx > 0:
                        self.x = p.rect.left - self.FOOT_W / 2
                    else:
                        self.x = p.rect.right + self.FOOT_W / 2
                    frect = self.foot_rect

        if dy != 0.0:
            self.y += dy
            self.y = max(48.0, min(WORLD_H - 18.0, self.y))
            frect = self.foot_rect
            for p in platforms:
                if self.z < p.top_z - wall_margin and frect.colliderect(p.rect):
                    if dy > 0:
                        self.y = p.rect.top - self.FOOT_H / 2
                    else:
                        self.y = p.rect.bottom + self.FOOT_H / 2
                    frect = self.foot_rect

    def resolve_moving_platform_push(self, platforms: list[Platform25D]) -> None:
        """움직이는 발판이 낮은 위치에 있는 플레이어를 밀고 들어올 때 끼임 방지."""
        frect = self.foot_rect
        for p in platforms:
            if self.z < p.top_z - 4.0 and frect.colliderect(p.rect):
                overlap_left = frect.right - p.rect.left
                overlap_right = p.rect.right - frect.left
                overlap_top = frect.bottom - p.rect.top
                overlap_bottom = p.rect.bottom - frect.top
                min_ov = min(overlap_left, overlap_right, overlap_top, overlap_bottom)
                if min_ov == overlap_left:
                    self.x -= overlap_left
                elif min_ov == overlap_right:
                    self.x += overlap_right
                elif min_ov == overlap_top:
                    self.y -= overlap_top
                else:
                    self.y += overlap_bottom
                frect = self.foot_rect

    def update(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper,
        platforms: list[Platform25D],
        particles: list[DustParticle],
    ) -> None:
        # 1) 움직이는 발판 위에 서 있으면 발판 이동량을 먼저 따라감
        if self.on_ground and self.standing_plat is not None:
            if self.standing_plat.last_dx != 0.0 or self.standing_plat.last_dy != 0.0:
                self._move_axis(
                    self.standing_plat.last_dx, self.standing_plat.last_dy, platforms
                )
        self.resolve_moving_platform_push(platforms)

        # 2) 4방향 입력 처리
        ix = 0.0
        iy = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            ix -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            ix += 1.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            iy -= 1.0
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            iy += 1.0

        moving_now = (ix != 0.0) or (iy != 0.0)
        if not self.is_attacking and moving_now:
            vec_key = (
                -1 if ix < 0 else (1 if ix > 0 else 0),
                -1 if iy < 0 else (1 if iy > 0 else 0),
            )
            cand_dir = VEC_TO_DIR8.get(vec_key, self.direction)
            if cand_dir in self.sprites.frames:
                self.direction = cand_dir
            else:
                # 4방향 시트 폴백
                if ix != 0.0 and iy == 0.0:
                    self.direction = "left" if ix < 0 else "right"
                elif iy != 0.0 and ix == 0.0:
                    self.direction = "up" if iy < 0 else "down"
                elif self.direction in ("left", "right"):
                    self.direction = "left" if ix < 0 else "right"
                else:
                    self.direction = "up" if iy < 0 else "down"
        if ix != 0.0 and iy != 0.0:
            inv = 1.0 / math.sqrt(2.0)
            ix *= inv
            iy *= inv

        is_running = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        speed = self.walk_speed * (self.run_multiplier if is_running else 1.0)
        if self.is_attacking:
            speed *= 0.45  # 공격 중에는 방향을 고정하고 이동 속도만 살짝 감속
        self._move_axis(ix * speed * dt, iy * speed * dt, platforms)

        # 3) 발아래 지면 높이(support_z) 계산: 현재 내 발이 겹친 발판 중 내 높이 이하에서 가장 높은 면
        prev_z = self.z
        frect = self.foot_rect
        best_z = 0.0
        best_plat: Platform25D | None = None
        for p in platforms:
            if frect.colliderect(p.rect) and p.top_z <= max(prev_z, self.z) + 3.0:
                if p.top_z > best_z:
                    best_z = p.top_z
                    best_plat = p

        # 발판 끝에서 걸어 나오면 자연스럽게 낙하 시작
        if self.on_ground and best_z < self.z - 1.0:
            self.on_ground = False
            self.standing_plat = None

        if self.on_ground:
            self.coyote_timer = 0.09
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        # 4) 점프 실행 (점프 버퍼 + 코요테 타임)
        if self.jump_buffer > 0.0:
            self.jump_buffer = max(0.0, self.jump_buffer - dt)
            if self.coyote_timer > 0.0:
                self.vz = JUMP_SPEED
                self.on_ground = False
                self.standing_plat = None
                self.coyote_timer = 0.0
                self.jump_buffer = 0.0
                self.jump_count += 1
                for _ in range(7):
                    ang = random.uniform(0, math.tau)
                    spd = random.uniform(25, 75)
                    particles.append(
                        DustParticle(
                            self.x,
                            self.y,
                            self.z + 2,
                            math.cos(ang) * spd,
                            math.sin(ang) * spd * 0.5,
                            random.uniform(10, 45),
                            0.28,
                            0.28,
                            random.uniform(3, 5),
                            (235, 240, 220),
                        )
                    )

        # 5) 수직(z) 중력 및 착지 판정
        if not self.on_ground:
            self.vz -= GRAVITY * dt
            self.z += self.vz * dt

            # 이동 후 위치 기준으로 착지 가능한 최고 높이 재확인
            land_z = 0.0
            land_plat: Platform25D | None = None
            for p in platforms:
                if frect.colliderect(p.rect) and p.top_z <= max(prev_z, self.z) + 3.0:
                    if p.top_z > land_z:
                        land_z = p.top_z
                        land_plat = p

            if self.vz <= 0.0 and self.z <= land_z:
                impact = abs(self.vz)
                self.z = land_z
                self.vz = 0.0
                self.on_ground = True
                self.standing_plat = land_plat
                if impact > 180.0:
                    for _ in range(6):
                        ang = random.uniform(0, math.tau)
                        spd = random.uniform(20, 65)
                        particles.append(
                            DustParticle(
                                self.x,
                                self.y,
                                self.z + 1,
                                math.cos(ang) * spd,
                                math.sin(ang) * spd * 0.45,
                                random.uniform(5, 25),
                                0.22,
                                0.22,
                                random.uniform(2.5, 4.5),
                                (220, 225, 205),
                            )
                        )
            self.support_z = land_z
        else:
            self.z = best_z
            self.standing_plat = best_plat
            self.support_z = best_z

        # 6) 공격 / 걷기 / 점프 애니메이션 프레임 갱신
        if self.attack_cooldown > 0.0:
            self.attack_cooldown = max(0.0, self.attack_cooldown - dt)

        if self.is_attacking and self.attack_sprites is not None:
            dur = 1.0 / self.attack_sprites.fps
            self.attack_timer += dt
            while self.attack_timer >= dur:
                self.attack_timer -= dur
                self.attack_index += 1
                if self.attack_index >= len(self.attack_sprites.attack_sequence):
                    self.is_attacking = False
                    self.attack_index = 0
                    self.attack_timer = 0.0
                    self.attack_cooldown = 0.06
                    break

            # 타격 정점 프레임에서 시안-골드 검기 스파크 파티클 (이펙트 켜짐 상태에서만)
            if (
                self.show_slash_vfx
                and self.is_attacking
                and not self.attack_spark_emitted
                and self.attack_sprites.attack_sequence[self.attack_index]
                in self.attack_sprites.hit_frames
            ):
                self.attack_spark_emitted = True
                ox, oy = {
                    "down": (0.0, 26.0),
                    "down_left": (-22.0, 18.0),
                    "left": (-32.0, -8.0),
                    "up_left": (-22.0, -26.0),
                    "up": (0.0, -34.0),
                    "up_right": (22.0, -26.0),
                    "right": (32.0, -8.0),
                    "down_right": (22.0, 18.0),
                }.get(self.direction, (0.0, 26.0))
                for _ in range(7):
                    ang = random.uniform(0, math.tau)
                    spd = random.uniform(35, 110)
                    col = random.choice(
                        [(110, 235, 255), (255, 230, 110), (225, 250, 255)]
                    )
                    particles.append(
                        DustParticle(
                            self.x + ox,
                            self.y + oy,
                            self.z + 18,
                            math.cos(ang) * spd,
                            math.sin(ang) * spd * 0.55,
                            random.uniform(10, 55),
                            0.20,
                            0.20,
                            random.uniform(2.5, 4.5),
                            col,
                        )
                    )
        elif not self.on_ground:
            # 공중에서는 발을 벌린 역동적인 걸음 프레임(0 또는 2) 유지
            self.anim_index = 0 if self.vz >= 0 else 2
        elif moving_now:
            if not self.is_moving:
                self.anim_index = 0
                self.anim_timer = 0.0
            anim_fps = self.base_anim_fps * (1.35 if is_running else 1.0)
            self.anim_timer += dt
            dur = 1.0 / anim_fps
            while self.anim_timer >= dur:
                self.anim_timer -= dur
                self.anim_index = (self.anim_index + 1) % len(
                    self.sprites.walk_sequence
                )
        else:
            self.anim_timer = 0.0

        self.is_moving = moving_now

    @property
    def current_col(self) -> int:
        if self.on_ground and not self.is_moving:
            return self.sprites.idle_col
        return self.sprites.walk_sequence[self.anim_index]

    def _active_sheet_and_col(self) -> tuple[SpriteSheet4Dir, int]:
        if self.is_attacking and self.attack_sprites is not None:
            col = self.attack_sprites.attack_sequence[self.attack_index]
            return self.attack_sprites, col
        return self.sprites, self.current_col

    def draw(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        silhouette_only: bool = False,
    ) -> None:
        sheet, col = self._active_sheet_and_col()
        sheet_dir = (
            self.direction
            if self.direction in sheet.frames
            else DIR8_TO_DIR4.get(self.direction, "down")
        )
        dx = round(self.x - cam_x - sheet.anchor_x)
        dy = round(self.y - self.z - cam_y - sheet.anchor_y)

        if silhouette_only:
            sil = sheet.silhouettes[sheet_dir][col]
            surface.blit(sil, (dx, dy))
            return

        # 1) 발아래 지면(support_z)에 그림자 투영 -> 어디에 착지할지 직관적으로 보여줌!
        air_gap = max(0.0, self.z - self.support_z)
        shrink = max(0.48, 1.0 - air_gap / 220.0)
        sw = max(16, round(52 * shrink))
        sh = max(8, round(18 * shrink))
        alpha = max(35, round(105 * shrink))
        shadow = pygame.Surface((sw, sh), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 35, 18, alpha), shadow.get_rect())
        surface.blit(
            shadow,
            (
                round(self.x - cam_x - sw / 2),
                round(self.y - self.support_z - cam_y - sh / 2),
            ),
        )

        # 2) 캐릭터 본체 + 분리된 검광 이펙트 런타임 합성 (show_slash_vfx=False면 순수 검 모션만 표시)
        frame = sheet.frames[sheet_dir][col]
        if (
            self.show_slash_vfx
            and self.is_attacking
            and self.slash_sprites is not None
            and self.attack_sprites is not None
        ):
            vfx = self.slash_sprites
            vfx_dir = (
                self.direction
                if self.direction in vfx.frames
                else DIR8_TO_DIR4.get(self.direction, "down")
            )
            total_char = len(self.attack_sprites.attack_sequence)
            progress = (
                self.attack_index + self.attack_timer * self.attack_sprites.fps
            ) / max(1, total_char)
            vfx_idx = min(
                len(vfx.attack_sequence) - 1,
                max(0, int(progress * len(vfx.attack_sequence))),
            )
            vfx_col = vfx.attack_sequence[vfx_idx]
            vfx_frame = vfx.frames[vfx_dir][vfx_col]
            vdx = round(self.x - cam_x - vfx.anchor_x)
            vdy = round(self.y - self.z - cam_y - vfx.anchor_y)
            if vfx.layer_order.get(vfx_dir, "front") == "back":
                surface.blit(vfx_frame, (vdx, vdy))
                surface.blit(frame, (dx, dy))
            else:
                surface.blit(frame, (dx, dy))
                surface.blit(vfx_frame, (vdx, vdy))
        else:
            surface.blit(frame, (dx, dy))


# ---------------------------------------------------------------------------
# 5. 레벨(나선형 5단 등반 코스) 구성
# ---------------------------------------------------------------------------
def build_course() -> tuple[list[Platform25D], pygame.Vector3, pygame.Vector3]:
    """
    바닥(0)에서 시작해 반시계 방향 나선형으로 5단(z=260) 중앙 황금 제단까지 올라가는 코스.
    반환값: (발판 리스트, 체크포인트 좌표(x,y,z), 탈출 포탈 좌표(x,y,z))
    """
    s = STEP_Z
    platforms = [
        # 1단 (z=52): 남쪽 입문 계단
        Platform25D(pygame.Rect(560, 960, 170, 120), s * 1, 1),
        Platform25D(pygame.Rect(790, 940, 160, 120), s * 1, 1),
        Platform25D(pygame.Rect(1010, 900, 170, 130), s * 1, 1),
        # 2단 (z=104): 동쪽 석탑 + 상하 이동 발판
        Platform25D(pygame.Rect(1220, 820, 170, 130), s * 2, 2),
        Platform25D(
            pygame.Rect(1240, 660, 140, 110),
            s * 2,
            2,
            move_axis="y",
            move_min=500.0,
            move_max=660.0,
            move_speed=95.0,
            move_dir=-1,
        ),
        Platform25D(pygame.Rect(1210, 330, 180, 125), s * 2, 2),
        # 3단 (z=156): 북쪽 다리 + 체크포인트 + 좌우 이동 발판
        Platform25D(pygame.Rect(980, 270, 175, 130), s * 3, 3),
        Platform25D(pygame.Rect(740, 250, 180, 135), s * 3, 3, label="CHECKPOINT"),
        Platform25D(
            pygame.Rect(540, 270, 140, 115),
            s * 3,
            3,
            move_axis="x",
            move_min=380.0,
            move_max=540.0,
            move_speed=105.0,
            move_dir=-1,
        ),
        # 4단 (z=208): 서쪽 자수정 회랑
        Platform25D(pygame.Rect(190, 340, 165, 135), s * 4, 4),
        Platform25D(pygame.Rect(210, 545, 165, 130), s * 4, 4),
        Platform25D(pygame.Rect(430, 620, 170, 130), s * 4, 4),
        # 5단 (z=260): 중앙 천공의 탈출 제단
        Platform25D(pygame.Rect(655, 625, 150, 125), s * 5, 5),
        Platform25D(pygame.Rect(860, 585, 220, 180), s * 5, 5, label="EXIT"),
    ]
    checkpoint = pygame.Vector3(830, 315, s * 3)
    portal = pygame.Vector3(970, 675, s * 5)
    return platforms, checkpoint, portal


def build_world_floor(
    font_sm: pygame.font.Font, tileset: TileSet | None = None
) -> pygame.Surface:
    """1600x1200 바닥 타일 배경을 시작 시 한 번만 생성합니다."""
    floor = pygame.Surface((WORLD_W, WORLD_H)).convert()
    if tileset is not None and tileset.grass_tiles:
        rng = random.Random(42)
        gt = tileset.grass_tiles
        tw, th = gt[0].get_size()
        weights = [0.55, 0.28, 0.17][: len(gt)]
        for y in range(0, WORLD_H, th):
            for x in range(0, WORLD_W, tw):
                tile = rng.choices(gt, weights=weights, k=1)[0]
                floor.blit(tile, (x, y))
    else:
        for y in range(0, WORLD_H, TILE_SIZE):
            for x in range(0, WORLD_W, TILE_SIZE):
                even = ((x // TILE_SIZE) + (y // TILE_SIZE)) % 2 == 0
                rect = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
                pygame.draw.rect(floor, GRASS_A if even else GRASS_B, rect)
                pygame.draw.rect(floor, GRASS_LINE, rect, 1)

    # 외곽 돌담 테두리
    pygame.draw.rect(floor, (70, 95, 62), floor.get_rect(), 14)

    # 시작 지점 바닥 안내 표시
    start_pad = pygame.Surface((96, 96), pygame.SRCALPHA)
    pygame.draw.circle(start_pad, (220, 245, 195, 110), (48, 48), 46)
    pygame.draw.circle(start_pad, (64, 112, 52, 210), (48, 48), 46, 3)
    floor.blit(start_pad, (420 - 48, 1020 - 48))

    guide_shadow = font_sm.render("START -> 1F 점프!", True, (24, 48, 22))
    guide = font_sm.render("START -> 1F 점프!", True, (248, 255, 232))
    floor.blit(guide_shadow, (366, 1073))
    floor.blit(guide, (365, 1072))
    return floor


# ---------------------------------------------------------------------------
# 6. 포탈 · 체크포인트 · UI 렌더링
# ---------------------------------------------------------------------------
def draw_checkpoint_flag(
    surface: pygame.Surface,
    pos: pygame.Vector3,
    active: bool,
    t: float,
    cam_x: float,
    cam_y: float,
) -> None:
    sx = round(pos.x - cam_x)
    sy = round(pos.y - pos.z - cam_y)
    # 깃대
    pygame.draw.line(surface, (230, 235, 245), (sx, sy + 6), (sx, sy - 42), 3)
    wave = round(math.sin(t * 5.0) * 3)
    col = (70, 235, 145) if active else (245, 195, 75)
    pts = [(sx + 2, sy - 42), (sx + 28, sy - 33 + wave), (sx + 2, sy - 24)]
    pygame.draw.polygon(surface, col, pts)
    pygame.draw.polygon(surface, (35, 50, 65), pts, 2)


def draw_escape_portal(
    surface: pygame.Surface,
    pos: pygame.Vector3,
    t: float,
    cam_x: float,
    cam_y: float,
) -> None:
    sx = round(pos.x - cam_x)
    sy = round(pos.y - pos.z - cam_y)

    # 바닥 마법진 + 회전 고리
    pulse = 1.0 + 0.10 * math.sin(t * 4.5)
    rx = round(38 * pulse)
    ry = round(22 * pulse)
    glow = pygame.Surface((rx * 2 + 24, ry * 2 + 64), pygame.SRCALPHA)
    cx, cy = glow.get_width() // 2, glow.get_height() - ry - 8

    pygame.draw.ellipse(
        glow, (80, 220, 255, 75), (cx - rx - 6, cy - ry - 4, (rx + 6) * 2, (ry + 4) * 2)
    )
    pygame.draw.ellipse(
        glow, (140, 245, 255, 190), (cx - rx, cy - ry, rx * 2, ry * 2), 3
    )

    # 위로 솟아오르는 빛기둥 링
    for i in range(3):
        lift = round(((t * 38 + i * 16) % 48))
        alpha = max(30, 185 - lift * 3)
        rr = max(10, round(rx * (1.0 - lift / 95.0)))
        rh = max(6, round(ry * (1.0 - lift / 95.0)))
        pygame.draw.ellipse(
            glow, (195, 250, 255, alpha), (cx - rr, cy - lift - rh, rr * 2, rh * 2), 2
        )

    surface.blit(glow, (sx - cx, sy - cy))


def draw_minimap(
    surface: pygame.Surface,
    platforms: list[Platform25D],
    player: Player25D,
    portal: pygame.Vector3,
    checkpoint: pygame.Vector3,
    cp_unlocked: bool,
) -> None:
    mw, mh = 184, 138
    mx, my = WIDTH - mw - 14, 14
    sx = mw / WORLD_W
    sy = mh / WORLD_H

    panel = pygame.Surface((mw, mh), pygame.SRCALPHA)
    pygame.draw.rect(panel, (16, 24, 34, 195), panel.get_rect(), border_radius=8)

    for p in platforms:
        col, _, _ = TIER_PALETTES.get(p.tier, TIER_PALETTES[1])
        r = pygame.Rect(
            round(p.rect.x * sx),
            round(p.rect.y * sy),
            max(3, round(p.rect.w * sx)),
            max(3, round(p.rect.h * sy)),
        )
        pygame.draw.rect(panel, col, r, border_radius=2)

    # 체크포인트 & 포탈 & 플레이어 점
    cp_col = (70, 235, 145) if cp_unlocked else (245, 195, 75)
    pygame.draw.circle(
        panel, cp_col, (round(checkpoint.x * sx), round(checkpoint.y * sy)), 3
    )
    pygame.draw.circle(
        panel, (95, 240, 255), (round(portal.x * sx), round(portal.y * sy)), 5
    )
    pygame.draw.circle(
        panel, (255, 80, 95), (round(player.x * sx), round(player.y * sy)), 4
    )
    pygame.draw.circle(
        panel, (255, 255, 255), (round(player.x * sx), round(player.y * sy)), 4, 1
    )

    pygame.draw.rect(panel, (120, 145, 175, 210), panel.get_rect(), 2, border_radius=8)
    surface.blit(panel, (mx, my))


def draw_hud(
    surface: pygame.Surface,
    font_md: pygame.font.Font,
    font_sm: pygame.font.Font,
    player: Player25D,
    elapsed: float,
    cp_unlocked: bool,
) -> None:
    panel = pygame.Surface((512, 94), pygame.SRCALPHA)
    pygame.draw.rect(panel, (16, 22, 34, 198), panel.get_rect(), border_radius=10)
    surface.blit(panel, (14, 14))

    cur_tier = round(player.z / STEP_Z)
    line1 = font_md.render(
        f"높이 z={round(player.z)}px (약 {cur_tier}F / 목표 5F) | 시간 {elapsed:05.1f}s",
        True,
        (242, 246, 255),
    )
    cp_txt = "활성 (C키 복귀)" if cp_unlocked else "미도달 (3F)"
    line2 = font_sm.render(
        f"점프 횟수: {player.jump_count} | 체크포인트: {cp_txt}",
        True,
        (170, 215, 255),
    )
    line3 = font_sm.render(
        "WASD/방향키: 이동 | Space: 점프 | Z/좌클릭: 공격 | Shift: 달리기 | R: 재시작",
        True,
        (175, 190, 210),
    )
    surface.blit(line1, (26, 22))
    surface.blit(line2, (26, 50))
    surface.blit(line3, (26, 74))


# ---------------------------------------------------------------------------
# 7. 메인 게임 루프
# ---------------------------------------------------------------------------
def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("천공의 유적 탈출 - 탑뷰 2.5D 플랫포머 샘플")
    clock = pygame.time.Clock()

    font_lg = pygame.font.SysFont("malgungothic,applegothic,sans-serif", 34, bold=True)
    font_md = pygame.font.SysFont("malgungothic,applegothic,sans-serif", 17, bold=True)
    font_sm = pygame.font.SysFont("malgungothic,applegothic,consolas", 14)

    sprites = SpriteSheet4Dir(SHEET_JSON, scale=0.78)
    attack_sprites = (
        SpriteSheet4Dir(ATTACK_JSON, scale=0.78) if ATTACK_JSON.exists() else None
    )
    slash_sprites = (
        SpriteSheet4Dir(SLASH_JSON, scale=0.78) if SLASH_JSON.exists() else None
    )
    tileset = TileSet(TILES_DIR)
    floor_surface = build_world_floor(font_sm, tileset)

    def reset_game() -> tuple[
        list[Platform25D], pygame.Vector3, pygame.Vector3, Player25D
    ]:
        plats, cp, port = build_course()
        pl = Player25D(420.0, 1020.0, sprites, attack_sprites, slash_sprites)
        return plats, cp, port, pl

    platforms, checkpoint, portal, player = reset_game()
    particles: list[DustParticle] = []

    cam_x = max(0.0, min(WORLD_W - WIDTH, player.x - WIDTH / 2))
    cam_y = max(0.0, min(WORLD_H - HEIGHT, player.y - HEIGHT / 2))

    elapsed = 0.0
    anim_time = 0.0
    cp_unlocked = False
    cleared = False

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        anim_time += dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    platforms, checkpoint, portal, player = reset_game()
                    particles.clear()
                    elapsed = 0.0
                    cp_unlocked = False
                    cleared = False
                elif event.key == pygame.K_c and cp_unlocked and not cleared:
                    player.x, player.y, player.z = (
                        checkpoint.x,
                        checkpoint.y,
                        checkpoint.z,
                    )
                    player.vz = 0.0
                    player.on_ground = True
                elif not cleared:
                    player.handle_keydown(event.key)
            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and not cleared
            ):
                # 마우스 좌클릭: 클릭한 각도(8방향 중 가장 가까운 방향)를 향해 공격!
                mx, my = event.pos
                px = player.x - cam_x
                py = player.y - player.z - cam_y - 36
                ang = math.degrees(math.atan2(my - py, mx - px))  # -180..180 (0=우, 90=하, -90=상)
                octant = round(ang / 45.0) % 8
                aim_dir = [
                    "right",
                    "down_right",
                    "down",
                    "down_left",
                    "left",
                    "up_left",
                    "up",
                    "up_right",
                ][octant]
                player.start_attack(aim_dir=aim_dir)

        keys = pygame.key.get_pressed()

        # 업데이트
        for p in platforms:
            p.update(dt)

        if not cleared:
            elapsed += dt
            player.update(dt, keys, platforms, particles)

            # 3단 체크포인트 도달 체크
            if (
                not cp_unlocked
                and abs(player.z - checkpoint.z) < 12.0
                and math.hypot(player.x - checkpoint.x, player.y - checkpoint.y) < 62.0
            ):
                cp_unlocked = True
                for _ in range(16):
                    ang = random.uniform(0, math.tau)
                    spd = random.uniform(40, 120)
                    particles.append(
                        DustParticle(
                            checkpoint.x,
                            checkpoint.y,
                            checkpoint.z + 16,
                            math.cos(ang) * spd,
                            math.sin(ang) * spd * 0.5,
                            random.uniform(30, 95),
                            0.55,
                            0.55,
                            random.uniform(3, 6),
                            (90, 245, 160),
                        )
                    )

            # 5단 정상 탈출 포탈 도달 체크
            if (
                player.z >= portal.z - 6.0
                and math.hypot(player.x - portal.x, player.y - portal.y) < 42.0
            ):
                cleared = True
                for _ in range(40):
                    ang = random.uniform(0, math.tau)
                    spd = random.uniform(60, 190)
                    col = random.choice(
                        [(110, 245, 255), (255, 230, 110), (190, 160, 255)]
                    )
                    particles.append(
                        DustParticle(
                            portal.x,
                            portal.y,
                            portal.z + 20,
                            math.cos(ang) * spd,
                            math.sin(ang) * spd * 0.6,
                            random.uniform(60, 180),
                            0.9,
                            0.9,
                            random.uniform(4, 7),
                            col,
                        )
                    )

        particles = [pt for pt in particles if pt.update(dt)]

        # 카메라 부드러운 추적 (높이 z가 올라가면 시야도 살짝 위로 이동)
        target_cx = max(0.0, min(WORLD_W - WIDTH, player.x - WIDTH / 2))
        target_cy = max(
            0.0, min(WORLD_H - HEIGHT, (player.y - player.z * 0.65) - HEIGHT / 2)
        )
        lerp = min(1.0, dt * 8.5)
        cam_x += (target_cx - cam_x) * lerp
        cam_y += (target_cy - cam_y) * lerp

        # ---------------- 그리기 (2.5D 깊이 정렬) ----------------
        screen.blit(floor_surface, (-round(cam_x), -round(cam_y)))

        # 플레이어를 가리는 높은 앞쪽 발판(Pass 2)과 그렇지 않은 발판(Pass 1) 분리
        sorted_plats = sorted(platforms, key=lambda p: (p.rect.bottom, p.top_z))
        behind_plats: list[Platform25D] = []
        front_occluders: list[Platform25D] = []
        for p in sorted_plats:
            if player.z < p.top_z - 2.0 and player.y < p.rect.bottom:
                front_occluders.append(p)
            else:
                behind_plats.append(p)

        for p in behind_plats:
            p.draw(screen, cam_x, cam_y, font_sm, tileset)
            if p.label == "CHECKPOINT":
                draw_checkpoint_flag(
                    screen, checkpoint, cp_unlocked, anim_time, cam_x, cam_y
                )
            elif p.label == "EXIT":
                draw_escape_portal(screen, portal, anim_time, cam_x, cam_y)

        if not cleared:
            player.draw(screen, cam_x, cam_y, silhouette_only=False)

        occluded_by_any = False
        for p in front_occluders:
            p.draw(screen, cam_x, cam_y, font_sm, tileset)
            if p.label == "CHECKPOINT":
                draw_checkpoint_flag(
                    screen, checkpoint, cp_unlocked, anim_time, cam_x, cam_y
                )
            elif p.label == "EXIT":
                draw_escape_portal(screen, portal, anim_time, cam_x, cam_y)
            # 실제로 플레이어 화면 영역과 발판 상판/벽이 겹치는지 체크
            plat_Visual = pygame.Rect(
                p.rect.x, p.rect.y - round(p.top_z), p.rect.w, p.rect.h + round(p.top_z)
            )
            pl_visual = pygame.Rect(
                round(player.x - 20), round(player.y - player.z - 64), 40, 64
            )
            if plat_Visual.colliderect(pl_visual):
                occluded_by_any = True

        # 높은 타워 뒤에 가려졌을 때만 반투명 실루엣을 살짝 표시해 위치 파악 보조
        if occluded_by_any and not cleared:
            player.draw(screen, cam_x, cam_y, silhouette_only=True)

        for pt in particles:
            pt.draw(screen, cam_x, cam_y)

        draw_hud(screen, font_md, font_sm, player, elapsed, cp_unlocked)
        draw_minimap(screen, platforms, player, portal, checkpoint, cp_unlocked)

        if cleared:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(overlay, (12, 18, 30, 165), overlay.get_rect())
            screen.blit(overlay, (0, 0))

            card = pygame.Rect(WIDTH // 2 - 230, HEIGHT // 2 - 95, 460, 190)
            pygame.draw.rect(screen, (26, 36, 56), card, border_radius=16)
            pygame.draw.rect(screen, (246, 218, 126), card, 3, border_radius=16)

            t1 = font_lg.render("ESCAPE CLEAR!", True, (255, 230, 120))
            t2 = font_md.render(
                f"클리어 기록: {elapsed:.2f}초  |  총 점프: {player.jump_count}회",
                True,
                (235, 244, 255),
            )
            t3 = font_sm.render(
                "R 키: 다시 도전   |   ESC 키: 종료", True, (175, 198, 225)
            )
            screen.blit(t1, (WIDTH // 2 - t1.get_width() // 2, card.y + 28))
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, card.y + 92))
            screen.blit(t3, (WIDTH // 2 - t3.get_width() // 2, card.y + 138))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
