# py_game — 2.5D 탑뷰 등반 · 거대 보스 액션 플랫포머

`Python 3.14` + `pygame-ce` 기반의 **2.5D 탑뷰(쿼터뷰) 단차 등반 및 거대 보스 액션 게임** 학습·개발 프로젝트입니다.  
게임 본체 개발과 함께 **ComfyUI + Blender 5.3 + Nano Banana 3 + Python 자동화 도구**를 결합한 1인 개발용 고퀄리티 2D 스프라이트·타일 제작 파이프라인을 구축·기록하고 있습니다.

---

## 미리보기 (8방향 여검사 공격 + 분리 검광 이펙트)

| 8방향 캐릭터 + 12컷(36 FPS) 분리 검광 합성 | 걷기(WALK) vs 공격(ATK) 1.00x 크기 · 발 0.0px 정렬 |
| :---: | :---: |
| ![8방향 공격 합성 GIF](./doc/devlog/8dir_swordswoman_trials/07_final_verification/final_composite_all_8dir.gif) | ![걷기 vs 공격 대조표](./doc/devlog/8dir_swordswoman_trials/07_final_verification/walk_vs_attack_scale_check.png) |

---

## 주요 문서 & 바로가기

- **최적 에셋 제작 파이프라인 (Golden Path)**: [doc/workflows/OPTIMAL_PIPELINE.md](./doc/workflows/OPTIMAL_PIPELINE.md)
- **ComfyUI 워크플로우 & 패킹 스크립트 인덱스**: [doc/workflows/README.md](./doc/workflows/README.md)
- **8방향 공격 모션 시행착오 기록 (Devlog + GIF)**: [doc/devlog/8dir_swordswoman_trials/README.md](./doc/devlog/8dir_swordswoman_trials/README.md)
- **게임 기획 및 설계서**: [doc/game_design_doc.md](./doc/game_design_doc.md)
- **에셋 제작 체크리스트**: [doc/comfyui_asset_handoff.md](./doc/comfyui_asset_handoff.md)

---

## 현재 진행 현황

- [x] **바닥 · 단차 발판 심리스 타일 15종** (`ComfyUI Z-Image Turbo + SeamlessTiling`, `128×128`)
- [x] **8방향 여검사 걷기 시트** (`ComfyUI Wan 2.2 4-Step` + Head-Lock 안정화, `9×8`, `128×128`)
- [x] **8방향 여검사 순수 검 공격 시트** (`Blender 5.3 3D 마네킹 → Nano Banana 3` + 머리 `1.00x`/발 `0.0px` 락, `6×8`, `256×256`)
- [x] **독립 분리형 8방향 검광 이펙트 시트** (검끝 실측 동기화, 4× 슈퍼샘플링 `12×8`, `36 FPS`, `layer_order` 깊이 합성)
- [x] **2.5D 프로토타입 적용 및 검증** (`example/topdown_escape.py`)
- [ ] 일반 몬스터 & 등반 가능한 거대 보스 에셋 제작 (`Blender 5.3 → NB3 / ComfyUI`)
- [ ] 본 게임 패키지(`game/`) 구현

---

## 프로토타입 실행 방법

```powershell
# 가상환경(.venv) 활성화 후 프로토타입 실행
.\.venv\Scripts\python.exe example\topdown_escape.py
```

### 조작키 (`example/topdown_escape.py`)
| 입력 | 동작 |
|---|---|
| `WASD` / `방향키` | 8방향 이동 |
| `Shift` | 달리기 |
| `Space` | 점프 (코요테 타임 · 선입력 버퍼 지원) |
| `Z` / `마우스 좌클릭` | 8방향 검 공격 (클릭 시 커서 방향 자동 조준) |
| `V` | 분리 검광 이펙트 실시간 ON/OFF 토글 |

---

## AI + 3D 하이브리드 에셋 제작 파이프라인 요약

1. **심리스 타일**: `ComfyUI (Z-Image Turbo + SeamlessTiling)`로 4변 완벽 심리스 생성
2. **캐릭터 원화 & 5방향 기준 포즈**: **ComfyUI 애니메 모델로 컨셉 아트 확정 → Nano Banana 3에 참조로 넘겨 5방향 전개**
3. **8방향 걷기 루프**: `ComfyUI (Wan 2.2 4-Step)` 5방향 생성 → `Head-Lock` 안정화 & 3방향 자동 미러링
4. **8방향 공격 · 액션**: `Blender 5.3` 3D 셀 마네킹 `3×2` 그리드(0.8초/방향) → `Nano Banana 3` 6컷 동시 리드레싱 → Python 자동 누끼·정렬·조립
5. **분리 이펙트**: 완성 시트에서 검끝 궤적을 실측해 `12컷(36 FPS)` 독립 검광 시트 생성 및 런타임 합성

---

## 저장소 구조

```text
py_game/
├── assets/
│   ├── blender/         # 편집 가능한 Blender 5.3 3D 치비 마네킹 리그 (.blend)
│   ├── effects/         # 독립 분리형 검광 이펙트 시트 (slash_8dir_sheet.*)
│   ├── player/          # 8방향 걷기·공격 스프라이트 시트 + 메타 JSON
│   └── tiles/           # 심리스 바닥·1F~5F 단차 발판 타일 15종
├── doc/
│   ├── devlog/          # 제작 과정 시행착오 이미지·GIF 아카이브
│   ├── workflows/       # ComfyUI .json 워크플로우 및 OPTIMAL_PIPELINE.md
│   └── game_design_doc.md
├── example/             # 2.5D 프로토타입 및 학습용 데모 (topdown_escape.py 등)
└── tools/               # Blender 리깅, IK 마네킹, NB3/Wan2.2 시트 패킹 스크립트
```
