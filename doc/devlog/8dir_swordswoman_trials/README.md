# 8방향 여검사 공격 모션 제작 시행착오 기록 (Devlog Archive)

최적 파이프라인([`doc/workflows/OPTIMAL_PIPELINE.md`](../../workflows/OPTIMAL_PIPELINE.md))에 도달하기까지의 단계별 중간 산출물과 시행착오 교훈을 시간순으로 정리한 아카이브입니다.

### 최종 완성 결과 미리보기
| 8방향 캐릭터 + 12컷 분리 검광 합성 | 걷기 vs 공격 크기(1.00x)·발(0.0px) 대조표 |
| :---: | :---: |
| ![최종 8방향 합성 GIF](./07_final_verification/final_composite_all_8dir.gif) | ![걷기 vs 공격 대조표](./07_final_verification/walk_vs_attack_scale_check.png) |

---

## 폴더 구성 및 단계별 교훈

### `01_reference_and_starts/` — 5방향 기준 포즈
- 여검사 5개 원본 방향(`down`, `down_left`, `left`, `up_left`, `up`)의 기준 정지 포즈와 대각선 턴어라운드 시트.

### `02_wan22_empty_hand/` — 1차 시도: 빈손 대기 자세 → Wan 2.2 I2V
- **문제**: 칼집에 검이 꽂힌 빈손에서 시작하자, 25프레임 중 절반을 허공에서 검을 억지로 꺼내는 데 써버림.
- **관찰된 결함**: 검날 두 갈래 쪼개짐(`down_left`), 쪼그려 앉은 3연속 정지 프레임(`down`), 바닥 찌르기 + 눈 감음(`left`), 스윙 없는 방패 들기(`up_left`), 내부 흰 배경 덩어리 잔존.

### `03_wan22_flf_keyframes/` — 2차 시도: 시작·끝 키프레임 + Wan 2.2 First-Last-Frame
- **개선**: Nano Banana 3로 시작/끝 2패널 키프레임을 먼저 확정하고 `WanFirstLastFrameToVideo`로 보간해 검날 쪼개짐은 해결.
- **한계**: 영상 디퓨전 모델 특성상 몸통·어깨·다리가 굳은 채 팔과 검만 기계적으로 돌아가 게임용 타격감이 부족함.

### `04_python_ik_mannequin/` — 3차 시도: Python 2-Bone IK 마네킹 (`3×2` 그리드)
- **돌파구**: `nb3-pixel-character-craft`의 `CC0 IK → NB3` 원리를 2.5등신 여검사 8방향 검 공격에 확장.
- **핵심**: `1×6` 대신 `3×2`(`3:2`) 그리드로 배치해 고해상도 6컷을 한 번에 생성하고, AI 호출 전에 마네킹 GIF로 모션 리듬을 선검수.

### `05_nb3_redress_trials/` — 4차 시도: Nano Banana 3 리드레싱 시행착오
- **`up_trial1_arm_behind_back_3x2.jpg` / `up_left_trial1_arm_behind_back_3x2.jpg`**: IK 팔꿈치 Pole이 등 뒤(`-Z`)를 향해 뒷모습에서 오른팔이 등 뒤로 꺾이는 기형 자세 발생 → **두 손 가슴 앞 파지 → 오른손 한 손 오픈 마무리**로 해부학 수정.
- **`up_trial2_wide_left_arm_3x2.jpg`**: `#3~#4`에서 놓은 왼팔이 옆으로 과하게 뻗음 + `#0` 시작점이 덜 왼쪽 → **`up_final_3x2.jpg`**에서 좌측 수평 시작 + 왼팔 차분한 휴식으로 완성.
- **`up_left_trial2_narrow_arc_3x2.jpg`**: 휘두르는 범위가 90°로 좁음 → **`up_left_trial3_stiff_stand_3x2.jpg`**에서 200°로 확장했으나 2D 마네킹의 입체감 부족으로 NB3가 직립(밋밋한) 자세로 해석.

### `06_blender_3d_mannequin/` — 5차 최종 돌파구: Blender 5.3 3D 툰 마네킹 → NB3
- **해결**: Blender 5.3 EEVEE 2톤 셀 셰이딩 + Inverted-Hull 외곽선으로 **저자세 히로익 런지(앞무릎 굽힘·뒷다리 뻗기·상체 숙임)** 3D 마네킹을 0.8초 만에 렌더링 (`blender_grid3x2_up_left.png`).
- **결과**: `up_left_final_blender_nb3_3x2.jpg`에서 단 한 번에 역동적인 저자세 런지 + 200° 광폭 베기 + 포니테일 바깥 선명한 검 노출 완성!

### `07_final_verification/` — 최종 검증 결과물
- `walk_vs_attack_scale_check.png`: 전체 키 기준 스케일링(웅크릴 때 머리 1.3배 팽창) 버그를 **순수 머리 크기 1.00x 통일 + 양발 0.0px 앵커 락**으로 해결한 최종 대조표.
- `final_char_inspect_*.png` / `final_composite_inspect_*.png`: 금속 반사광 보호 누끼 및 검끝 실측 기반 12컷(36 FPS) 검광 위상 동기화·대각선 상단 범위 조정(`-62°` 종료) 최종 검수본.
- `final_attack_all_8dir.gif` / `final_composite_all_8dir.gif`: 최종 8방향 순수 검 & 검광 합성 애니메이션 GIF.
