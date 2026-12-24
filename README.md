# 클리어루트 · 장벽 없는 여행 도우미

> 내가 갈 여행지, 얼마나 편한지 미리 알아봐요.

클리어루트는 휠체어를 타거나 유모차를 끌거나 어르신과 함께 이동하는 사람을 위한 앱인토스 미니앱입니다. 가려는 곳의 경사로·엘리베이터·장애인 화장실·주차구역, 지역 이동지원, 방문일 날씨를 함께 안내합니다. 정보가 확인되지 않은 항목은 임의로 채우지 않고 `정보 없음`으로 표시합니다.

이 저장소는 특정 AI 도구에 종속되지 않습니다. GitHub, Cloudflare, Supabase, 앱인토스 콘솔에서 수정·검증·배포를 이어갈 수 있습니다.

> **2026-09-30 장애 복구:** Railway 체험 만료로 중단된 API를 Cloudflare Workers + Containers로 이전했습니다. 현재 운영 주소와 인수 절차는 [Cloudflare 배포 안내](docs/CLOUDFLARE_DEPLOYMENT.md)를 우선합니다. 기존 출시 앱은 옛 주소를 포함하므로 새 `.ait` 등록·출시가 필요합니다. [업로드 파일·메모·검토 문구](docs/출시_안내_20260930.md)를 함께 확인하세요.

## 현재 상태

| 항목                 | 상태                                                                                                          |
| -------------------- | ------------------------------------------------------------------------------------------------------------- |
| 기존 앱인토스 버전   | `20260821-8` 제출·운영 기준선                                                                                 |
| 공식 체크리스트 보완 | 익명 식별키·직접 진입·TDS 모달·공유 링크·확대 제어 완료                                                       |
| 통합 업데이트 코드   | 토스 로그인·저장·지도 3회 제한·알림·숙소·설정·UI 보정 완료                                                    |
| 통합 업데이트 번들   | `releases/clearroute-cloudflare-20260930.ait` 생성 완료, 토스 콘솔 URL 변경·실기기 QR·등록/출시 필요          |
| 운영 API             | `https://clearroute-api.bsfire1237.workers.dev` — 검색·추천 실서버 검증 통과                                    |
| 데이터               | Supabase 우선 조회와 한국관광공사·기상청·카카오 등 외부 API 보완                                              |
| 배너 광고            | 모든 일반 화면을 상단 메뉴·독립 스크롤 본문·하단 96px 광고 영역으로 분리, 콘솔 운영 광고 그룹 ID 주입 후 출시 |
| 결제                 | 미적용                                                                                                        |

> **출시 주의:** 새 번들은 서버 주소만 자동 전환할 수 없습니다. 새 파일을 등록하고 콘솔의 콜백·약관 URL 변경, 실기기 QR 확인 후 출시하세요. 저장하기와 세 번째 지도 보기는 토스 계정 연결을 사용합니다. 알림은 현재 비활성 상태를 유지합니다.

## 통합 업데이트 기능

| 기능      | 동작                                                                             |
| --------- | -------------------------------------------------------------------------------- |
| 저장하기  | TDS 사전 안내 후 토스 계정 연결, 계정별 최대 20개 서버 저장                      |
| 지도 보기 | 연결 전 2회 허용, 3회째부터 토스 계정 연결 안내                                  |
| 공유하기  | 로그인 없이 유지                                                                 |
| 여행 알림 | 사용자가 동의한 저장 여행만 날씨·접근성 변경 점검                                |
| 주변 숙소 | 접근성 확인 숙소를 우선하고 부족하면 카카오 일반 숙소를 `접근성 미확인`으로 분리 |
| 설정      | 기본 지도 앱, 기본 알림, 저장별 알림, 이 기기 연결 해제                          |
| 개인정보  | 토스 필수 이름 항목은 즉시 폐기하고 앱별 `userKey`와 저장 여행만 보관            |

## 현장 검증과 내 조건 맞춤

| 기능 | 동작 |
| --- | --- |
| 내 조건 맞춤 | 휠체어·유모차 폭, 넘을 수 있는 턱 등을 적으면 장소마다 맞음·주의·안 맞음·모름을 근거와 함께 표시. 값은 기기에만 저장 |
| 직접 잰 정보 | 측정 표준 32항목으로 접수, 검수한 기록만 공개, 확인한 사람과 날짜 표시 |
| 주의 문장 | 공공데이터의 '출입 어려움' 같은 문장을 좋은 정보로 세지 않고 따로 표시 |
| 웹 버전 | `npm run dev:web`, `npm run build:web`(결과 `dist-web/`). 토스 없이 동작하고 공유 링크로 같은 결과를 연다 |
| 장소·지역 페이지 | `/place/{id}`, `/region/{시도}/{시군구}`를 서버가 HTML로 만들어 검색에 잡히게 한다. `backend/app/place_pages.py`, 사이트맵은 `/sitemap.xml` |
| 영어 페이지 | `/en/place/{id}`, `/en/region/{busan 등}`. 잰 값은 cm와 inch로, 공공데이터는 한국어 원문과 영어 상태를 함께 표시 |
| 영어 찾기 | `/en/find`. 도시와 종류를 고르고 cm나 inch로 적은 치수를 화면에서 비교한다. 치수는 서버로 보내지 않는다 |
| 제보와 리워드 | `/report`에서 재야 할 곳을 고른다. 두 사람의 값이 맞으면 확인 완료, 어긋나면 모름. 리워드는 `REPORT_REWARD_WON`과 `REPORT_REWARD_BUDGET_WON`을 정해야 켜지며 송금은 하지 않는다 |
| 시설용 화면 | `/place/{id}/manage`에서 빠진 항목 확인, 측정값 보내기, 홈페이지에 붙일 코드(`/embed/place/{id}`) 복사 |
| 지역 검증 보고서 | `python backend/scripts/region_report.py 부산광역시 영도구 --out report.html`. 공개하지 않고 의뢰한 기관에만 준다 |
| 이용 단계 합계 | 방문·결과·저장·제보 등을 날짜별 합계로만 센다. 사람을 구분하는 값은 저장하지 않는다. `python backend/scripts/usage_report.py` |
| 이름 | 웹과 영어 페이지는 스텝프리 트립(StepFree Trip), 토스 앱은 콘솔 등록 이름인 클리어루트. 코드에서는 `platform.ts`의 `APP_NAME` |
| 변경분 갱신 | `sync_accessibility.py --changed-since auto`. `.github/workflows/sync-accessibility.yml`이 매일 실행하며 `SYNC_ENABLED` 변수로 켠다 |

설계와 운영 순서는 [한국형 휠더월드 1차 구현](docs/superpowers/specs/2026-12-23-korean-wheel-the-world-design.md)에 있습니다.

## 기술 구성

프런트엔드는 React 18, TypeScript, Vite, 앱인토스 WebView SDK 3.0.3으로 구성합니다. 빌드는 Node.js 24 이상과 `npm ci`를 사용합니다. FastAPI는 Cloudflare Container에서 실행하고 기존 Supabase PostgreSQL을 유지합니다. 알림 작업 코드는 보존하지만 현재 `messagingEnabled=false`이며 이번 이전에서 예약 발송을 새로 활성화하지 않았습니다.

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
| `cloudflare/`                       | Worker 프록시·Container 배포 설정·환경변수 경계 테스트   |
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
node --test scripts/api-network.test.mjs scripts/fit.test.mjs
for f in backend/tests/test_*.py; do python3 "$f"; done
node --test cloudflare/test/gateway.test.mjs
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

현재 API는 `cloudflare/wrangler.jsonc`와 `backend/Dockerfile`로 배포합니다. [Cloudflare 배포 안내](docs/CLOUDFLARE_DEPLOYMENT.md)에 환경변수, 콜백 URL, 검증·롤백 절차를 정리했습니다. [이전 Railway 문서](docs/BACKEND_DEPLOYMENT.md)는 과거 구성 참고용이며 현재 운영 배포 절차가 아닙니다.

최종 앱 번들은 앱인토스에서 승인된 알림 동의문 코드와 콘솔에서 발급한 리스트형 배너 광고 그룹 ID를 넣어 생성합니다.

```bash
VITE_API_BASE_URL=https://clearroute-api.bsfire1237.workers.dev \
VITE_TOSS_NOTIFICATION_TEMPLATE_CODE=approved_template_code \
VITE_TOSS_BANNER_AD_MODE=live \
VITE_TOSS_BANNER_AD_GROUP_ID=console_issued_banner_ad_group_id \
VITE_ALLOW_DEMO=false \
npm run build
```

QR 테스트 번들은 운영 광고 ID 대신 공식 테스트 ID만 사용합니다.

```bash
VITE_API_BASE_URL=https://clearroute-api.bsfire1237.workers.dev \
VITE_TOSS_BANNER_AD_MODE=test \
VITE_TOSS_BANNER_AD_GROUP_ID=ait-ad-test-banner-id \
VITE_ALLOW_DEMO=false \
npm run build
```

광고는 홈·알아보기·앱 정보·내 정보의 화면 최하단에 고정 배너 1개로 표시됩니다. 4개 화면 메뉴는 상단에 고정하고 본문만 메뉴와 광고 사이에서 스크롤되므로 광고가 내용을 덮지 않습니다. 페이지를 전환해도 같은 슬롯을 유지하고, 제보 모달이나 입력 키보드가 열리면 숨깁니다. 광고 로드 실패나 No Fill이면 광고 영역도 접힙니다.

## 보안 원칙

모든 인증값은 Cloudflare Worker Secrets에서 서버 환경으로만 전달하고 코드·문서·채팅에 기록하지 않습니다. 토스 mTLS 개인키와 파트너 AccessToken은 서버에만 둡니다. 이번 장애 복구는 기존 운영 값을 이전했으며 인증서·키를 새로 발급하거나 삭제하지 않았습니다. 계정 세션이 만료되거나 이 기기에서 연결을 해제하면 계정 저장 캐시를 즉시 비웁니다.

## 운영 원칙

앱은 완벽한 접근성을 보장한다고 말하지 않습니다. 접근성 확인 숙소와 일반 숙소를 명확히 구분하고, 일반 숙소에는 `접근성 미확인`을 표시합니다. 사용자 제보는 검수를 거치기 전까지 공개하지 않습니다. 알림 거부는 검색·저장·지도·공유 사용을 막지 않습니다.

## 문서

| 문서                                                                            | 내용                                                 |
| ------------------------------------------------------------------------------- | ---------------------------------------------------- |
| [현재 Cloudflare 배포](docs/CLOUDFLARE_DEPLOYMENT.md)                            | 운영 서버·비밀변수·배포·검증·롤백·후속 콘솔 작업    |
| [2026-09-30 출시 안내](docs/출시_안내_20260930.md)                              | 새 AIT 파일·버전 메모·검토 요청 문구                 |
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
