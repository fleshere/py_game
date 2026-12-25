# 무에서 완성까지: 2.5D 액션 게임 리소스 최적 제작 파이프라인 (Golden Path)

시행착오를 모두 걷어내고, **가장 빠르고 품질·정합성이 확실한 최종 확정 워크플로우**만 정리한 실전 레시피입니다.  
새로운 플레이어 액션(점프 베기·구르기·스킬), 일반 몬스터, 등반 가능한 거대 보스를 제작할 때도 이 순서를 그대로 적용합니다.

---

## 1. 한눈에 보는 역할 분담 (도구별 최적 영역)

```mermaid
flowchart LR
    A["1. 타일 (바닥/발판)"] --> B["ComfyUI\nZ-Image Turbo + SeamlessTiling"]
    C0["2-A. 캐릭터 컨셉 아트 창작"] --> C1["ComfyUI (애니메 모델)\n원화·화풍·디자인 확정"]
    C1 --> D["2-B. 5방향 기준 포즈 전개\nNano Banana 3 (컨셉 아트 참조)"]
    D --> E["3. 8방향 걷기 루프\n(부드러운 주기 모션)"]
    E --> F["ComfyUI Wan 2.2 4-Step\n(5방향 생성 → 3방향 미러링)"]
    D --> G["4. 8방향 공격·액션\n(정확한 포즈·타격감 필수)"]
    G --> H["Blender 5.3 (0.8초/방향)\n3D 셀 마네킹 3×2 그리드"]
    H --> I["Nano Banana 3\n(3×2 6컷 동시 리드레싱)"]
    I --> J["Python 자동 조립\n머리 1.00x · 발 0.0px 락"]
    J --> K["5. 분리 검광 이펙트\n검끝 실측 → 12컷(36 FPS)"]
```

| 제작 대상 | 최적 생성 도구 | 이유 |
|---|---|---|
| **심리스 바닥·발판 타일** | **ComfyUI** (`Z-Image Turbo` + `SeamlessTiling`) | 수학적으로 완벽한 4변 심리스, RTX 5080 기준 5초/장 |
| **오리지널 캐릭터 컨셉 아트** | **ComfyUI** (애니메 특화 모델: `Z-Image` / `Illustrious` 등) | 백지 디자인·귀여운 실루엣·취향 화풍 창작은 로컬 애니메 모델이 압도적 |
| **5방향 기준 포즈 전개** | **Nano Banana 3** (**ComfyUI 컨셉 아트 참조 필수!**) | 백지 창작은 약하지만 **컨셉 참조 이미지를 주면 일관된 다방향 전개 능력이 폭발** |
| **8방향 걷기 루프** | **ComfyUI** (`Wan 2.2 I2V 4-Step` + Head-Lock) | 33프레임 연속 보행에서 자연스러운 8컷 루프 자동 추출 |
| **8방향 공격·복잡한 액션** | **Blender 5.3** (`3×2` 3D 툰 마네킹) → **Nano Banana 3** | 3D Z-버퍼로 관절 꼬임 0%, 저자세 런지·직선 검 각도 1:1 고정 |
| **검광·타격 이펙트** | **Python 프로시저럴 4× 슈퍼샘플링** (별도 시트 분리) | 무기 교체·파워업 대응, 36 FPS 2배속 부드러움, 8방향 완벽 대칭 |

> **공통 핵심 원칙 — 5방향만 만들고 3방향은 미러링**  
> 고유 5방향(`down`, `down_left`, `left`, `up_left`, `up`)만 생성하고, 우측 3방향(`up_right`, `right`, `down_right`)은 스크립트가 자동 좌우 반전합니다. (비용·시간 37.5% 절감 + 100% 대칭 보장)

---

## 2. Step-by-Step 실행 레시피

### Step 1. 심리스 바닥·발판 타일 제작 (ComfyUI)
- **워크플로우**: [`01_seamless_tile_zit.json`](./01_seamless_tile_zit.json)
- **모델**: `zit_turbo_anime_v2_fp8.safetensors` + `qwen_3_4b_fp8_mixed.safetensors` (`lumina2`) + `ae.safetensors`
- **필수 노드**: `ModelSamplingAuraFlow(shift=3)` + `SeamlessTiling(tile_x=True, tile_y=True)` + `SeamlessTilingVAE(tile_x=True, tile_y=True)`
- **샘플러**: `steps=9`, `cfg=1.0`, `euler`, `simple` → `128×128` 다운샘플 후 `assets/tiles/` 저장
- **프롬프트 핵심**: `flat orthogonal top-down view, edge to edge texture, no perspective, no characters`

---

### Step 2. 캐릭터 컨셉 아트(ComfyUI) → 5방향 기준 포즈 전개(Nano Banana 3)

> [!TIP]
> **실전 핵심 노하우: "디자인은 ComfyUI, 다방향·포즈 전개는 Nano Banana 3"**  
> Nano Banana 3는 텍스트만으로 백지에서 캐릭터를 디자인시키면 평범하거나 어색하게 나오는 반면, **ComfyUI(애니메 특화 모델)에서 마음에 드는 컨셉 아트를 먼저 뽑아 참조 이미지로 넘겨주면 갑자기 압도적인 일관성과 퀄리티로 다방향·액션 포즈를 뽑아냅니다.**

1. **Step 2-A (ComfyUI 컨셉 아트 확정)**: 로컬 ComfyUI(`Z-Image Turbo`, `Illustrious` 등 애니메 모델)에서 주인공·몬스터·보스의 **원화 컨셉 아트**(체형·머리·의상·무기·화풍)를 만족할 때까지 자유롭게 뽑아 확정합니다. ([`02_chibi_turnaround_zit.json`](./02_chibi_turnaround_zit.json) 참고)
2. **Step 2-B (Nano Banana 3 5방향 전개)**: 확정된 컨셉 아트를 참조 이미지로 첨부해 **고유 5방향 정지 포즈**(`down`, `down_left`, `left`, `up_left`, `up`)를 순백(`#FFFFFF`) 배경에 생성합니다.
3. 각 방향 이미지를 `512×512` 순백 캔버스 중앙(동일 키·발밑 기준선)에 정리해 저장합니다.  
   → 이 5장이 **Step 3(걷기)**과 **Step 4(공격/액션)**의 공통 디자인 기준 카드가 됩니다.

---

### Step 3. 8방향 걷기 시트 제작 (ComfyUI Wan 2.2 + Head-Lock)
1. **ComfyUI 렌더링**: [`05_wan22_i2v_8dir_walk.json`](./05_wan22_i2v_8dir_walk.json)
   - 모델: `wan2.2_i2v_{high,low}_noise_14B_fp8_scaled` + `wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise`
   - 해상도/길이: `480×480`, `length=33` (4-Step Dual-Noise, 클립당 약 10초)
   - 프롬프트 핵심:
     - Positive: `walks calmly and steadily in place, head remains completely upright without swaying`, 대각선은 `maintains the exact 3/4 front-left angle without turning`
     - Negative: `head sway, tilting, high knees, blinking, turning to front, turning to side`
2. **시트 패킹 & 안정화**:
   ```powershell
   d:\Study\py_game\.venv\Scripts\python.exe tools\pack_walk_8dir_sheet.py <Wan2.2_5방향_폴더>
   ```
   - 상단 36% **Head-Lock 안정화**로 머리 흔들림 제거
   - 양발 착지 프레임을 `Col 0 (idle)`로 고정해 정지 시 한 발 들림 방지
   - 출력 규격: `assets/player/walk_8dir_sheet.png` + `.json` (**`128×128` 셀, `9열×8행`, `anchor: [64, 120]`**, 캐릭터 본체 높이 `~112px`)
   - *(선택)* 선명도를 더 끌어올리고 싶으면 함께 출력되는 `walk_8dir_sheet_blackbg.png`를 Nano Banana 3로 리파인합니다.

---

### Step 4. 8방향 공격·액션 시트 제작 (Blender 5.3 → Nano Banana 3 → Python)

#### 4-1. Blender 5.3으로 3D 툰 마네킹 `3×2` 그리드 렌더링
- **도구**: [`tools/blender_chibi_mannequin.py`](../../tools/blender_chibi_mannequin.py)
- **편집용 `.blend` 리그**: [`assets/blender/chibi_swordswoman_rig.blend`](../../assets/blender/chibi_swordswoman_rig.blend)
- **실행 명령** (EEVEE 헤드리스, 방향당 **약 0.8초**):
  ```powershell
  & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python tools\blender_chibi_mannequin.py -- --dir up_left
  ```
- **마네킹 설계 핵심**:
  - **2톤 플랫 셀 셰이딩 + Inverted-Hull 검정 외곽선** + 순백(`#FFFFFF`, `Standard` View Transform) 배경
  - **직교 2.5D 탑다운 카메라** (앙각 `28°`, 45°씩 5방위 자동 공전: `up=0°`, `up_left=-45°`, `left=-90°`, `down_left=-135°`, `down=180°`)
  - **색상 분리**: 몸통/사지는 좌우 명암 회색, 무기는 **진한 청색 직선 검 + 금색 코등이 + 갈색 손잡이**로 칠해 AI가 팔과 무기를 100% 구분
  - **해부학 규칙**:
    - 팔꿈치 Pole은 항상 가슴 앞/측면(`+Y`) 유지 — 뒷모습에서 팔이 등 뒤로 꺾이는 현상 원천 차단
    - 넓은 베기는 **두 손 파지 시작(`#0~#2`) → 왼팔 가동 한계에서 왼허리 쪽으로 차분히 분리 → 오른손 한 손 오픈 마무리(`#3~#5`)**
    - **저자세 런지**(골반 하강·앞무릎 굽힘·뒷다리 뻗기·상체 숙임)를 3D로 명확히 잡아야 NB3가 밋밋한 직립 자세로 그리지 않음
  - **그리드 비율은 반드시 `3열 × 2행 (3:2)`**: `1×6` 납작한 띠 대신 `3:2` 비율로 배치해야 NB3 출력 해상도가 컷당 ~3배 높아지고 검 끝이 옆 칸을 침범하지 않음.

#### 4-2. Nano Banana 3로 6컷 동시 리드레싱 (방향당 1회, 총 5회)
아래 **이미지 2장**을 동시에 첨부해 생성합니다 (`3:2` 가로 비율, 출력 `1248×832`):
1. **이미지 1 (포즈·위치 락)**: `blender_grid3x2_<방향>.png`
2. **이미지 2 (캐릭터 디자인 원본)**: 해당 방향 기준 포즈 (`sw_atk_start_<방향>.png`)

**표준 프롬프트 템플릿:**
```text
Redress/paint over the EXACT 3-column x 2-row (3:2 landscape) 6-pose 3D mannequin sprite sheet (Image 1) using the exact character design and 2D anime cel shading style of Image 2.

CRITICAL RULES:
1. Keep the EXACT 3x2 grid layout, cell positions, 2.5-head chibi scale, low athletic lunge stances (bent front knee, extended back leg, forward torso lean), and straight sword angles of Image 1.
2. Maintain natural human swordsmanship anatomy: two-handed front-of-torso grip on frames 1–3, relaxing the left arm calmly near the left hip while finishing one-handed with the right arm on frames 4–6. NEVER wrap any arm behind the back.
3. Replace the blue/gold mannequin sword with a plain STRAIGHT silver shortsword with gold crossguard; keep the hip scabbard EMPTY.
4. Pure solid flat white (#FFFFFF) background. Strictly NO grid lines, NO borders, NO text, NO ground shadows, NO magic effects, NO slash trails, NO motion blur.
```

#### 4-3. Python 자동 추출 · 크기 통일 · 발 앵커 락 · 8방향 조립
```powershell
d:\Study\py_game\.venv\Scripts\python.exe tools\pack_nb3_attack_8dir.py
```
[`tools/pack_nb3_attack_8dir.py`](../../tools/pack_nb3_attack_8dir.py)가 수행하는 **3가지 필수 정밀 보정**:
1. **금속 반사광 보호 누끼**: 외곽 플러드필 + 외곽선으로 둘러싸인 내부 순백 틈새만 제거 (은검 표면의 밝은 금속 하이라이트 구멍 방지) + 메인 실루엣 1개만 유지 + 1px 디프린징
2. **머리 크기 `1.00x` 정규화 (Neck-Pinch Head-Lock)**: 웅크릴 때 줄어드는 전체 키가 아니라 **정수리~목 경계 순수 머리 크기**를 `walk_8dir_sheet.png`와 1:1 비교해 스케일 계산 → 공격 시 머리가 커지는 현상 `0%`
3. **양발 `0.0px` 앵커 락 (Foot-Anchor Lock)**: 모든 프레임의 양발 중심(`foot_cx`, `foot_bot`)을 `walk_8dir_sheet.png`의 앵커 오프셋에 고정 → 공격 시작 시 좌우/상하 순간이동 `0px`
- **출력 규격**: `assets/player/attack_8dir_sheet.png` + `.json` (**`256×256` 셀, `6열×8행`, `anchor: [128, 184]`**, `18.0 FPS`)

---

### Step 5. 분리형 검광 이펙트 동기화 & 검증
1. **검끝 궤적 실측 → 12컷(36 FPS) 동기화**:
   - 완성된 `attack_8dir_sheet.png`의 은검 픽셀에서 각 프레임 `#0~#5`의 **검끝 좌표·각도·회전 방향(CW/CCW)**을 측정합니다.
   - [`tools/pack_attack_8dir_sheet.py`](../../tools/pack_attack_8dir_sheet.py)의 `render_slash_8dir_frame()`에 방향별 `(cx, cy, rx, ry, start_deg, end_deg)`를 입력하고, 12프레임 선단(`t1`)을 은검 끝단 진행도에 1:1 위상 동기화합니다 (`#0` 준비 프레임은 검광 `0%`).
   - 대각선 상단(`up_left`/`up_right`)처럼 실제 검 회전이 넓은 경우에도, 트레일은 **머리 조금 지난 지점(`-62°`)에서 깔끔히 종료**해 8방향 체감 공격 범위를 균등하게 유지합니다.
   - 출력 규격: `assets/effects/slash_8dir_sheet.png` + `.json` (**`256×256` 셀, `12열×8행`, `36.0 FPS`, `anchor: [128, 184]`, `layer_order` 포함**)
2. **게임 엔진 런타임 합성** ([`example/topdown_escape.py`](../../example/topdown_escape.py)):
   - `walk_8dir_sheet`(`128×128`), `attack_8dir_sheet`(`256×256`), `slash_8dir_sheet`(`256×256`) 모두 동일한 `scale`과 JSON의 `anchor`로 그리기 때문에 위치 계산이 100% 일치합니다.
   - `layer_order`에 따라 `up`/`up_left`/`up_right`는 캐릭터 뒤, 나머지는 캐릭터 앞에 자동 합성하며 `V` 키로 실시간 ON/OFF 검수가 가능합니다.

---

## 3. 실전 검수 체크리스트 (게임 반영 전 필수 3종)

작업을 마칠 때마다 아래 3장을 반드시 눈으로 확인하고 통과하면 완료입니다.

1. **8방향 애니메이션 GIF (`attack_all_8dir.gif`, `composite_all_8dir.gif`)**: 프레임 끊김·팔 꺾임·검광 역주행 여부 확인
2. **걷기 vs 공격 대조표 (`walk_vs_attack_scale_check.png`)**: 빨간 십자선 위에서 머리 크기 `1.00x` 일치 + 발 위치 `±1px` 이내 고정 확인
3. **체커보드 고해상도 스트립 (`nb3_inspect_*.png`, `composite_inspect_*.png`)**: 내부 흰 배경 찌꺼기·은검 반사광 구멍·검광 선단 위상 어긋남 `0개` 확인

---

## 4. 다음 에셋(몬스터·거대 보스·신규 스킬)에 바로 적용하는 요령

- **여검사 추가 모션 (점프 베기·회피 구르기·3연타 콤보)**: `chibi_swordswoman_rig.blend`를 복제해 타임라인에 6프레임 포즈만 잡고 `Step 4 → Step 5` 그대로 실행
- **일반 몬스터 / 등반 가능한 거대 보스**: 블렌더에서 단순 3D 블록/캡슐로 체형과 액션(팔 내려찍기·몸통 흔들기)을 잡은 뒤 5방향 카메라 렌더링 → Nano Banana 3(주인공/보스) 또는 ComfyUI(일반 몬스터 대량 양산)로 스키닝
