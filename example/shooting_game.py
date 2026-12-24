"""
간단한 2D 우주 슈팅 게임 예제 (pygame-ce 학습용).

실행 방법 (가상환경 활성화 후):
    python example\\shooting_game.py

조작법:
    - 이동: 방향키 또는 W / A / S / D
    - 발사: Space (길게 누르면 연사)
    - 재시작: 게임 오버 상태에서 R
    - 종료: ESC 또는 창 닫기 버튼

핵심 학습 포인트:
    1. pygame 기본 게임 루프 (이벤트 -> 업데이트 -> 그리기 -> flip)
    2. 델타 타임(dt)을 이용한 프레임 독립적 이동
    3. Rect 기반 충돌 판정과 리스트 필터링
    4. 단발 입력(KEYDOWN 이벤트)과 지속 입력(key.get_pressed)의 차이
    5. 간단한 시차(Parallax) 별 배경과 폭발 파티클 효과
"""

# 타입 힌트를 문자열처럼 지연 평가해, 클래스 정의 순서에 구애받지 않게 해 줍니다.
from __future__ import annotations

from dataclasses import dataclass
import math
import random
import pygame

# ---------------------------------------------------------------------------
# 1. 화면 및 게임 기본 설정 상수
# ---------------------------------------------------------------------------
# pygame 좌표계는 왼쪽 위가 (0, 0)이며, x는 오른쪽으로, y는 아래쪽으로 증가합니다.
WIDTH = 640
HEIGHT = 720
FPS = 60  # 목표 초당 프레임 수

# 색상 정의: (R, G, B) 각 채널은 0~255 정수
BG_COLOR = (14, 18, 34)  # 밤하늘 배경색
WHITE = (240, 244, 255)  # 기본 텍스트 및 강조색
MUTED = (150, 165, 195)  # 보조 텍스트(최고 점수, 조작 안내)
PLAYER_COLOR = (80, 210, 255)  # 플레이어 우주선 색
ENGINE_COLOR = (255, 190, 70)  # 우주선 엔진 불꽃 색
BULLET_COLOR = (255, 245, 140)  # 총알 색
ENEMY_NORMAL = (235, 95, 110)  # 일반 적 색
ENEMY_FAST = (255, 200, 75)  # 빠른 적 색
ENEMY_TANK = (180, 115, 255)  # 단단한 적(체력 2) 색


# ---------------------------------------------------------------------------
# 2. 게임 오브젝트 클래스 정의
# ---------------------------------------------------------------------------
# @dataclass를 붙이면 __init__ 같은 반복 코드를 자동으로 만들어 줍니다.
@dataclass
class Star:
    """배경에서 아래로 천천히 흐르는 별 하나를 표현합니다."""

    x: float
    y: float
    speed: float
    radius: int
    color: tuple[int, int, int]

    def update(self, dt: float) -> None:
        """경과 시간(dt초)만큼 별을 아래로 내리고, 화면을 벗어나면 위로 되돌립니다."""
        self.y += self.speed * dt
        if self.y > HEIGHT + self.radius:
            self.y = -self.radius
            self.x = random.uniform(0, WIDTH)


@dataclass
class Bullet:
    """플레이어가 발사한 총알 하나를 표현합니다."""

    rect: pygame.Rect  # 위치와 크기, 충돌 박스를 동시에 관리하는 사각형 객체
    speed: float = 700.0  # 초당 이동 픽셀 수

    def update(self, dt: float) -> None:
        """y좌표를 줄여서 총알을 화면 위쪽 방향으로 이동시킵니다."""
        # Rect 좌표는 정수만 저장하므로 round()로 반올림해 더합니다.
        self.rect.y -= round(self.speed * dt)


@dataclass
class Enemy:
    """위에서 아래로 내려오는 적 캐릭터를 표현합니다."""

    rect: pygame.Rect
    speed: float
    hp: int
    max_hp: int
    score: int
    color: tuple[int, int, int]
    kind: str  # "normal", "fast", "tank"

    def update(self, dt: float) -> None:
        """y좌표를 늘려서 적을 화면 아래쪽 방향으로 이동시킵니다."""
        self.rect.y += round(self.speed * dt)

    def draw(self, surface: pygame.Surface) -> None:
        """적 종류에 따라 다른 도형으로 화면(surface)에 그립니다."""
        cx, cy = self.rect.center

        if self.kind == "fast":
            # 빠른 적: 날렵한 다이아몬드(마름모) 형태
            points = [
                (cx, self.rect.bottom),
                (self.rect.left, cy - 4),
                (cx, self.rect.top),
                (self.rect.right, cy - 4),
            ]
            pygame.draw.polygon(surface, self.color, points)
        elif self.kind == "tank":
            # 단단한 적: 둥근 사각형 + 흰색 테두리
            pygame.draw.rect(surface, self.color, self.rect, border_radius=8)
            pygame.draw.rect(surface, WHITE, self.rect, width=2, border_radius=8)

            # 피해를 입었을 때만 머리 위에 남은 체력 바를 표시합니다.
            if self.hp < self.max_hp:
                ratio = max(self.hp / self.max_hp, 0.0)
                bar_rect = pygame.Rect(
                    self.rect.left, self.rect.top - 8, self.rect.width, 4
                )
                pygame.draw.rect(surface, (60, 60, 80), bar_rect)
                fill_rect = pygame.Rect(
                    bar_rect.left, bar_rect.top, int(bar_rect.width * ratio), 4
                )
                pygame.draw.rect(surface, (120, 255, 160), fill_rect)
        else:
            # 일반 적: 둥근 사각형 몸체 + 간단한 눈 2개
            pygame.draw.rect(surface, self.color, self.rect, border_radius=6)
            eye_y = self.rect.top + self.rect.height // 3
            pygame.draw.circle(surface, BG_COLOR, (cx - 8, eye_y), 3)
            pygame.draw.circle(surface, BG_COLOR, (cx + 8, eye_y), 3)


@dataclass
class Particle:
    """적 처치나 피격 시 퍼졌다가 사라지는 작은 원형 파편입니다."""

    x: float
    y: float
    vx: float  # x방향 속도 (픽셀/초)
    vy: float  # y방향 속도 (픽셀/초)
    life: float  # 남은 수명(초)
    max_life: float  # 처음 수명(크기 비율 계산에 사용)
    radius: float
    color: tuple[int, int, int]

    def update(self, dt: float) -> None:
        """속도에 따라 파편을 움직이고 남은 수명을 줄입니다."""
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        """남은 수명 비율에 맞춰 크기를 점점 줄여가며 그립니다."""
        if self.life <= 0:
            return
        scale = self.life / self.max_life
        radius = max(1, int(self.radius * scale))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), radius)


class Player:
    """플레이어 우주선의 이동, 발사 쿨다운, 무적 시간, 그리기를 담당합니다."""

    def __init__(self) -> None:
        # 충돌 박스와 그리기 기준으로 사용할 42x38 크기의 사각형
        self.rect = pygame.Rect(0, 0, 42, 38)
        self.speed = 380.0  # 초당 이동 픽셀 수
        self.fire_interval = 0.16  # 총알 발사 간격(초) -> 작을수록 연사가 빠름
        self.reset()

    def reset(self) -> None:
        """게임 시작 또는 재시작 시 플레이어 상태를 초기화합니다."""
        self.rect.midbottom = (WIDTH // 2, HEIGHT - 48)
        self.lives = 3
        self.fire_cooldown = 0.0  # 다음 발사까지 남은 대기 시간
        self.invincible_timer = 0.0  # 피격 직후 무적 유지 시간

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        """현재 눌려 있는 키 상태를 읽어 우주선을 이동시키고 타이머를 갱신합니다."""
        dx = 0.0
        dy = 0.0

        # 방향키와 WASD를 모두 지원
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += 1.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            dy -= 1.0
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy += 1.0

        # 대각선으로 이동할 때 벡터 길이가 sqrt(2)배(약 1.414배)가 되어 빨라지는 현상을 방지
        if dx != 0.0 and dy != 0.0:
            inv_sqrt2 = 1.0 / math.sqrt(2.0)
            dx *= inv_sqrt2
            dy *= inv_sqrt2

        # 위치 갱신 후 화면 경계(0, 0, WIDTH, HEIGHT) 밖으로 나가지 않도록 고정
        self.rect.x += round(dx * self.speed * dt)
        self.rect.y += round(dy * self.speed * dt)
        self.rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))

        # 발사 쿨다운과 무적 타이머 감소
        if self.fire_cooldown > 0.0:
            self.fire_cooldown -= dt
        if self.invincible_timer > 0.0:
            self.invincible_timer -= dt

    def can_fire(self) -> bool:
        """쿨다운이 끝나 총알을 발사할 수 있는지 반환합니다."""
        return self.fire_cooldown <= 0.0

    def fire(self) -> Bullet:
        """우주선 앞부분(midbottom 기준)에서 새 총알을 생성하고 쿨다운을 설정합니다."""
        self.fire_cooldown = self.fire_interval
        bullet_rect = pygame.Rect(0, 0, 6, 16)
        bullet_rect.midbottom = (self.rect.centerx, self.rect.top - 2)
        return Bullet(rect=bullet_rect)

    def draw(self, surface: pygame.Surface, elapsed: float) -> None:
        """엔진 불꽃과 우주선 본체를 그립니다."""
        # 피격 후 무적 시간 동안 일정 주기로 그리지 않아 깜빡임 효과를 냅니다.
        if self.invincible_timer > 0.0 and int(self.invincible_timer * 14) % 2 == 0:
            return

        cx = self.rect.centerx
        top = self.rect.top
        bottom = self.rect.bottom

        # sin() 함수로 매 프레임 불꽃 길이를 자연스럽게 흔듭니다.
        flame_len = 8 + int(4 * abs(math.sin(elapsed * 25.0)))
        flame = [(cx - 6, bottom - 2), (cx + 6, bottom - 2), (cx, bottom + flame_len)]
        pygame.draw.polygon(surface, ENGINE_COLOR, flame)

        # 꼭짓점 4개로 날개가 파인 삼각형 우주선 본체를 그립니다.
        body = [
            (cx, top),
            (self.rect.left, bottom),
            (cx, bottom - 9),
            (self.rect.right, bottom),
        ]
        pygame.draw.polygon(surface, PLAYER_COLOR, body)
        # 조종석(콕핏) 원
        pygame.draw.circle(surface, WHITE, (cx, top + 18), 5)


# ---------------------------------------------------------------------------
# 3. 생성 도우미 함수 (폭발 파티클 / 적 / 배경 별)
# ---------------------------------------------------------------------------
def spawn_explosion(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 12,
) -> None:
    """(x, y) 위치에서 360도 무작위 방향으로 퍼지는 파티클들을 추가합니다."""
    for _ in range(count):
        angle = random.uniform(0.0, math.tau)  # math.tau = 2 * pi (한 바퀴 라디안)
        speed = random.uniform(70.0, 240.0)
        life = random.uniform(0.22, 0.55)
        particles.append(
            Particle(
                x=x,
                y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                life=life,
                max_life=life,
                radius=random.uniform(2.5, 5.5),
                color=color,
            )
        )


def create_enemy(elapsed: float) -> Enemy:
    """경과 시간(elapsed)에 따라 속도가 점점 빨라지는 적을 확률적으로 생성합니다."""
    roll = random.random()  # 0.0 이상 1.0 미만의 난수
    # 시간이 지날수록 적 속도가 최대 +140까지 빨라집니다.
    speed_bonus = min(elapsed * 3.0, 140.0)

    if roll < 0.22:
        # 22% 확률: 빠르고 작은 적 (1방, 20점)
        size = 32
        x = random.randint(16, WIDTH - size - 16)
        return Enemy(
            rect=pygame.Rect(x, -size, size, size),
            speed=240.0 + speed_bonus,
            hp=1,
            max_hp=1,
            score=20,
            color=ENEMY_FAST,
            kind="fast",
        )
    if roll < 0.40:
        # 18% 확률(0.22 ~ 0.40): 느리지만 단단한 적 (2방, 30점)
        size = 48
        x = random.randint(16, WIDTH - size - 16)
        return Enemy(
            rect=pygame.Rect(x, -size, size, size),
            speed=115.0 + speed_bonus * 0.5,
            hp=2,
            max_hp=2,
            score=30,
            color=ENEMY_TANK,
            kind="tank",
        )

    # 나머지 60% 확률: 기본 적 (1방, 10점)
    size = 38
    x = random.randint(16, WIDTH - size - 16)
    return Enemy(
        rect=pygame.Rect(x, -size, size, size),
        speed=160.0 + speed_bonus * 0.8,
        hp=1,
        max_hp=1,
        score=10,
        color=ENEMY_NORMAL,
        kind="normal",
    )


def create_stars(count: int = 65) -> list[Star]:
    """거리감(depth 1~3)에 따라 속도와 밝기가 다른 배경 별 목록을 만듭니다."""
    stars: list[Star] = []
    for _ in range(count):
        depth = random.choice((1, 2, 3))  # 1: 멀고 어두움, 3: 가깝고 빠르고 밝음
        shade = 100 + depth * 45
        stars.append(
            Star(
                x=random.uniform(0, WIDTH),
                y=random.uniform(0, HEIGHT),
                speed=35.0 * depth + random.uniform(-10.0, 10.0),
                radius=1 if depth < 3 else 2,
                color=(shade, shade, min(255, shade + 20)),
            )
        )
    return stars


# ---------------------------------------------------------------------------
# 4. 메인 함수 및 게임 루프
# ---------------------------------------------------------------------------
def main() -> None:
    """pygame을 초기화하고 메인 게임 루프를 실행합니다."""
    pygame.init()  # 디스플레이·폰트·시간 등 pygame 하위 모듈 초기화
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Simple Shooting Game")
    clock = pygame.time.Clock()

    # None을 넘기면 pygame 기본 내장 폰트를 사용합니다(영문·숫자용, 한글은 별도 TTF 필요).
    hud_font = pygame.font.SysFont(None, 32)
    title_font = pygame.font.SysFont(None, 64)
    small_font = pygame.font.SysFont(None, 24)

    stars = create_stars()
    player = Player()
    bullets: list[Bullet] = []
    enemies: list[Enemy] = []
    particles: list[Particle] = []

    score = 0
    high_score = 0  # 프로그램 실행 중 유지되는 최고 점수
    elapsed = 0.0  # 현재 판 누적 플레이 시간(난이도 조절 및 불꽃 애니메이션용)
    spawn_timer = 0.5  # 다음 적 등장까지 남은 시간
    game_over = False

    def reset_game() -> None:
        """최고 점수(high_score)는 유지한 채 새 판을 시작하도록 상태를 초기화합니다."""
        nonlocal score, elapsed, spawn_timer, game_over
        player.reset()
        bullets.clear()
        enemies.clear()
        particles.clear()
        score = 0
        elapsed = 0.0
        spawn_timer = 0.5
        game_over = False

    # 게임 오버 화면을 어둡게 덮을 반투명 Surface (매 프레임 만들지 않고 1회만 생성해 재사용)
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 12, 24, 175))  # 마지막 값 175는 투명도(0=완전 투명, 255=불투명)

    running = True
    while running:
        # clock.tick(FPS)는 목표 FPS를 맞추고 직전 프레임 이후 경과 ms를 반환합니다.
        # 1000.0으로 나눠 초 단위(dt)로 바꾸고, 창을 드래그할 때 순간이동을 막기 위해 최대 0.05초로 제한합니다.
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        # --- (A) 이벤트 처리: 창 닫기, ESC, 재시작 같은 단발성 입력 ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif game_over and event.key == pygame.K_r:
                    reset_game()

        # 배경 별은 게임 오버 상태에서도 계속 흐르게 둡니다.
        for star in stars:
            star.update(dt)

        # --- (B) 게임 상태 업데이트 (플레이 중일 때만 실행) ---
        if not game_over:
            elapsed += dt

            # get_pressed()는 키를 '누르고 있는 동안' 계속 True를 반환하므로 이동·연사에 적합합니다.
            keys = pygame.key.get_pressed()
            player.update(dt, keys)

            if keys[pygame.K_SPACE] and player.can_fire():
                bullets.append(player.fire())

            # 적 등장 타이머: 시간이 지날수록 간격이 0.85초 -> 최소 0.28초까지 줄어듭니다.
            spawn_timer -= dt
            if spawn_timer <= 0.0:
                enemies.append(create_enemy(elapsed))
                spawn_timer = max(0.28, 0.85 - elapsed * 0.012)

            # 총알 이동 후 화면 위로 완전히 벗어난 총알 제거
            for bullet in bullets:
                bullet.update(dt)
            bullets = [b for b in bullets if b.rect.bottom > 0]

            # 적 이동
            for enemy in enemies:
                enemy.update(dt)

            # 총알과 적 충돌 판정
            # 순회 중인 리스트에서 직접 remove하면 요소가 건너뛰어지므로 새 리스트에 살아남은 총알만 모읍니다.
            remaining_bullets: list[Bullet] = []
            for bullet in bullets:
                hit_enemy: Enemy | None = None
                for enemy in enemies:
                    if bullet.rect.colliderect(enemy.rect):
                        hit_enemy = enemy
                        break  # 총알 하나는 적 한 명만 맞힘

                if hit_enemy is not None:
                    hit_enemy.hp -= 1
                    if hit_enemy.hp <= 0:
                        score += hit_enemy.score
                        if score > high_score:
                            high_score = score
                        spawn_explosion(
                            particles,
                            hit_enemy.rect.centerx,
                            hit_enemy.rect.centery,
                            hit_enemy.color,
                        )
                        enemies.remove(hit_enemy)
                    else:
                        # 아직 살아남은 단단한 적에게는 작은 흰색 피격 불꽃만 표시
                        spawn_explosion(
                            particles,
                            bullet.rect.centerx,
                            bullet.rect.top,
                            WHITE,
                            count=5,
                        )
                else:
                    remaining_bullets.append(bullet)
            bullets = remaining_bullets

            # 플레이어와 적 충돌 판정 및 화면 하단 이탈 적 정리
            remaining_enemies: list[Enemy] = []
            for enemy in enemies:
                if enemy.rect.top > HEIGHT:
                    # 화면 아래로 벗어난 적은 목숨을 깎지 않고 그대로 제거
                    continue

                if player.invincible_timer <= 0.0 and player.rect.colliderect(
                    enemy.rect
                ):
                    player.lives -= 1
                    player.invincible_timer = 1.5  # 연속 피격 방지용 1.5초 무적
                    spawn_explosion(
                        particles,
                        enemy.rect.centerx,
                        enemy.rect.centery,
                        PLAYER_COLOR,
                        count=16,
                    )

                    if player.lives <= 0:
                        game_over = True
                        if score > high_score:
                            high_score = score
                        spawn_explosion(
                            particles,
                            player.rect.centerx,
                            player.rect.centery,
                            ENGINE_COLOR,
                            count=24,
                        )
                    continue

                remaining_enemies.append(enemy)
            enemies = remaining_enemies

        # 파티클은 게임 오버 직후에도 마지막 폭발이 자연스럽게 사라지도록 계속 갱신합니다.
        for particle in particles:
            particle.update(dt)
        particles = [p for p in particles if p.life > 0.0]

        # --- (C) 화면 그리기 (뒤에 깔리는 배경부터 앞쪽 UI 순서대로) ---
        screen.fill(BG_COLOR)  # 이전 프레임 잔상을 지우기 위해 배경색으로 전체 채우기

        for star in stars:
            pygame.draw.circle(
                screen, star.color, (int(star.x), int(star.y)), star.radius
            )

        for bullet in bullets:
            pygame.draw.rect(screen, BULLET_COLOR, bullet.rect, border_radius=3)

        for enemy in enemies:
            enemy.draw(screen)

        if not game_over:
            player.draw(screen, elapsed)

        for particle in particles:
            particle.draw(screen)

        # HUD (점수, 최고 점수, 남은 목숨, 조작 안내)
        score_surf = hud_font.render(f"SCORE: {score}", True, WHITE)
        best_surf = small_font.render(f"BEST: {high_score}", True, MUTED)
        screen.blit(score_surf, (16, 14))
        screen.blit(best_surf, (16, 44))

        # 오른쪽 상단에 남은 목숨만큼 작은 우주선 삼각형 아이콘을 표시
        for i in range(player.lives):
            x = WIDTH - 28 - i * 26
            y = 22
            life_icon = [(x, y), (x - 9, y + 16), (x + 9, y + 16)]
            pygame.draw.polygon(screen, PLAYER_COLOR, life_icon)

        hint_surf = small_font.render(
            "Move: Arrow/WASD   Shoot: Space   Quit: ESC", True, MUTED
        )
        screen.blit(hint_surf, (16, HEIGHT - 28))

        # 게임 오버 시 반투명 덮개와 안내 문구 표시
        if game_over:
            screen.blit(overlay, (0, 0))
            over_surf = title_font.render("GAME OVER", True, WHITE)
            final_surf = hud_font.render(
                f"Final Score: {score}  (Best: {high_score})", True, BULLET_COLOR
            )
            retry_surf = small_font.render(
                "Press R to Restart  |  ESC to Quit", True, MUTED
            )
            # get_rect(center=...)를 쓰면 글자 크기에 상관없이 화면 중앙에 깔끔하게 정렬됩니다.
            screen.blit(
                over_surf, over_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 48))
            )
            screen.blit(
                final_surf, final_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 12))
            )
            screen.blit(
                retry_surf, retry_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 58))
            )

        # --- (D) 지금까지 그린 버퍼를 실제 모니터 화면에 한 번에 반영 ---
        pygame.display.flip()

    # 루프 종료 후 pygame 자원 정리
    pygame.quit()


# 이 파일을 직접 실행했을 때만 main()을 호출합니다 (다른 파일에서 import할 때는 자동 실행 방지).
if __name__ == "__main__":
    main()
