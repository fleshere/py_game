# ComfyUI 게임 리소스 제작 인수인계서

> 새 세션에서 바로 이어서 ComfyUI로 게임 리소스를 제작하기 위한 요약 문서입니다.  
> 전체 게임 기획서: [game_design_doc.md](./game_design_doc.md) / 프로토타입: [topdown_escape.py](../example/topdown_escape.py)

---

## 1. 프로젝트 & 화풍 기준
- **프로젝트 경로**: `d:\Study\py_game` (`Python 3.14.7`, `pygame-ce 2.5.8`)
- **게임 장르**: 탑뷰(위에서 바라보는) **2.5D 단차 점프 등반 + 맵 전체 크기 거대 보스 액션 플랫포머**
- **기준 화풍**: 현재 보유 중인 플레이어 시트([walk_4dir_sheet.png](../assets/player/walk_4dir_sheet.png))에 맞춘 **2D 치비/RPG풍, 굵은 검은 외곽선, 선명한 셀 셰이딩**
- **투명 배경 필수**: 캐릭터·몬스터·보스 부위·소품·이펙트는 모두 투명 배경 PNG (`RGBA`), 발밑 기준선(bottom-center) 정렬

---

## 2. ComfyUI 환경 정보

### A. 로컬 노트북 (`C:\ComfyUI`, `http://127.0.0.1:8188`)
- **GPU / RAM**: `NVIDIA GeForce RTX 3080 Ti Laptop GPU` (VRAM 16GB) / RAM 31.7GB
- **후처리 Python**: `C:\ComfyUI\venv\Scripts\python.exe` (`PIL`, `numpy` 설치됨 — 프로젝트 `.venv`에는 Pillow 미설치)
- **설치된 주요 모델**:
  - Checkpoint: `WAI-Nsfw-Illustrious-17.safetensors` (권장: `CLIPSetLastLayer -2`, `euler_ancestral`, `normal`, `steps 24~26`, `cfg 5.5`, 네거티브에 `nsfw, nude, explicit, cleavage` 필수 포함)
  - LoRA:
    - `Walking_Sprite.safetensors` (Nythorin, Illustrious, RPG Maker식 4방향 치비 걷기 시트 전용)
    - `Smooth_Booster_v5.safetensors`
  - ControlNet: `controlnet-union-sdxl-openpose-depth-lineart-canny-softedge-tile-promax.safetensors`
  - Upscaler: `RealESRGAN_x4plus_anime_6B.pth`
  - Custom Nodes: `comfyui-impact-pack`, `comfyui-impact-subpack`, `comfyui_controlnet_aux`, `comfyui-kjnodes`, `comfyui-lora-manager`, `comfyui-autocomplete-plus`

### B. 집 데스크탑 (`Wan 2.2` 설치됨)
- 연속 동작(플레이어/몬스터 공격 모션 등)은 **Wan 2.2 I2V**로 짧은 클립 생성 → 균등 프레임 추출 → 배경 투명화 → 시트 패킹 방식으로 제작 예정

### C. 연결 시 주의사항
- `comfyui` MCP 서버 설정은 원격 주소(`http://192.168.50.34:8188`)를 가리킬 수 있음.
- 원격 서버가 켜져 있으면 MCP 도구 사용, 로컬 `C:\ComfyUI`를 켰을 때는 `http://127.0.0.1:8188` HTTP API(`/prompt`, `/history`, `/view`, `/upload/image`)로 직접 실행 가능.

---

## 3. 이전 세션에서 확인된 핵심 노하우 (시행착오 방지)
1. **Illustrious 단독으로 1프레임씩 따로 생성하는 연속 모션은 비추천**
   - `img2img` / `ControlNet OpenPose`로 프레임을 따로 뽑으면 옷·리본·무기·각도가 매 프레임 흔들려 GIF 재생 시 깜빡임이 심함.
2. **`Walking_Sprite.safetensors`는 4방향 걷기 시트에 매우 효과적**
   - 해상도 `832×1024`(3열×4행: 아래/왼쪽/오른쪽/위) 또는 `1024×1024`(4열×4행), 강도 `0.90~0.95`
   - 프롬프트 기본 틀: `chibi, multiple views, {캐릭터/몬스터 설명}, simple background, white background`
   - 주의: 빈손 보행 위주로 학습되어 **검 휘두르기·점프 동작에는 부적합**. (색상 번짐 방지를 위해 원치 않는 머리색은 네거티브에 명시)
3. **정지 이미지(바닥 타일, 발판 텍스쳐, 소품, 거대 보스 부위)는 로컬 Illustrious로 바로 고퀄리티 제작 가능**
4. **배경 투명화 팁**
   - `solid pure white background, simple background`로 뽑고 `shadow on ground, cast shadow`를 네거티브에 넣음.
   - 단순 색상 치환 대신 **이미지 테두리에서 시작하는 flood-fill**로 외부 흰색만 제거해야 눈 흰자·하이라이트·은색 칼날에 구멍이 나지 않음.

---

## 4. 현재 보유 리소스 & 시트/JSON 규약

### 보유 파일 (`d:\Study\py_game\assets\player\`)
- `walk_4dir_sheet.png`: `384×512` RGBA 투명 PNG (`3열 × 4행`, 셀 `128×128`, 발밑 기준선 `y=118`)
- `walk_4dir_sheet.json`:
  ```json
  {
    "image": "walk_4dir_sheet.png",
    "frame_width": 128,
    "frame_height": 128,
    "cols": 3,
    "rows": 4,
    "idle_col": 1,
    "walk_sequence": [0, 1, 2, 1],
    "directions": { "down": 0, "left": 1, "right": 2, "up": 3 }
  }
  ```
- 앞으로 만드는 모든 스프라이트 시트도 **동일한 `PNG + JSON` 쌍**으로 저장해 `game/assets.py`에서 코드 수정 없이 교체 가능하게 유지한다.

---

## 5. 제작할 리소스 목록 (우선순위순)

| 우선순위 | 분류 | 저장 경로 | 규격 / 형식 | 추천 제작 방식 |
| :---: | --- | --- | --- | --- |
| **1** | 바닥 심리스 타일 | `assets/tiles/floor_grass_0.png`, `floor_grass_1.png`, `floor_grass_flower.png` | `128×128` 심리스 PNG (기본 + 변주 2종) | 로컬 Illustrious + 오프셋 심리스 후처리 |
| **1** | 발판 상판/절벽 타일 | `assets/tiles/plat_top_*.png`, `assets/tiles/plat_wall_*.png` | `128×128` 심리스 PNG (돌/유적 1~2종 기본 + `1F~5F` 색조 변주 또는 층별 제작) | 로컬 Illustrious (탑뷰 상판 / 정면 벽돌) |
| **2** | 소품 / 오브젝트 | `assets/props/portal.png`, `checkpoint_flag.png`, `heart.png`, `rock_*.png` | 투명 PNG 단품 (`64~192px`) | 로컬 Illustrious + flood-fill 투명화 |
| **2** | 일반 몬스터 (걷기) | `assets/enemies/<name>_sheet.png` + `.json` | `3×4` (셀 `128×128`) 투명 PNG + JSON (2~3종: 순찰형/원거리형 등) | 로컬 Illustrious + `Walking_Sprite.safetensors` |
| **3** | 거대 보스 (부위 분리) | `assets/boss/boss_body.png`, `boss_hand.png`, `boss_core.png` | 투명 PNG (맵 상단/전체 거대 몸통 + 타격 약점인 양손·코어 **반드시 분리**) | 로컬 Illustrious 단품 생성 + 투명화 |
| **4** | 플레이어 공격/피격 | `assets/player/attack_sheet.png` + `.json` | 4방향 공격 모션 투명 시트 + JSON | **집 데스크탑 `Wan 2.2` I2V** → 프레임 추출 |
| **4** | 이펙트 / UI | `assets/effects/slash.png`, `shockwave.png`, `assets/ui/heart_*.png` | 투명 PNG (또는 코드 `SRCALPHA` 절차적 렌더링 병행) | 로컬 Illustrious 또는 Python 생성 |

---

## 6. 새 세션 시작 시 추천 작업 순서
1. ComfyUI 연결 확인 (원격 `192.168.50.34:8188` 또는 로컬 `127.0.0.1:8188`)
2. **바닥 잔디 타일 + 발판(상판/절벽) 텍스쳐**부터 제작 → `example/topdown_escape.py` 또는 `game/`에 입혀 화풍 통일감 확인
3. **일반 몬스터 4방향 시트** (`Walking_Sprite` LoRA) & **소품(포탈·하트·체크포인트)** 제작
4. **거대 보스 부위별 이미지(`body` / `hand` / `core`)** 제작
5. **플레이어 공격 모션** (`Wan 2.2` I2V) 제작 및 시트화
