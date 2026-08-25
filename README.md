# 클리어루트 · 장벽 없는 여행 도우미

> 내가 갈 여행지, 얼마나 편한지 미리 알아봐요.

클리어루트는 휠체어를 타거나 유모차를 끌거나 어르신과 함께 이동하는 사람을 위한 앱인토스 미니앱입니다. 가려는 곳의 경사로·엘리베이터·장애인 화장실·주차구역, 지역 이동지원, 방문일 날씨를 함께 안내합니다. 정보가 확인되지 않은 항목은 임의로 채우지 않고 `정보 없음`으로 표시합니다.

이 저장소는 특정 AI 도구에 종속되지 않습니다. GitHub, Railway, Supabase, 앱인토스 콘솔만 있으면 다른 개발자나 AI가 수정·검증·배포를 이어갈 수 있습니다.

## 현재 상태

| 항목                 | 상태                                                                                                          |
| -------------------- | ------------------------------------------------------------------------------------------------------------- |
| 기존 앱인토스 버전   | `20260821-8` 제출·운영 기준선                                                                                 |
| 공식 체크리스트 보완 | 익명 식별키·직접 진입·TDS 모달·공유 링크·확대 제어 완료                                                       |
| 통합 업데이트 코드   | 토스 로그인·저장·지도 3회 제한·알림·숙소·설정·UI 보정 완료                                                    |
| 통합 업데이트 번들   | 운영 API 기준 생성 검증 완료, 콘솔 로그인·알림 설정 후 최종 재빌드 필요                                       |
| 운영 API             | `https://clearroute-api-production.up.railway.app`                                                            |
| 데이터               | Supabase 우선 조회와 한국관광공사·기상청·카카오 등 외부 API 보완                                              |
| 배너 광고            | 모든 일반 화면을 상단 메뉴·독립 스크롤 본문·하단 96px 광고 영역으로 분리, 콘솔 운영 광고 그룹 ID 주입 후 출시 |
| 결제                 | 미적용                                                                                                        |

> **업로드 주의:** 토스 로그인과 스마트 발송의 콘솔·Railway 설정이 끝나기 전에는 통합 `clearroute.ait`를 출시하지 않습니다. 새 버전에서는 저장하기와 세 번째 지도 보기가 토스 계정 연결을 사용합니다.

## 통합 업데이트 기능

| 기능      | 동작                                                                             |
| --------- | -------------------------------------------------------------------------------- |
| 저장하기  | TDS 사전 안내 후 토스 계정 연결, 계정별 최대 20개 서버 저장                      |
| 지도 보기 | 연결 전 2회 허용, 3회째부터 토스 계정 연결 안내                                  |
| 공유하기  | 로그인 없이 유지                                                                 |
| 여행 알림 | 사용자가 동의한 저장 여행만 날씨·접근성 변경 점검                                |
| 주변 숙소 | 접근성 확인 숙소를 우선하고 부족하면 카카오 일반 숙소를 `접근성 미확인`으로 분리 |
| 설정      | 기본 지도 앱, 기본 알림, 저장별 알림, 이 기기 연결 해제                          |
| 개인정보  | 이름·전화번호·이메일 없이 앱별 `userKey`와 저장 여행만 보관                      |

## 기술 구성

프런트엔드는 React 18, TypeScript, Vite, 앱인토스 WebView SDK 3.x로 구성합니다. 백엔드는 FastAPI와 PostgreSQL이며 같은 Docker 이미지로 Railway API 서비스와 종료형 예약 작업을 실행합니다. 예약 작업은 하루 두 번 저장 여행의 날씨·접근성 서명을 비교하고 승인된 스마트 발송 템플릿을 호출합니다.

## 폴더 구조

| 경로                                 | 역할                                                      |
| ------------------------------------ | --------------------------------------------------------- |
| `src/App.tsx`                        | 탭·검색·결과·계정 연결·저장·지도·공유·제보 흐름           |
| `src/components/DataInfo.tsx`        | 내 정보·저장 목록·지도·알림·연결 설정                     |
| `src/lib/platform.ts`                | 앱인토스 SDK 격리: 로그인·알림 동의·공유·외부 지도        |
| `src/lib/auth.ts`                    | 내부 세션과 비연결 지도 사용 횟수                         |
| `src/lib/storage.ts`                 | 기기 설정·이전 버전 저장·계정 캐시 구분                   |
| `backend/app/main.py`                | 공개 API, 토스 로그인 교환, 저장·알림 API, 연결 해제 콜백 |
| `backend/app/notification_worker.py` | Railway 예약용 날씨·정보 변경 점검                        |
| `backend/app/toss_partner.py`        | mTLS 토스 로그인·스마트 발송 클라이언트                   |
| `backend/app/user_store.py`          | 사용자 세션·저장 여행 PostgreSQL 저장 계층                |
| `backend/legacy/`                    | 추천 엔진, 공공 API, Supabase·카카오 조회                 |
| `backend/scripts/`                   | 운영 점검과 백엔드 단위 테스트                            |
| `scripts/`                           | 화면 간격·저장·통합 로그인·진입 경로·콘솔 오류 검증       |

## 빠른 시작

```bash
npm install
npm run dev
```

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

로컬 백엔드를 쓰려면 프런트에 `VITE_API_BASE_URL=http://localhost:8000`을 지정합니다. API 주소가 없으면 개발 모드에서만 데모 데이터가 사용됩니다.

## 검증

프런트 개발 서버를 `4173` 포트에 띄운 뒤 다음 검사를 실행합니다.

```bash
npm run lint
npm run typecheck
python3 -m compileall -q backend/app backend/legacy backend/scripts
python3 backend/scripts/test_auth_saved_api.py
python3 backend/scripts/test_notification_worker.py
python3 backend/scripts/test_nearby_stays.py
AUDIT_URL=http://127.0.0.1:4173 node scripts/audit-spacing.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-saved-flow.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-integrated-flow.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-entry-routes.mjs
AUDIT_URL=http://127.0.0.1:4173 node scripts/check-console-clean.mjs
python3 backend/scripts/smoke_release_api.py
```

간격 검사는 360·390·430px의 홈·알아보기·조건 펼침·앱 정보·내 정보 화면을 확인합니다. 통합 흐름 검사는 공유 비로그인, 지도 3회 제한, 저장 로그인, 설정 영속성, 연결 해제 캐시 삭제를 확인합니다.

## 배포

Railway API 서비스는 `backend/Dockerfile`의 기본 명령을 사용합니다. 알림 예약 서비스는 같은 이미지에서 `python -m app.notification_worker`를 한국시간 09:00·21:00에 실행합니다. 자세한 환경변수와 콜백 URL은 [백엔드·알림 배포 문서](docs/BACKEND_DEPLOYMENT.md)를 따릅니다.

최종 앱 번들은 앱인토스에서 승인된 알림 동의문 코드와 콘솔에서 발급한 리스트형 배너 광고 그룹 ID를 넣어 생성합니다.

```bash
VITE_API_BASE_URL=https://clearroute-api-production.up.railway.app \
VITE_TOSS_NOTIFICATION_TEMPLATE_CODE=approved_template_code \
VITE_TOSS_BANNER_AD_MODE=live \
VITE_TOSS_BANNER_AD_GROUP_ID=console_issued_banner_ad_group_id \
VITE_ALLOW_DEMO=false \
npm run build
```

QR 테스트 번들은 운영 광고 ID 대신 공식 테스트 ID만 사용합니다.

```bash
VITE_API_BASE_URL=https://clearroute-api-production.up.railway.app \
VITE_TOSS_BANNER_AD_MODE=test \
VITE_TOSS_BANNER_AD_GROUP_ID=ait-ad-test-banner-id \
VITE_ALLOW_DEMO=false \
npm run build
```

광고는 홈·알아보기·앱 정보·내 정보의 화면 최하단에 고정 배너 1개로 표시됩니다. 4개 화면 메뉴는 상단에 고정하고 본문만 메뉴와 광고 사이에서 스크롤되므로 광고가 내용을 덮지 않습니다. 페이지를 전환해도 같은 슬롯을 유지하고, 제보 모달이나 입력 키보드가 열리면 숨깁니다. 광고 로드 실패나 No Fill이면 광고 영역도 접힙니다.

## 보안 원칙

모든 인증값은 Railway 환경변수로만 관리하고 코드·문서·채팅에 기록하지 않습니다. 토스 mTLS 개인키와 파트너 AccessToken은 서버에만 둡니다. 과거 노출 이력이 있는 `DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`는 재발급 후 교체해야 합니다. 계정 세션이 만료되거나 이 기기에서 연결을 해제하면 계정 저장 캐시를 즉시 비웁니다.

## 운영 원칙

앱은 완벽한 접근성을 보장한다고 말하지 않습니다. 접근성 확인 숙소와 일반 숙소를 명확히 구분하고, 일반 숙소에는 `접근성 미확인`을 표시합니다. 사용자 제보는 검수를 거치기 전까지 공개하지 않습니다. 알림 거부는 검색·저장·지도·공유 사용을 막지 않습니다.

## 문서

| 문서                                                                            | 내용                                                 |
| ------------------------------------------------------------------------------- | ---------------------------------------------------- |
| [다음 통합 업데이트 체크리스트](docs/다음_업데이트_보안_사업자_체크리스트.md)   | 기존 보완 포함, 보안·로그인·알림·최종 번들 출시 순서 |
| [백엔드·알림 Railway 배포](docs/BACKEND_DEPLOYMENT.md)                          | API·mTLS·연결 해제 콜백·스마트 발송·예약 작업 설정   |
| [통합 업데이트 구현 설계](docs/통합업데이트_구현설계_20260823.md)               | 데이터 모델·API·Railway 작업 구조                    |
| [통합 업데이트 검증 기록](docs/통합업데이트_검증기록_20260823.md)               | 화면·기능·보안·운영 API 전수검사 결과                |
| [공식 사양 조사](docs/통합업데이트_공식사양_조사_20260823.md)                   | 토스·카카오·Railway 공식 근거                        |
| [운영 가이드](docs/운영_가이드_수정_업데이트_배포.md)                           | 수정·검증·배포·데이터 갱신·문제 해결                 |
| [AI 인계 문서](docs/AI_HANDOFF.md)                                              | 프로젝트 맥락과 다음 작업 인계                       |
| [공식 비게임 체크리스트 대조](docs/공식_비게임_체크리스트_대조_20260821.md)     | 출시 가이드 항목별 판정                              |
| [앱인토스 대표 앱 벤치마킹](docs/앱인토스_상위권_비게임앱_벤치마킹_20260823.md) | 로그인·재방문·수익화 성공 패턴                       |
| [대표 앱 비교 데이터](docs/앱인토스_대표앱_비교데이터.csv)                      | 공개 성과·핵심 루프·로그인·수익화 원자료             |
