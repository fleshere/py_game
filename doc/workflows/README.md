# 게임 리소스 제작 워크플로우 가이드

> **[필독 — 무에서 완성까지 최적 제작 파이프라인 (Golden Path)](./OPTIMAL_PIPELINE.md)**  
> 시행착오를 모두 걷어내고 **타일(ComfyUI Z-Image) → 8방향 걷기(ComfyUI Wan 2.2) → 8방향 공격·액션(Blender 5.3 → Nano Banana 3) → 분리 검광 이펙트**까지 검증된 최단 경로와 프롬프트·명령어를 한 문서에 정리했습니다.

이 폴더의 `.json` 파일은 **ComfyUI Web UI 포맷**으로 저장되어 있어, 브라우저(`http://192.168.50.34:8188/`)의 ComfyUI 캔버스에 **드래그 앤 드롭**하거나 ComfyUI 좌측 Workflows 라이브러리(`py_game/` 폴더)에서 바로 열어 실행·학습할 수 있습니다.

---

## 저장된 워크플로우 목록

### 1. [01_seamless_tile_zit.json](./01_seamless_tile_zit.json) — 심리스 바닥·발판 타일 생성
- **사용 모델**: `zit_turbo_anime_v2_fp8.safetensors` + `qwen_3_4b_fp8_mixed.safetensors` (`lumina2`) + `ae.safetensors`
- **핵심 노드**:
  - `ModelSamplingAuraFlow (shift=3)` — Z-Image Turbo 계열 전용 스케줄러 시프트
  - `SeamlessTiling (tile_x=True, tile_y=True)` + `SeamlessTilingVAE (tile_x=True, tile_y=True)` — 모델 어텐션과 VAE 디코딩 단계에서 이미지 상하좌우 경계를 순환(wrap)시켜 **후처리 없이도 수학적으로 완벽한 심리스 타일**을 생성
  - `KSampler`: `steps=9`, `cfg=1.0`, `sampler=euler`, `scheduler=simple` (RTX 5080 기준 장당 약 4~7초)
- **프롬프트 팁**:
  - SDXL/Illustrious 계열보다 자연어 이해도가 높아, `flat orthogonal top-down view`, `edge to edge texture`, `no perspective`로 구도를 정확히 고정할 수 있음.

---

### 2. [02_chibi_turnaround_zit.json](./02_chibi_turnaround_zit.json) — 치비 캐릭터 3면도 디자인
- **사용 모델**: `zit_turbo_anime_v2_fp8.safetensors` (해상도 `1280×512`)
- **핵심 포인트**:
  - 정면(`front`), 측면(`side profile`), 후면(`back`)을 **한 장의 턴어라운드 시트로 동시에 생성**해야 의상·머리색·등신대·외곽선 굵기가 4방향 모두 100% 일치함.
  - `solid pure white background, no ground shadow, no text, no dividing lines`를 넣어 이후 자동 크롭·배경 투명화 작업을 쉽게 만듦.
- **다음 단계 준비**:
  - 생성된 턴어라운드에서 정면·측면·후면 포즈를 각각 `480×480` 순백 캔버스 중앙(동일 키·발밑 기준선)에 배치해 Wan 2.2 입력 이미지(`start_down.png`, `start_left.png`, `start_up.png`)로 사용.

---

### 3. [03_wan22_i2v_walk_cycle.json](./03_wan22_i2v_walk_cycle.json) — Wan 2.2 I2V 4-Step 걷기 애니메이션
- **사용 모델 (Dual-Noise 구조)**:
  - High Noise: `wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors` + `Wan2.2_I2V\wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors`
  - Low Noise: `wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors` + `Wan2.2_I2V\wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors`
  - Text Encoder / VAE: `umt5_xxl_fp8_e4m3fn_scaled.safetensors` (`wan`) + `wan_2.1_vae.safetensors`
- **핵심 노드 흐름**:
  1. `LoadImage` → `WanImageToVideo (480×480, length=33)`에 시작 포즈 이미지 주입
  2. `ModelSamplingSD3 (shift=5)`을 High/Low 모델 양쪽에 각각 연결
  3. **2단 `KSamplerAdvanced`**:
     - 1단계 (High Noise): `steps=4`, `start_at_step=0`, `end_at_step=2`, `add_noise=enable`, `return_with_leftover_noise=enable`, `cfg=1.0`
     - 2단계 (Low Noise): `steps=4`, `start_at_step=2`, `end_at_step=4`, `add_noise=disable`, `return_with_leftover_noise=disable`, `cfg=1.0`
  4. `VAEDecode` → `SaveImage`로 33프레임을 무손실 PNG 시퀀스로 바로 저장 (RTX 5080 기준 클립당 약 10~11초!)
- **프롬프트 노하우 (흔들림·망토 튐 방지)**:
  - 포지티브에 `walks calmly and steadily in place`, `head remains completely upright and steady without swaying`, `red cape hangs mostly down with subtle motion` 명시
  - 네거티브에 `head sway, head tilting, rocking side to side, exaggerated marching, high knees, billowing cape, flying cape, blinking, walking away`를 반드시 포함
  - 길이를 `33`프레임 이상으로 뽑아야 초반 가속 구간을 건너뛰고 **왼발→양발→오른발→양발**의 완전한 1사이클 루프를 안정적으로 추출할 수 있음.

---

### 4. [04_wan22_i2v_attack_motion.json](./04_wan22_i2v_attack_motion.json) — Wan 2.2 I2V 4-Step 순수 검 휘두르기 모션
- **사용 모델**: `03_wan22_i2v_walk_cycle.json`과 동일한 Wan 2.2 14B Dual-Noise + LightX2V 4-Step LoRA 구조
- **핵심 전략 — 캐릭터 모션과 검광 이펙트 분리 (실제 2D 액션 RPG 방식)**:
  1. **왜 Wan 2.2에서 검광을 직접 뽑지 않는가?**
     - AI 영상 모델에 검광까지 함께 맡기면 방향마다 360° 원을 그리거나, 처음부터 칼에 검광이 붙어 낫처럼 보이거나, 등 뒤에서 이펙트가 생기는 등 4방향 통일성이 깨지기 쉬움.
  2. **Wan 2.2는 순수 물리 '직선 검 휘두르기'에만 집중**:
     - 포지티브에 `plain straight silver shortsword`, `Pure physical sword swing with NO magic effects, NO glowing energy, NO slash trails` 명시
     - 네거티브에 `magic effect, glowing energy, slash trail, slash arc, crescent wave, light ring, circle, scythe, sickle, curved blade`를 넣어 **팔·어깨·망토·직선 검 동작만 부드럽고 역동적으로** 생성
  3. **넓은 여백의 `512×512` 입력 캔버스 (`length=25`)**:
     - 캐릭터 키를 `280px`로 여유 있게 배치해 검을 머리 위로 들어 올리거나 앞으로 크게 뻗어도 캔버스 경계에 잘리지 않음.

---

### 5. [05_wan22_i2v_8dir_walk.json](./05_wan22_i2v_8dir_walk.json) — Wan 2.2 I2V 8방향(대각선 포함) 걷기 모션
- **사용 모델**: `03_wan22_i2v_walk_cycle.json`과 동일한 Wan 2.2 14B Dual-Noise + LightX2V 4-Step LoRA 구조 (`480×480`, `length=33`)
- **8방향 제작 핵심 포인트 (5방향 생성 + 3방향 미러링)**:
  1. **고유 5방향만 생성**: 정면(`down`), 남서 45°(`down_left`), 서(`left`), 북서 45°(`up_left`), 북(`up`) 5종만 Wan 2.2로 렌더링하고, 나머지 3방향(`up_right`, `right`, `down_right`)은 후처리에서 좌우 대칭 미러링해 비용·시간을 절감하면서 100% 대칭을 보장함.
  2. **대각선 각도 고정 프롬프트 (`down_left` / `up_left`)**:
     - 포지티브에 `in a 3/4 front-left diagonal view (facing 45 degrees bottom-left)` / `maintains the exact 3/4 front-left angle the entire time without turning` 명시
     - 네거티브에 `turning to front, turning to side, rotating angle`을 넣어 영상 도중 정면이나 측면으로 몸이 돌아가는 현상을 방지
  3. **나노바나나 리파인 연계**:
     - Wan 2.2로 자연스러운 8프레임 보행 움직임과 헤드-락 정렬을 먼저 확보한 뒤, 흑배경 시트(`walk_8dir_sheet_blackbg.png`)를 나노바나나에 넣어 선명도와 디테일을 최종 리파인하는 하이브리드 워크플로우에 최적화됨.

---

## 6. 스프라이트 시트 후처리 스크립트

### A. 걷기 시트 ([pack_walk_sheet.py](../../tools/pack_walk_sheet.py))

Wan 2.2가 출력한 PNG 프레임 시퀀스를 게임용 `walk_4dir_sheet.png` + `walk_4dir_sheet.json`으로 변환하는 파이썬 도구입니다 (`pygame-ce`만 사용).

- **외곽 Flood-Fill 투명화 + 1px 디프린징**: 이미지 4변에서 시작해 흰 배경만 지우므로 은발·흰 옷에 구멍이 나지 않으며, 경계 1px의 흰 테두리(halo)까지 제거합니다.
- **헤드-락 안정화 (Head-Lock Stabilization)**: 캐릭터 상단 36%(머리 영역)의 가로 중심(`head_cx`)을 매 프레임 셀 정중앙(`x=64`)에 고정해 AI 영상 특유의 머리 좌우 흔들림과 드리프트를 `0px`로 잡습니다.
- **연속 루프 검증**: `idle -> f1`, 프레임 간 평균 변화량, `f8 -> f1` 루프 경계 오차를 수치로 출력해 끊김 없는 프레임을 확인합니다.

```powershell
# 실행 예시
d:\Study\py_game\.venv\Scripts\python.exe tools\pack_walk_sheet.py <Wan2.2_프레임_폴더>
```

### B. 공격 시트 & 독립 검광 이펙트 시트 ([pack_attack_sheet.py](../../tools/pack_attack_sheet.py))

순수 직선 검 모션과 4방향 대칭 검광 이펙트를 **별도의 PNG + JSON 쌍으로 완전 분리**해 출력합니다 (파워업·속성 부여·무기 교체 시 이펙트만 독립적으로 교체/확대 가능):
- **캐릭터 순수 공격 시트**: `assets/player/attack_sheet.png` + `attack_sheet.json` (`192×192` × `6열×4행`, `anchor: [96, 152]`, 이펙트 미포함)
- **독립 검광 이펙트 시트**: `assets/effects/slash_sheet.png` + `slash_sheet.json` (`192×192` × `12열×4행`, `36 FPS`, `anchor: [96, 152]`, `layer_order` 포함 — 캐릭터 6컷의 2배 프레임으로 초매끄럽게 재생!) + 단독 검기 에셋 `assets/effects/slash.png`

- **6프레임 부드러운 리듬 & 4방향 완벽한 통일성**:
  - `Frame 0 (준비)` / `Frame 5 (회수)`: **검광 0%** — 순수 직선 검 자세만 보여 낫처럼 보이지 않음
  - `Frame 1 → 2 → 3 → 4`: 4배 슈퍼샘플링(`768×768 → 192×192`)으로 그린 시안-골드-순백 반달 검광이 실제 검 궤적(하단 베기는 다리 앞쪽을 낮게 통과)을 따라 전방에만 매끄럽게 펼쳐졌다가 3가닥 잔상으로 흩어짐 (`down ⌣ / up ⌒ / left ( / right )` 완벽 대칭)
- **2.5D 깊이감 런타임 레이어링**: `slash_sheet.json`의 `layer_order`에 따라 게임 렌더링 시 `down`/`left`/`right`는 캐릭터 앞, `up`은 캐릭터 뒤에 자동 합성합니다.
- **걷기↔공격 픽셀 크기 100% 일치 (Anchor 설계)**: 걷기(`128×128`, 앵커 `[64, 120]`)와 동일한 캐릭터 키(`112px`)를 유지하면서 여백만 사방 `+32px` 확장(`192×192`, 앵커 `[96, 152]`)했습니다.

```powershell
# 실행 예시
d:\Study\py_game\.venv\Scripts\python.exe tools\pack_attack_sheet.py <Wan2.2_순수검_프레임_폴더>
```

### C. 8방향 걷기 시트 ([pack_walk_8dir_sheet.py](../../tools/pack_walk_8dir_sheet.py))

고유 5방향(`down`, `down_left`, `left`, `up_left`, `up`)의 33프레임 Wan 2.2 클립에서 **자동 최적 8프레임 루프 탐색 + 헤드-락 안정화 + 양발 착지 정지(Idle) 포즈 보정 + 3방향 좌우 대칭 미러링**을 수행해 `9열×8행 (1152×1024)` 시트를 생성합니다.

- **출력 파일 3종**:
  - `assets/player/walk_8dir_sheet.png` + `walk_8dir_sheet.json` (게임 즉시 로드용 투명 RGBA 시트)
  - `assets/player/walk_8dir_sheet_blackbg.png` (나노바나나 리파인 입력용 순수 검은 배경 시트)
- **정지 포즈(Col 0) 보정**: 입력 1번 프레임이 걷는 도중(한 발 든 자세)일 수 있으므로, 발 폭과 양발 높이 차가 가장 작은 양발 착지 프레임을 `Col 0 (idle)`로 자동/수동 지정해 정지 시 자연스럽게 서 있도록 처리합니다.

```powershell
# 실행 예시
d:\Study\py_game\.venv\Scripts\python.exe tools\pack_walk_8dir_sheet.py <Wan2.2_8방향_프레임_폴더>
```

### D. Blender 5.3 3D 마네킹 렌더러 & NB3 8방향 공격 시트 조립기

- **[blender_chibi_mannequin.py](../../tools/blender_chibi_mannequin.py)**: Blender 5.3 헤드리스 EEVEE로 2.5등신 치비 3D 툰 마네킹(2톤 셀 셰이딩 + Inverted-Hull 외곽선 + 2.5D 직교 5방향 카메라)을 0.8초/방향으로 렌더링하고 편집 가능한 [chibi_swordswoman_rig.blend](../../assets/blender/chibi_swordswoman_rig.blend)를 저장합니다.
- **[render_ik_attack_mannequin.py](../../tools/render_ik_attack_mannequin.py)**: Blender 없이 순수 `pygame` 2-Bone IK 수학만으로 `3×2` 마네킹 그리드와 확인용 8방향 GIF를 빠르게 뽑는 경량 대체 렌더러입니다.
- **[pack_nb3_attack_8dir.py](../../tools/pack_nb3_attack_8dir.py)**: Nano Banana 3가 생성한 5방향 `3×2` 그리드(`1248×832`)를 자동 슬라이스 → 금속 반사광 보호 누끼 → `walk_8dir_sheet.png` 기준 **머리 크기 `1.00x` 정규화** + **양발 `0.0px` 앵커 락** → 3방향 미러링하여 `assets/player/attack_8dir_sheet.png`+`.json` (`256×256`, `6×8`)과 동기화된 `assets/effects/slash_8dir_sheet.png`+`.json` (`256×256`, `12×8`, `36 FPS`)을 한 번에 생성합니다.

> 자세한 실행 순서, 프롬프트 템플릿, 검수 체크리스트는 **[OPTIMAL_PIPELINE.md](./OPTIMAL_PIPELINE.md)**를 참고하세요.
