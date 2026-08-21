# 클리어루트 수동 DB 갱신 및 앱인토스 콘솔 업로드 가이드

이 문서는 **마누스와 무관하게** GitHub 저장소, Railway, Supabase, 앱인토스 콘솔만으로 클리어루트를 운영·갱신하는 방법을 정리한다. API 키나 비밀번호 값은 이 문서나 소스 코드에 기록하지 않는다.

## 1. 현재 운영 구조

클리어루트의 장소 접근성 정보는 이제 사용자 요청마다 한국관광공사 API를 대량 호출하지 않는다. `accessibility_places` 테이블에 적재된 데이터를 **Supabase에서 먼저 조회**한다. DB에 아직 없는 특정 목적지는 한국관광공사 무장애여행 API로 정확히 확인하고, 확인된 상세를 DB에 보강 저장한다. 공공 API는 초회 적재·수동 갱신·DB 미적재 목적지의 보조 확인에만 사용한다.

| 데이터 | 사용자 요청 시 조회 방식 | 갱신 방식 |
|---|---|---|
| 관광지·문화시설·음식점·숙박의 접근성 | Supabase DB 우선 | 필요할 때 수동 적재 |
| 특정 목적지의 DB 미적재 상세 | 한국관광공사 API 보조 확인 후 DB 보강 | 사용 시 자동 보강 |
| 장애인콜택시·기저귀교환대·제보 | Supabase DB | 기존 운영 방식 |
| 날씨·지도·교통허브 | 실시간 보조 API, 짧은 제한 시간과 캐시 적용 | 별도 적재 없음 |

> **중요:** DB에 있는 장소 접근성은 적재 시점 기준이다. 공공정보 변경 가능성이 큰 사안이나 실제 시설 이용 전에는 공식 연락처로 한 번 더 확인해야 한다.

## 2. 최초 적재 완료 상태

초기 적재는 2026-08-21에 완료했다. 관광지 1,624곳, 문화시설 852곳, 음식점 1,339곳, 숙박 496곳으로 총 **4,311곳**의 장소와 접근성 상세가 Supabase에 저장돼 있다. 전국 17개 광역권과 핵심 목적지·제보·입력 검증을 포함한 실서버 34개 점검 항목도 통과했다.

기본 적재 범위는 현재 앱의 결과 화면에서 쓰는 네 유형이다. 행사·여행코스·레포츠·쇼핑은 필요해졌을 때 같은 도구의 `--categories` 옵션으로 추가한다.

## 3. 수동 데이터 갱신 명령

작업 PC에서 프로젝트의 `backend` 폴더로 이동한다. Railway CLI는 Railway에 저장된 환경변수(`DATA_KEY`, `SUPABASE_PW` 등)를 현재 실행에만 주입하므로, 키 값을 소스나 명령에 직접 쓰지 않는다.

```powershell
$env:Path = "$env:APPDATA\npm;$env:Path"
Set-Location "C:\Users\최용우\Desktop\Toss\클리어루트\backend"
```

먼저 목록 규모만 확인하려면 다음 명령을 쓴다. 이 명령은 DB에 쓰지 않는다.

```powershell
railway run --service clearroute-api python scripts\sync_accessibility.py --dry-run
```

기본 범위 전체를 다시 적재하려면 다음 명령을 쓴다. 동일 `content_id`는 덮어써서 갱신하므로 여러 번 실행해도 중복 행이 생기지 않는다.

```powershell
railway run --service clearroute-api python scripts\sync_accessibility.py --workers 4 --commit-every 25
```

특정 지역·유형만 우선 갱신하려면 다음과 같이 범위를 좁힌다.

```powershell
railway run --service clearroute-api python scripts\sync_accessibility.py `
  --areas 서울,부산 `
  --categories 관광지,문화시설 `
  --workers 4
```

기본 범위 외의 행사·여행코스·레포츠·쇼핑까지 적재하려면 다음 명령을 쓴다.

```powershell
railway run --service clearroute-api python scripts\sync_accessibility.py `
  --categories 관광지,문화시설,행사,여행코스,레포츠,숙박,쇼핑,음식점 `
  --workers 4
```

적재가 끝나면 아래 명령으로 건수·적재 시각·유형별 분포를 확인한다.

```powershell
railway run --service clearroute-api python scripts\check_accessibility_cache.py
```

## 4. 갱신 후 필수 점검

데이터 적재는 백엔드 코드 배포가 아니다. 데이터만 새로 적재했다면 Railway 재배포는 필요하지 않다. 반면 `legacy/server.py`, `legacy/db.py`, `legacy/apis.py` 같은 소스를 바꿨다면 아래처럼 배포한다.

```powershell
railway up "C:\Users\최용우\Desktop\Toss\클리어루트\backend" `
  --path-as-root --service clearroute-api --detach `
  --message "변경 내용을 짧게 설명"
```

배포 또는 적재 후에는 아래를 확인한다.

| 점검 | 기준 |
|---|---|
| 지역 검색 | 서울·부산·제주 등에서 장소와 해당 지역 장애인콜택시가 함께 표시됨 |
| 특정 목적지 | `국립중앙박물관`, `경복궁` 검색 시 해당 장소가 1위이며 `verified`로 표시됨 |
| 미검증 장소 | 스타벅스 광화문점처럼 공공 상세이 없는 장소는 `not_verified` 안내가 표시됨 |
| 캐시 | `scripts/check_accessibility_cache.py`에서 장소 수·최신 적재 시각 확인 |
| 사진 제보 | 정상 사진은 `photosStored: 1`, 위조 파일은 HTTP 422 |

## 5. 앱인토스 콘솔: 지금 입력할 검색 키워드

앱 검색 키워드 칸에는 아래 한 줄을 그대로 붙여 넣는다.

```text
무장애 여행, 휠체어 여행, 유모차 여행, 임산부 여행, 어르신 여행, 장애인 콜택시, 여행지 접근성, 이동약자 여행
```

## 6. 스크린샷 권장 노출 순서

콘솔의 `업로드\2_스크린샷` 폴더에서 아래 순서대로 선택한다. 첫 두 장은 서비스가 무엇인지, 다음 세 장은 실제 사용 흐름, 마지막 두 장은 신뢰와 참여 방식을 보여준다.

| 콘솔 순서 | 파일 | 역할 |
|---:|---|---|
| 1 | `1_소개_세로.png` | 한 문장 가치 제안과 주요 기능 |
| 2 | `2_만화_세로.png` | 사용 전·후를 직관적으로 설명 |
| 3 | `3_홈.png` | 서비스 시작 화면과 브랜드 |
| 4 | `4_조건선택.png` | 영유아·임산부·휠체어·고령자 조건 선택 |
| 5 | `5_결과.png` | 입력한 목적지의 접근성·이동지원·날씨 결과 |
| 6 | `6_제보.png` | 무장애 정보 제보와 사진 검수 방식 |
| 7 | `7_데이터출처.png` | 공공데이터 출처와 정보 한계 고지 |

`8_미리보기_가로.png`는 가로 홍보 미리보기 전용이다. 콘솔이 세로 스크린샷만 받거나 가로 이미지 비율을 거절하면 스크린샷 목록에는 넣지 않고, 가로형 홍보 미리보기 입력란이 있을 때만 사용한다.

## 7. AI·개발자 인계 메모

다른 AI나 개발자가 작업할 때는 다음 순서로 시작한다.

1. 루트의 `AGENTS.md`, `README.md`, `docs`를 먼저 읽는다.
2. `backend/scripts/check_accessibility_cache.py`로 적재 현황을 확인한다.
3. 코드 변경 전에는 `backend/tests/test_db_first.py`와 `backend/tests/test_secondary_api.py`를 실행한다.
4. 공공 API 키·Supabase 비밀번호는 GitHub에 넣지 않고 Railway 환경변수에서만 관리한다.
5. 변경 후에는 GitHub에 커밋·푸시하고 Railway 배포와 실서버 호출 검증을 분리해 수행한다.

## 8. 보안 조치

과거 Git 이력에 노출됐을 수 있는 `DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`는 모두 재발급·교체 대상이다. 현재 소스는 환경변수만 읽는다. 재발급 후 Railway Variables의 값을 새 값으로 바꾸고, 헬스체크·장소 검색·사진 제보를 다시 점검한다.
