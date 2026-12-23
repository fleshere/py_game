# pygame (`pygame-ce`) 필수 요약 설명서

이 프로젝트(`d:\Study\py_game`)에서 게임을 만들 때 자주 보는 `pygame` 핵심 개념만 압축해 정리했습니다.

---

## 1. `pygame` vs `pygame-ce`

- 이 프로젝트 가상환경에는 **`pygame-ce 2.5.8`** (Python `3.14.7`)이 설치되어 있습니다.
- `pygame-ce`(Community Edition)는 기존 `pygame`의 활발한 유지보수 버전이며, 코드에서는 동일하게 **`import pygame`**으로 사용합니다.
- Python `3.14`에서는 일반 `pygame` Windows wheel이 없으므로 반드시 `pygame-ce`를 설치합니다.

```powershell
# 가상환경 켜기 / 끄기 (PowerShell)
.\.venv\Scripts\Activate.ps1
deactivate

# 패키지 설치 / 확인
pip install pygame-ce          # 또는 uv pip install pygame-ce
python -c "import pygame; print(pygame.__version__)"

# 슈팅 게임 예제 실행
python example\shooting_game.py
```

---

## 2. 화면 좌표계

pygame은 수학 그래프와 달리 **왼쪽 위가 원점 `(0, 0)`**입니다.

```text
(0, 0) ───────────▶ +x (오른쪽)
  │
  │    (320, 360)  ← 가운데 부근
  │
  ▼
 +y (아래쪽)
```

- **위로 이동 / 점프**: `y`를 **감소**시킴 (`y -= 속도`)
- **아래로 낙하 / 중력**: `y`를 **증가**시킴 (`y += 중력`)

---

## 3. 핵심 객체 3가지

| 객체 | 역할 | 자주 쓰는 코드 |
| :--- | :--- | :--- |
| **`Surface`** | 그림이 그려지는 **도화지** (화면 자체도 `Surface`) | `screen = pygame.display.set_mode((W, H))`<br>`screen.blit(img, (x, y))` |
| **`Rect`** | **위치·크기·충돌 박스**를 관리하는 사각형 | `rect = pygame.Rect(x, y, w, h)`<br>`rect.center`, `rect.midbottom`, `rect.clamp_ip(bounds)` |
| **`Clock`** | **FPS 유지** 및 **경과 시간(`dt`)** 계산 | `clock = pygame.time.Clock()`<br>`dt = min(clock.tick(60) / 1000.0, 0.05)` |

> **팁 (`Rect` 기준점 속성):** `topleft`, `topright`, `bottomleft`, `bottomright`, `midtop`, `midbottom`, `center` 등을 대입하면 크기는 유지한 채 위치만 편하게 맞출 수 있습니다.

---

## 4. 게임 루프 4단계

모든 pygame 게임은 `while running:` 안에서 아래 4단계를 매 프레임 반복합니다.

```mermaid
flowchart LR
    A["1. 이벤트 처리<br/>(event.get)"] --> B["2. 상태 업데이트<br/>(이동·충돌·타이머, dt)"]
    B --> C["3. 화면 그리기<br/>(fill → draw/blit)"]
    C --> D["4. 화면 반영<br/>(display.flip)"]
    D --> A
```

```python
import pygame

pygame.init()
screen = pygame.display.set_mode((800, 600))
pygame.display.set_caption("My Game")
clock = pygame.time.Clock()

running = True
while running:
    # 1) 프레임 시간(초) 계산 — 최대 0.05초로 제한해 순간이동 방지
    dt = min(clock.tick(60) / 1000.0, 0.05)

    # 2) 이벤트 처리 (단발성 입력)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # 3) 게임 상태 업데이트 (이동, 충돌, 점수 등)

    # 4) 화면 그리기 (배경 -> 오브젝트 -> UI 순서)
    screen.fill((20, 24, 40))
    # ... draw / blit ...
    pygame.display.flip()

pygame.quit()
```

### 델타 타임(`dt`)을 쓰는 이유
- 프레임당 `x += 5`처럼 고정 픽셀로 움직이면 모니터/성능에 따라 게임 속도가 달라집니다.
- `x += speed * dt` (`speed` 단위: 픽셀/초)로 계산하면 어느 환경에서도 같은 속도로 움직입니다.

---

## 5. 입력 처리: `event.get()` vs `key.get_pressed()`

| 방식 | 언제 쓰나? | 예시 |
| :--- | :--- | :--- |
| `pygame.event.get()` + `KEYDOWN` | **한 번 누를 때 1회**만 반응해야 할 때 | 점프 시작, 메뉴 선택, `R` 재시작, `ESC` 종료 |
| `pygame.key.get_pressed()` | 키를 **누르고 있는 동안 계속** 반응해야 할 때 | 좌우 이동, 총알 연사 |

```python
# 단발 입력 예시 (이벤트 루프 안)
if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
    player.jump()

# 지속 입력 예시 (매 프레임)
keys = pygame.key.get_pressed()
if keys[pygame.K_RIGHT]:
    player.x += player.speed * dt
```

마우스 입력은 `event.type == pygame.MOUSEBUTTONDOWN`(클릭), `pygame.mouse.get_pos()`(현재 좌표)를 씁니다.

---

## 6. 그리기 · 이미지 · 텍스트 · 사운드

### 도형 그리기
```python
pygame.draw.rect(screen, color, rect, border_radius=6)
pygame.draw.circle(screen, color, (cx, cy), radius)
pygame.draw.polygon(screen, color, [(x1, y1), (x2, y2), (x3, y3)])
pygame.draw.line(screen, color, (x1, y1), (x2, y2), width=2)
```

### 이미지(스프라이트) 불러오기
```python
# 투명 배경이 있는 PNG는 convert_alpha()로 최적화
img = pygame.image.load("assets/images/player.png").convert_alpha()
img = pygame.transform.scale(img, (48, 48))            # 크기 조절
img_flipped = pygame.transform.flip(img, True, False)  # 좌우 반전 (오른쪽/왼쪽 바라보기)
screen.blit(img, rect)                                 # 화면에 그리기
```

### 텍스트 출력
```python
# 영문/숫자 기본 폰트 (한글은 깨질 수 있음!)
font = pygame.font.SysFont(None, 32)

# 한글이 필요하면 .ttf 폰트 파일 경로를 직접 지정
# font = pygame.font.Font("assets/fonts/NanumGothic.ttf", 28)

text_surf = font.render("SCORE: 100", True, (255, 255, 255))
screen.blit(text_surf, (16, 16))
```

### 사운드
```python
jump_sfx = pygame.mixer.Sound("assets/sounds/jump.wav")
jump_sfx.set_volume(0.5)
jump_sfx.play()

# 배경음악(BGM)
pygame.mixer.music.load("assets/sounds/bgm.mp3")
pygame.mixer.music.play(-1)  # -1 = 무한 반복
```

---

## 7. 충돌 판정

| 메서드 | 용도 |
| :--- | :--- |
| `rect_a.colliderect(rect_b)` | 두 사각형이 겹치는지 (`bool`) — 가장 많이 사용 |
| `rect.collidepoint(pos)` | 마우스 좌표 같은 점 `(x, y)`가 사각형 안에 있는지 |
| `rect.collidelist(rects)` | 여러 사각형 중 첫 번째 충돌 인덱스 반환 (없으면 `-1`) |
| `pygame.mask.from_surface(img)` | 투명 영역을 제외한 **픽셀 단위** 정밀 충돌 |

---

## 8. 자주 하는 실수 & 실전 팁

1. **한글 폰트 깨짐**: `SysFont(None, ...)`은 한글을 지원하지 않습니다. 한글 UI가 필요하면 프로젝트에 `.ttf`/`.otf` 폰트를 넣고 `pygame.font.Font(경로, 크기)`를 사용하세요.
2. **리스트 순회 중 삭제 버그**: `for enemy in enemies: enemies.remove(enemy)`는 다음 원소를 건너뛸 수 있습니다. 새 리스트에 남길 항목만 모으는 패턴(예제의 `remaining_bullets`)을 사용하세요.
3. **무거운 객체 반복 생성 금지**: `Font`, `image.load()`, 반투명 오버레이 `Surface((W, H), pygame.SRCALPHA)`는 게임 루프 **밖에서 1번만** 만들어 재사용하세요.
4. **소수점 이동 정밀도**: `Rect`는 정수 좌표만 저장합니다. 속도가 느리거나 중력을 섬세하게 다루는 플랫포머에서는 `x`, `y`를 `float` 변수로 따로 계산한 뒤 `rect.x = round(x)`, `rect.y = round(y)`로 반영하는 것이 깔끔합니다.
5. **대각선 이동 속도 보정**: `dx`, `dy`가 모두 0이 아닐 때 `1 / sqrt(2)`를 곱해야 대각선으로 `1.414`배 빨라지지 않습니다.
6. **자원 정리**: 게임 루프가 끝나면 `pygame.quit()`을 호출하세요.

---

## 9. 다음 단계: 메이플스토리 스타일 점프 게임 핵심 공식

슈팅 게임 다음으로 플랫포머(점프 게임)를 만들 때 추가되는 3가지 요소입니다.

- **중력과 점프**
  ```python
  GRAVITY = 1500.0
  JUMP_POWER = 620.0

  # 점프 입력 시 (땅에 닿아 있을 때만)
  if on_ground:
      vy = -JUMP_POWER
      on_ground = False

  # 매 프레임 업데이트
  vy += GRAVITY * dt
  pos_y += vy * dt
  ```
- **단방향 발판(아래→위 통과, 위→아래 착지)**
  - `vy >= 0` (떨어지는 중)이면서 **직전 프레임 바닥(`prev_bottom`) <= 발판 윗면(`plat.top`)**이고 **현재 프레임 바닥(`rect.bottom`) >= 발판 윗면(`plat.top`)**일 때만 착지 처리하면 메이플스토리처럼 아래에서 위로 뚫고 올라가는 발판을 만들 수 있습니다.
- **하향 점프**: `아래 + 점프` 입력 시 현재 밟고 있는 발판을 잠깐 무시하고 `y`를 살짝 내려 주면 구현됩니다.
- **카메라 오프셋**: 모든 오브젝트의 월드 좌표는 그대로 두고, 그릴 때만 `(world_x - cam_x, world_y - cam_y)` 위치에 그리면 넓은 맵을 스크롤할 수 있습니다.
