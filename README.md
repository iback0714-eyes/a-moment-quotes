# A Moment — 전체 시스템 업데이트 패키지

이번 패키지는 **A Moment**의 문구 자동 수집·정제 파이프라인과 Android 클라이언트(오버레이 페이드 연출, 노출 안전 스케줄러, 원격 `quotes.json` 및 홈 위젯 동기화)를 한 번에 덮어쓸 수 있도록 구성한 업데이트 번들입니다.

## 포함된 구성 요소

1. **문구 자동 수집 및 가독성 정제 파이프라인 (`scripts/`, `data/`, `dist/`, `.github/workflows/`)**
   - `scripts/collect_and_build_quotes.py`:
     - 사용자 한 호흡 가독성 기준 적용: **허용 범위 10~36자**, **최적 권장 구간 16~32자**
     - 텍스트 정규화, 금칙어 필터, 톤 점수(`tone_score >= 0.65`), 2-gram 자카드 유사도 중복 제거 및 `dist/quotes.json` 자동 빌드
   - `data/seed_candidates.json` & `data/reader_submissions.json`: 시드 데이터 및 독자 추천 검수 큐
   - `.github/workflows/update_quotes.yml`: 매주 정기 실행 및 데이터 변경 시 `dist/quotes.json` 자동 갱신 워크플로우

2. **Android 앱 핵심 시스템 모듈 (`android/app/src/main/java/com/amoment/app/`)**
   - `model/MomentModels.kt` & `data/MomentConfigStore.kt`:
     - 배경 농도 기본값 **55%** (`overlayOpacityPercent`)와 페이드 인/아웃 시간(`fadeInMs`, `fadeOutMs`) 독립 제어
     - 홈·상세·오버레이·위젯 전역 글씨 크기(`globalFontScaleSp`) 일관 반영
   - `overlay/MomentOverlayController.kt`:
     - `LinearInterpolator` 기반 균일 페이드 인·유지·페이드 아웃 연출
   - `scheduler/ExposureScheduler.kt`:
     - 허용 시간 창 내 일일 최대 횟수·최소 간격 분산 스케줄링
     - 화면 꺼짐/잠금 화면 차단, 1시간 일시 중지(`pauseForMinutes`), 당일 종료(`disableForToday`) 안전 제어
   - `data/QuoteSyncRepository.kt` & `widget/MomentWidgetSynchronizer.kt`:
     - 원격 `quotes.json` 동기화 및 로컬 캐시 폴백, 10~36자 2차 방어 검증
     - 오버레이 노출 시 홈 화면 위젯과 문구·글씨 크기 원자적 동기화

## 프로젝트 덮어쓰기 적용 방법

1. 압축 해제 후 루트의 `scripts/`, `data/`, `dist/`, `.github/` 폴더를 저장소 루트에 덮어씁니다.
2. `android/app/src/main/java/com/amoment/app/` 하위 패키지 파일들을 기존 Android 프로젝트의 동일 패키지 경로에 덮어씁니다.
3. `QuoteSyncRepository` 초기화 시 원격 호스팅된 `dist/quotes.json`의 Raw URL을 연결하고, 위젯 `AppWidgetProvider`의 `onReceive` 및 `onUpdate`에서 `MomentWidgetSynchronizer`를 호출합니다.
