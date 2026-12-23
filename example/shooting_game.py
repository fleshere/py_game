from __future__ import annotations

from dataclasses import dataclass
import math
import random
import pygame

# 화면 및 기본 설정
WIDTH = 640
HEIGHT = 720
FPS = 60

# 색상 정의
BG_COLOR = (14, 18, 34)
WHITE = (240, 244, 255)
MUTED = (150, 165, 195)
PLAYER_COLOR = (80, 210, 255)
ENGINE_COLOR = (255, 190, 70)
BULLET_COLOR = (255, 245, 140)
ENEMY_NORMAL = (235, 95, 110)
ENEMY_FAST = (255, 200, 75)
ENEMY_TANK = (180, 115, 255)


@dataclass
class Star:
    x: float
    y: float
    speed: float
    radius: int
    color: tuple[int, int, int]

    def update(self, dt: float) -> None:
        self.y += self.speed * dt
        if self.y > HEIGHT + self.radius:
            self.y = -self.radius
            self.x = random.uniform(0, WIDTH)


@dataclass
class Bullet:
    rect: pygame.Rect
    speed: float = 700.0

    def update(self, dt: float) -> None:
        self.rect.y -= round(self.speed * dt)


@dataclass
class Enemy:
    rect: pygame.Rect
    speed: float
    hp: int
    max_hp: int
    score: int
    color: tuple[int, int, int]
    kind: str

    def update(self, dt: float) -> None:
        self.rect.y += round(self.speed * dt)

    def draw(self, surface: pygame.Surface) -> None:
        cx, cy = self.rect.center
        if self.kind == "fast":
            points = [
                (cx, self.rect.bottom),
                (self.rect.left, cy - 4),
                (cx, self.rect.top),
                (self.rect.right, cy - 4),
            ]
            pygame.draw.polygon(surface, self.color, points)
        elif self.kind == "tank":
            pygame.draw.rect(surface, self.color, self.rect, border_radius=8)
            pygame.draw.rect(surface, WHITE, self.rect, width=2, border_radius=8)
            if self.hp < self.max_hp:
                ratio = max(self.hp / self.max_hp, 0.0)
                bar_rect = pygame.Rect(self.rect.left, self.rect.top - 8, self.rect.width, 4)
                pygame.draw.rect(surface, (60, 60, 80), bar_rect)
                fill_rect = pygame.Rect(bar_rect.left, bar_rect.top, int(bar_rect.width * ratio), 4)
                pygame.draw.rect(surface, (120, 255, 160), fill_rect)
        else:
            pygame.draw.rect(surface, self.color, self.rect, border_radius=6)
            eye_y = self.rect.top + self.rect.height // 3
            pygame.draw.circle(surface, BG_COLOR, (cx - 8, eye_y), 3)
            pygame.draw.circle(surface, BG_COLOR, (cx + 8, eye_y), 3)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    radius: float
    color: tuple[int, int, int]

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life <= 0:
            return
        scale = self.life / self.max_life
        radius = max(1, int(self.radius * scale))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), radius)


class Player:
    def __init__(self) -> None:
        self.rect = pygame.Rect(0, 0, 42, 38)
        self.speed = 380.0
        self.fire_interval = 0.16
        self.reset()

    def reset(self) -> None:
        self.rect.midbottom = (WIDTH // 2, HEIGHT - 48)
        self.lives = 3
        self.fire_cooldown = 0.0
        self.invincible_timer = 0.0

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        dx = 0.0
        dy = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += 1.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            dy -= 1.0
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy += 1.0

        # 대각선 이동 속도 보정
        if dx != 0.0 and dy != 0.0:
            inv_sqrt2 = 1.0 / math.sqrt(2.0)
            dx *= inv_sqrt2
            dy *= inv_sqrt2

        self.rect.x += round(dx * self.speed * dt)
        self.rect.y += round(dy * self.speed * dt)
        self.rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))

        if self.fire_cooldown > 0.0:
            self.fire_cooldown -= dt
        if self.invincible_timer > 0.0:
            self.invincible_timer -= dt

    def can_fire(self) -> bool:
        return self.fire_cooldown <= 0.0

    def fire(self) -> Bullet:
        self.fire_cooldown = self.fire_interval
        bullet_rect = pygame.Rect(0, 0, 6, 16)
        bullet_rect.midbottom = (self.rect.centerx, self.rect.top - 2)
        return Bullet(rect=bullet_rect)

    def draw(self, surface: pygame.Surface, elapsed: float) -> None:
        # 무적 상태일 때 깜빡임
        if self.invincible_timer > 0.0 and int(self.invincible_timer * 14) % 2 == 0:
            return

        cx = self.rect.centerx
        top = self.rect.top
        bottom = self.rect.bottom

        # 엔진 불꽃
        flame_len = 8 + int(4 * abs(math.sin(elapsed * 25.0)))
        flame = [(cx - 6, bottom - 2), (cx + 6, bottom - 2), (cx, bottom + flame_len)]
        pygame.draw.polygon(surface, ENGINE_COLOR, flame)

        # 우주선 본체
        body = [(cx, top), (self.rect.left, bottom), (cx, bottom - 9), (self.rect.right, bottom)]
        pygame.draw.polygon(surface, PLAYER_COLOR, body)
        pygame.draw.circle(surface, WHITE, (cx, top + 18), 5)


def spawn_explosion(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 12,
) -> None:
    for _ in range(count):
        angle = random.uniform(0.0, math.tau)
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
    roll = random.random()
    speed_bonus = min(elapsed * 3.0, 140.0)

    if roll < 0.22:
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
    stars: list[Star] = []
    for _ in range(count):
        depth = random.choice((1, 2, 3))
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


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Simple Shooting Game")
    clock = pygame.time.Clock()

    hud_font = pygame.font.SysFont(None, 32)
    title_font = pygame.font.SysFont(None, 64)
    small_font = pygame.font.SysFont(None, 24)

    stars = create_stars()
    player = Player()
    bullets: list[Bullet] = []
    enemies: list[Enemy] = []
    particles: list[Particle] = []

    score = 0
    high_score = 0
    elapsed = 0.0
    spawn_timer = 0.5
    game_over = False

    def reset_game() -> None:
        nonlocal score, elapsed, spawn_timer, game_over
        player.reset()
        bullets.clear()
        enemies.clear()
        particles.clear()
        score = 0
        elapsed = 0.0
        spawn_timer = 0.5
        game_over = False

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 12, 24, 175))

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif game_over and event.key == pygame.K_r:
                    reset_game()

        for star in stars:
            star.update(dt)

        if not game_over:
            elapsed += dt
            keys = pygame.key.get_pressed()
            player.update(dt, keys)

            if keys[pygame.K_SPACE] and player.can_fire():
                bullets.append(player.fire())

            # 시간이 지날수록 적 등장 간격 단축
            spawn_timer -= dt
            if spawn_timer <= 0.0:
                enemies.append(create_enemy(elapsed))
                spawn_timer = max(0.28, 0.85 - elapsed * 0.012)

            for bullet in bullets:
                bullet.update(dt)
            bullets = [b for b in bullets if b.rect.bottom > 0]

            for enemy in enemies:
                enemy.update(dt)

            # 총알과 적 충돌 판정
            remaining_bullets: list[Bullet] = []
            for bullet in bullets:
                hit_enemy: Enemy | None = None
                for enemy in enemies:
                    if bullet.rect.colliderect(enemy.rect):
                        hit_enemy = enemy
                        break
                if hit_enemy is not None:
                    hit_enemy.hp -= 1
                    if hit_enemy.hp <= 0:
                        score += hit_enemy.score
                        if score > high_score:
                            high_score = score
                        spawn_explosion(particles, hit_enemy.rect.centerx, hit_enemy.rect.centery, hit_enemy.color)
                        enemies.remove(hit_enemy)
                    else:
                        spawn_explosion(particles, bullet.rect.centerx, bullet.rect.top, WHITE, count=5)
                else:
                    remaining_bullets.append(bullet)
            bullets = remaining_bullets

            # 플레이어와 적 충돌 판정
            remaining_enemies: list[Enemy] = []
            for enemy in enemies:
                if enemy.rect.top > HEIGHT:
                    continue
                if player.invincible_timer <= 0.0 and player.rect.colliderect(enemy.rect):
                    player.lives -= 1
                    player.invincible_timer = 1.5
                    spawn_explosion(particles, enemy.rect.centerx, enemy.rect.centery, PLAYER_COLOR, count=16)
                    if player.lives <= 0:
                        game_over = True
                        if score > high_score:
                            high_score = score
                        spawn_explosion(particles, player.rect.centerx, player.rect.centery, ENGINE_COLOR, count=24)
                    continue
                remaining_enemies.append(enemy)
            enemies = remaining_enemies

        for particle in particles:
            particle.update(dt)
        particles = [p for p in particles if p.life > 0.0]

        # 화면 그리기
        screen.fill(BG_COLOR)
        for star in stars:
            pygame.draw.circle(screen, star.color, (int(star.x), int(star.y)), star.radius)

        for bullet in bullets:
            pygame.draw.rect(screen, BULLET_COLOR, bullet.rect, border_radius=3)

        for enemy in enemies:
            enemy.draw(screen)

        if not game_over:
            player.draw(screen, elapsed)

        for particle in particles:
            particle.draw(screen)

        # HUD
        score_surf = hud_font.render(f"SCORE: {score}", True, WHITE)
        best_surf = small_font.render(f"BEST: {high_score}", True, MUTED)
        screen.blit(score_surf, (16, 14))
        screen.blit(best_surf, (16, 44))

        for i in range(player.lives):
            x = WIDTH - 28 - i * 26
            y = 22
            life_icon = [(x, y), (x - 9, y + 16), (x + 9, y + 16)]
            pygame.draw.polygon(screen, PLAYER_COLOR, life_icon)

        hint_surf = small_font.render("Move: Arrow/WASD   Shoot: Space   Quit: ESC", True, MUTED)
        screen.blit(hint_surf, (16, HEIGHT - 28))

        if game_over:
            screen.blit(overlay, (0, 0))
            over_surf = title_font.render("GAME OVER", True, WHITE)
            final_surf = hud_font.render(f"Final Score: {score}  (Best: {high_score})", True, BULLET_COLOR)
            retry_surf = small_font.render("Press R to Restart  |  ESC to Quit", True, MUTED)
            screen.blit(over_surf, over_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 48)))
            screen.blit(final_surf, final_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 12)))
            screen.blit(retry_surf, retry_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 58)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
