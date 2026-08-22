# 클리어루트 · 장벽 없는 여행 도우미

> 내가 갈 여행지, 얼마나 편한지 미리 알아봐요.

클리어루트는 휠체어를 타거나 유모차를 끌거나 어르신과 함께 이동하는 사람을 위한 앱인토스 미니앱입니다. 가려는 곳의 경사로와 엘리베이터, 장애인 화장실과 주차구역을 방문 전에 확인하고, 그 지역에서 이용할 수 있는 장애인콜택시와 방문일 날씨를 함께 안내합니다. 정보는 공공데이터를 근거로 하며, 확인되지 않은 항목은 임의로 채우지 않고 정보 없음으로 표시합니다.

이 저장소는 특정 AI 도구나 특정 개발 환경에 종속되지 않습니다. GitHub와 Railway, 앱인토스 콘솔만 있으면 누구나 수정과 배포를 이어서 진행할 수 있습니다.

## 현재 상태

| 항목 | 상태 |
| --- | --- |
| 앱인토스 심사 | 첫 출시 검토 요청 제출 완료 |
| 보완 번들 | 공식 체크리스트 보완 항목을 모두 반영해 대기 중 |
| 운영 API | `https://clearroute-api-production.up.railway.app` |
| 데이터 | Supabase에 전국 무장애 장소 4,311곳 적재 |
| 로그인 | 없음. 저장과 설정은 기기 안에만 보관 |
| 광고와 결제 | 미적용 |

## 기술 구성

프런트엔드는 React 18과 TypeScript, Vite로 만들고 앱인토스 WebView SDK를 플랫폼 어댑터로만 사용합니다. 백엔드는 Python FastAPI이며 Docker 이미지로 Railway에 배포합니다. 데이터는 Supabase(PostgreSQL)를 우선 조회하고, 필요한 경우 한국관광공사와 행정안전부, 보건복지부, 기상청, 카카오맵 API를 호출합니다.

## 폴더 구조

| 경로 | 역할 |
| --- | --- |
| `src/App.tsx` | 화면 흐름 전체. 탭, 검색, 결과, 저장, 제보 연결 |
| `src/App.css` | 전체 스타일. 간격과 글자 크기 조정 지점 |
| `src/components/` | 제보 시트, 내 정보, 앱 정보 화면 |
| `src/lib/` | API 호출, 기기 저장소, 정렬 유틸 |
| `backend/app/` | FastAPI 진입점과 공개 API 라우트 |
| `backend/legacy/` | 추천 엔진, 공공 API 래퍼, Supabase 조회 |
| `backend/scripts/` | 운영 점검과 데이터 갱신 도구 |
| `scripts/` | 화면 간격, 저장 흐름, 진입 경로, 콘솔 오류, 릴리스 환경 검증 |
| `docs/` | 운영 가이드, 정책, 검토 기록 |

## 빠른 시작

```bash
npm install
npm run dev
```

백엔드를 함께 띄우려면 다음과 같이 실행하고, 프런트엔드에 `VITE_API_BASE_URL=http://localhost:8000`을 지정합니다.

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## 검증

화면이나 기능을 수정한 뒤에는 아래 검사를 통과시켜야 합니다. 간격 검사는 360·390·430픽셀 세 가지 폭에서 텍스트 겹침과 좁은 간격을 자동으로 찾아냅니다.

```bash
npm run typecheck
npm run lint
node scripts/audit-spacing.mjs
node scripts/check-saved-flow.mjs
node scripts/check-entry-routes.mjs
node scripts/check-console-clean.mjs
cd backend && for f in tests/*.py; do python "$f"; done
python scripts/smoke_release_api.py
```

## 배포

앱 번들은 운영 API 주소를 지정해 빌드합니다. 결과물 `clearroute.ait`를 앱인토스 콘솔에 새 버전으로 등록합니다.

```bash
VITE_API_BASE_URL=https://clearroute-api-production.up.railway.app \
VITE_ALLOW_DEMO=false \
npm run build
```

백엔드는 반드시 `backend` 폴더에서 배포합니다. 저장소 루트에서 실행하면 프런트엔드 빌드로 잘못 인식되어 실패합니다.

```bash
cd backend
railway up --service clearroute-api --path-as-root .
```

자세한 절차와 문제 해결은 **[운영 가이드](docs/운영_가이드_수정_업데이트_배포.md)**에 정리돼 있습니다.

## 보안 원칙

모든 인증값은 환경변수로만 다루며 코드에 직접 적지 않습니다. `.env` 파일은 커밋하지 않습니다. 과거 커밋 이력에 노출된 적이 있는 `DATA_KEY`, `KAKAO_KEY`, `SOOYU_KEY`, `SUPABASE_PW`는 재발급 후 Railway 환경변수를 교체해야 합니다.

## 운영 원칙

앱은 완벽한 접근성을 보장한다고 말하지 않습니다. 확인된 항목과 확인되지 않은 항목을 구분해 보여 주고, 방문 전 재확인을 권합니다. 사용자 제보는 검수를 거치기 전까지 다른 사용자에게 공개되지 않습니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [운영 가이드](docs/운영_가이드_수정_업데이트_배포.md) | 수정, 검증, 배포, 데이터 갱신, 문제 해결 |
| [AI 인계 문서](docs/AI_HANDOFF.md) | 프로젝트 맥락과 인수인계 메모 |
| [출시 전 전수검토](docs/출시_전_전수검토_20260821.md) | 출시 직전 검증 결과 |
| [공식 체크리스트 대조](docs/공식_비게임_체크리스트_대조_20260821.md) | 비게임 출시 가이드 항목별 판정 |
| [반려 대비 보완 번들](docs/반려대비_보완번들_안내.md) | 보완 내용과 재제출 절차 |
| [보완 구현 사양](docs/보완_구현_사양_정리.md) | 식별키·라우팅·모달·공유 구현 기준 |
| [다음 업데이트·보안·사업자 체크리스트](docs/다음_업데이트_보안_사업자_체크리스트.md) | 보완 번들 출시, 보안 키 교체, 사업자 기능 도입 순서 |
| [콘솔 규정](docs/앱인토스_콘솔_규정.md) | 앱인토스 정책과 제약 |
| [제품과 수익화](docs/PRODUCT_AND_REVENUE.md) | 제품 정의와 향후 수익화 방향 |
| [앱인토스 대표 앱 벤치마킹](docs/앱인토스_상위권_비게임앱_벤치마킹_20260823.md) | 공개 성과 사례의 로그인·재방문·수익화 패턴과 클리어루트 적용안 |
| [대표 앱 비교 데이터](docs/앱인토스_대표앱_비교데이터.csv) | 앱별 공개 성과·핵심 루프·로그인·수익화 비교 원자료 |
